---
title: The GitHub reusable-workflow contract (interface, permissions, secrets, references, limits) as of 2026-12
topic: gha-reusable-workflows
agent: deep-dive researcher gha-reusable-workflows (group ci-gha-reuse, wave 1)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 15
scope: |
  Covers `on.workflow_call`, the calling job (`jobs.<id>.uses/with/secrets`), limits, permissions ceiling, secrets, refs and re-run, dispatch input limits, reusable-workflow vs composite decision, lint coverage (actionlint 1.7.12, zizmor 1.33.1) and `act` 0.2.99 behaviour.
  Not covered: pin/lock policy (gha-pin-or-lock), composite-action authoring detail (action-authoring dive), release/testing of units (gha-unit-test-release). Runtime behaviour on github.com was not run (no pushes allowed); items that need a real run are marked UNVERIFIED.
---

# The GitHub reusable-workflow contract (as of 2026-12)

## Table of contents
1. Summary
2. Findings (1 interface, 2 limits, 3 env/outputs, 4 permissions, 5 secrets, 6 references and re-run, 7 concurrency/matrix/names, 8 dispatch inputs, 9 composite decision table, 10 local experiment)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary
- A reusable workflow is called at job level (`jobs.<id>.uses`), never from a step, and you cannot add steps to that job ([how-to](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows), [concept](https://docs.github.com/en/actions/concepts/workflows-and-actions/reusable-workflows)).
- Limits (as of 2025-11-06): 10 levels of nesting, 50 unique reusable workflows; previously 4 and 20 ([changelog](https://blog.github.com/changelog/2025-11-06-new-releases-for-github-actions-november-2025/)).
- Every `workflow_call` input needs `type:` (`boolean`, `number`, `string` only); unset defaults are `false`, `0`, `""` ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)).
- Inputs are NOT env vars in the callee; the caller `env` is NOT visible there; `GITHUB_ENV` cannot reach the caller. Return data through `outputs` ([reusing-workflow-configurations](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)).
- Callee `GITHUB_TOKEN` permissions can only be kept or reduced, never raised, through the whole chain.
- Declare secrets under `on.workflow_call.secrets`; passing an undeclared secret is an error; `secrets: inherit` passes everything and GitHub's 2026 roadmap says implicit inheritance is going away ([roadmap](https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/)).
- Secrets reach only the directly called workflow; a nested call must pass them again.
- `uses:` accepts SHA, tag or branch; no expressions, no `refs/heads` prefix; SHA is "the safest option". Tag beats a same-named branch.
- Re-run all jobs uses the ref as written; re-run failed jobs reuses the first attempt's commit SHA. A moving ref therefore changes between "re-run all" and "re-run failed".
- No redirects for renamed repositories: callers break.
- `$/.github/workflows/x.yml` (no `@ref`, not on GHES) is the new same-repo form; zizmor `self-repository` prefers it, actionlint 1.7.12 does not understand it (see 2.10 and the topic map).
- Local lint split: actionlint checks required/undefined inputs, types, undefined secrets, output names; zizmor flags `secrets: inherit`, missing caller `permissions`; NEITHER catches a callee requesting more than the caller grants.
- `act` runs reusable workflows locally but does not enforce the permissions ceiling and left an unset boolean input empty (docs say `false`).
- Choose reusable workflow when you need jobs, own runners, separate log lines or secrets; choose composite when you need steps inside the caller's job and to share its filesystem.

## Findings

### 1. Interface: typed, described, defaulted
[workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): "`on.workflow_call.inputs` requires a `type` parameter", one of `boolean`, `number`, `string`. Unset default "is `false` for a boolean, `0` for a number, and `""` for a string". `outputs.<id>.value` "must be set to the value of an output from a job within the called workflow" (job-level output, per the [how-to](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)). Secrets: "a map of the secrets that can be used in the called workflow", with `required`. Passing an undeclared one "results in an error".

Caller side: `with:` must match the callee's input specs, and "the inputs you pass with `jobs.<job_id>.with` are not available as environment variables in the called workflow" (read via `inputs` context). Allowed contexts in `with`: `github, needs, strategy, matrix, inputs, vars`; in `secrets`: those plus `secrets`.

Incorrect vs correct:
```yaml
# WRONG: untyped, undocumented, relies on implicit default
on:
  workflow_call:
    inputs:
      dry-run: {}
# RIGHT
on:
  workflow_call:
    inputs:
      dry-run:
        description: Skip side effects
        type: boolean
        default: false
        required: false
    secrets:
      token:
        description: Deploy token
        required: true
```
Pitfall: a boolean unset and a boolean `false` are indistinguishable; a number `0` may be a real value, so use a sentinel `default` you can test (UNVERIFIED on github.com; act left an unset boolean empty, see 10).

### 2. Limits and conflict 12 (settled)
- Docs: "You can connect up to ten levels of workflows" and "You can call a maximum of 50 unique reusable workflows from a single workflow file", nested calls counting toward the total ([reusing-workflow-configurations](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)). Loops are forbidden ([how-to](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)).
- Changelog 2025-11-06: "up to 10 nested reusable workflows and call up to 50 workflows in total from a given workflow run"; "The previous limits were four and 20" ([changelog](https://blog.github.com/changelog/2025-11-06-new-releases-for-github-actions-november-2025/)).
- Settlement: depth 10, count 50. Unit: the reference doc says UNIQUE reusable workflows (the same callee used by 11 jobs counts once) from a top-level workflow file including nested ones; the changelog says "per workflow run". Both are one tree rooted at the triggering file, so author to the stricter reading: at most 50 distinct callees in the whole tree. Whether the top-level file counts as level 1 of 10 is UNVERIFIED. The fleet's heaviest caller has 5 reusable calls ([fleet-github-shape.md:89](../ci-audit/fleet-github-shape.md)), far from either limit.

### 3. env, GITHUB_ENV, outputs
Caller `env` is not propagated; callee `env` is not visible to the caller; "You cannot ... use `GITHUB_ENV` to pass values to job steps in the caller workflow" ([ref](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)). Share config through `vars` (org/repo/env) or typed inputs.
Experiment (see 10): in act the callee printed `caller env FOO=[unset]` for a caller `env`.
```yaml
# callee
outputs:
  result: { description: x, value: ${{ jobs.build.outputs.result }} }   # job output, not env
jobs:
  build:
    outputs: { result: ${{ steps.r.outputs.result }} }
```

### 4. Permissions
No caller `permissions` => callee gets the default token permissions; with caller `permissions`, callee "can be only downgraded (not elevated)"; nested: "same or more restrictive"; the callee is "automatically granted access to `github.token`" ([ref](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)). An unspecified scope becomes `none` once any is set; `permissions: {}` disables all ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). Rule: the caller job states the ceiling, the callee job states what it needs, and the callee `permissions:` never exceeds the ceiling. Experiment: callee job asked `id-token: write`, caller ceiling `contents: read` or `{}`: actionlint exit 0, zizmor silent about the mismatch (it only flagged the caller missing top-level `permissions`, `excessive-permissions`, `scratch/.../zizmor-ep.out`). The runtime rejection is UNVERIFIED; no local tool detects it, so a reviewer must compare by reading.

### 5. Secrets
- `secrets: inherit` (since [2022-05-03](https://blog.github.com/changelog/2022-05-03-github-actions-simplify-using-secrets-with-reusable-workflows/)) passes "all secrets the calling workflow has access to, namely organization, repository, and environment secrets"; allowed within one organization or enterprise ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)).
- "Secrets are only passed to directly called workflow": a nested call needs explicit `secrets:` or `inherit` again ([how-to](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)).
- Roadmap 2026-03-26 (updated 03-30): scoped secrets, "Secrets are no longer implicitly inherited", "Callers don't automatically pass credentials"; public preview in 3-6 months, GA at 6 months ([roadmap](https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/)). I found no GA changelog by 2026-12-11: status UNVERIFIED. Declared secrets are the forward-compatible form.
- zizmor `secrets-inherit` detects "excessive secret inheritance between calling workflows and reusable workflows", no autofix ([audits](https://docs.zizmor.sh/audits/)); observed: `warning[secrets-inherit]` at `caller.yml:41`.
- Fleet: 7 `secrets: inherit` call sites, all to same-repo callees ([fleet-github-posture.md:116](../ci-audit/fleet-github-posture.md)); `ocx-sh/conventions` forbids it for its `repo` job.

### 6. References and re-run
`{owner}/{repo}/.github/workflows/{file}@{ref}`, `./.github/workflows/{file}` (same repo, caller's commit), `$/.github/workflows/{file}` (same repo, no `@ref`, not on GHES). `{ref}` is SHA, tag or branch; tag wins over same-named branch; "Ref prefixes such as `refs/heads` and `refs/tags` are not allowed"; "You cannot use contexts or expressions in this keyword" ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). Experiment: `uses: ./.github/workflows/${{ github.ref_name }}.yml` gave actionlint `context "github" is not allowed here` (`actionlint.out`). Re-run all jobs uses the ref as written; re-run failed or specific jobs "will use the reusable workflow from the same commit SHA of the first attempt" ([ref](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)). "GitHub Actions does not support redirects for actions or reusable workflows": a rename breaks callers. Same-repo `./` always runs the caller's commit, so it cannot drift; cross-repo `@main` can change under a re-run-all. Pin policy: hand to gha-pin-or-lock.

### 7. Concurrency, matrix, check names
With `cancel-in-progress: true`, a caller and callee must not share the same `concurrency.group`, or the running workflow is cancelled (reference above). A job with `strategy.matrix` may call a reusable workflow ([how-to](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)). Check names `caller / callee`: not stated in the fetched docs, so UNVERIFIED; act printed `[ok/callee/build]` (caller job id / callee file / job). Treat the display form as unstable and never hard-code required-check names without looking at a real run.

### 8. workflow_dispatch inputs
Types `boolean, choice, number, environment, string`; max 25 top-level inputs (raised from 10 on [2025-12-04](https://blog.github.com/changelog/2025-12-04-actions-workflow-dispatch-workflows-now-support-25-inputs/)); payload max "65,535 characters" ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). `choice` and `environment` exist only for dispatch, not `workflow_call`. A workflow with both triggers must give both input sets the same names and types by hand.

### 9. Decision table: reusable workflow vs composite action
| Axis | Reusable workflow | Composite action |
|---|---|---|
| Called from | a job (`jobs.<id>.uses`), no extra steps in that job | a step (`steps[*].uses`) |
| Runner owner | callee picks `runs-on` per job | caller's job runner and filesystem |
| Contains jobs | yes (parallel, `needs`, matrix, `environment`) | no, steps only |
| Secrets | declared `secrets:` or `inherit` | `secrets` context "not available for composite actions"; pass as inputs ([contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)) |
| Permissions | callee token <= caller job ceiling; callee may set per job | runs with the caller job's token |
| Log visibility | "every job and step is logged separately" | "run as a single step within the caller workflow" ([concept](https://docs.github.com/en/actions/concepts/workflows-and-actions/reusable-workflows)) |
| Nesting | 10 levels, 50 unique, no loops | nesting through `uses:` steps; limit not found in the fetched docs: UNVERIFIED |
| Outputs | `workflow_call.outputs` from job outputs | `outputs.<id>.value` from step outputs |
| Env | caller env not passed | shares the caller job env; inputs via `inputs` context |
| Publishing | no Marketplace | Marketplace possible |
| `shell:` | n/a | required on every `run` step ([metadata-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax)) |
Decide: need a different runner, a matrix, an environment gate, a secret, or per-job permissions => reusable workflow. Need a few steps (setup, cache, install) inside the caller's job => composite.

### 10. Local experiment (scratch: `.agents/research/ci-gha-reuse/scratch/gha-reusable-workflows/`)
Fixtures `.github/workflows/{callee,caller}.yml`: typed inputs, a missing required input, `bogus` input, wrong type, undeclared secret, `secrets: inherit`, output use and a bad output name, an expression in `uses:`.
- `actionlint 1.7.12` (`actionlint.out`): flagged missing required `target` (`[workflow-call]`), undefined `bogus` ("defined inputs are dry-run, retries, target, untyped"), `retries: many` typed number ("[expression]"), undefined secret `extra`, undefined output `nope`, context in `uses:`. NOT flagged: `dry-run: "yes"` for a boolean, `secrets: inherit`, callee permission elevation, an untyped callee input (my `untyped` had a type).
- `zizmor 1.33.1 --offline --pedantic` (`zizmor.out`, `zizmor-ep.out`): `secrets-inherit` warning, `self-repository` help on every `./` call, `excessive-permissions` on a caller with no `permissions`, `undocumented-permissions` on `id-token: write`, template-injection (low) on `needs.*.outputs`.
- `act 0.2.99` (`act.out`; `act push -P ubuntu-latest=-self-hosted --secret TOKEN=x`): works: nested call executed as `ok/callee/build`, typed `retries` default `2` applied, output flowed to `needs.ok.outputs.result`, caller `env` not visible, `GITHUB_ENV` write succeeded in callee. Quirks: unset boolean printed empty (docs: `false`); secret masking rewrote `x` inside "linux" ("linu***"), so use a long fake secret; `permissions: {}` in the caller was not enforced. Local run is for wiring, not for security semantics.

## Normative guidance candidates
1. Rule: every `workflow_call` input has `type`, `description`, and an explicit `default` unless `required: true`. Why: unset defaults are silent (`false`/`0`/`""`). Verify: read each `on.workflow_call.inputs` block; `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -A4 -E '^      [a-z-]+:$'` then check type/description present; actionlint passes.
2. Rule: use only `boolean`, `number`, `string` in `workflow_call`; reserve `choice`/`environment` for `workflow_dispatch`. Why: others invalid. Verify: actionlint on the callee.
3. Rule: pass callee values to scripts via `env: X: ${{ inputs.x }}` then `"$X"`, never `${{ inputs.x }}` inline in `run:`. Why: inputs are not env vars and inline expansion is injection. Verify: zizmor `template-injection`.
4. Rule: declare every secret under `on.workflow_call.secrets` and pass by name; never `secrets: inherit`. Why: least privilege and the scoped-secrets roadmap ends implicit passing. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -E 'secrets:[[:space:]]*inherit'` returns nothing; zizmor `secrets-inherit`.
5. Rule: a nested call re-passes the secrets it needs. Why: secrets reach only the directly called workflow. Verify: reading: each `uses:` in a callee that needs a secret lists it.
6. Rule: the caller sets `permissions:` on the calling job (or top-level `{}`/`contents: read`); the callee sets per-job permissions that are a subset. Why: callee can only downgrade. Verify: reading heuristic: for each callee job grant, find the caller job's grant at or above it; zizmor `excessive-permissions` for the caller. No tool compares them.
7. Rule: return data through `workflow_call.outputs` mapped to job outputs; never rely on `env` or `GITHUB_ENV` across the call. Why: neither crosses. Verify: grep callee for `GITHUB_ENV` and check no caller step reads it; actionlint checks output names.
8. Rule: no expression in `uses:` and no `refs/heads/` prefix. Why: invalid. Verify: actionlint.
9. Rule: external reusable workflow refs follow the pin policy in gha-pin-or-lock; same-repo calls use `./` (or `$/` once actionlint supports it). Why: re-run-failed reuses the first SHA, re-run-all resolves moving refs again. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -E 'uses:[[:space:]]+[^./$][^@]*/\.github/workflows/[^@]+@(main|master|v[0-9]+)'` lists moving refs for review; zizmor `unpinned-uses`.
10. Rule: callee and caller `concurrency.group` differ. Why: shared group with `cancel-in-progress` cancels the run. Verify: grep both for `group:`; compare strings.
11. Rule: keep reusable-workflow tree within 10 levels and 50 distinct callees; no loops. Why: hard limits. Verify: count distinct `uses:` workflow paths per top-level file.
12. Rule: do not rename or move a published reusable-workflow repository or file path without a deprecation release of the old path. Why: no redirects. Verify: review of any rename PR against `grep` of consumers.
13. Rule: pick reusable workflow vs composite by the table in 9; secrets only via reusable workflow or composite inputs. Verify: reading heuristic: composite referencing `secrets.` is a defect (`grep -n 'secrets\.' action.yml`).
14. Rule: dispatch workflows stay at or below 25 inputs and 65,535 characters payload. Verify: count top-level keys under `workflow_dispatch.inputs`.
15. Rule: do not trust local `act` for permissions, masking or unset-boolean semantics; test wiring only. Verify: reviewer checks the PR ran on GitHub.

## AI-agent angle
- Inline `${{ inputs.x }}` inside `run:` (injection) => zizmor `template-injection`.
- Assuming caller `env` or `GITHUB_ENV` reach the callee/caller => grep `GITHUB_ENV` in callee, run act.
- `secrets: inherit` by default, copied from 2022 examples => grep (rule 4).
- Untyped inputs or `type: choice` in `workflow_call` => actionlint.
- Calling a reusable workflow from a step (`steps: - uses: ./.github/workflows/x.yml`) => actionlint syntax error.
- Expecting callee to raise permissions (`id-token: write`) => no tool; reading heuristic of rule 6.
- Stale limits "4 levels / 20 workflows" => grep the text for "four"/"20".
- Hard-coding check names `a / b` => verify on a real run.
- Passing `env:` from the caller expecting the callee to see it => act output.

## Contested / evolving
- Limit unit: docs say unique per file, changelog says per run (2.2). Trend: limits rose 2025-11; author to the strict reading.
- Secrets: roadmap (2026-03) removes implicit inheritance; GA not found as of 2026-12-11. Trend: explicit passing becomes mandatory.
- `$/` self-reference (documented in workflow-syntax) vs actionlint 1.7.12 lacking it and zizmor `self-repository` pushing it (unsafe autofix): tool disagreement; see topic map.
- Dependency locking (`dependencies:` roadmap) vs SHA pins for reusable workflows: gha-pin-or-lock.
- Cross-org `secrets: inherit`: workflow-syntax says it works across organizations in one enterprise; the how-to example passes a named secret to a different org. Prefer named.

## Sources
| URL | What | Date/era | Why |
|---|---|---|---|
| https://docs.github.com/en/actions/reference/workflows-and-actions/reusable-workflows | reusable workflow reference (limits, env, perms, re-run) | 2026-12 fetch | primary contract |
| https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations | reuse reference page, same limits | 2026-12 | primary, limits text |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | `workflow_call`, dispatch, `uses`, `secrets: inherit` | 2026-12 | primary syntax |
| https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows | how-to: calling, nested secrets, matrix, outputs | 2026-12 | primary |
| https://docs.github.com/en/actions/concepts/workflows-and-actions/reusable-workflows | concept: vs composite | 2026-12 | primary |
| https://docs.github.com/en/actions/reference/workflows-and-actions/contexts | contexts: composite secrets | 2026-12 | primary |
| https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax | composite `runs`, shell | 2026-12 | primary |
| https://docs.github.com/en/actions/tutorials/create-actions/create-a-composite-action | composite tutorial | 2026-12 | primary |
| https://blog.github.com/changelog/2025-11-06-new-releases-for-github-actions-november-2025/ | limits 10/50 (was 4/20) | 2025-11-06 | primary dated |
| https://blog.github.com/changelog/2025-12-04-actions-workflow-dispatch-workflows-now-support-25-inputs/ | 25 dispatch inputs | 2025-12-04 | primary dated |
| https://blog.github.com/changelog/2022-05-03-github-actions-simplify-using-secrets-with-reusable-workflows/ | `secrets: inherit` introduced | 2022-05-03 | origin |
| https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/ | scoped secrets, dependencies lock | 2026-03-26 | direction |
| https://docs.zizmor.sh/audits/ | zizmor audit list | zizmor 1.33.1 era | lint coverage |
| https://github.com/rhysd/actionlint/blob/main/docs/checks.md | actionlint reusable-workflow checks | 1.7.12 era | lint coverage |
| https://github.com/nektos/act | act local runner (0.2.99 binary run; README not fetched) | 2026 | local experiment |
