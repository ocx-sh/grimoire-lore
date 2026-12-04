---
title: "Desktop app, editor extension, AI agent and test-run telemetry"
topic: "telemetry-use-cases / desktop-and-agent"
agent: "deep-dive researcher (wave 2)"
model: "claude-sonnet-5-5"
date_researched: 2026-12-04
sources_count: 28
scope: >
  Covers what differs for a desktop app or editor extension, an AI agent / LLM application
  (OpenTelemetry GenAI conventions, MCP, what Claude Code, Codex CLI and Gemini CLI emit), and a test
  run (test.* conventions, retries, flaky keys). Builds on TEL-USE-* and TEL-PRIV-* (telemetry-usage.md).
  Does not cover crash reporting depth (crash-and-law), per-language SDK setup, or the JUnit/BEP
  converters (UNVERIFIED here, see Contested).
---

# Desktop app, editor extension, AI agent and test-run telemetry

## Contents

1. Summary
2. Findings: 2.1 Desktop and extension; 2.2 GenAI conventions as of 2026-12; 2.3 Agent spans and correlation;
   2.4 Content as personal data; 2.5 What coding agents emit; 2.6 Test runs; 2.7 Metric sets and trace shapes; 2.8 Experiment
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- GenAI semantic conventions left the main semconv repo: every page under `/docs/specs/semconv/gen-ai/` is a "Moved" stub; the live text is `open-telemetry/semantic-conventions-genai`, first release v0.1.0, depends on semantic-conventions v1.45.0.
- Everything GenAI is **Development** stability as of 2026-12 (README status line, every attribute badge). Pin a version and expect renames; v0.1.0 alone lists about 15 breaking changes.
- `gen_ai.client.token.usage` and `gen_ai.token.type` are gone. Use the counters `gen_ai.client.inference.usage.input_tokens` / `.output_tokens` (cost and totals) and the per-operation histograms `gen_ai.client.inference.operation.input_tokens` / `.output_tokens` (percentiles only).
- `gen_ai.client.operation.duration` no longer covers inference, embeddings, invoke_agent or execute_tool; each has its own duration metric (`gen_ai.client.inference.duration`, `gen_ai.execute_tool.duration`, `gen_ai.invoke_agent.duration`, `gen_ai.client.invoke_agent.duration`).
- Agent span names: `invoke_agent {gen_ai.agent.name}` (INTERNAL in-process, CLIENT remote), `chat {gen_ai.request.model}` (CLIENT), `execute_tool {gen_ai.tool.name}` (INTERNAL). `invoke_workflow` is merged into the internal invoke_agent span.
- Content capture is one switch: `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT` = `NO_CONTENT` (default) | `SPAN_ONLY` | `EVENT_ONLY` | `SPAN_AND_EVENT`; unrecognised value means `NO_CONTENT`. The old `OTEL_SEMCONV_STABILITY_OPT_IN` transition guidance was removed.
- Ten attributes are "content" and gated: input/output messages, system instructions, tool definitions, tool call arguments and result, retrieval query text, prompt variables, memory query text and records.
- `gen_ai.conversation.id` must come from the application; spec forbids a fallback to a fresh UUID, a trace id or a content hash. A session id is not a trace id.
- MCP context rides in `params._meta` as unprefixed `traceparent`/`tracestate`/`baggage` (SEP-414); the server span is parented on it and links the ambient context.
- Coding agents differ on privacy defaults: Claude Code and Codex redact prompts by default; Gemini CLI `logPrompts` defaults to `true` and puts `user.email` on data. Never copy the Gemini default.
- Claude Code exports `TRACEPARENT` to Bash subprocesses only when tracing is on, ignores inbound `TRACEPARENT` in interactive sessions, honours it in `-p`/SDK sessions, and strips `OTEL_*` from children.
- VS Code: gate every send on `env.isTelemetryEnabled`, re-check on `onDidChangeTelemetryEnabled`, prefer `env.createTelemetryLogger` which applies the setting for you. The setting `telemetry.telemetryLevel` has four values (`all`, `error`, `crash`, `off`).
- A Sentry-style DSN or an App Insights connection string is a write-only identifier, safe to ship; a key that can read or query is never shipped in a desktop binary.
- Test conventions `test.case.name`, `test.suite.name`, `test.case.result.status`, `test.suite.run.status` are Development; `cicd.pipeline.*` are Release Candidate.
- Retries are separate test-case spans with an attempt number; Datadog marks them `test.is_retry=true` and does not bill them as test spans.
- Never put test case name, tool name from user input, or session id on a metric; put them on spans and events.
- Local experiment confirmed: with `NO_CONTENT` zero canary strings reach the collector; with `SPAN_ONLY` four content attributes appear and three canaries leak.

## Findings

### 2.1 Desktop app and editor extension

**Host setting is the first gate.** The VS Code extension guide says: "If `isTelemetryEnabled` reports false, even if your setting is enabled, telemetry must not be sent", names `onDidChangeTelemetryEnabled`, and says not to rely on `telemetry.telemetryLevel` alone because it can differ from `isTelemetryEnabled` ([VS Code telemetry guide](https://code.visualstudio.com/api/extension-guides/telemetry)). The typings: `env.isTelemetryEnabled: boolean`, `env.onDidChangeTelemetryEnabled: Event<boolean>`, and `env.createTelemetryLogger(sender, options)` returning a logger with `isUsageEnabled`, `isErrorsEnabled`, `logUsage`, `logError`; `logError` differs in that it still logs when the level is Error+ ([vscode.d.ts](https://raw.githubusercontent.com/microsoft/vscode/main/src/vscode-dts/vscode.d.ts), read lines 10811-10832 and 19762-19869, fetched 2026-12-04). `TelemetryLoggerOptions` has `ignoreBuiltInCommonProperties`, `ignoreUnhandledErrors`, `additionalCommonProperties`.

`telemetry.telemetryLevel` values: `all` (crash, error, usage), `error` (crash and error), `crash`, `off`; extensions are not governed by it ([VS Code telemetry docs](https://code.visualstudio.com/docs/configure/telemetry)). Extension rules from the guide: collect as little as possible, no custom collection that skips consent, no PII, tag a custom setting `telemetry` and `usesOnlineServices`, optional `telemetry.json` listing events.

```ts
// WRONG: own setting only; ignores the host switch
if (vscode.workspace.getConfiguration("my").get("telemetry")) send(event);

// RIGHT: the logger applies host level; own setting can only narrow
const logger = vscode.env.createTelemetryLogger(sender, { ignoreBuiltInCommonProperties: true });
if (myOwnSettingOn) logger.logUsage("cli_spawned", { exit_class: "ok" });
// and pass the decision to the CLI child (TEL-USE-11): never arm it from OTEL_* alone (TEL-USE-07)
env: { ...process.env, ...(vscode.env.isTelemetryEnabled ? {} : { DO_NOT_TRACK: "1" }) }
```

Setting `DO_NOT_TRACK=1` on a spawned CLI is a user's-switch pass-through, not arming; it is allowed by TEL-USE-11 because it narrows. An editor that wraps a CLI (the owner's fleet case) should do exactly this when `isTelemetryEnabled` is false.

**JetBrains.** The IDE data-sharing page says release builds default to sharing off except automatic error reports, EAP builds default on, ids are "random IDs and additionally hashed and salted", and third-party plugins collect on their own: "IntelliJ IDEA settings do not control such data collection" ([JetBrains Data Sharing](https://www.jetbrains.com/help/idea/usage-statistics.html)). So a JetBrains plugin has no host switch to read; it needs its own consent UI. UNVERIFIED: any Platform SDK API exposing the user's data-sharing choice to plugins (search found none).

**Connection strings.** `@vscode/extension-telemetry` says the connection string "can be hardcoded", flushes on disposal (push the reporter onto `context.subscriptions`), adds twelve common properties incl. `common.vscodemachineid`, and documents no offline buffering ([README](https://github.com/microsoft/vscode-extension-telemetry)). Sentry's DSN is "safe to keep public": it only submits events; treat as an identifier ([Sentry DSN](https://docs.sentry.io/concepts/key-terms/dsn-explainer/)). Consequence: a desktop binary may carry a write-only ingest key; it must never carry a key that can read, query or administer. Use one project/key per component and make the endpoint configurable so a leak is rotated without a release.

**Process model.** Electron's main process has full Node.js; the renderer "has no direct access to `require` or other Node.js APIs"; a utility process can host an untrusted or crash-prone component ([Electron process model](https://www.electronjs.org/docs/latest/tutorial/process-model)). Tauri "assume[s] the webview is insecure" and restricts it with CSP and capabilities ([Tauri lifecycle](https://v2.tauri.app/security/lifecycle/)). Design consequence (inference, not stated by either page): export from the main process or Rust core, never the renderer; the renderer sends events over IPC as a closed enum plus bounded fields; the main process owns the consent state, the spool and the endpoint. Each renderer window then cannot widen the allow-list.

**Offline queue and spool.** None of the host docs defines a bounded spool (extension-telemetry documents none). Design rule drawn from TEL-USE-01 and TEL-PRIV-05: spool only when armed, cap by count and bytes, drop oldest, delete on opt-out, never retry beyond a day. The numbers are a recommendation, not sourced; see Contested.

**Session versus installation identity.** Keep the three ids separate: installation id (random UUID v4, TEL-PRIV-02, optional), session id (one per app launch, random), invocation/run id (TEL-PRIV-13). Claude Code is an example of the layering: `user.id` is a random anonymous id in `~/.claude.json`, `session.id` is replaced by `/clear`, `prompt.id` links events of one prompt ([Claude Code monitoring](https://code.claude.com/docs/en/monitoring-usage)).

**Update checks as telemetry.** An update check reveals IP, version and time; list it in the telemetry page with its own switch (TEL-USE-13). Crash hand-off: usage consent never implies crash reporting (TEL-PRIV-12); depth is in crash-and-law.

### 2.2 GenAI conventions as of 2026-12

- Location: all `docs/specs/semconv/gen-ai/*` pages on opentelemetry.io are stubs reading "GenAI semantic conventions have moved to the OpenTelemetry GenAI semantic conventions repository" ([moved stub](https://opentelemetry.io/docs/specs/semconv/gen-ai/)). The repo ([README](https://github.com/open-telemetry/semantic-conventions-genai)) is Weaver-driven (`versions.env` pins Weaver v0.28.0). Read at commit `c95bb3b` dated 2026-12-02, cloned to `~/.cache/research-lang/telemetry-tools/desktop-and-agent/clones/genai`.
- Release: [CHANGELOG v0.1.0](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/CHANGELOG.md) is "First standalone release", lists changes since semantic-conventions v1.41.0, depends on v1.45.0. The GitHub README showed no published release and Schema URL "TODO" (fetched 2026-12-04): UNVERIFIED whether a schema URL is published.
- Stability: [docs/gen-ai/README.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/README.md) says "**Status**: Development"; every `gen_ai.*` attribute and metric badge is Development; `error.type`, `server.*`, `rpc.status_code` are Stable (inherited).
- Docs present: client-inference, client-embeddings, execute-tool, retrieval, client-invoke-agent, gen-ai-agent-spans, events, exceptions, metrics, token-metrics, spans, realtime, anthropic, aws-bedrock, azure-ai-inference, openai, a2a, mcp.
- Opt-in variable: `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT` ([gen-ai-spans.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-spans.md), "Content capture configuration", ~line 560). Not `OTEL_SEMCONV_STABILITY_OPT_IN=gen_ai_latest_experimental`: v0.1.0 removed that transition guidance for instrumentations on v1.36.0 or earlier ([CHANGELOG](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/CHANGELOG.md)). An LLM trained on 2025 text will write the old one.
- Content upload: `OTEL_INSTRUMENTATION_GENAI_CONTENT_HOOK` and `*_ref` attributes (`gen_ai.input.messages_ref` etc., absolute URI) move content to external storage; the spec warns the URI "may expose sensitive storage metadata".
- Prompt event shape: the event `gen_ai.client.inference.operation.details` carries content on a log record ([client-inference.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-inference.md) line 988); the evaluation event is `gen_ai.evaluation.result` with `gen_ai.evaluation.name` (Required), `gen_ai.evaluation.score.value` (double), `gen_ai.evaluation.score.label` (low cardinality), `gen_ai.evaluation.explanation`, `gen_ai.response.id`; "SHOULD be parented to GenAI operation span being evaluated when possible" ([gen-ai-events.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-events.md)). Exceptions are per-operation events: `gen_ai.client.inference.exception`, `gen_ai.client.embeddings.exception`, `gen_ai.client.invoke_agent.exception` (WARN severity).
- Changelog v0.1.0 renames an LLM still gets wrong: `gen_ai.usage.cache_creation.input_tokens` becomes `gen_ai.usage.cache_write.input_tokens`; provider `mistral_ai` becomes `mistral`; `rpc.response.status_code` becomes `rpc.status_code`; `gen_ai.workflow.name` becomes `gen_ai.agent.name`; `gen_ai.system` was replaced by `gen_ai.provider.name` earlier.

Metrics (units from the token-metrics and metrics docs, all Development):

| Name | Instrument | Unit | Use |
|---|---|---|---|
| `gen_ai.client.inference.usage.input_tokens` / `.output_tokens` | Counter | `{token}` | spend, rate, cost proxy; input includes cached, output includes reasoning |
| `gen_ai.client.inference.usage.cache_read.input_tokens` / `.cache_write.input_tokens` / `.reasoning.output_tokens` | Counter | `{token}` | subsets of the above |
| `gen_ai.client.inference.operation.input_tokens` / `.output_tokens` | Histogram | `{token}` | p95/p99 only; "should not be used for total usage or cost" |
| `gen_ai.client.inference.duration` | Histogram | `s` | model latency |
| `gen_ai.execute_tool.duration` | Histogram | `s` | tool latency |
| `gen_ai.invoke_agent.duration`, `.inference_calls`, `.tool_calls` | Histogram | `s`, `{inference_call}`, `{tool_call}` | per invocation |
| `mcp.client.operation.duration`, `mcp.server.operation.duration`, `mcp.*.session.duration` | Histogram | `s` | MCP |

There is no cost metric in the conventions: counters are "a proxy for cost approximation" ([gen-ai-token-metrics.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-token-metrics.md)). Compute cost at query time from tokens times a price table you own; Claude Code does ship `claude_code.cost.usage` (unit USD) as a vendor metric.

### 2.3 Agent spans and correlation

- `invoke_agent {gen_ai.agent.name}`: INTERNAL in-process, CLIENT for a remote agent service; `gen_ai.operation.name` is `invoke_agent` when an LLM drives control flow, `invoke_workflow` when the application does, `invoke_{framework_entrypoint}` otherwise. Not reported when it is an internal implementation detail of another operation ([gen-ai-agent-spans.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-agent-spans.md)).
- `gen_ai.agent.name` "MUST have low cardinality"; with no meaningful name it MUST NOT be captured. `gen_ai.agent.id` is for hosted agents; in-memory instance ids are NOT RECOMMENDED.
- Sampling-relevant attributes must be set at span creation: `gen_ai.agent.name`, `gen_ai.operation.name`, `gen_ai.provider.name`, `gen_ai.request.model`, `server.address`, `server.port`.
- `chat {gen_ai.request.model}` CLIENT (MAY be INTERNAL for in-process); required `gen_ai.operation.name`, `gen_ai.provider.name`.
- `execute_tool {gen_ai.tool.name}` INTERNAL; Required `gen_ai.operation.name`, `gen_ai.tool.name`; Conditionally Required `gen_ai.tool.call.id`, `gen_ai.conversation.id`; Opt-In `gen_ai.tool.call.arguments`, `gen_ai.tool.call.result` ([execute-tool.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/execute-tool.md)). There are also `transfer` and skill variants (`execute_tool {tool} {gen_ai.skill.name}`).
- Structured content: v0.1.0 "Require structured values for JSON-schema-defined attributes on spans and events, removing the JSON-string fallback for spans" (changelog #634). The Python API cannot set a map attribute on a span in the SDK version I used; my experiment (2.8) uses JSON strings and is marked `shortcut`. A reviewer should treat JSON-string content as non-conformant to v0.1.0.

**Agent as a chain of subprocesses.** Correlation applies as for any CLI chain (TEL-CORR-*): the agent injects the carrier into each child's environment, the child reads it once at startup and never mutates its own env. Evidence from a shipping agent: Claude Code gives Bash and PowerShell children `TRACEPARENT` of the active tool span when tracing is active; in `-p` and Agent SDK sessions it reads inbound `TRACEPARENT`/`TRACESTATE` and parents under it; interactive sessions ignore inbound `TRACEPARENT` "so CI or container values aren't picked up accidentally"; it does not pass `OTEL_*` to Bash, hooks, MCP servers or language servers ([Claude Code monitoring](https://code.claude.com/docs/en/monitoring-usage)). So `OTEL_EXPORTER_*` and headers never reach a tool; only the parent context does. A tool that wants its own spans must be configured out of band.

Session versus trace: a trace should be one user turn or one task; a conversation is an application-owned id (`gen_ai.conversation.id`) carried on every span of every trace in the session. The spec's rule: when no id exists "SHOULD NOT populate", and "a new UUID, a trace identifier, or a hash of request content SHOULD NOT be used as a fallback" ([registry gen-ai.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/registry/attributes/gen-ai.md), `gen_ai.conversation.id`). Claude Code's equivalent is `session.id` on all signals plus `prompt.id` (events only, never metrics). A long session that cannot be one trace becomes N per-turn traces; link them with span links added at span creation, because "Links added after Span creation may not be considered by Samplers" ([Trace API spec](https://opentelemetry.io/docs/specs/otel/trace/api/#link)). The spec gives no explicit parent-versus-link rule: UNVERIFIED beyond that.

**MCP.** Inject `traceparent`, `tracestate`, `baggage` unprefixed into `params._meta`; the server uses it as the remote parent and links the ambient context; MCP and HTTP contexts are independent, so HTTP context may be a link ([mcp.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/mcp.md)). Span name `{mcp.method.name} {target}`; attributes `mcp.method.name` (Required), `mcp.session.id`, `mcp.protocol.version`, `mcp.resource.uri` (Opt-In on metrics), `rpc.status_code`; for `tools/call` also set `gen_ai.operation.name=execute_tool` so MCP tool spans group with other tools.

### 2.4 Prompt and tool-argument content is personal data

Spec text: capture "is gated by an explicit user opt-in", default `NO_CONTENT`; `gen_ai.input.messages` carries a warning "likely to contain sensitive information including user/PII data"; a content attribute MUST NOT be reported on a signal that does not reference it. Plus the tool-argument case: arguments are file paths with user names, URLs with tokens. TEL-PRIV-07 and TEL-PRIV-09 already forbid free text and paths in usage telemetry; agent content telemetry is therefore a second, separate, local-or-own-backend stream and never part of usage telemetry. Redaction belongs at the Collector first hop (TEL-PRIV-08), but redaction is pattern-matching and will miss content; the only safe default is not capturing.

### 2.5 What coding agents emit (fetched 2026-12-04)

| | Claude Code | Codex CLI | Gemini CLI |
|---|---|---|---|
| Enable | `CLAUDE_CODE_ENABLE_TELEMETRY=1` | `[otel] exporter = "otlp-http"/"otlp-grpc"` (default `"none"`) | `telemetry.enabled` or `GEMINI_TELEMETRY_ENABLED` (default false) |
| Signals | metrics, logs (events), traces (beta: `CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1`) | logs/events, metrics, headers helper covers traces | logs, metrics, traces (`traces` setting) |
| Names | `claude_code.session.count`, `.token.usage`, `.cost.usage`, `.active_time.total`, `.code_edit_tool.decision`; events `claude_code.user_prompt`, `.tool_result`, `.api_request`, `.api_error`, `.tool_decision`, `.subagent_completed`; spans `claude_code.interaction`, `.llm_request`, `.tool` | `codex.conversation_starts`, `.api_request`, `.user_prompt`, `.tool_decision`, `.tool_result`; metrics `codex.tool.call`, `codex.api_request.duration_ms` | `gemini_cli.*` events and metrics, plus `gen_ai.client.token.usage`, `gen_ai.client.operation.duration` and event `gen_ai.client.inference.operation.details` |
| Prompt content | off: `OTEL_LOG_USER_PROMPTS` | off: `log_user_prompt = false` | **on**: `logPrompts` default `true` |
| Other content flags | `OTEL_LOG_TOOL_DETAILS`, `OTEL_LOG_TOOL_CONTENT`, `OTEL_LOG_ASSISTANT_RESPONSES`, `OTEL_LOG_RAW_API_BODIES`, max 61440 bytes | `otel.log_agent_responses` | `request_text`, `response_text` optional |
| Cardinality | `OTEL_METRICS_INCLUDE_SESSION_ID` default true, `_VERSION` false, `_ACCOUNT_UUID` true | tags `auth_mode`, `originator`, `session_source`, `model`, `app.version` | `session.id`, `installation.id`, `user.email` on all data |
| Temporality | delta by default | UNVERIFIED | UNVERIFIED |

Sources: [Claude Code monitoring](https://code.claude.com/docs/en/monitoring-usage) (page 186,705 chars; first 100,000 read plus the event tail), [Codex advanced config](https://learn.chatgpt.com/docs/config-file/config-advanced) (redirect from developers.openai.com/codex), [Gemini CLI telemetry](https://geminicli.com/docs/cli/telemetry/). Notes: Claude Code uses vendor names and `session.id`; only Gemini CLI emits GenAI-convention names, with a mix. None of the three emits the v0.1.0 token counters. Repository settings cannot set Claude Code exporter variables; managed settings can lock the destination. Gemini CLI's page states it was replaced by Antigravity CLI for unpaid tier on 2026-06-18 (as quoted by the page).

### 2.6 Test runs

- Conventions: `test.case.name`, `test.suite.name`, `test.case.result.status` (`pass`, `fail`), `test.suite.run.status` (`success`, `failure`, `skipped`, `aborted`, `timed_out`, `in_progress`): all **Development** ([test registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/test/)). `cicd.pipeline.run.id`, `cicd.pipeline.task.run.id`, `cicd.pipeline.name`, `cicd.pipeline.result` are **Release Candidate**; `test` is a `cicd.pipeline.task.type` value ([cicd registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/)). The test registry has no attempt number and no retry attribute: UNVERIFIED that none is defined elsewhere in semantic-conventions.
- Retry prior art: Datadog tags retried attempts `@test.is_retry` true, new tests `@test.is_new`, flaky `@test.is_known_flaky`/`@test.is_new_flaky`; default `DD_CIVISIBILITY_FLAKY_RETRY_COUNT` 5; retries "are not billed as test spans" ([Datadog Auto Test Retries](https://docs.datadoghq.com/tests/flaky_tests/auto_test_retries/)). The docs do not say each attempt is a span nor define how flakiness is detected.
- Design (not sourced): key a case by `(test.suite.name, test.case.name)` stable across runs, plus `attempt` (int, 1-based) and the pipeline run id; flaky = same key, same commit, both `pass` and `fail` across attempts or reruns. Emit one span per attempt, never overwrite attempt 1 with the final result; a run-level span carries the suite status.
- Cardinality: test case name is unbounded (thousands per repo, parameterised tests worse). Put it on spans and log records. Metrics get only suite name (bounded) and status; a per-case metric needs a hard cap, for example top-N failing cases from a span query.
- Timestamps: spans built after the fact from JUnit XML must preserve original start and end; JUnit carries only a duration and often a suite `timestamp`. UNVERIFIED: no converter source read; see Contested.

### 2.7 Per-use-case metric sets and trace shapes

**Desktop app / extension** (usage telemetry only, TEL-USE and TEL-PRIV apply):
- Counters: `app.session.count` (attrs: `app.version`, `os.type`, `entrypoint` closed enum), `app.command.count` (`command` closed enum, `outcome` ok|error|cancelled), `app.update.check.count` (`result`).
- Histograms: `app.startup.duration` (s), `app.command.duration` (s). Gauge-like via counter of `app.spool.dropped.count` (reason enum).
- No installation id on metrics.
- Trace shape: usually no traces. If wanted, one local-only trace per user action: `command {command}` (INTERNAL, main process) with a child `cli.spawn` (CLIENT) and the spawned CLI's root span parented via `TRACEPARENT`.

**AI agent:**
- `gen_ai.client.inference.usage.input_tokens`/`.output_tokens` (counters, attrs `gen_ai.request.model`, `gen_ai.provider.name`, `gen_ai.token.modality`), `gen_ai.client.inference.duration`, `gen_ai.execute_tool.duration` (`gen_ai.tool.name` only if a bounded set, else drop), `gen_ai.invoke_agent.duration`, `.tool_calls`, `.inference_calls`, error counts via `error.type` on duration histograms; `gen_ai.client.inference.operation.input_tokens` histogram for p95. Cost is derived at query time.
- Shape (measured in 2.8):

```
invoke_agent demo-agent            INTERNAL  gen_ai.conversation.id
  chat stub-model-1                CLIENT    usage.input_tokens, finish_reasons
  execute_tool read_file           INTERNAL  tool.call.id
    tool.process [subprocess]      INTERNAL  parented via TRACEPARENT
  chat stub-model-1                CLIENT
```
  Sub-agents: a nested `invoke_agent {sub}` under `execute_tool`; the per-session link to other turns is the conversation id plus a span link.

**Test run:**
- Counters `test.case.count` (`test.case.result.status`, `test.suite.name`, `retry` bool), `test.suite.run.count` (`test.suite.run.status`); histograms `test.suite.duration` (s); gauge-style retried-then-passed counter `test.case.flaky.count` by suite only. Names `test.case.count` etc. are project-local (the conventions define attributes, not these metrics): label as custom.
- Shape:

```
cicd run (root, synthesized by closing job)   cicd.pipeline.run.id, run attempt
  task: test                                  cicd.pipeline.task.type=test
    test suite {suite}                        test.suite.name, test.suite.run.status
      test case {case}  attempt=1  fail       test.case.name, test.case.result.status
      test case {case}  attempt=2  pass       (separate span, same key)
```

### 2.8 Experiment: stub agent loop, content capture off versus on

Setup: `otel/opentelemetry-collector-contrib:0.166.0` container `tel-w2-desktop-and-agent-collector` on `127.0.0.1:44718` (OTLP/HTTP), file exporter to scratch; Python venv with `opentelemetry-sdk` 1.45.3 and `opentelemetry-exporter-otlp-proto-http` 1.45.3 under `~/.cache/research-lang/telemetry-tools/desktop-and-agent/venv`. Model stubbed; no AI-provider network. A tool subprocess reads `TRACEPARENT` once. Files: `.agents/research/telemetry-use-cases/scratch/desktop-and-agent/{agent.py,collector.yaml,run.sh,tree.py,out/}`. Run: `sh run.sh <scratch-dir>` (container removed after each mode; `docker ps -a` empty afterwards).

Observed (`out/trees.txt`): one trace id, five spans across two services; the subprocess span is a child of `execute_tool read_file`. Diff of attribute keys between modes (`out/canary.txt`):

```
NO_CONTENT canary hits:
SPAN_ONLY canary hits:   2 alice@example.com   3 launch code 1234   3 secret-project
only with content: ['gen_ai.input.messages', 'gen_ai.output.messages', 'gen_ai.tool.call.arguments', 'gen_ai.tool.call.result']
```

Metrics exported in both modes (`out/*/metrics.jsonl`): `gen_ai.client.inference.duration` s, `gen_ai.client.inference.operation.input_tokens` / `.output_tokens` `{token}`, `gen_ai.execute_tool.duration` s, `gen_ai.invoke_agent.duration` s, `gen_ai.invoke_agent.tool_calls` `{tool_call}`. Two pitfalls hit: `metrics.get_meter()` on the global API with a locally built `MeterProvider` exported nothing (use `mp.get_meter`); and the stub's JSON-string content is non-conformant to v0.1.0 structured values (see 2.3). The first run produced empty metric files for exactly the first reason; evidence kept in this paragraph, not as a file.

## Normative guidance candidates

1. **Gate every send of a host-embedded tool on the host's switch first.** In a VS Code extension, require `vscode.env.isTelemetryEnabled` (or use `createTelemetryLogger`) and re-check on `onDidChangeTelemetryEnabled`; own settings may only narrow. Rationale: the host guide says telemetry must not be sent when it reports false. Verify: `git ls-files -z '*.ts' | xargs -0 -r grep -L -E 'isTelemetryEnabled|createTelemetryLogger'` over files that import a telemetry client must be empty.
2. **When an editor extension spawns a CLI, pass the user's off decision to it as `DO_NOT_TRACK=1`, never arm the CLI with `OTEL_*`.** Rationale: TEL-USE-07, TEL-USE-11. Verify: grep the spawn site for `DO_NOT_TRACK`; a test with `isTelemetryEnabled=false` asserts zero outbound connections from the child.
3. **Ship only write-only ingest keys in a desktop or extension binary; keep read and query credentials out.** Rationale: DSNs and connection strings are identifiers, a read key is a credential. Verify: `git ls-files -z | xargs -0 -r grep -E -i '(api|read|query|admin)[_-]?(key|token)'` in client sources returns no hit that is not on a documented write-only list.
4. **In Electron or Tauri export telemetry from the main process or Rust core; the renderer sends a closed enum over IPC.** Rationale: the renderer is the untrusted tier. Verify: no OTLP/analytics client import under the renderer source root (`grep -E "opentelemetry|posthog|sentry" renderer/`).
5. **Bound the offline spool by count and bytes, drop oldest, delete on opt-out, and never create it unarmed.** Rationale: TEL-USE-01, TEL-PRIV-05; unbounded queues fill disks. Verify: the config has explicit `max_events` and `max_bytes`; an opt-out test asserts the spool dir is absent afterwards.
6. **Keep installation id, session id and run id as three separate random values.** Rationale: derivation links or defeats reset (TEL-PRIV-02, TEL-PRIV-13). Verify: grep that the session id source is `randomUUID`/CSPRNG and not hashed from the installation id.
7. **Pin the GenAI conventions version in code and in the registry check, and treat every `gen_ai.*` name as Development.** Rationale: v0.1.0 has about fifteen breaking changes. Verify: a Weaver `registry check` or `live-check` against the pinned semantic-conventions-genai tag in CI; reviewers grep for the removed names in rule 9.
8. **Never write the old GenAI names.** Verify: `git ls-files -z | xargs -0 -r grep -E 'gen_ai\.client\.token\.usage|gen_ai\.token\.type|gen_ai\.system\b|gen_ai\.usage\.cache_creation|gen_ai\.workflow\.name|gen_ai\.client\.operation\.duration|gen_ai_latest_experimental|rpc\.response\.status_code'` returns nothing outside a dated compatibility note.
9. **Name agent spans exactly:** `invoke_agent {gen_ai.agent.name}`, `chat {gen_ai.request.model}`, `execute_tool {gen_ai.tool.name}`, with `gen_ai.operation.name` set at creation. Rationale: sampling-relevant attributes must exist at span creation. Verify: grep for `start_span\("(invoke_agent|chat|execute_tool)` and check each call passes `gen_ai.operation.name` in the constructor attributes, not a later `set_attribute`.
10. **Record tokens with the counters for spend and the per-operation histograms for percentiles; never compute cost from the histograms.** Rationale: the spec says so. Verify: no `histogram` query named `*.operation.*_tokens` inside a `sum(` cost dashboard (grep dashboard JSON).
11. **Content capture defaults to `NO_CONTENT`, is read only from `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT` (case-insensitive), and an unrecognised value is `NO_CONTENT`.** Verify: unit test table: unset, `""`, `true`, `garbage` all yield zero content attributes; canary test as in 2.8.
12. **Never enable content capture in a pipeline that exports to a shared or third-party backend; if enabled, route it to a separate pipeline with its own retention.** Rationale: prompts and tool arguments carry PII and secrets (spec warning). Verify: Collector config has two pipelines; the shared one has a `redaction` or `attributes` processor deleting the ten content keys, plus a canary test.
13. **Do not set `gen_ai.conversation.id` unless the application owns a conversation id; never fall back to a UUID, trace id or content hash.** Verify: grep for `gen_ai.conversation.id` assignments and confirm the source is a stored session id.
14. **Keep `gen_ai.agent.name`, `gen_ai.tool.name`, `gen_ai.request.model` bounded; never put user-supplied strings, tool arguments or session ids on metric attributes.** Verify: metric attribute allow-list in a constants module (TEL-PRIV-07); a cardinality check on the staging Collector (distinct series per metric below a stated cap).
15. **An agent that spawns tools exports `TRACEPARENT` (and `TRACESTATE`) per child from a copied environment, never `OTEL_EXPORTER_*` headers, and never reads inbound `TRACEPARENT` in an interactive session without an explicit switch.** Rationale: Claude Code's shipped behaviour; a CI-set parent must not capture a developer's session. Verify: grep the spawn code for env construction; test that a child sees `TRACEPARENT` and no `OTEL_EXPORTER_OTLP_HEADERS`.
16. **A tool invoked by an agent reads `TRACEPARENT` once at startup and treats an absent or malformed value as "no parent".** Rationale: TEL-CORR. Verify: unit test with unset, empty, `garbage` values yields a fresh root.
17. **Break a long agent session into one trace per user turn and join turns by `gen_ai.conversation.id` plus span links created at span creation.** Rationale: links added later may not reach samplers. Verify: link construction passes `links=` to `start_span`, not `add_link` after.
18. **MCP clients inject `traceparent`/`tracestate`/`baggage` into `params._meta` unprefixed; MCP servers parent on it and link the ambient context.** Verify: a handshake test captures the JSON-RPC message and asserts `_meta.traceparent`.
19. **Treat agent callers as tags, never as consent inputs** (TEL-USE-10). Do not copy Gemini CLI's `logPrompts=true` default. Verify: default-config test asserts no `prompt` or `response` attribute in exported logs.
20. **Test spans: one span per attempt, key `(suite, case, attempt, pipeline run id)`, `attempt` is a 1-based int, retry is never an overwrite.** Verify: a fixture with a flaky case yields two spans with distinct `attempt` and the same case key.
21. **Do not put `test.case.name` on a metric.** Verify: grep metric-recording calls for `test.case.name`; must be empty.
22. **Spans synthesized from JUnit or similar must carry the original start and end, never conversion time.** Verify: assert `start_time` of the synthesized span equals the source timestamp in a fixture test.
23. **Label project-local metric names as custom** (`test.*` metrics and `app.*` metrics are not in semantic conventions). Verify: the registry marks them `stability: development` with a `custom` note.

## AI-agent angle

| Typical LLM mistake | Smallest check |
|---|---|
| Writes `OTEL_SEMCONV_STABILITY_OPT_IN=gen_ai_latest_experimental` to enable content | grep that string; replace with `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT` |
| Uses `gen_ai.system` and `gen_ai.client.token.usage` with `gen_ai.token.type` | rule 8 grep |
| Puts prompt text on spans by default "for debugging" | canary test, NO_CONTENT default test |
| Sets `gen_ai.conversation.id` to a fresh UUID or `trace_id` | grep assignment source |
| Records `gen_ai.tool.call.arguments` unconditionally | grep: assignments must sit under the capture gate |
| Uses `metrics.get_meter()` after building a local `MeterProvider` (nothing exported) | run the unit with an in-memory reader and assert at least one data point |
| Reads the spec from `opentelemetry.io/docs/specs/semconv/gen-ai/` and cites it | the page is a "Moved" stub; link the genai repo tag |
| Gates a VS Code extension on its own setting only | rule 1 grep |
| Ships a read-capable API key in an Electron renderer bundle | rule 3 and 4 greps |
| Assumes a test runner emits `test.*` spans by itself | check for a converter or plugin in the repo; the conventions define only attributes |
| Names per-case metrics `test.case.duration{test.case.name=...}` | rule 21 grep |

## Contested / evolving

- **GenAI conventions are in flux.** Every group is Development; the repo went standalone in 2026; v0.1.0 breaks token, duration, exception and workflow names. Trend as of 2026-12: more per-operation metrics and structured content attributes; expect further renames before any Stable. Pin and dual-emit when changing.
- **Content on spans versus events.** The spec lets content go to spans, events or both; only `NO_CONTENT` is default. Vendors differ (Gemini CLI default on). Trend: external-storage `*_ref` plus hooks for large content.
- **Offline spool numbers** (cap, age) have no fetched source; the VS Code package documents no buffering. UNVERIFIED recommendation.
- **JUnit/BEP conversion and the `test.*` status.** Only the attribute registry was fetched (Development). I did not read converter source (for example Jenkins or GitHub JUnit exporters): UNVERIFIED whether any sets original timestamps or an attempt attribute.
- **Claude Code traces are beta**, require two switches, and detailed tracing "against production"; the page reads as likely to change.
- **JetBrains plugin consent API** was not found; UNVERIFIED.
- **Tauri updater telemetry and a Tauri/Electron-specific telemetry guide** were not found; the process-split guidance is inference from the security pages.
- **Codex and Gemini metric temporality** UNVERIFIED (Claude Code defaults to delta, which needs a backend that accepts delta).

## Sources

| URL | What | Date/era | Why |
|---|---|---|---|
| https://github.com/open-telemetry/semantic-conventions-genai | GenAI semconv repo README (primary) | 2026-12 | New home; layout, Weaver pin |
| https://github.com/open-telemetry/semantic-conventions-genai/blob/main/CHANGELOG.md | v0.1.0 changelog (primary) | 2026 | Every rename and removal |
| https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/README.md | Status and index (primary) | 2026-12 | Development status |
| https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-agent-spans.md | Agent spans (primary) | 2026-12 | invoke_agent names, cardinality |
| https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/execute-tool.md | Tool spans (primary) | 2026-12 | execute_tool attributes |
| https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-inference.md | Inference spans and events (primary) | 2026-12 | Content attributes, operation.details event |
| https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-spans.md | Content capture config (primary) | 2026-12 | The opt-in variable |
| https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-token-metrics.md | Token metrics (primary) | 2026-12 | Counters vs histograms |
| https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-metrics.md | Duration and agent metrics (primary) | 2026-12 | Metric names and units |
| https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-events.md | Evaluation event (primary) | 2026-12 | gen_ai.evaluation.result |
| https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/mcp.md | MCP conventions (primary) | 2026-12 | _meta propagation |
| https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/registry/attributes/gen-ai.md | Attribute registry (primary) | 2026-12 | conversation.id rule |
| https://opentelemetry.io/docs/specs/semconv/gen-ai/ | Moved stub (primary) | 2026-12 | Proof of relocation |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/test/ | test.* registry (primary) | 2026-12 | Development status |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/ | cicd.* registry (primary) | 2026-12 | RC status |
| https://opentelemetry.io/docs/specs/otel/trace/api/#link | Trace API links (primary) | 2026-12 | Links at creation |
| https://code.claude.com/docs/en/monitoring-usage | Claude Code telemetry docs (primary vendor) | 2026-12 | Names, flags, TRACEPARENT |
| https://learn.chatgpt.com/docs/config-file/config-advanced | Codex CLI otel config (primary vendor) | 2026-12 | Exporter, log_user_prompt |
| https://geminicli.com/docs/cli/telemetry/ | Gemini CLI telemetry (primary vendor) | 2026-12 | logPrompts default true |
| https://code.visualstudio.com/api/extension-guides/telemetry | VS Code extension telemetry guide (primary) | 2026-12 | Host switch rules |
| https://code.visualstudio.com/docs/configure/telemetry | VS Code telemetry levels (primary) | 2026-12 | all/error/crash/off |
| https://raw.githubusercontent.com/microsoft/vscode/main/src/vscode-dts/vscode.d.ts | VS Code API typings (primary) | 2026-12 | Exact API |
| https://github.com/microsoft/vscode-extension-telemetry | extension-telemetry README | 2026-12 | Flush on dispose, no buffer |
| https://www.jetbrains.com/help/idea/usage-statistics.html | JetBrains data sharing | 2026-12 | Plugins not controlled |
| https://www.electronjs.org/docs/latest/tutorial/process-model | Electron process model | 2026-12 | Main vs renderer |
| https://v2.tauri.app/security/lifecycle/ | Tauri security | 2026-12 | Untrusted webview |
| https://docs.sentry.io/concepts/key-terms/dsn-explainer/ | Sentry DSN | 2026-12 | Write-only key |
| https://docs.datadoghq.com/tests/flaky_tests/auto_test_retries/ | Datadog ATR | 2026-12 | test.is_retry |

## Spot-check (independent, 2026-12-04)

Re-fetched primary sources; page text treated as data. Pages over 100k chars were read only in their first 100k.

| Claim | Verdict | Source URL | Correction |
|---|---|---|---|
| `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT`, four values, default `NO_CONTENT`, unrecognised becomes `NO_CONTENT`, case-insensitive | confirmed | https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-spans.md | Spec wording is "SHOULD" (default on unrecognised, case-insensitive parse), not MUST. |
| Gemini CLI `logPrompts` default `true`, `user.email` on all data | confirmed | https://geminicli.com/docs/cli/telemetry/ | `user.email` only "when authenticated"; env var is `GEMINI_TELEMETRY_LOG_PROMPTS`. |
| Claude Code: `TRACEPARENT` to Bash only when tracing on; interactive ignores inbound; `-p`/SDK honours; no `OTEL_*` to children | corrected | https://code.claude.com/docs/en/monitoring-usage | Subprocess `TRACEPARENT` is also gated by `ANTHROPIC_BASE_URL` (unset or Anthropic API) unless `CLAUDE_CODE_PROPAGATE_TRACEPARENT=1`. Rule 15 should mention it. |
| Claude Code content flag max "61440 bytes" (2.5 table) | corrected | https://code.claude.com/docs/en/monitoring-usage | `CLAUDE_CODE_OTEL_CONTENT_MAX_LENGTH` default 61440 is in UTF-16 code units, not bytes. Other defaults (`OTEL_LOG_USER_PROMPTS` off, SESSION_ID true, VERSION false, ACCOUNT_UUID true, two-switch traces) confirmed. |
| VS Code: `isTelemetryEnabled` false means never send; re-check on `onDidChangeTelemetryEnabled`; `telemetryLevel` alone unreliable | confirmed | https://code.visualstudio.com/api/extension-guides/telemetry | Guide page does not mention `createTelemetryLogger`; that claim rests on vscode.d.ts only. |
| `telemetry.telemetryLevel` = all / error / crash / off; extensions not governed | confirmed | https://code.visualstudio.com/docs/configure/telemetry | none |
| Token counters `gen_ai.client.inference.usage.*`; operation histograms not for total or cost | confirmed | https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-token-metrics.md | Not seen: units of histograms and the cache_write/reasoning rows (page truncated); `gen_ai.client.token.usage` absent in first 100k. |
| `gen_ai.conversation.id`: no UUID / trace id / content-hash fallback | confirmed | https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/registry/attributes/gen-ai.md | Wording is "SHOULD NOT", the dive's "spec forbids" (Summary) is stronger than the text. |
| MCP `_meta` unprefixed `traceparent`/`tracestate`/`baggage`; server parents on it, links ambient | confirmed | https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/mcp.md | Unprefixed is "SHOULD", and it departs from MCP's DNS-prefix convention; rule 18 says "unprefixed" without that. |
| `test.*` attrs Development, status enums, no attempt attr; `cicd.pipeline.*` RC; `test` task type | confirmed | https://opentelemetry.io/docs/specs/semconv/registry/attributes/test/ and .../cicd/ | `test` task-type value is also RC. |
| Datadog retry default 5, `@test.is_retry`, retries not billed | confirmed | https://docs.datadoghq.com/tests/flaky_tests/auto_test_retries/ | none |
