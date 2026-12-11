---
title: "GitLab job selection: rules, workflow:rules, duplicate pipelines, rules:changes, manual jobs"
topic: gl-rules-workflow
agent: gl-rules-workflow (CI research program, wave 1, group ci-gitlab-pipelines)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 15
scope: |
  Covers how a `.gitlab-ci.yml` or a component decides which pipelines and jobs exist: `rules` vs `only`/`except`,
  `workflow:rules`, branch-plus-MR duplicate pipelines, `rules:changes` (+ `compare_to`, limits, `regexp`), `when: manual`,
  and the `$CI_PIPELINE_SOURCE` values. Not covered: `needs`/stages, `include:rules`, components' `spec:inputs`, merge trains,
  CI Lint API simulation (no token, so not run). Fleet is GitHub-only; the rules serve any GitLab team.
---

# GitLab job selection rules (as of 2026-12)

## Table of contents
1. Summary
2. Findings (2.1 only/except, 2.2 duplicates, 2.3 MR rules and includes, 2.4 changes, 2.5 manual, 2.6 sources of pipelines, 2.7 tools, 2.8 exemplars)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- `only`/`except` are deprecated with no removal date; write `rules` only. A pipeline with zero `only`/`except` keys is the target (exemplars: 229 `rules:` vs 0 `only/except`).
- Never mix jobs with `rules` and jobs without (or with `only`) in one pipeline: a job with no `rules` defaults to `except: merge_requests`, so branch and MR pipelines each run a different half.
- Any `rules` set that can match both push and `merge_request_event` creates duplicate pipelines on every push to a branch with an open MR.
- Always put a `workflow:rules` block at the top of the root `.gitlab-ci.yml`. Canonical (MR pipelines wanted): MR event, then `$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` -> `never`, then `$CI_COMMIT_BRANCH`, then `$CI_COMMIT_TAG`.
- Canonical (no MR pipelines): `merge_request_event` -> `never`, then branch, then tag.
- MR pipelines need `merge_request_event` rules or `workflow:rules` in the root `.gitlab-ci.yml` itself. Rules arriving through `include`/`include:component` do not satisfy it. A component cannot enable MR pipelines.
- A component can still be duplicate-safe: its job rules start with `$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` -> `never` (exemplar gl-c-secret-detection).
- `rules:changes` is always true for new-branch pipelines, tag, scheduled and manual pipelines. Pair it with `if: $CI_PIPELINE_SOURCE == "merge_request_event"` or `changes:compare_to`.
- `rules:changes`: max 50 patterns per section, 50,000 checks, past which the rule always matches. No `./`, no `//`, no trailing slash in variables.
- `rules:changes:regexp` exists only from GitLab 19.2: Ruby regex, 255 chars max, anchor with `\A`/`\z`, mutually exclusive with `paths`.
- `when: manual` inside `rules` makes the job blocking (`allow_failure: false`); outside `rules` it is optional (`allow_failure: true`). State `allow_failure` explicitly.
- A rule that matches ends evaluation. A bare `- when: manual` or `- when: always` at the end catches everything, including MR/push duplicates.
- End every `rules` list deliberately: either an explicit catch-all (`- when: on_success`/`never`) or none (no match = job absent). Do not leave an accidental catch-all.
- Checkov CKV_GITLABCI_2 is a string-prefix heuristic: it flags push+MR rules even under a correct `workflow:rules`, and misses final-`when` duplicates. Use it as a prompt to read, not a gate.
- `compare_to` is unreliable with merged results pipelines and in forks (open issue 424584, Backlog, `backlog::prospective`, last update 2025-10-08).
- gitlab-ci-local 4.78.0 does not drop a pipeline on `workflow:rules` `when: never`, does not model implicit `except: merge_requests`, and ignores `changes` semantics: do not use it to prove these rules.

## Findings

### 2.1 `rules` vs `only`/`except`

- Deprecated, no date. Quote: "`only` and `except` are deprecated. To control when to add jobs to pipelines, use `rules` instead." and they "could be scheduled for removal in a future major milestone" ([deprecated keywords](https://docs.gitlab.com/ci/yaml/deprecated_keywords/), fetched 2026-12-11). Also deprecated there: `only:refs`, `only:variables`, `only:changes`, `only:kubernetes` and global `image/services/cache/before_script/after_script` (use `default`).
- Defaults differ: "If a job does not use `only`, `except`, or `rules`, then `only` is set to `branches` and `tags` by default." (same page). Under `rules`, no match means the job is absent; when a rule matches and has no `when`, `when: on_success` applies ([YAML reference, rules](https://docs.gitlab.com/ci/yaml/)).
- Mixing: "do not mix `only/except` jobs with `rules` jobs in the same pipeline. It may not cause YAML errors, but the different default behaviors ... can cause issues that are difficult to troubleshoot" and "Jobs with no rules default to `except: merge_requests`, so `job-with-no-rules` runs in all cases except merge requests" ([job rules](https://docs.gitlab.com/ci/jobs/job_rules/), "Avoid duplicate pipelines").
- Experiment (scratch `fx/03-mix.yml`, `gcl-matrix.txt`): the schema accepts the mix (`check-jsonschema --builtin-schema vendor.gitlab-ci` 0.40.0: "ok -- validation done"), so only reading catches it. Checkov raised nothing on it either.

Wrong / right:
```yaml
# WRONG: unconditional job + MR rule job
lint:  { script: make lint }
test:
  script: make test
  rules: [ { if: '$CI_PIPELINE_SOURCE == "merge_request_event"' } ]
# RIGHT: every job has rules; workflow:rules owns pipeline types
lint:
  script: make lint
  rules: [ { when: on_success } ]
test:
  script: make test
  rules: [ { when: on_success } ]
```

### 2.2 Duplicate pipelines and `workflow:rules`

- Cause: "If a job uses `rules`, a single action, like pushing a commit to a branch, can trigger multiple pipelines." A final `when: always` or `when: on_success` rule is enough: "If you use a `when` clause as the final rule (not including `when: never`), two simultaneous pipelines may start." ([job rules](https://docs.gitlab.com/ci/jobs/job_rules/)).
- Doc fixes, quoted: use `workflow` to restrict pipeline types; or "rewrite the rules to run the job only in very specific cases, and avoid a final `when` rule"; "You should not include both push and merge request pipelines in the same job without `workflow:rules` that prevent duplicate pipelines". The final-`when: always` form "displays a pipeline warning" without `workflow:rules`.
- Canonical block, quoted from [workflow](https://docs.gitlab.com/ci/yaml/workflow/) ("Switch between branch pipelines and merge request pipelines"):
```yaml
workflow:
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
    - if: $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS
      when: never
    - if: $CI_COMMIT_BRANCH
```
  Meaning: MR pipelines when an MR is open; branch pipelines otherwise. `$CI_OPEN_MERGE_REQUESTS` is "a comma-separated list of up to four merge requests", "only available in branch and merge request pipelines if the branch has an associated merge request" ([predefined variables](https://docs.gitlab.com/ci/variables/predefined_variables/)). `CI_COMMIT_BRANCH` is "not available in merge request or tag pipelines" (same page), so the second rule only affects branch pipelines.
- That block drops tag pipelines (a tag has no `CI_COMMIT_BRANCH`; with no matching rule "the pipeline does not run"). This is why the canonical block here adds `- if: $CI_COMMIT_TAG` (decision below). Docs' example is a minimal illustration, not tag-safe: UNVERIFIED on a live instance (no server), but follows from "When no rules evaluate to true, the pipeline does not run" ([workflow](https://docs.gitlab.com/ci/yaml/), `workflow:rules`).
- `workflow:rules` allows only `if`, `changes`, `exists`, `when` (`always|never`) and `variables`; `start_in`, `allow_failure`, `needs` "have no effect" and may break later (issue 436473 cited by docs).
- Simulation (scratch `gcl-matrix.txt`, probe jobs `10-workflow-probe.yml`, `11-workflow-no-mr.yml` carry the same rules as a job, because gitlab-ci-local 4.78.0 applies `workflow:rules` only for its `variables`; read from `dist/index.js`):

| context | 01-dup job(s) | 10 canonical probe pipeline | 11 no-MR probe pipeline |
|---|---|---|---|
| push, no MR | job | created | created |
| push, MR open | job | NOT created | created |
| MR event | job | created | NOT created |
| tag | job | created | created |
| schedule (CI_COMMIT_BRANCH=main) | none | created | created |

  01-dup: `job` is selected in both push-with-open-MR and MR contexts = two pipelines. With the probe in front, exactly one of the two exists in each mode. Without MR pipelines (11) the push pipeline is the only one.
- Checkov 3.4.14 (`python -m checkov.main -d ck -d ck2 --framework gitlab_ci`): CKV_GITLABCI_2 FAILS on 01-dup and on 14-dup-with-workflow (same job rules plus the correct `workflow:rules`: false positive), PASSES the docs' own double-pipeline examples 13-final-always and 15-final-on-success (false negatives). Logic read from `checkov/gitlab_ci/checks/job/AvoidDoublePipelines.py`: counts `if` values that `startswith` exactly `$CI_PIPELINE_SOURCE == "merge_request_event"` or `... == "push"`; two matches fail. A rewrite like `$CI_PIPELINE_SOURCE=="push"` or single-quoted strings evades it (read from source, not run). Checkov index lists CKV_GITLABCI_1 (curl with CI vars), 2 (double pipelines), 3 (image usage) ([policy index](https://checkov.io/5.Policy%20Index/gitlab_ci.html)).
- Exemplar guard at job level (gl-c-secret-detection `templates/secret-detection.yml:34-43`): `if: $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` -> never; tag -> never; `when: always`; toggled by input `enable_mr_pipelines`. gl-c-opentofu `.gitlab-ci.yml:19-24` has `workflow:rules` of MR, schedule, tag, `CI_COMMIT_REF_PROTECTED == "true"` with no open-MR guard: a protected branch with an open MR gets both a branch and an MR pipeline (reading, not run).

### 2.3 MR pipelines and includes (why a component cannot ship them)

- Quote ([MR pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)): "you must configure jobs in your `.gitlab-ci.yml` file to run when `CI_PIPELINE_SOURCE` equals `merge_request_event`. Rules defined in `include:` (for example, with `include:component`) do not satisfy this requirement. You must define matching `rules:` or `workflow: rules` directly in `.gitlab-ci.yml`."
- Consequence: a component job with `rules: - if: $CI_PIPELINE_SOURCE == "merge_request_event"` runs in an MR pipeline only if the consumer's own file already enables MR pipelines. Experiment `fx/07-mr-include.yml` + `07-inc.yml`: gitlab-ci-local selects `mr-job` in an MR context (it cannot model the server restriction), so this rule is documentation-only: UNVERIFIED on a live server.
- Component rule set: ship `rules` that are correct under both modes (job-level open-MR guard, section 2.2); document that consumers must add the `workflow:rules` block to get MR pipelines. Fork MR pipelines run in the fork with fork variables ([MR pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)); the parent project's secrets are not available there.
- MR pipeline facts: variables like `CI_MERGE_REQUEST_IID` exist only there; `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` "is empty in merge request pipelines"; do not use `CI_MERGE_REQUEST_DIFF_BASE_SHA` for changes (same page).

### 2.4 `rules:changes`

Quoted from [YAML reference](https://docs.gitlab.com/ci/yaml/) and [job troubleshooting](https://docs.gitlab.com/ci/jobs/job_troubleshooting/):
- "For new branch pipelines or when there is no Git push event, `rules: changes` always evaluates to true and the job always runs. Pipelines like tag pipelines, scheduled pipelines, and manual pipelines, all do not have a Git push event". Fix: `compare_to`, or "use `rules: changes` only with branch pipelines or merge request pipelines". "`rules:changes` still evaluates to true when creating a new branch."
- Branch pipelines diff "with the previous commit on the branch" (equivalent to `git diff HEAD~`); MR pipelines diff "with the target MR branch". Scheduled: "All files are considered to have changed".
- Limits: max 50 patterns/paths per `rules:changes`; 50,000 checks, "After the 50,000th check, rules with patterned globs always match" (the docs state the same for `rules:exists`, history: raised from 10,000 to 50,000 in 17.7).
- Paths: "Do not use `./`, double slashes (`//`), or any other kind of relative path. Paths are matched with exact string comparison". Globs use Ruby `File.fnmatch` with `FNM_PATHNAME | FNM_DOTMATCH | FNM_EXTGLOB`. Paths starting with `*` must be double-quoted. `$VAR` paths: a trailing `/` in the variable yields `path/to/files//*`.
- `compare_to`: branch, tag or SHA; CI/CD variables since 17.2; combine only with `paths`. Docs: unexpected results "With merged results pipelines, because the comparison base is an internal commit that GitLab creates. In a forked project, see issue 424584."
- Issue [gitlab-org/gitlab#424584](https://gitlab.com/gitlab-org/gitlab/-/issues/424584) "Make `compare_to` useful with forks": state `opened` (API `GET /api/v4/projects/gitlab-org%2Fgitlab/issues/424584`, 2026-12-11), milestone Backlog, labels `backlog::prospective`, `group::pipeline authoring`, `type::feature`, created 2023-09-08, last update 2025-10-08, not closed. The compare ref is resolved in the fork, not upstream; a fork lacking the named branch may get no pipeline. Proposal: resolve in upstream or add a `compare_to_upstream:` key. No fix as of 2026-12.
- `rules:changes:regexp`: "Introduced in GitLab 19.2"; Ruby regex string, max 255 chars (after variable expansion); `regexp` and `paths` mutually exclusive; matched against each changed path, anchor with `\A`/`\z` not `^`/`$` (newlines in paths); lookahead supported; per-path timeout 50 ms, 2 s total, timeout = pipeline config error; more than 50,000 changed files = true. `check-jsonschema` 0.40.0 with `vendor.gitlab-ci` accepted `fx/12-regexp.yml` (regexp + manual_confirmation) - so this bundled schema is current; whether the user's GitLab server is 19.2+ is not checkable offline.
- Experiment (`fx/04-changes.yml`, `gcl-matrix.txt`): gitlab-ci-local 4.78.0 lists job `docs` in push, tag and schedule alike after a `docs/a.md` commit and a following empty commit: it diffs against the default branch, not the push event SHA, and gives no "always true" result on tags/schedules. It cannot test `changes`.

Wrong / right:
```yaml
# WRONG: true on tags, schedules, new branches (job always runs there)
docs: { script: make docs, rules: [ { changes: [ "docs/**/*" ] } ] }
# RIGHT: MR event only, plus default-branch with an explicit base
docs:
  script: make docs
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
      changes: [ "docs/**/*" ]
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
      changes: { paths: [ "docs/**/*" ], compare_to: refs/heads/main }
```
Caution: if `docs` is a required check, an unmatched `changes` leaves the job absent (the GitLab twin of the GitHub path-filter trap): MR "Pipelines must succeed" passes with no job. Use `allow_failure`-free jobs plus a `when: on_success` rule only where the check is mandatory.

### 2.5 Manual jobs

- "`rules:when: manual` ... `allow_failure` becomes false by default. This default is the opposite of using `when: manual` to add a manual job." Optional manual (outside rules): `allow_failure: true`, "A pipeline can succeed even if all of its manual jobs fail"; blocking (inside rules): "The pipeline stops at the stage where the job is defined", pipeline status `blocked`, and a project with "Pipelines must succeed" cannot merge ([YAML `rules:when`](https://docs.gitlab.com/ci/yaml/), [job control](https://docs.gitlab.com/ci/jobs/job_control/)). Skipped (unstarted) manual jobs count as successful for `on_success` of later stages.
- Evaluation: first matching rule wins ("When a match is found, no more rules are checked"), including a `when: manual` rule; the rule-level `allow_failure` overrides the job-level one, and "`when` configuration in `rules` takes precedence over `when` at the job-level."
- `manual_confirmation`: string, introduced 17.1, environment-stop support 18.3, "If no manual job is defined with `when: manual`, this keyword has no effect" ([YAML reference](https://docs.gitlab.com/ci/yaml/)).
- gitlab-ci-local listing (`06-manual.yml`): `deploy-blocking` (rules manual) allow_failure=false; `deploy-optional` (job `when: manual`) allow_failure listed `false`, which contradicts the docs' `true` default for that form (gcl listing quirk; do not trust it for this); `manual-then-always` with rule-level `allow_failure: true` listed `true`; on MR/tag contexts the first rule is skipped and the final `- when: always` selects it.

### 2.6 `$CI_PIPELINE_SOURCE` values ([job rules](https://docs.gitlab.com/ci/jobs/job_rules/))

`api`, `chat`, `external`, `external_pull_request_event`, `merge_request_event`, `ondemand_dast_scan`, `ondemand_dast_validation`, `parent_pipeline`, `pipeline` (multi-project), `push` ("including for branches and tags"), `schedule`, `security_orchestration_policy`, `trigger`, `web` (New pipeline in UI), `webide`. Confusions agents make:
- `merge_request_event` is the only value for MR pipelines, merged results and merge trains; there is no `merge_request` value (that spelling is only in `only: [merge_requests]`).
- `push` covers tag pushes as well as branch pushes; use `CI_COMMIT_TAG` for tags. `CI_COMMIT_BRANCH` is unset in MR and tag pipelines (use `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` in MRs).
- `web`/`api`/`trigger` are not `push`; `schedule` sets `CI_COMMIT_TAG` only if the schedule targets a tag.
- `pipeline` = multi-project; `parent_pipeline` = child. Child pipeline configs must match `parent_pipeline` or `pipeline` to run.
- Quote style: "In variable expressions, strings should be quoted, while variables should not be quoted"; `=~` needs a `/regex/` on the right else it is a substring test (`"23" =~ "1234"` is true). Variables in a regex are not expanded in `rules:if` (RE2 syntax).

### 2.7 Tooling results (all in scratch)

| check | tool/version | result |
|---|---|---|
| schema validity of all 17 fixtures | check-jsonschema 0.40.0 `--builtin-schema vendor.gitlab-ci` | all ok, including mixed only/rules, MR rule in include, `changes` without `compare_to`: schema cannot find any of these bugs |
| double pipelines | Checkov 3.4.14 CKV_GITLABCI_2 | 1 true positive (01), 1 false positive (14 with workflow), 2 false negatives (13, 15) |
| job selection | gitlab-ci-local 4.78.0 | selection by context reproduces the duplicate (01) and the first-match order bug (08); cannot reproduce implicit `except: merge_requests`, workflow drop, `changes` always-true, include-in-MR restriction |
| CI Lint API simulation | not run (no token) | UNVERIFIED |

Order bug (`08-ordering.yml`): `- if: $CI_COMMIT_BRANCH` before `- if: $CI_COMMIT_BRANCH == "main"` / `when: never`: on main push job `a` is selected, because the broad rule matched first.

## Normative guidance candidates

Verification greps use `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E ...`.

1. **Write `rules`, never `only`/`except`.** Deprecated, no removal date, different defaults. Verify: `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '^[[:space:]]*(only|except):'` returns nothing (ignore `only:`/`except:` under `spec:inputs` or other non-job contexts by reading).
2. **No job without `rules` in a pipeline that has any `rules`/`workflow:rules` MR logic.** Jobs without rules get `except: merge_requests`. Verify: read; any job lacking `rules:` or `extends` to a rules template is a finding.
3. **The root `.gitlab-ci.yml` has a `workflow:rules` block.** Verify: `grep -n '^workflow:' .gitlab-ci.yml` returns a line; component repos must also have it in their own self-test `.gitlab-ci.yml`.
4. **Canonical block with MR pipelines:** `merge_request_event` (no `when`), `$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` -> `when: never`, `$CI_COMMIT_BRANCH`, `$CI_COMMIT_TAG`. Rationale: one pipeline per push; tag pipelines kept. Verify: grep for `CI_OPEN_MERGE_REQUESTS` next to `when: never` in `.gitlab-ci.yml`.
5. **Canonical block without MR pipelines:** `merge_request_event` -> `when: never`, `$CI_COMMIT_BRANCH`, `$CI_COMMIT_TAG`. Use when contributors push branches and MR pipelines are not wanted. Verify: workflow lacks a bare `merge_request_event` accept rule.
6. **Any job whose rules mention both `push` and `merge_request_event`, or end in a bare `when:` rule, requires rule 3.** Verify: `grep -n -B1 -E '^\s*- when:' ` on rule lists, then confirm `workflow:rules` exists.
7. **Rules MR pipelines must be enabled in the root file, not in an include.** A component never ships `workflow:`. Verify: components' `templates/*.yml` contain no top-level `workflow:` (`grep -n '^workflow:'` on `templates/`), and its README states the consumer must add the block.
8. **Component job rules must not duplicate:** put `- if: $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` / `when: never` first, or expose an input to toggle MR behaviour (pattern of gl-c-secret-detection). Verify: read each component job's `rules` for that guard.
9. **Order rules most-specific first; `when: never` exclusions before broad accepts.** First match ends evaluation. Verify: for each `rules` list, no earlier broad `if` subsumes a later `when: never` (reading heuristic).
10. **End every `rules` list on purpose:** no trailing `- when: always` unless the job must run in every pipeline type; prefer positive conditions with no catch-all. Verify: grep `^\s*- when:` and justify each.
11. **Never use `rules:changes` without a pipeline-type guard or `compare_to`.** Always true on tags, schedules, new branches. Verify: every `changes:` appears under a rule with `if:` containing `merge_request_event` (or `CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH`) or has `compare_to`.
12. **`changes` paths: no leading `./`, no `//`, quote globs starting with `*`, no trailing slash in path variables, at most 50 per rule.** Verify: `grep -n -E '^\s*-\s*"?\./|//'` in `changes:` blocks.
13. **Do not use `changes:regexp` unless the server is 19.2+; anchor with `\A..\z`, under 255 chars, not combined with `paths`.** Verify: grep `regexp:` and confirm the documented minimum GitLab version.
14. **Do not rely on `compare_to` with merged results pipelines or forks (issue 424584 open).** Verify: grep `compare_to`; if the project enables merged results or accepts fork MRs, require an alternative.
15. **State `allow_failure` on every `when: manual` rule.** In rules the default is `false` (blocking). Verify: `grep -n -A2 'when: manual'` and check an `allow_failure:` line next to each.
16. **Use blocking manual jobs only for deploys that must gate later stages; add `manual_confirmation` for destructive ones (17.1+).** Verify: read destructive manual jobs for `manual_confirmation`.
17. **Quote `if:` expressions that contain `:` or `#`; strings in double quotes, variables bare.** Verify: `check-jsonschema --builtin-schema vendor.gitlab-ci` and the CI Lint API on the root file.
18. **Use `=~ /regex/` with slashes on the right.** Without slashes it is a substring test. Verify: `grep -n -E '=~ [^/]'` on rules.
19. **`$CI_PIPELINE_SOURCE` values must be exact strings from the documented list;** use `CI_COMMIT_TAG` for tags, never `== "tag"`. Verify: grep `CI_PIPELINE_SOURCE ==` and compare with section 2.6.
20. **Verify rules by reading plus a context matrix:** list, for push (no MR), push (MR open), MR, tag, schedule, which jobs and which pipelines exist. gitlab-ci-local covers `if:` selection only. Verify: the PR description has the matrix, or the CI Lint API (`POST /projects/:id/ci/lint?dry_run=true&ref=...` with a token) was run.
21. **Treat CKV_GITLABCI_2 as advisory.** Verify: a Checkov finding is checked against rule 3, not auto-suppressed or auto-trusted.

## AI-agent angle

| Mistake an LLM makes | Why | Smallest check |
|---|---|---|
| Emits `only: [main]` / `except: [tags]` / `only: [merge_requests]` | Training data from 2017-2021 | rule 1 grep |
| Adds `rules: - if: $CI_PIPELINE_SOURCE == "merge_request_event"` to a component and calls MR support done | Does not know includes do not enable MR pipelines | rule 7 plus README check |
| Copies the docs' workflow block, losing tag pipelines | Docs example has no `CI_COMMIT_TAG` | rule 4 grep for `CI_COMMIT_TAG` in workflow |
| Writes `if: $CI_COMMIT_BRANCH` and `if: $CI_PIPELINE_SOURCE == "merge_request_event"` in the same job with no workflow | Looks like clean "branch or MR" logic | rule 6; Checkov fires here only |
| Final `- when: always` to "run everywhere" | Shape common in other CI systems | rule 10 grep |
| `changes:` alone on a release/tag/schedule job | Assumes a diff exists | rule 11 |
| `changes: ["./src/**"]` | Shell-path habit | rule 12 grep |
| `rules:when: manual` with no `allow_failure` and expects an optional job | Reads `when: manual` as always optional | rule 15 |
| `if: $CI_PIPELINE_SOURCE == "merge_request"` or `"tag"` | Plausible names | rule 19 against the list |
| `if: '$VAR =~ "regex"'` | Quoted right side silently becomes a substring test | rule 18 grep |
| Invents `workflow:rules:allow_failure` or `needs` | Job-rule habits | docs: no effect, rule 3 reading |

## Contested / evolving

- `only`/`except`: deprecated for years, still no removal date (2026-12); trend is to keep them alive. Do not take a removal date from older posts.
- Branch vs MR pipelines: GitLab's own example prefers MR pipelines once an MR exists; many teams prefer branch-only to keep fork MRs simple. Decide by whether you need `CI_MERGE_REQUEST_*` variables, merged results or merge trains (those need `merge_request_event`).
- `compare_to`: open feature gap for forks (issue 424584, Backlog since 2023; no movement visible in the API through 2025-10-08).
- `rules:changes:regexp` (19.2) is new; availability across self-managed versions will vary: gate on version.
- Checkov's check has not changed to account for `workflow:rules` (false positive on 14); no upstream fix seen. Not checked: Checkov's issue tracker.
- MR-pipeline requirement for the root file may be relaxed later: UNVERIFIED, treat the docs quote as current.

## Sources

| URL | What | Date/era | Why |
|---|---|---|---|
| https://docs.gitlab.com/ci/jobs/job_rules/ | Job rules, duplicates, source values, migration | fetched 2026-12-11 | Primary: duplicate and mix quotes |
| https://docs.gitlab.com/ci/yaml/workflow/ | workflow:rules and branch/MR switch | 2026-12-11 | Primary: canonical block |
| https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/ | MR pipelines, include limitation, forks | 2026-12-11 | Primary: include requirement |
| https://docs.gitlab.com/ci/yaml/deprecated_keywords/ | Deprecated keywords | 2026-12-11 | Primary: only/except status |
| https://docs.gitlab.com/ci/yaml/ | YAML reference: rules, changes, compare_to, regexp (19.2), when, manual_confirmation | 2026-12-11 (full page read via curl) | Primary: limits and defaults |
| https://docs.gitlab.com/ci/variables/predefined_variables/ | Predefined variables | 2026-12-11 | Primary: CI_OPEN_MERGE_REQUESTS, CI_COMMIT_BRANCH availability |
| https://docs.gitlab.com/ci/jobs/job_control/ | Manual jobs, optional vs blocking | 2026-12-11 | Primary |
| https://docs.gitlab.com/ci/jobs/job_troubleshooting/ | changes always true, duplicate warning | 2026-12-11 | Primary |
| https://docs.gitlab.com/ci/jobs/ | Jobs index | 2026-12-11 | Primary (context) |
| https://gitlab.com/gitlab-org/gitlab/-/issues/424584 | compare_to with forks | opened 2023-09-08 | Primary: status |
| https://gitlab.com/api/v4/projects/gitlab-org%2Fgitlab/issues/424584 | Issue metadata (state, milestone, labels) | 2026-12-11 | Primary: status proof |
| https://checkov.io/5.Policy%20Index/gitlab_ci.html | Checkov GitLab CI policy index | 2026-12-11 | Primary: CKV_GITLABCI_2 |
| Checkov 3.4.14 `checkov/gitlab_ci/checks/job/AvoidDoublePipelines.py` | Check source (pip target `~/.cache/research-lang/ci-tools/checkov`) | 2026 | Primary: heuristic |
| gitlab-ci-local 4.78.0 `dist/index.js` (npm, `~/.cache/research-lang/ci-tools/gcl`) | Simulator source and behaviour | 2026 | Primary: workflow handling |
| check-jsonschema 0.40.0 `vendor.gitlab-ci` | Bundled GitLab CI schema | 2026 | Primary: what schema validates |
| gl-c-secret-detection, gl-c-opentofu (`~/.cache/research-lang/exemplars/ci/`) | Real component rules | 2026 | Exemplar |
