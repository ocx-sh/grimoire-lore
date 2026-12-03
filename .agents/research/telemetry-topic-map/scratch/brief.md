# Worker brief — telemetry program (read in full before working)

These blocks are context for you, not content to reproduce.

Date: 2026-12-04. Repository root for outputs (a git worktree):
`/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry`
All output paths below are relative to it. Write ONLY your own output file
(plus scratch files under `.agents/research/telemetry-topic-map/scratch/<your-slug>/`).
Never run git commands that change state. Every other repository is read-only.

## PROJECT CONTEXT

- grimoire-lore publishes AI-agent configuration (rules and skills) that coding
  agents load while they work, with no human in the loop. This program adds a
  telemetry set: OpenTelemetry-first observability (traces, metrics, logs,
  profiles) AND opt-in usage telemetry / crash reporting for developer tools.
- Adopting fleet under `/home/mherwig/dev` (`ocx-sh/*`, `grimoire-rs/*`): mostly
  Rust CLIs (`ocx`, `grim`, mirrors, indexers), Python and C# SDKs wrapping a
  CLI, TypeScript (indexer, VS Code extension, GUI), doc sites, installers,
  GitHub Actions pipelines chaining many short tool invocations.
- Published artifacts must serve ANY team, so they cover every language the
  catalog supports: Rust, Python, TypeScript/JavaScript, Go, Swift, C#/.NET,
  Java, Kotlin, C++, POSIX shell/Bash, PowerShell; and build tools Bazel,
  CMake, Gradle, Maven, Nix, Cargo.
- Use cases to distinguish: CLI, long-running service, CI pipeline, build tool,
  library, batch job, desktop app, AI agent.
- The owner's sharpest question: sustaining identity across invocations — a
  short-lived process that is one step of something larger (CI pipeline/run id,
  parent trace in TRACEPARENT, resource attributes, baggage, a run id shared
  across machines and retries).
- The owner also wants analysis: the best metrics per use case, and
  ready-to-use queries and dashboard designs. DuckDB and Grafana are examples,
  not the scope; tool choice is a research output.
- Rules are vendor-neutral; backend nuances go in one dated reference.
- Era: late 2026. Your training data is stale on OpenTelemetry stability
  levels, semantic-convention names, env-var names and SDK versions. FETCH and
  date them; never write them from memory.

## ALREADY COVERED (do not re-tread; route to it)

Per-language logging and CLI stream discipline (stdout for data, stderr for
diagnostics, exit codes, log levels, structured-log library choice) in the
language sets: rust, python, go, csharp research `*-observability.md` under
`.agents/research/`. Documentation-site analytics (`docs-observability`),
marketing attribution (`marketing-measurement`).

## SOURCE DISCIPLINE

- Load the web tools first (ToolSearch "select:WebFetch,WebSearch"), then research.
- Actually FETCH primary sources (specs, official docs, source code, release
  notes); never write from search snippets. Every non-obvious claim carries an
  inline markdown link to the exact URL read.
- Date everything version-, stability- or era-specific ("as of 2026-12").
- No "it depends" without saying what it depends on.

## SCOUT CONTRACT

You are a LANDSCAPE SCOUT. Your job is NOT to answer questions — it is to
DISCOVER which questions exist. Survey your corpus and come back with the
topics an expert must be expert in, ranked by how much each changes real
telemetry quality.

Output file structure:
1. YAML frontmatter: title, corpus, agent, model, date_researched, sources_count.
2. "## What was surveyed" — the sources actually fetched, with URLs.
3. "## Candidate topics" — table: slug | topic (phrased as a QUESTION, not a
   subject area) | why it matters | source URL | already-covered? (yes/partial/no)
   | priority (high/medium/low) for the project shape above. Aim for 25-45
   candidates. Include the ones that sound boring but bite: flush on exit of a
   short-lived process, fork and exec, clock skew, cardinality, units, id
   formats, sampling consistency across processes, env-var precedence, opt-out
   precedence, PII in attributes, offline and air-gapped operation, telemetry
   cost on startup time, schema evolution, retries and duplicate ids.
4. "## Surprises" — anything that contradicts common belief or the project
   context above.
5. "## Sources" — table: URL | what it is | date/era.

Return (max 30 lines): the path, the source count, and the top 15 candidates
as `slug — why`.

## GROUNDING CONTRACT

You are producing a numbers-first audit so a later authoring pass is grounded
in what is actually there. YAML frontmatter (title, agent, model, scope,
method). `method` describes the exact commands used so every number is
re-runnable; inline each command next to its result. Every claim needs a
file:line citation. The requester's assumptions are HYPOTHESES; if
measurements contradict them, say so plainly with counts — that is the most
valuable result. Read-only tools only. End with "## Smells" (ranked) and
"## Patterns worth encoding".

Return (max 35 lines): path, headline numbers, top smells, top patterns.
