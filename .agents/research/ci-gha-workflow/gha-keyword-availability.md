---
title: "Availability, runner floors and GHES status of the 2025-2026 GitHub Actions workflow keywords"
topic: gha-keyword-availability
agent: gha-keyword-availability (group ci-gha-workflow, wave 2)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 26
scope: |
  Covers GA date on github.com, minimum runner version and GHES status for `concurrency.queue`, the background-step family, `case()`, `cache-mode`, YAML anchors, `$/`, `ubuntu-26.04` and the `-latest` mapping, plus the actionlint 1.7.12 and zizmor 1.33.1 response to each, `fromJSON('')` in the runner source, and `paths:` on `merge_group`.
  Does not cover: live hosted runs (NOT MEASURED items name their experiment), GHES behaviour beyond what GHES docs and release notes state, and the semantics of the keywords (see ci-gha-workflow.md).
  Read-only. Fixtures, lint output and the .NET probe sit under `.agents/research/ci-gha-workflow/scratch/gha-keyword-availability/`.
---

# Availability of the 2025-2026 workflow keywords (as of 2026-12-11)

## Table of contents

1. Summary
2. Findings
   1. What the `actions-nga` gate hides
   2. Per-keyword availability
   3. GHES status, release by release
   4. `ubuntu-26.04`, `ubuntu-latest` and larger runners
   5. Local lint experiment: actionlint 1.7.12 and zizmor 1.33.1
   6. `fromJSON('')` in the runner source
   7. `paths:` on `merge_group`
   8. Dated availability table for `references/facts.md`
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Every keyword in scope is github.com and GHEC only. None is documented for GHES 3.19 to 3.23 (3.23 went GA 2026-12-10). A rule that prints one must say so.
- `concurrency.queue: max` shipped 2026-05-07 (changelog). It is evaluated by the service: the runner's own workflow schema has no `queue` key, so there is no runner floor.
- The background family (`background`, `parallel`, `wait`, `wait-all`, `cancel`) was announced 2026-06-25. The runner execution engine first shipped in v2.335.0 (2026-06-08). Self-hosted runners need at least 2.335.0, and 2.336.0 or later is the safer floor (it fixed "canceled background steps should not impact job result").
- `case()` was announced 2026-01-29. The runner added it in v2.331.0 (2026-01-09). Step-level expressions run on the runner, so a self-hosted runner needs at least 2.331.0.
- `cache-mode` is GA on github.com for all plans since 2026-09-10. Runner v2.336.0 added `ACTIONS_CACHE_MODE` for steps. The floor for the keyword itself is UNVERIFIED: enforcement is by the cache service.
- YAML anchors and aliases have worked since 2025-09-18. Merge keys `<<:` are rejected (actionlint says so too). GHES docs gate the anchors section to github.com and GHEC.
- `$/` self-repository references: runner v2.336.0 (2026-07-20) for workflow steps, changelog 2026-07-30. The commit "Accept `$/` in action manifests" (composite `action.yml`) first appears in v2.338.0 (2026-10-06). The docs say "The `$/` syntax is not available in GitHub Enterprise Server".
- `ubuntu-26.04` was in public preview from 2026-06-11 (search result only, UNVERIFIED by fetch) and GA on 2026-09-17. `ubuntu-latest` moved to 26.04 between 2026-10-19 and 2026-11-19. Larger runners are not covered by that move (open [#15505](https://github.com/actions/runner-images/issues/15505)).
- `actions-nga` is a docs feature flag whose data file lists only `fpt` and `ghec`. It hides `queue` and the background family from GHES docs. It does not tell you what the product does on GHES: only the absence from the 3.19-3.23 docs and release notes does.
- actionlint 1.7.12 rejects: `queue`, `background`, `parallel`, `wait`, `wait-all`, `cancel`, `cache-mode` (workflow and job level), `$/` (step and reusable-workflow `uses:`), and the labels `ubuntu-26.04` and `ubuntu-26.04-arm`. It accepts `case()` and anchors.
- zizmor 1.33.1 parses every fixture with no error. It prints a WARN for `parallel` and for anchors ("support is experimental").
- `fromJSON('')` throws at runtime on the runner: `JToken.ReadFrom` on an empty reader raises `JsonReaderException: Error reading JToken from JsonReader. Path '', line 0, position 0.` (reproduced with Newtonsoft.Json 13.0.3). A failed step `if:` fails the step. Service-side contexts (job `if`, matrix) are NOT MEASURED. actionlint flags only the literal `fromJSON('')`.
- `paths:` on `merge_group` is not documented as ignored. It is documented as absent: the `paths` section lists only `push`, `pull_request` and `pull_request_target`, and the `merge_group` section lists only `branches` and `branches-ignore`. actionlint rejects it with an `[events]` error. Runtime behaviour is NOT MEASURED.
- GHA-GATE-03 shim list: queue, background family, cache-mode, `$/` and the two `ubuntu-26.04` labels. Nothing else.

## Findings

### 1. What the `actions-nga` gate hides

`actions-nga` is defined in [data/features/actions-nga.yml](https://raw.githubusercontent.com/github/docs/main/data/features/actions-nga.yml) as "Versioning for Actions NGA (Next Generation Architecture) features" with `versions: fpt: '*'` and `ghec: '*'` and no `ghes` line. The feature was added 2026-03-23 ([commit eff854eca](https://api.github.com/repos/github/docs/commits?path=data/features/actions-nga.yml&per_page=5), PR #60400).

Raw docs source, read 2026-12-11 (scratch copies in `raw/`):

| Gated by `actions-nga` | Where | Effect on the non-gated (GHES) rendering |
|---|---|---|
| Concurrency `queue` text and the `queue: max` example | [actions-group-concurrency.md](https://raw.githubusercontent.com/github/docs/main/data/reusables/actions/actions-group-concurrency.md) lines 1, 13, 103 | GHES prose says "at most one running and one pending job", with no `queue` |
| `jobs.<job_id>.steps[*].background` through `parallel` | [workflow-syntax.md](https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/workflow-syntax.md) line 1088 to 1238 | whole block absent |
| Workflow template availability | [reusing-workflow-configurations.md](https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/reusing-workflow-configurations.md) line 126 | absent |

Other gates in the same files, all different flags:

- `actions-cache-mode` hides `cache-mode` at workflow level (ws.md:419), job level (ws.md:529) and in the reusable-workflow list (reusing-workflow-configurations.md:84). Its data file says: "This feature is dotcom-only and is not available on GitHub Enterprise Server" ([actions-cache-mode.yml](https://raw.githubusercontent.com/github/docs/main/data/features/actions-cache-mode.yml)).
- `case()` sits inside `{% ifversion fpt or ghec %}` ([expressions.md](https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/expressions.md) lines 278-318).
- The anchors section sits inside `{% ifversion fpt or ghec %}` (reusing-workflow-configurations.md:190), and the page intro adds anchors only for `fpt or ghec`.
- `jobs.<job_id>.snapshot` sits under `{% ifversion not ghes %}` (ws.md:513).

What the gate means: it is a docs versioning flag, not a rollout flag. It says "documented for github.com and GHEC only". It does not prove the product refuses the key on GHES. Treat the keywords as unavailable on GHES because the 3.23 rendering of workflow-syntax and expressions contains none of them (0 matches for `queue:`, `background`, `cache-mode`, `case(`, `wait-all`, `anchor` in the fetched [3.19](https://docs.github.com/en/enterprise-server@3.19/actions/reference/workflows-and-actions/workflow-syntax), [3.22](https://docs.github.com/en/enterprise-server@3.22/actions/reference/workflows-and-actions/workflow-syntax) and [3.23](https://docs.github.com/en/enterprise-server@3.23/actions/reference/workflows-and-actions/workflow-syntax) pages; scratch `raw/ghesdocs/`).

### 2. Per-keyword availability

**`concurrency.queue`.** The [changelog of 2026-05-07](https://github.blog/changelog/2026-05-07-github-actions-concurrency-groups-now-allow-larger-queues) says: "Increased queuing can be enabled by adding `queue: max` to the concurrency block in YAML when `cancel-in-progress` is false or not set", up to 100 queued runs per group. The changelog carries no preview wording, so the entry date is the GA date on github.com. The docs reusable gives the values `single` (default) and `max`, and says the combination of `queue: max` and `cancel-in-progress: true` "is not allowed and will result in a workflow validation error". Runner: the schema [workflow-v1.0.json](https://github.com/actions/runner/blob/main/src/Sdk/WorkflowParser/workflow-v1.0.json) has no `queue`, `cache-mode` or `background` key (grep on a runner clone at commit 75697f7, v2.339.0). Queueing is a service function, so there is no runner floor.

**Background family.** [Changelog 2026-06-25](https://github.blog/changelog/2026-06-25-actions-steps-can-now-be-run-in-parallel): "Four new keywords are being introduced" and `parallel` is "syntactic sugar for the 'run these steps concurrently, then continue' pattern". The changelog states no runner version. The [runner releases](https://github.com/actions/runner/releases) show the order: v2.335.0 (2026-06-08) "Background steps execution engine" (PR 4476), "background step deferral infrastructure" (PR 4479) and "SDK types and results plumbing for background step control" (PR 4472); v2.336.0 (2026-07-20) "Canceled background steps should not impact job result" (PR 4482). In a clone, `git grep wait-all` finds `src/Runner.Worker/BackgroundStepCoordinator.cs` at tag v2.335.0 and not at v2.334.0. Docs facts (ws.md): at most 10 concurrent background steps per job; outputs only after `wait` or `wait-all`; an implicit `wait-all` runs before post-job cleanup. A docs line for a minimum runner version does not exist (UNVERIFIED that the service rejects the keywords for older runners; the safe reading is "needs a runner that has the engine").

**`case()`.** [Changelog 2026-01-29](https://github.blog/changelog/2026-01-29-github-actions-smarter-editing-clearer-debugging-and-a-new-case-function): "GitHub Actions expressions now support a case function". Runner release v2.331.0 (2026-01-09): "Add support for case function" (PR 4147), and `ExpressionConstants.cs:12` has `AddFunction<Case>("case", 3, Byte.MaxValue)`: so at least three arguments (one predicate, one value, one default). The runner shipped before the announcement. The docs gate it to fpt and ghec.

**`cache-mode`.** [Changelog 2026-09-10](https://github.blog/changelog/2026-09-10-control-github-actions-cache-access-with-cache-mode): values `read`, `write`, `write-only`, `none`; "Job-level settings override workflow-level settings"; the mode is enforced by the cache service and carries through reusable workflows ("a called workflow cannot receive more cache access than its caller granted"); an explicit `write` or `write-only` on low-trust events adds a warning annotation; "now generally available on all plans" and "generally available on github.com for all GitHub plans". The default is `read` for low-trust events such as `pull_request_target` and `write` for trusted events such as `push`. Runner v2.336.0 added `ACTIONS_CACHE_MODE` (PR 4538, "expose effective cache-mode to steps"). Whether an older self-hosted runner ignores or rejects the key is UNVERIFIED: enforcement is by "scoped cache tokens" ([ws.md:419-423](https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/workflow-syntax.md)).

**YAML anchors.** [Changelog 2025-09-18](https://github.blog/changelog/2025-09-18-actions-yaml-anchors-and-non-public-workflow-templates): "GitHub Actions now supports YAML anchors ... automatically enabled for all GitHub Actions users and repositories". The anchors are resolved by the service when it parses the workflow, so no runner floor is documented. The runner releases list from 2025-09 on has no anchor entry (grep over the 120 latest releases, scratch `raw/rel1.json`).

**`$/`.** [Changelog 2026-07-30](https://github.blog/changelog/2026-07-30-reference-same-repository-actions-with-self-repository-syntax): "This feature requires the GitHub Actions runner to be on version 2.336.0 or newer", "available on github.com", and "now the recommended way to compose actions and reusable workflows within a repository". Runner v2.336.0 (2026-07-20) "feat: add self-repository action reference syntax" (PR 4457). The release notes of v2.338.0 (2026-10-06) add "Accept `$/` self-repository references in action manifests" (PR 4669). Reading: a `$/` in a workflow step needs 2.336.0, and a `$/` inside a composite action's `action.yml` steps needs 2.338.0 (inference from the PR titles; the changelog states only 2.336.0). Docs (ws.md:753-761): no `@ref` suffix; resolves "against the repository of the file it appears in, not the repository that called it"; "The `$/` syntax is not available in GitHub Enterprise Server" (also present in the [GHES 3.23 render](https://docs.github.com/en/enterprise-server@3.23/actions/reference/workflows-and-actions/workflow-syntax)).

### 3. GHES status, release by release

Supported GHES per the docs repo ([enterprise-server-releases.ts](https://raw.githubusercontent.com/github/docs/main/src/versions/lib/enterprise-server-releases.ts)): 3.23, 3.22, 3.21, 3.20, 3.19; 3.23 is the release candidate in that file, and [enterprise-dates.json](https://raw.githubusercontent.com/github/docs/main/src/ghes-releases/lib/enterprise-dates.json) gives GA 2026-12-10. 3.18 reached its deprecation date 2026-10-16.

| GHES | GA | Min. runner (`runner_required_version`) | Release notes name any of the keywords? |
|---|---|---|---|
| 3.18 | 2025-10-14 | not in scope: deprecated 2026-10-16 | not fetched |
| 3.19 | 2025-12-09 | 2.328.0 | no |
| 3.20 | 2026-03-17 | 2.330.0 | no |
| 3.21 | 2026-06-11 | 2.331.0 | no |
| 3.22 | 2026-09-08 | 2.334.0 | no |
| 3.23 | 2026-12-10 | 2.337.0 | no |

Evidence: [data/variables/product.yml](https://raw.githubusercontent.com/github/docs/main/data/variables/product.yml) `runner_required_version` ladder (`<3.20: 2.328.0`, `<3.21: 2.330.0`, `<3.22: 2.331.0`, `<3.23: 2.334.0`, `<3.24: 2.337.0`); I fetched the 64 release-note files for 3.19 to 3.23 from [data/release-notes/enterprise-server](https://github.com/github/docs/tree/main/data/release-notes/enterprise-server) and `grep -l -i -E 'yaml anchor|queue: max|cache-mode|case function|background steps|self-repository|steps in parallel'` matched none (scratch `raw/ghes/`). The Actions notes mention other features (25 `workflow_dispatch` inputs and 10 nested reusable workflows in 3.20, timezone for `cron` in preview in 3.22). 3.18 notes were not available in the docs tree (the directory lists 3-19 to 3-23), so 3.18 is UNVERIFIED; it is past its deprecation date.

A side fact: the GHES 3.23 minimum runner 2.337.0 is above the 2.336.0 floor of `$/`. The runner on GHES could parse `$/` and `case()` (2.331.0 is the 3.21 floor), but the server does not document them for GHES, so a rule must not assume it.

### 4. `ubuntu-26.04`, `ubuntu-latest` and larger runners

- [Changelog 2026-09-17](https://github.blog/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration): the image "is now out of public preview and fully supported for production workflows on both x64 and arm64"; labels `ubuntu-26.04` and `ubuntu-26.04-arm`; `ubuntu-latest` "will migrate from Ubuntu 24.04 to Ubuntu 26.04 ... gradually between October 19 and November 19, 2026". The preview start, 2026-06-11 ("New runner images in public preview"), comes from a search result only: the page itself was not fetched (UNVERIFIED by fetch).
- [runner-images README](https://raw.githubusercontent.com/actions/runner-images/main/README.md) line 23: `ubuntu-latest` or `ubuntu-26.04` for Ubuntu 26.04 x64; line 24: `ubuntu-26.04-arm` for arm64. Lines 41-42: "In general the `-latest` label is used for the latest OS image version that is GA" and the move is announced "with sufficient lead time". The README `-latest` migration section says the move "happens over 1-2 months".
- Larger runners: [#15505](https://github.com/actions/runner-images/issues/15505) "GitHub Actions - Large Runners ubuntu-latest stuck on 24.04", opened 2026-12-10, image version 20261129.29.1. It is open with one staff comment ("We will take a look", 2026-12-10, `v-SergeiRadich`) and no resolution as of 2026-12-11. The mechanism, from [manage-larger-runners.md](https://raw.githubusercontent.com/github/docs/main/content/actions/how-tos/manage-runners/larger-runners/manage-larger-runners.md) line 132-135: a larger runner is a named runner whose image you pick and can change ("You can edit the image of your ... runners if you are using a GitHub-owned image"). So on a larger runner, the label is the runner's name and its image is whatever was chosen at creation or last edit. The docs do not state that an `ubuntu-latest` named larger runner follows the platform label. Conclusion: a rule must not infer the OS from `-latest` on a larger runner. Also, the GHEC larger-runner page lists `macos-latest-large` next to `macos-15-large (latest)`, while the runner-images README line 31 gives `macos-latest-large` for macOS 26 Intel: the two pages disagree today ([GHEC page](https://docs.github.com/en/enterprise-cloud@latest/actions/reference/runners/larger-runners), [README](https://raw.githubusercontent.com/actions/runner-images/main/README.md)).

### 5. Local lint experiment: actionlint 1.7.12 and zizmor 1.33.1

One fixture per keyword under `scratch/gha-keyword-availability/fixtures/.github/workflows/` (`f01` to `f14`, `f14` is a clean control). Commands run from `fixtures/`:

```
actionlint -oneline .github/workflows/fNN-*.yml          # actionlint 1.7.12, output: actionlint.out
zizmor --offline --no-progress --persona pedantic --format plain .github/workflows/fNN-*.yml   # zizmor 1.33.1, output: zizmor.out
actionlint -config-file shim/.github/actionlint.yaml -oneline .github/workflows/f*.yml        # output: actionlint-shim.out
```

Do not run a bare `actionlint` with no file arguments in the scratch tree: it walks up to the enclosing repository and lints its own `.github/workflows`. I did that once by accident (it reported `cache-mode` at `pages.yml:224`, `publish.yml:37`, `validate.yml:71`, which also confirms the fleet's generated workflows trip the same staleness).

| Fixture | Keyword | actionlint 1.7.12 | zizmor 1.33.1 |
|---|---|---|---|
| f01, f02 | `concurrency.queue: max` / `single` | `[syntax-check]` unexpected key "queue" for "concurrency" section. expected one of "cancel-in-progress", "group" | parses; no finding |
| f03 | `background: true`, `wait: [srv]` | `[syntax-check]` unexpected key "background" for step to run shell command; "step must run script with "run" section or run action with "uses" section" | parses; no finding |
| f04 | `parallel:` | `[syntax-check]` step must run script with "run" section or run action with "uses" section | WARN "one or more inputs contains parallel steps; zizmor's support for these is currently experimental" |
| f05 | `cancel:`, `wait-all:` | same two messages as f03 | parses; no finding |
| f06 | `case(...)` in `env:` | clean | clean |
| f07 | `cache-mode:` workflow and job | `[syntax-check]` unexpected key "cache-mode" for "workflow" section; same for "job" section | parses; no finding |
| f08 | anchor `&e` and alias `*e` | clean | WARN "one or more inputs contains YAML anchors" |
| f09 | merge key `<<: *e` | `[syntax-check]` GitHub Actions does not support YAML merge key "<<" | WARN anchors; no merge-key finding |
| f10 | `uses: $/.github/actions/hello` and reusable `uses: $/.github/workflows/reuse.yml` | `[action]` specifying action "$/..." in invalid format because ref is missing; reusable workflow call "$/..." is not following the format | no finding |
| f11 | `ubuntu-26.04`, `ubuntu-26.04-arm` | `[runner-label]` label "ubuntu-26.04" is unknown (and `-arm`) | no finding |
| f12 | `paths:` under `merge_group` | `[events]` "paths" filter is not available for merge_group event. it is only for push, pull_request, pull_request_target events | no finding |
| f13 | `if: ${{ fromJSON('') }}` | `[expression]` broken JSON string is passed to fromJSON() at offset 0: unexpected end of JSON input | no finding |
| f14 | control | clean | only `anonymous-definition` and `concurrency-limits` |

The shim in `fixtures/shim/.github/actionlint.yaml` (labels plus six `ignore:` patterns) turns f01 to f08, f10 and f11 clean. After it, only the three legitimate findings remain (f09 merge key, f12 `paths` on `merge_group`, f13 `fromJSON('')`): the shim hides nothing real in the fixtures. One risk: the message `step must run script with "run" section or run action with "uses" section` is generic, so ignoring it hides a real step that has neither `run` nor `uses`. Scope that ignore to the workflow files that use the background family, and drop it once actionlint ships the keywords.

Latest releases at the time of the experiment: actionlint v1.7.12 (2026-03-30) and zizmor v1.33.1 (2026-11-22), per the consolidated file; the runner is at v2.339.0 (2026-12-10, [runner releases](https://github.com/actions/runner/releases)).

### 6. `fromJSON('')` in the runner source

Source, runner v2.339.0 (commit 75697f7, cloned under `~/.cache/research-lang/exemplars/ci/runner`):

- [`src/Sdk/DTExpressions2/Expressions2/Sdk/Functions/FromJson.cs:16-22`](https://github.com/actions/runner/blob/main/src/Sdk/DTExpressions2/Expressions2/Sdk/Functions/FromJson.cs): `var json = Parameters[0].Evaluate(context).ConvertToString();` then `JToken.ReadFrom(jsonReader)` on a `JsonTextReader` over a `StringReader`, with no empty-string guard.
- [`src/Sdk/Expressions/Sdk/Functions/FromJson.cs:20-47`](https://github.com/actions/runner/blob/main/src/Sdk/Expressions/Sdk/Functions/FromJson.cs): the newer copy. With `StrictJsonParsing` it calls `JsonParser.Parse(json)` and rethrows as `System.Text.Json.JsonException`. Otherwise it keeps the Newtonsoft path and wraps a `JsonReaderException` as "Error parsing fromJson". `StrictJsonParsing` defaults to `false` ("Default to false since this is temporary for telemetry purposes only", `src/Sdk/WorkflowParser/WorkflowFeatures.cs:75`).
- Tests: `src/Test/L0/Worker/StepsRunnerL0.cs:398-399` (`TreatsConditionErrorAsFailure`) evaluates `fromJson('not json')` as a step condition and asserts `TaskResult.Failed`. `src/Test/L0/Worker/PipelineTemplateEvaluatorWrapperL0.cs:816` builds the legacy exception with the exact text `Error reading JToken from JsonReader. Path '', line 0, position 0.`, which is what an empty input produces. No test names the empty string directly.

Experiment (no hosted run): `scratch/gha-keyword-availability/fromjson/Program.cs` mirrors FromJson.cs lines 17-20 (Newtonsoft.Json 13.0.3, .NET SDK 8.0.428 under `~/.cache/research-lang/ci-tools/dotnet`). Observed (`fromjson/out.txt`):

```
[] -> JsonReaderException: Error reading JToken from JsonReader. Path '', line 0, position 0.
[ ] -> JsonReaderException: Error reading JToken from JsonReader. Path '', line 1, position 1.
[null] -> Null
[not json] -> JsonReaderException: Unexpected character encountered while parsing value: n. Path '', line 0, position 0.
[{}] -> Object {}
```

Decision: the dropped gha-expressions-yaml rule 22 is decided for the runner side. An empty or whitespace string makes `fromJSON` throw, and a thrown condition fails the step. The literal `'null'` is safe and yields null. A guard is `fromJSON(x || 'null')`: `''` is falsy in the expression language ([expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions)), so `''` becomes `'null'`. NOT MEASURED: service-side evaluation (job-level `if`, `strategy.matrix`, `with:` of a `uses:` job). The experiment that would settle it is one hosted run of `strategy.matrix: ${{ fromJSON(needs.a.outputs.m) }}` with `m` empty, reading the run's error annotation.

### 7. `paths:` on `merge_group`

- [workflow-syntax.md](https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/workflow-syntax.md): heading line 159 is `on.<push|pull_request|pull_request_target>.<paths|paths-ignore>`; heading line 81 is `on.merge_group.<branches|branches-ignore>`; there is no `merge_group` paths heading.
- [events-that-trigger-workflows.md](https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/events-that-trigger-workflows.md) lines 432-455: for `merge_group`, "You can use the `branches` or `branches-ignore` filter" and nothing else.
- actionlint rejects it (f12). So the answer is: not documented as ignored, and not documented as supported. "Silently ignored" stays UNVERIFIED. Experiment to settle it: a scratch repository with a merge queue, a workflow with `merge_group: paths: ['src/**']` and a PR touching only `docs/`, then read whether the queue run exists. GHA-FLOW-04 does not need the answer, because it forbids the filter either way.

### 8. Dated availability table for `references/facts.md`

All dates as of 2026-12-11. "Floor" means the lowest self-hosted runner that has the engine for the feature. GHES means GHES 3.19 to 3.23.

| Keyword | github.com GA | Runner floor | GHES | Evidence |
|---|---|---|---|---|
| `concurrency.queue: single\|max` | 2026-05-07 | none (service-side) | not on GHES | changelog 2026-05-07; docs gate `actions-nga` (fpt, ghec) |
| `background`, `parallel`, `wait`, `wait-all`, `cancel` | 2026-06-25 | 2.335.0 (2.336.0 advised) | not on GHES | changelog 2026-06-25; runner v2.335.0, v2.336.0; gate `actions-nga` |
| `case(pred, val, ..., default)` | 2026-01-29 (runner 2026-01-09) | 2.331.0 for step-level expressions | not on GHES (docs `fpt or ghec`) | changelog 2026-01-29; runner v2.331.0 |
| `cache-mode` (workflow, job, reusable call) | 2026-09-10 | 2.336.0 for `ACTIONS_CACHE_MODE`; keyword floor UNVERIFIED | not on GHES | changelog 2026-09-10; feature file comment "dotcom-only" |
| YAML anchors and aliases (no `<<:`) | 2025-09-18 | none documented (parse-time) | not documented on GHES (docs `fpt or ghec`) | changelog 2025-09-18 |
| `$/` self-repository `uses:` | 2026-07-30 | 2.336.0 in workflow steps; 2.338.0 in composite `action.yml` (inferred) | not on GHES (stated in docs) | changelog 2026-07-30; runner v2.336.0, v2.338.0 |
| `ubuntu-26.04`, `ubuntu-26.04-arm` | preview 2026-06-11 (UNVERIFIED by fetch); GA 2026-09-17 | n/a (hosted image) | n/a | changelog 2026-09-17 |
| `ubuntu-latest` | 26.04 since the rollout 2026-10-19 to 2026-11-19 | n/a | n/a | changelog 2026-09-17; README line 23 |
| `ubuntu-latest` on larger runners | not moved as of 2026-12-11 for the reporter | n/a | n/a | [#15505](https://github.com/actions/runner-images/issues/15505), open |

## Normative guidance candidates

1. **GHA-FLOW-10 (replace the gate sentence).** "`queue: max` exists only on github.com and GHEC (since 2026-05-07). A workflow that must also run on GHES uses `cancel-in-progress: false` only, and accepts that a newer pending run replaces an older one. Never combine `queue: max` with `cancel-in-progress: true`."
   - Rationale: the key is documented only under the `actions-nga` flag (fpt, ghec), and GHES 3.19-3.23 docs describe one running plus one pending run.
   - Verify: `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -n -E -A2 'queue: *max'` shows no `cancel-in-progress: true` in the same block. For a GHES-targeted repository the same grep prints nothing.
2. **GHA-FLOW-17 (replace the gate sentence).** "The background family exists only on github.com and GHEC (since 2026-06-25). On self-hosted runners it needs runner 2.335.0 or later, and 2.336.0 or later is the recommended floor. Never use it in a workflow that must run on GHES."
   - Rationale: engine first shipped in v2.335.0, and v2.336.0 fixed cancelled background steps; docs gate the block.
   - Verify: `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -n -E '^ +- +(parallel|wait|wait-all|cancel):|^ +background: *true'` lists the uses. Each file needs a runner-floor note, or `runs-on` must be a GitHub-hosted label (reading heuristic).
3. **GHA-FLOW-21 (add the gate).** "`case()` needs github.com or GHEC, and a self-hosted runner at 2.331.0 or later for step-level conditions. It takes at least three arguments: predicate, value, default."
   - Rationale: runner v2.331.0 added it; `ExpressionConstants.cs:12` fixes the arity; docs gate it to fpt and ghec.
   - Verify: `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -n -E 'case\('` lists uses; compare to the repository's runner floor and GHES target.
4. **GHA-FLOW-25 (add the gate).** "Anchors and aliases need github.com or GHEC (since 2025-09-18). GHES docs do not document them. Never use `<<:`." Keep the existing verification (`grep -n -E '<<:'` prints nothing).
   - Rationale: changelog 2025-09-18; actionlint 1.7.12 reports the merge key as `[syntax-check]`; zizmor warns that anchor support is experimental.
5. **GHA-CACHE row (cache-mode).** "Declare `cache-mode` explicitly on jobs that restore or save caches in workflows reachable from untrusted triggers: `read` (restore only), `write-only` and `none` are the other values; `write` on a low-trust event needs a reason. `cache-mode` exists only on github.com and GHEC (GA 2026-09-10) and needs runner 2.336.0 for `ACTIONS_CACHE_MODE`."
   - Rationale: job-level overrides workflow-level; a called workflow cannot exceed its caller; explicit `write` or `write-only` on low-trust events adds a warning annotation.
   - Verify: `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -n -E 'cache-mode: *(write|write-only)'` lists each grant: each must sit on a trusted event (reading heuristic).
6. **GHA-FLOW-29 (new, SHOULD).** "Reference an action or reusable workflow of the same repository as `$/path` (no `@ref`, no checkout), only when every runner is at 2.336.0 or later (2.338.0 inside a composite `action.yml`) and the repository is not on GHES. Otherwise use `./path` after a checkout."
   - Rationale: `$/` resolves to the running commit and keeps SHA pinning intact; unavailable on GHES (docs).
   - Verify: `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' '*action.yml' '*action.yaml' | xargs -0 -r grep -n -E 'uses: *\$/[^ ]*@'` prints nothing (an `@ref` after `$/` is invalid).
7. **GHA-FLOW-16 (add one sentence).** "On a larger runner, `-latest` is a name chosen by the owner, not a platform alias: do not infer the OS from it. State the image in the runner's settings, or use a pinned platform label." Source: [#15505](https://github.com/actions/runner-images/issues/15505) open as of 2026-12-11.
   - Verify: reading heuristic on `runs-on: { group: ..., labels: ... }` and `*-latest-*core*` labels.
8. **GHA-FLOW-04 (confirm, add wording).** "Never put `paths` or `paths-ignore` on `merge_group`: the docs list `paths` only for `push`, `pull_request` and `pull_request_target`, and actionlint 1.7.12 reports it as an `[events]` error." Rule stays MUST and unchanged otherwise.
   - Verify: `actionlint` reports no `"paths" filter is not available for merge_group`.
9. **GHA-EXPR-NN (new from dropped rule 22, SHOULD).** "Never pass a value that can be empty to `fromJSON()`. Write `fromJSON(x || 'null')` or give the producer a default of `'[]'` or `'{}'`."
   - Rationale: runner source `FromJson.cs:16-22` and the probe in section 6: `''` throws `JsonReaderException`, and a thrown `if:` fails the step. Service-side contexts are NOT MEASURED.
   - Verify: `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -n -E "fromJSON\((needs|steps|env|inputs|github)[^|]*\)" | grep -v -F '||'` lists unguarded calls: read each producer. actionlint catches only the literal `fromJSON('')`.
10. **GHA-FLOW-27 and GHA-GATE-03 (shim list, exact).** The staleness shim lists exactly these seven names for actionlint 1.7.12: `ubuntu-26.04`, `ubuntu-26.04-arm` (labels); `queue` (concurrency); `background`, `parallel`, `wait`, `wait-all`, `cancel` (steps); `cache-mode` (workflow and job); `$/` (step and reusable `uses:`). `case()`, anchors and `ubuntu-latest` need no shim. Config:
    ```yaml
    # .github/actionlint.yaml, dated 2026-12-11, remove each entry when actionlint releases it
    self-hosted-runner:
      labels: [ubuntu-26.04, ubuntu-26.04-arm]
    paths:
      .github/workflows/**/*.yml:
        ignore:
          - 'unexpected key "queue" for "concurrency" section'
          - 'unexpected key "background" for step'
          - 'unexpected key "cache-mode" for'
          - 'step must run script with "run" section or run action with "uses" section'
          - 'specifying action "\$/.+" in invalid format'
          - 'reusable workflow call "\$/.+" at "uses" is not following'
    ```
    - Rationale: this config turned every keyword fixture clean and left the three real findings (section 5).
    - Verify: `git ls-files -z '.github/actionlint.yaml' '.github/actionlint.yml' | xargs -0 -r grep -n -E 'labels:|ignore:'` shows only dated entries from this list. The `step must run script` pattern is broad: scope it to the files that use the background family.
11. **Version-gate sentence for every rule that prints one of these keywords.** "As of 2026-12-11 this is github.com and GHEC only; GHES 3.19 to 3.23 do not document it." Print the runner floor next to it where the table in section 8 has one.
    - Verify: reading heuristic: each of `queue`, `background`, `case(`, `cache-mode`, `$/` and anchors in a rule file sits within two lines of a gate statement.

## AI-agent angle

- An agent trained before mid-2026 does not know `queue`, `background`, `parallel`, `wait`, `cancel`, `cache-mode` or `$/`, and "fixes" the actionlint errors by deleting them. Check: diff review for removed keys (GHA-FLOW-27) and the seven-name shim.
- An agent that knows `queue` invents siblings: `max-queued`, `queue: fifo`, `queue: 5`. Only `single` and `max` exist. Check: `grep -n -E 'max-queued|queue: *(fifo|[0-9])'` (GHA-FLOW-10).
- An agent writes `uses: $/path@v1` or `uses: owner/repo/path@$/...`. The `@ref` form after `$/` is invalid. Check: the grep in candidate 6.
- An agent copies `case()` or background steps into a GHES-targeted repository, because the keywords look like plain syntax. Check: candidate 11.
- An agent assumes `ubuntu-latest` is 22.04 or 24.04 everywhere, including larger runners. Check: GHA-FLOW-16 grep and the larger-runner sentence.
- An agent passes `fromJSON(needs.x.outputs.y)` with a possibly empty `y`, because the expression "looks safe". Check: candidate 9.
- An agent adds `paths:` to `merge_group` to "save minutes". Check: actionlint `[events]`.
- An agent treats a docs sentence like "now generally available" as proof for GHES. Check: the GHES column of section 8 always comes from the GHES render or the release notes.

## Contested / evolving

- **actionlint staleness.** As of 2026-12-11 the latest release is v1.7.12 (2026-03-30), and it rejects all seven shim names. The `ubuntu-26.04` label fix (issue 742) is closed and unreleased per the consolidation. Trend: the shim shrinks at the next actionlint release.
- **zizmor and the new syntax.** zizmor 1.33.1 treats `parallel` steps and anchors as experimental (WARN), and sees no problem in `queue`, `background` or `cache-mode`. Whether future zizmor audits will cover background steps (for example secrets exposed to a long-running step) is not announced.
- **Larger-runner `-latest`.** #15505 is open and unanswered beyond an acknowledgement. Two GitHub-owned pages disagree on which macOS image `macos-latest-large` means. Trend: expect a doc fix or a platform fix within weeks. Do not write a rule that depends on either.
- **GHES.** GHES 3.23 went GA 2026-12-10. A GHES 3.24 release candidate is planned for 2027-02-23 ([enterprise-dates.json](https://raw.githubusercontent.com/github/docs/main/src/ghes-releases/lib/enterprise-dates.json)); whether it carries any of these keywords is unknown. Re-check the 3.24 docs render then.
- **Preview versus GA wording.** None of the `queue`, background or `$/` changelog entries uses "public preview" or "generally available" (only `cache-mode` and Ubuntu 26 do). This file reads the entry date as the GA date on github.com. If GitHub later labels `queue` or background steps a preview, the rule wording ("since") needs revisiting.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/workflow-syntax.md | Raw docs source of workflow syntax (primary) | main, read 2026-12-11 | The `ifversion` gates, `$/`, background block, `cache-mode` |
| https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/expressions.md | Raw docs source of expressions (primary) | main, 2026-12-11 | `case()` gate, `fromJSON` |
| https://raw.githubusercontent.com/github/docs/main/data/reusables/actions/actions-group-concurrency.md | Concurrency reusable with the `queue` text (primary) | main, 2026-12-11 | What the `actions-nga` gate swaps |
| https://raw.githubusercontent.com/github/docs/main/data/features/actions-nga.yml | Feature flag definition (primary) | added 2026-03-23 | Versions are `fpt` and `ghec` only |
| https://raw.githubusercontent.com/github/docs/main/data/features/actions-cache-mode.yml | Feature flag definition (primary) | 2026-09-10 | "dotcom-only" comment |
| https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/reusing-workflow-configurations.md | Raw docs with the anchors section (primary) | main, 2026-12-11 | Anchors gated to `fpt or ghec` |
| https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/events-that-trigger-workflows.md | `merge_group` event docs (primary) | main, 2026-12-11 | Only `branches` filters documented |
| https://github.blog/changelog/2026-05-07-github-actions-concurrency-groups-now-allow-larger-queues | Changelog: `queue: max` (primary) | 2026-05-07 | GA date and the 100-run cap |
| https://github.blog/changelog/2026-06-25-actions-steps-can-now-be-run-in-parallel | Changelog: background family (primary) | 2026-06-25 | The five keywords named |
| https://github.blog/changelog/2026-09-10-control-github-actions-cache-access-with-cache-mode | Changelog: `cache-mode` (primary) | 2026-09-10 | Values, defaults, GA wording |
| https://github.blog/changelog/2026-01-29-github-actions-smarter-editing-clearer-debugging-and-a-new-case-function | Changelog: `case()` (primary) | 2026-01-29 | Announcement date |
| https://github.blog/changelog/2025-09-18-actions-yaml-anchors-and-non-public-workflow-templates | Changelog: YAML anchors (primary) | 2025-09-18 | Enabled for all users |
| https://github.blog/changelog/2026-07-30-reference-same-repository-actions-with-self-repository-syntax | Changelog: `$/` (primary) | 2026-07-30 | "runner ... 2.336.0 or newer" |
| https://github.blog/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration | Changelog: Ubuntu 26 GA (primary) | 2026-09-17 | Rollout window for `ubuntu-latest` |
| https://github.com/actions/runner/releases | Runner release notes, fetched via the releases API (primary) | v2.331.0 to v2.339.0 | The release that added each keyword |
| https://github.com/actions/runner/blob/main/src/Sdk/DTExpressions2/Expressions2/Sdk/Functions/FromJson.cs | Runner source of `fromJSON` (primary) | v2.339.0 | Lines 16-22: no empty guard |
| https://github.com/actions/runner/blob/main/src/Sdk/Expressions/Sdk/Functions/FromJson.cs | Newer `fromJSON` with `StrictJsonParsing` (primary) | v2.339.0 | Flag off by default |
| https://github.com/actions/runner/blob/main/src/Test/L0/Worker/StepsRunnerL0.cs | Runner tests (primary) | v2.339.0 | Condition error fails the step |
| https://raw.githubusercontent.com/github/docs/main/src/ghes-releases/lib/enterprise-dates.json | GHES release calendar (primary) | 2026-12 | GA dates 3.19 to 3.23 |
| https://raw.githubusercontent.com/github/docs/main/src/versions/lib/enterprise-server-releases.ts | Supported GHES list (primary) | 2026-12 | 3.19 to 3.23 supported |
| https://raw.githubusercontent.com/github/docs/main/data/variables/product.yml | `runner_required_version` ladder (primary) | 2026-12 | Minimum runner per GHES release |
| https://github.com/github/docs/tree/main/data/release-notes/enterprise-server | GHES release notes 3.19 to 3.23 (primary) | 2025-12 to 2026-12 | None names the keywords |
| https://docs.github.com/en/enterprise-server@3.23/actions/reference/workflows-and-actions/workflow-syntax | Rendered GHES 3.23 docs | 2026-12 | Shows `$/` "not available" and no `queue` or background |
| https://raw.githubusercontent.com/actions/runner-images/main/README.md | Runner images README | 2026-12 | Label table, `-latest` policy |
| https://github.com/actions/runner-images/issues/15505 | Larger-runner `ubuntu-latest` issue | opened 2026-12-10, open | Current status of the large-runner mapping |
| https://raw.githubusercontent.com/github/docs/main/content/actions/how-tos/manage-runners/larger-runners/manage-larger-runners.md | Larger-runner management docs | main, 2026-12-11 | The image is chosen per runner |
| https://github.blog/changelog/2026-06-11-new-runner-images-in-public-preview/ | Ubuntu 26.04 public preview (search result only, page not fetched) | 2026-06-11 | UNVERIFIED by fetch |
