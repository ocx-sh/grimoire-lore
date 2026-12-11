---
title: "GitHub Actions failure propagation, aggregate gates and required checks"
topic: gha-run-gates
agent: gha-run-gates (ci-gha-workflow, wave 1)
model: sonnet
date_researched: 2026-12-11
sources_count: 16
scope: |
  Covers `needs` and `if` status functions, the single aggregate gate job, path filters and skipped workflows versus skipped jobs, `merge_group`, `GITHUB_TOKEN` non-retrigger, required-check binding (rulesets, classic protection, app binding, WFX Phantom), and check-name stability.
  Not covered: concurrency groups and cancel policy, token permission design, pinning, per-ecosystem release gates. Local experiments: act v0.2.99 (host mode), actionlint 1.7.12, zizmor 1.33.1. The "cancelled dependency" case could not be run under act (UNVERIFIED locally).
---

# GitHub Actions failure propagation, aggregate gates and required checks

## Contents
Summary · Findings (1 needs semantics · 2 status functions · 3 gate snippet · 4 skipped job vs skipped workflow · 5 path filters · 6 merge_group · 7 GITHUB_TOKEN retrigger · 8 binding and WFX Phantom · 9 rulesets vs classic and check names · 10 experiment · 11 fleet patterns) · Normative guidance candidates · AI-agent angle · Contested / evolving · Sources

## Summary

- A job whose `needs` dependency failed or was skipped is itself skipped unless its `if:` contains a status function; with the default `success()` it does not run.
- A skipped job reports success to a required check, so a required job downstream of a failure can merge. Never require a job that `needs` others without an always-reachable gate.
- Build exactly one aggregate gate job, make it the only required check, and give it `if: ${{ !cancelled() }}` plus `needs: [every job]`.
- The gate must inspect `toJSON(needs)` and accept only `success` and `skipped`; the status function alone never fails a gate.
- `always()` also runs on cancellation (docs); GitHub recommends `!cancelled()` for run-regardless jobs. Use `always()` only for cleanup that must outlive a cancel.
- A workflow skipped by trigger filters (`paths`, `branches`, commit-message skip) leaves its checks Pending and blocks merge; a job skipped by `if:` reports success.
- When a check is required, never put `paths:`/`paths-ignore:` on the trigger; run the workflow always and decide inside (a `changes` job, `if:` on jobs, gate accepts skipped).
- When a merge queue is on, every workflow producing a required check must list `merge_group:`; without it the queue never receives the check and the merge fails.
- Pushes, PRs and tags made with `GITHUB_TOKEN` start no workflow, except `workflow_dispatch` and `repository_dispatch`; use a GitHub App installation token, or dispatch explicitly.
- Required checks match by name; pin each to its producing GitHub App (`integration_id` / `app_id`) so a forged commit status cannot satisfy it.
- Required check names equal the job name (or `caller job / reusable job`) and ignore workflow and matrix; keep the gate's `name:` constant and unique across all workflows.
- Prefer rulesets over classic branch protection; both bind a check by context plus optional app.
- zizmor `unsound-condition` and actionlint `if-cond` catch only the always-true `${{ }}` mis-forms, not a missing `always()`/`!cancelled()` on a gate; that needs a reviewer check.

## Findings

### 1. `needs` semantics
Docs: "If a job fails or is skipped, all jobs that need it are skipped" unless the dependent job's `if:` says otherwise via a status function such as `always()` ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). An `if` with no status function gets an implicit `success()` ([expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions)). The job-level `if` is evaluated before the matrix is expanded ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)); a `matrix.*` context in a job `if:` is therefore unavailable.

Experiment (act v0.2.99, host mode; fixture `scratch/gha-run-gates/.github/workflows/gates.yml`, raw log `act-run.txt`, summary `expected-matrix.txt`). One dependency `dep` (success, fail or skip), four dependents:

| dep result | `always()` | `!cancelled()` | no `if` | `!cancelled()` + jq gate |
|---|---|---|---|---|
| success | ran | ran | ran | pass |
| failure | ran, green | ran, green | NOT run | job FAILED (correct) |
| skipped | ran, green | ran, green | NOT run | pass |

Command: `act workflow_dispatch -W .github/workflows/gates.yml --input mode=fail -P ubuntu-latest=-self-hosted --pull=false`. Observation: a gate with only a status function is green even when `dep` failed; the `jq` over `needs` is what withdraws. A gate with no `if` never runs on failure, so its check shows skipped (green for a required check, see 4).

### 2. `always()` versus `!cancelled()`
Docs: `always()` "Causes the step to always execute, and returns `true`, even when canceled"; `cancelled()` "Returns `true` if the workflow was canceled"; and "Avoid using `always` for any task that could suffer from a critical failure ... use the recommended alternative: `if: ${{ !cancelled() }}`" ([expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions)).

Decision table:

| Need | Function |
|---|---|
| Gate / report / withdraw that must still run after a dependency failed, but not on a user-cancelled or superseded run | `!cancelled()` |
| Cleanup, log upload, lock release that must run even in a cancel | `always()` (accepting it runs in a cancel window) |
| Run only to react to a failure | `failure()` (true when a previous step/needed job failed) |
| Default | none (`success()`) |

A fail-closed withdraw job uses `!cancelled()` so a gate that errors still reaches it ([fleet evidence, ci-audit/fleet-github-posture.md:57](../ci-audit/fleet-github-posture.md)). Fleet counts: `always()` 44, `!cancelled()` 18 job-level (`ci-audit/fleet-github-shape.md:140`); the shape audit lists "`always()` where `!cancelled()` is intended" as a smell (`fleet-github-shape.md:230`).
UNVERIFIED: whether a gate skipped because the run was cancelled leaves its required check Pending or Success; act cannot cancel mid-run. Treat a cancelled run as not mergeable and rely on the superseding run.

### 3. Canonical aggregate gate

```yaml
  gate:
    name: gate            # stable, unique across workflows; the only required check
    if: ${{ !cancelled() }}
    needs: [lint, test, build]   # EVERY job; add a job -> add it here
    runs-on: ubuntu-latest
    permissions: {}
    timeout-minutes: 5
    steps:
      - name: Require every needed job to succeed or be skipped
        env:
          NEEDS: ${{ toJSON(needs) }}
        run: |
          jq -r 'to_entries[] | "\(.key): \(.value.result)"' <<<"$NEEDS"
          jq -e 'all(.[]; .result == "success" or .result == "skipped")' <<<"$NEEDS" >/dev/null
```

Wrong:

```yaml
  gate:
    if: always()              # runs on cancel; and a status function alone is green after failure
    needs: [lint, test]
    steps: [{ run: echo ok }] # never inspects needs -> green gate over red job
```

```yaml
  gate:
    needs: [lint, test]       # no status function: skipped on failure, skipped = green for a required check
```

The jq check is the fleet's form (`conventions/.github/workflows/verify-basic.yml:68-79`). `cancelled` and `failure` both fail the `all(...)`. The `re-actors/alls-green` action packages the same idea (`jobs: ${{ toJSON(needs) }}`, `allowed-skips`, `if: always()`) and notes the naive gate is "skipped" not failed ([alls-green README](https://github.com/re-actors/alls-green)); a 4-line jq step avoids a third-party dependency. Its `if: always()` should become `!cancelled()` here per section 2.

### 4. Skipped job versus skipped workflow
Docs: a workflow skipped by path, branch or commit-message filters leaves "Associated checks stay in a Pending state and block merging"; a job skipped by a conditional "reports Success"; and "a job that depends on a failed job is skipped and may not block merging. Use `always()` with `needs` for required checks" ([troubleshooting required status checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks), as summarised by the fetch tool; quote verified via two pages below). The workflow-syntax page states the same under `paths`: checks "will remain in a 'Pending' state" and the PR "will be blocked from merging" ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). Skip keywords (`[skip ci]`, `[ci skip]`, `[no ci]`, `[skip actions]`, `[actions skip]`, `skip-checks: true` trailer) skip push and pull_request workflows entirely, hence the same Pending state ([skip workflow runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs)). A check and a commit status of the same name must both pass ([troubleshooting](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)).

Consequence: a bot or release commit carrying `[skip ci]` onto a PR head can never merge if any required check lives in the skipped workflow. Keep skip keywords off PR branches.

### 5. Path filters with required checks
Wrong (check never reported for a docs-only PR; PR blocks with "Waiting for status to be reported"):

```yaml
on:
  pull_request:
    paths: ['src/**']
jobs:
  build: {runs-on: ubuntu-latest, steps: [{run: echo build}]}
```

Right: always trigger, filter inside (fixture `scratch/gha-run-gates/.github/workflows/paths-fixed.yml`):

```yaml
on: {pull_request: {}, merge_group: {}}
jobs:
  changes:            # outputs flag; use dorny/paths-filter or `git diff --name-only` against the base
    runs-on: ubuntu-latest
    outputs: {src: "${{ steps.f.outputs.src }}"}
    steps: [...]
  build:
    needs: changes
    if: needs.changes.outputs.src == 'true'   # skipped job = Success for the check
    runs-on: ubuntu-latest
    steps: [...]
  gate:
    if: ${{ !cancelled() }}
    needs: [changes, build]
    ...jq gate (section 3)
```

In the fixture the filter output is stubbed (true only on `merge_group`); a real `changes` job must compute it. On `merge_group` run everything (or diff against the queue base) because paths are not evaluated there: the events page's `merge_group` section does not mention `paths` ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)); UNVERIFIED whether a `paths:` key is silently ignored on `merge_group`, so never rely on it. Alternative with identical effect: keep two workflows with the same job name (one filtered, one a no-op) is brittle and conflicts with the unique-name rule (section 9); avoid.

### 6. `merge_group`
Docs: "You must use the `merge_group` event to trigger your GitHub Actions workflow when a pull request is added to a merge queue"; the event is separate from `pull_request` and `push`; if absent "the merge will fail as the required status check will not be reported"; the queue waits for required checks, with a configurable timeout ([managing a merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)). Activity type is `checks_requested`; `GITHUB_SHA` is the merge group SHA ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)). Merge queue cannot be enabled on a wildcard-named protection rule ([queue docs](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)). Fleet: 7 workflows declare `merge_group` (`fleet-github-shape.md:59,162`).
Rules that follow: every workflow containing a required job lists `merge_group:` (optionally `types: [checks_requested]`); do not guard jobs with `github.event.pull_request.*` without a `merge_group` branch; checkout the default ref (the merge SHA) there.

### 7. `GITHUB_TOKEN` does not retrigger
Docs: "events triggered by the `GITHUB_TOKEN` will not create a new workflow run, with the following exceptions": `workflow_dispatch` and `repository_dispatch` always create runs; for workflow-created PRs that need checks, "use a GitHub App installation access token or a personal access token" ([GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token)). Consequence: a release PR or auto-merge made with `github.token` shows no required check and sits Pending forever; also the merge commit a bot lands triggers no `push` workflow. The fleet handles the second case with an explicit dispatch: `gh workflow run pages.yml --ref "$BRANCH"` after `gh pr merge --match-head-commit "$HEAD_SHA"` (`grimoire-rs/index/.github/workflows/validate.yml:184-219`; `--match-head-commit` stops a push that landed mid-gate from being merged unreviewed).

Decision: (a) need CI on a bot PR/push -> mint a short-lived GitHub App installation token (e.g. `actions/create-github-app-token`; UNVERIFIED version here) and give it only `contents`/`pull-requests`; (b) need only a downstream deploy -> `gh workflow run` with `actions: write`, which is the documented exception; (c) never a long-lived PAT. A bot token that can push is also what WFX Phantom abused (section 8): scope it and keep it out of bypass lists.

### 8. Required-check binding and WFX Phantom
Semgrep (10-12 Nov 2026): attackers used stolen tokens to push a stealer whose first step "post[ed] forged success statuses for the repository's required checks"; branch protection matches checks "by name, not by who posted them", so the gate opened "unless you've pinned each required check to a specific app"; a bot allowed to bypass protection also pushed malicious commits ([Semgrep](https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/)). Settings (verified): rulesets accept `integration_id` ("the optional integration ID that this status check must originate from") ([REST rules](https://docs.github.com/en/rest/repos/rules)); classic protection `checks[].app_id`, where omitting it auto-selects the app that recently provided the check, and `-1` allows any app; `contexts` is a closing-down field ([REST branch protection](https://docs.github.com/en/rest/branches/branch-protection#update-status-check-protection)); the UI offers a Source selector, "any source" being the unsafe choice ([ruleset rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)). The GitHub Actions app id is not stated on these pages: UNVERIFIED, read it from an existing check run (`gh api repos/{o}/{r}/commits/{sha}/check-runs --jq '.check_runs[]|[.name,.app.id]'`).

Auditable form: `gh api repos/{o}/{r}/rules/branches/main --jq '.[]|select(.type=="required_status_checks").parameters.required_status_checks'` must show every entry with a non-null `integration_id`.

### 9. Rulesets versus classic, and check-name stability
Ruleset docs and classic docs both gate on required checks; rulesets add layered rules, `integration_id`, and `do_not_enforce_on_create` ([REST rules](https://docs.github.com/en/rest/repos/rules)). Bypass lists should hold no bot that can write workflows (Semgrep, section 8); bypass requires an org-owned repo ([about protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)). "Require branches to be up to date" (strict) is the default for required checks ([ruleset rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)).
Naming: "Required status checks do not take workflow, matrix, or event trigger types into account"; the name is `<job name>`, and for a reusable workflow `<job name> / <reusable job name>` ([troubleshooting rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/troubleshooting-rules)); same job name in several workflows "can cause ambiguous status check results and block pull requests" ([about protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)). So: require only the gate; never require matrix legs (their names change with the matrix); never rename the gate job (the ruleset keeps waiting for the old name); if the gate sits in a reusable workflow the required name is `<caller job> / gate` and changes if the caller job is renamed.

### 10. Linters (scratch: `actionlint.txt`, fixtures `unsound.yml`)
- actionlint 1.7.12 on `gates.yml`/`paths*.yml`: no findings. It does not detect a gate without `always()`/`!cancelled()`. On `unsound.yml` it reports `if-cond` for `if: ${{ x }} && always()` and the block-scalar `if: |` form ("always evaluated to true because extra characters are around ${{ }}").
- zizmor 1.33.1 (`--pedantic --offline`): `unsound-condition` (error) on the same two lines (`unsound.yml:9`, `:11`); silent on bare `if: always()` and on gates that never inspect `needs`. Docs: block scalars keep a trailing newline, so `${{ false }}` becomes `'false\n'` and is truthy; fix with a bare expression or `|-`/`>-` ([zizmor audits](https://docs.zizmor.sh/audits/)). Other hits on the fixtures were unrelated (`template-injection` on `${{ inputs.mode }}` in `run:`, `concurrency-limits`, `anonymous-definition`).
- Conclusion: the lint pair cannot enforce the gate rules; they need the reading heuristics below.

### 11. Fleet patterns (de-identified)
- Gate with `if: always()` + `needs` + jq over `toJSON(needs)` (success or skipped) as the single required check, `permissions: {}` (`conventions/.github/workflows/verify-basic.yml:68-79`). Keep; change `always()` to `!cancelled()`.
- Fail-closed withdraw job gated `!cancelled()`, with a header explaining a cancelled job flips the whole run's conclusion, so run-level conclusion carries no meaning and per-job conclusions must be read (`index/.github/workflows/governance.yml:78-114,172-179`). Keep; never require jobs that are cancelled by design.
- `needs: validate` as the entire authorization, `--match-head-commit`, then `gh workflow run` because a `GITHUB_TOKEN` push triggers nothing (`grimoire-rs/index/.github/workflows/validate.yml:184-219`).

## Normative guidance candidates

1. **Rule:** Every workflow that feeds branch protection ends in one aggregate job named `gate` with `needs:` listing every other job. *Why:* one stable required name survives matrix and job churn. *Verify:* `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -L -E '^  gate:'` lists only workflows that declare no required check; reviewer diffs `needs:` of `gate` against `^  [a-z0-9_-]+:$` job keys.
2. **Rule:** The gate carries `if: ${{ !cancelled() }}`, never a bare omission and not `always()`. *Why:* no `if` makes it skip (green) on failure; `always()` runs on cancel. *Verify:* `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -A3 -E '^  gate:' | grep -E 'if:'` shows `!cancelled()`.
3. **Rule:** The gate body inspects `toJSON(needs)` and accepts exactly `success` and `skipped`. *Why:* a status function alone makes a green gate over a red job (act experiment, section 1). *Verify:* `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -E 'toJSON\(needs\)'` and `grep -E 'result == "success" or .result == "skipped"'` in the same file.
4. **Rule:** Use `!cancelled()` for run-regardless jobs and `always()` only for cleanup that must survive a cancel; justify each `always()` in a comment. *Why:* docs recommend `!cancelled()`; fleet ratio 44:18 shows drift. *Verify:* `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -E 'if: +\$?\{?\{? *always\(\)'` and read each hit.
5. **Rule:** A workflow that produces a required check has no `paths:` or `paths-ignore:` under `pull_request`/`push`; filter in a `changes` job and `if:` jobs on its output. *Why:* a filtered-out workflow leaves checks Pending and blocks merge. *Verify:* `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -E '^ +paths(-ignore)?:'` then check none of those workflows has a job named in the ruleset.
6. **Rule:** Never put `[skip ci]`-style keywords or a `skip-checks` trailer in commits that land on a PR branch with required checks; bots must not write them. *Why:* skipped workflows stay Pending. *Verify:* `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -i -E '\[(skip ci|ci skip|no ci|skip actions|actions skip)\]|skip-checks'`.
7. **Rule:** With a merge queue enabled, every workflow with a required job lists `merge_group:` in `on:`. *Why:* otherwise the queue never gets the check and the merge fails. *Verify:* `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -L -E '^ +merge_group:'` cross-read with `gh api repos/{o}/{r}/rules/branches/main --jq '.[].type'` containing `merge_queue`.
8. **Rule:** Jobs under `merge_group` must not read `github.event.pull_request.*` without a fallback. *Why:* the payload has no `pull_request`. *Verify:* `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -E 'github\.event\.pull_request\.'` in workflows that also match `merge_group`.
9. **Rule:** Bot PRs or pushes that must run CI use a GitHub App installation token; `GITHUB_TOKEN` is used only with an explicit `gh workflow run`/`workflow_dispatch` follow-up. *Why:* `GITHUB_TOKEN` events start no run except the two dispatch events. *Verify:* `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -E 'gh pr create|git push|peter-evans/create-pull-request'` and read which token each hit uses.
10. **Rule:** Every required check in the ruleset or protection names a producing app (`integration_id` / `app_id`), never "any source" / `-1`; the bypass list holds no bot that can push. *Why:* name-only matching lets a forged status open the gate (WFX Phantom). *Verify:* `gh api repos/{o}/{r}/rules/branches/main --jq '.[]|select(.type=="required_status_checks").parameters.required_status_checks[]|select(.integration_id==null)'` prints nothing.
11. **Rule:** Require only the `gate` check; never require a matrix leg, a cancel-by-design job, or a job that `needs` others. *Why:* leg names change; dependent required jobs skip to green after a failure. *Verify:* `gh api repos/{o}/{r}/rules/branches/main --jq '.[]|select(.type=="required_status_checks").parameters.required_status_checks[].context'` returns gate names only.
12. **Rule:** The gate job `name:` is unique across all workflows in the repo and never renamed without updating the ruleset in the same change; for a reusable gate the required context is `<caller job> / <callee job>`. *Why:* contexts bind by name. *Verify:* `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -h -E '^    name: gate'` returns one line.
13. **Rule:** `if:` expressions are bare or wrapped in a single `${{ }}` with no surrounding text and no `|` block scalar. *Why:* mixed text is always true. *Verify:* `actionlint` (`if-cond`) and `zizmor` (`unsound-condition`) both pass.
14. **Rule:** An automated merge uses `gh pr merge --match-head-commit <sha-judged>` after a `needs:`-guarded gate, and dispatches downstream workflows explicitly. *Why:* closes the push-mid-gate window and the no-retrigger hole. *Verify:* `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -E 'gh pr merge' | grep -v -- '--match-head-commit'` prints nothing.
15. **Rule:** Never audit or alert on a workflow RUN's conclusion when a job is cancelled by design; read per-job conclusions. *Why:* one cancelled job flips the run. *Verify:* review of any `workflow_run` consumer: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -E 'workflow_run.conclusion'`.

## AI-agent angle

- Writes `if: always()` on every aggregate or cleanup job (copied from older snippets) -> runs on cancel. Check: rule 4 grep.
- Believes `needs:` plus `if: always()` makes the gate fail when a dependency fails; the gate is green unless it reads `needs.*.result`. Check: rule 3 grep.
- Adds `paths:` to the trigger of a CI workflow "to save minutes" and then lists it as required. Check: rule 5 grep plus ruleset context list.
- Requires matrix legs or per-job checks in the ruleset; renames the gate job. Check: rule 11/12.
- Forgets `merge_group:` when enabling a merge queue. Check: rule 7.
- Assumes a bot PR opened with `${{ github.token }}` runs CI, or that a `GITHUB_TOKEN` push will deploy. Check: rule 9; reference the documented dispatch exceptions.
- Writes `if: |` block scalars or `${{ x }} && y` mixes. Check: rule 13 (linters).
- Treats a skipped job as a failure (or a Pending check as running); the two are different (success versus Pending).
- Uses `fromJSON`-less string compares on `needs.x.result` with wrong casing; values are lowercase `success`, `failure`, `cancelled`, `skipped`.

## Contested / evolving

- Gate function: GitHub's own recommendation is `!cancelled()`; community snippets and `alls-green` still use `always()` (docs 2026-12 versus README). Trend: `!cancelled()`.
- Skip handling: `alls-green` warns skipped can be dangerous; GitHub treats a conditional skip as success. Decide per gate with the `allowed-skips` equivalent: list jobs that may be skipped, treat others strictly (stricter variant: `jq -e` per named job). The default here accepts skipped for all; tighten for jobs that must always run.
- Required checks by app: documented in REST; the UI Source selector exists but app ids of the Actions app are not documented on the pages read. Post-WFX Phantom (2026-11) guidance is new and not yet in a GitHub "best practices" page: UNVERIFIED.
- Reusable-workflow naming `<job> / <reusable job>` is documented on the rulesets troubleshooting page only (as of 2026-12); other pages are silent.
- Cancelled gate status (Pending vs Success after a cancel under `!cancelled()`): UNVERIFIED.

## Sources

| URL | What | Date/era | Why |
|---|---|---|---|
| https://docs.github.com/en/actions/reference/workflows-and-actions/expressions | status check functions, `!cancelled()` advice | read 2026-12-11 | primary, quotes |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | `needs`, `if`, paths Pending note | 2026-12 | primary |
| https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs | skip keywords | 2026-12 | primary |
| https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks | skipped job vs workflow, same-name check | 2026-12 | primary |
| https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue | `merge_group` requirement | 2026-12 | primary |
| https://docs.github.com/en/actions/concepts/security/github_token | no-retrigger and exceptions | 2026-12 | primary |
| https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | `merge_group` types, SHA | 2026-12 | primary |
| https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/troubleshooting-rules | check name formats | 2026-12 | primary, reusable naming |
| https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets | status-check rule, source, strict | 2026-12 | primary |
| https://docs.github.com/en/rest/repos/rules | `integration_id`, `strict_...`, `do_not_enforce_on_create` | 2026-12 | primary, API |
| https://docs.github.com/en/rest/branches/branch-protection#update-status-check-protection | `checks[].app_id`, `contexts` closing down | 2026-12 | primary, API |
| https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches | unique job names, bypass | 2026-12 | primary |
| https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/ | WFX Phantom forged statuses | 2026-11-10..12 | incident, binding rationale |
| https://github.com/re-actors/alls-green | packaged gate action | current | third-party contrast |
| https://docs.zizmor.sh/audits/ | `unsound-condition` | zizmor 1.33.1 era | lint behaviour |
| https://github.com/nektos/act/releases/tag/v0.2.99 | act used for experiment | v0.2.99 | tool version |
