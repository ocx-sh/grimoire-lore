---
title: Telemetry — phase 0 frame
program: telemetry
date: 2026-12-04
method: research-lang, ported from a programming language to a cross-language practice domain (emitting, correlating, transporting and analysing telemetry from software)
status: active
branch: telemetry worktree (.agents/worktrees/telemetry) — research and artifacts land on branch `telemetry`, not `main`
---

# Telemetry — the frame

Written before any worker was spawned. Everything below is a hypothesis the
grounding wave may overturn; corrections are appended at the bottom, never
edited into the body.

## The domain and its era

Two halves share one program because they share the pipeline, the identifiers
and the privacy constraints.

- **Observability** — traces, metrics, logs and profiles, OpenTelemetry-first
  (API, SDK, OTLP, semantic conventions, Collector), for command-line tools,
  long-running services, CI pipelines, build tools, libraries and batch jobs.
- **Usage telemetry** — opt-in product analytics and crash reporting for
  developer tools: what to collect, consent and disclosure, anonymous
  identifiers, CI detection, opt-out conventions, the law around it.

Era: late 2026. OpenTelemetry signals, semantic conventions (including the
CI/CD and process conventions), declarative configuration, the Collector and
every language SDK moved in the last 24 months, and every worker's training
data predates part of that. Stability levels, environment-variable names,
attribute names and SDK versions are fetched and dated; none is written from
memory.

## The owner's questions (the seed, not the scope)

1. Per-language detail for every language the catalog supports: Rust, Python,
   TypeScript/JavaScript, Go, Swift, C#/.NET, Java, Kotlin, C++, POSIX shell
   and Bash, PowerShell; plus the build tools the catalog covers (Bazel,
   CMake, Gradle, Maven, Nix, Cargo).
2. How to integrate it best: where instrumentation lives, how it is
   configured, how it is switched off, what it costs.
3. Nuances per use case: CLI, service, CI pipeline, build tool, library,
   batch job, desktop app, AI agent.
4. Common patterns that are not specific to a language.
5. **Sustaining knowledge across invocations**: a short-lived process that is
   one step of something larger — a CI pipeline id, a parent trace carried in
   `TRACEPARENT`, resource attributes, baggage, a run id shared across
   machines and retries.
6. **Analysis and dashboards** (added by the owner mid-frame): the program
   must itself know the best metrics per use case and ship exemplary or
   ready-to-use queries and dashboard designs. DuckDB and Grafana were the
   owner's examples, not the scope: the tool choice is a research output
   (SQL engines over exported files, PromQL, TraceQL, LogQL, dashboards as
   code, alerting and service-level objectives).

## Owner decisions (2026-12-04)

| Decision | Value |
|---|---|
| Scope | Both halves, OpenTelemetry-first |
| Vendors | Vendor-neutral rules; one dated reference covers backend nuances (Grafana stack, Jaeger, Prometheus, Honeycomb, Datadog, Sentry, PostHog) and CI-native surfaces (GitHub Actions, GitLab, Buildkite) |
| Other repositories | Read-only. The fleet is measured for grounding; local throwaway backends may be run to verify rules. No pull requests, issues or commits elsewhere |
| Release | One-time grant for this program: merge the program pull request to `main` once CI is green, watch the publish workflow, merge the announce pull request it opens. Stop and report instead if CI is red twice on one SHA for a non-infrastructure reason |

## The adopting codebases

The fleet under `/home/mherwig/dev`: the OCX family (`ocx-sh/*`) and the
Grimoire family (`grimoire-rs/*`). Mostly Rust command-line tools (`ocx`,
`grim`, mirrors, indexers), Python and C# SDKs that wrap a CLI, TypeScript
(indexer, VS Code extension, GUI), Astro and MkDocs sites, installers, and
GitHub Actions pipelines that chain many short tool invocations.

The fleet is the grounding target, not the only audience: published artifacts
must serve any team instrumenting software, so an exemplar corpus of public
repositories is measured alongside it. Exemplars are cloned to
`~/.cache/research-lang/exemplars/telemetry` and deleted on landing.

## Already covered by this catalog

Each language set has an observability section in its research and rules
(`rust-docs-observability`, `python-observability`, `go-observability`,
`csharp-observability`), mostly logging and stream discipline for CLIs.
`docs-observability` and the `docs-instrument` skill cover documentation-site
analytics. `marketing-measurement` covers marketing attribution. The CLI
exit-code and stream contracts live in the language sets and `ux-cli`. The new
set routes to these and does not restate them; where it contradicts one, the
contradiction is a finding and the older rule is revised.

## The intended artifact set (a hypothesis for the map to revise)

| Kind | Candidate | Loads when |
|---|---|---|
| Rule + reference skill | `telemetry-quality` (index + depth files: one per language, one per use case, correlation, privacy, pipeline) | editing instrumentation code, telemetry configuration, Collector or CI pipeline files |
| Skill | `telemetry-instrument` | adding telemetry to a codebase that has none or too little |
| Skill | `telemetry-correlate` | carrying identity across processes, pipeline steps, retries and machines |
| Skill | `telemetry-analyze` | querying exported telemetry, choosing metrics, building dashboards and alerts |
| Skill | `telemetry-review` | reviewing instrumentation against the ruleset |
| Bundle | `telemetry-essentials` | — |

## Corrections

(appended as grounding and scouting land)

### 2026-12-04, after grounding and scouting

- **"The fleet has no exported telemetry" is wrong.** `ocx` and `grim` each
  ship an opt-in OTLP/HTTP usage exporter, and seven repositories push CI
  timings as OTLP traces to a fleet collector
  ([fleet-inventory](telemetry-audit/fleet-inventory.md)). The program
  reviews and unifies an existing design; it does not introduce one.
- **Trace context is absent by decision, not by omission.** `TRACEPARENT`
  appears zero times in the fleet, an `ocx` ADR rejects it, and the catalog's
  one rule on it (`CS-OBS-29`) forbids injecting it
  ([catalog-inventory](telemetry-audit/catalog-inventory.md),
  [invocation-chains](telemetry-audit/invocation-chains.md)). The program
  researches the carrier on its merits and records any disagreement with that
  decision as a finding for the owner.
- **Run identity exists on the platform and is unused by the tools.** Every
  step sees `GITHUB_RUN_ID`; only `ocx` exports it, nothing exports the run
  attempt, and dispatch hops start a new run with no link back.
- **Opt-out is the measured norm among exemplars** (7 of 10 usage-telemetry
  tools), and only 3 of 19 honour `DO_NOT_TRACK`
  ([exemplars](telemetry-audit/exemplars.md)). The fleet's opt-in stance is
  the minority position; the rules state a default and its evidence.
- **The catalog layout is one rule file plus a `<stem>-reference` skill**, not
  a rule directory. The artifact set above follows that shape.
- **Scouts disagree on the env-carrier specification's status** (Stable versus
  Release Candidate). A dive fetches the specification text and settles it.
