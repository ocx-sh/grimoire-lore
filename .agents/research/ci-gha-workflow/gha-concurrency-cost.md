---
title: "GitHub Actions concurrency, timeouts, matrix and runner labels (as of 2026-12)"
topic: gha-concurrency-cost
agent: gha-concurrency-cost (deep-dive researcher, ci-gha-workflow, wave 1)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 21
scope: >
  Covers workflow and job `concurrency` (incl. `queue`), `timeout-minutes`, `strategy`
  (matrix, fail-fast, max-parallel, include/exclude), `runs-on` label policy, hosted limits,
  the new step keywords (`background`, `wait`, `wait-all`, `cancel`, `parallel`) and
  `jobs.<id>.snapshot`, plus local lint experiments (actionlint 1.7.12, zizmor 1.33.1).
  Not covered: GitLab twins (gl-cancel-timeout-retry), cache keys, token permissions, pinning of actions.
---

## Table of contents

1. Summary
2. Findings (1 concurrency semantics, 2 templates, 3 timeouts, 4 matrix, 5 runner labels and dated facts, 6 new step keywords, 7 local experiment, 8 fleet evidence)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- A concurrency group allows one running and (default `queue: single`) one pending run; a newer pending run replaces the older pending one, so intermediate pushes vanish even with `cancel-in-progress: false`.
- Deploy, publish and release groups use `cancel-in-progress: false` (or `queue: max`); PR check groups use `cancel-in-progress: true`.
- `queue: max` allows 100 pending runs, FIFO, extra runs are cancelled; `queue: max` with `cancel-in-progress: true` is a validation error.
- Group names are case-insensitive and repo-wide: `Prod` and `prod` collide; always prefix with `${{ github.workflow }}` unless a cross-workflow lock is the goal.
- `github.head_ref` exists only on `pull_request` events; use `${{ github.head_ref || github.run_id }}` so non-PR events never share one group.
- A caller and callee must not use the same group value built from `github.workflow` (callee sees the caller's workflow name): the caller gets cancelled.
- Default job timeout is 360 minutes (6 h hosted cap); every job sets `timeout-minutes` explicitly; step-level `timeout-minutes` for network and server steps.
- `ubuntu-slim` jobs are hard-capped at 15 minutes and run in an unprivileged container (no Docker-in-Docker).
- `fail-fast` defaults to true; test matrices set `fail-fast: false`; a matrix produces at most 256 jobs; `include` is processed after `exclude`.
- Matrix job outputs with the same name: last finisher wins and empty values are not set; use unique output names per leg.
- As of 2026-12: `ubuntu-latest` = Ubuntu 26.04 (standard runners), `windows-latest` = Windows Server 2025 with VS 2026, `macos-latest` = macOS 26 arm64; larger runners may still lag on 24.04.
- Pin exact versioned labels for release, publish and deploy jobs and anything toolchain-sensitive; run a scheduled canary on `-latest`.
- macOS 14 is retired (2026-11-02); `ubuntu-22.04` retires 2027-04-17; `macos-15` retires 2027-11-29.
- `background`, `wait`, `wait-all`, `cancel`, `parallel` cannot be used to declare background steps inside a composite action; actionlint 1.7.12 rejects all of them.
- actionlint 1.7.12 (latest release 2026-03-30) does not know `ubuntu-26.04` or `concurrency.queue`; add labels via config, do not downgrade the workflow.
- zizmor `concurrency-limits` (pedantic only) flags only a missing concurrency block; it does not flag a deploy with `cancel-in-progress: true`.

## Findings

### 1. Concurrency semantics (dated 2026-12)

Quoted from the docs source behind [concurrency reference](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) (raw: [github/docs reusable](https://github.com/github/docs/blob/main/data/reusables/actions/actions-group-concurrency.md)):

- "By default, any existing `pending` job or workflow in the same concurrency group will be canceled and the new queued job or workflow will take its place."
- `queue`: "`single` (default): At most one job or workflow run can be `pending`..."; "`max`: Up to 100 jobs or workflow runs can be `pending` in the concurrency group. When the queue is full, any additional jobs or workflow runs are canceled."
- "The combination of `queue: max` and `cancel-in-progress: true` is not allowed and will result in a workflow validation error."
- "The concurrency group name is case insensitive. For example, `prod` and `Prod` will be treated as the same concurrency group." Groups are scoped to the repository.
- FIFO "according to the time each one started waiting on the concurrency group, not the time each workflow was dispatched. ... ordering is not guaranteed."
- Allowed expression contexts at workflow level: `github`, `inputs`, `vars`; job level adds `needs`, and others (list truncated in my read; see the [job-level reusable](https://github.com/github/docs/blob/main/data/reusables/actions/jobs/section-using-concurrency-jobs.md)).
- `cancel-in-progress` may be an expression: `${{ !contains(github.ref, 'release/')}}` ([how-to](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)).
- `github.head_ref` "is only defined on `pull_request` events"; fallback "the concurrency group will fallback to the run ID".
- The `queue` text is wrapped in a docs feature gate (`actions-nga`) in the docs source, so it is a github.com feature; GHES docs show the old "one running and one pending" text. I did not find a GA changelog date: UNVERIFIED.

Caller and callee ([reusing workflow configurations](https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/reusing-workflow-configurations.md), note under "supported keywords"): "don't use the same value for `jobs.<job_id>.concurrency.group` in the called and caller workflows ... A called workflow uses the name of its caller workflow in `${{ github.workflow }}`, so using this context as the value ... in both caller and called workflows will cause the caller workflow to be cancelled."

Incorrect (planted, `scratch/gha-concurrency-cost/fx/.github/workflows/caller.yml` + `callee.yml`):

```yaml
# caller.yml (top level AND job c)  and  callee.yml (top level)
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}   # identical string in both
  cancel-in-progress: true
```

Correct: give the callee no concurrency (the caller owns it) or a distinct prefix.

```yaml
# callee.yml
concurrency:
  group: callee-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
```

Also: the caller job may only carry `name, uses, with, secrets, strategy, needs, if, concurrency, permissions` (and `cache-mode`) per the same page, so `timeout-minutes` and `runs-on` live inside the callee.

### 2. Templates (decision)

PR checks (cancel superseded runs; group distinct per workflow and PR):

```yaml
concurrency:
  group: ${{ github.workflow }}-${{ github.head_ref || github.run_id }}
  cancel-in-progress: true
```

Default-branch builds (every push must finish, artifacts and commit statuses stay complete; superseded pending runs are still collapsed by `single`):

```yaml
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: false
```

Mixed trigger (one file serves PR and main): `cancel-in-progress: ${{ github.event_name == 'pull_request' }}` with group `${{ github.workflow }}-${{ github.head_ref || github.ref }}` (fleet already uses the `github.event_name == 'pull_request'` form 8 times, [shape:112-114](../ci-audit/fleet-github-shape.md)).

Deploy / publish / release / pages (must never be cut mid-flight; one group per target, fixed string, no ref component unless each ref deploys separately):

```yaml
concurrency:
  group: deploy-production        # same string in every workflow that touches production
  cancel-in-progress: false
```

Need every commit deployed in order (not collapsed to the latest)? Use `queue: max` and no `cancel-in-progress`:

```yaml
concurrency:
  group: deploy-production
  queue: max
```

Incorrect deploy:

```yaml
concurrency: { group: deploy-prod, cancel-in-progress: true }   # a second push kills a half-done deploy
concurrency: { group: deploy-prod, queue: max, cancel-in-progress: true }  # validation error
```

Behaviour of `cancel-in-progress: false` with `queue: single`: run 1 running, run 2 pending, run 3 arrives and replaces run 2. Intermediate commits are skipped, the latest still deploys. That is correct for idempotent "deploy latest"; it is wrong for an ordered migration chain (use `queue: max`).

### 3. Timeouts and platform caps (dated 2026-12)

From [limits](https://docs.github.com/en/actions/reference/limits): job on GitHub-hosted "up to 6 hours"; self-hosted "up to 5 days"; workflow run 35 days (includes waiting and approval time); matrix "maximum of 256 jobs per workflow run"; self-hosted queue wait 24 h. macOS concurrency is capped at 5 jobs (Free, Pro, Team) and 50 (Enterprise); standard concurrency 20/40/60/500.

From workflow syntax: job `timeout-minutes` "Default: 360"; step `timeout-minutes`: "Maximum: 360 ... Fractional values are not supported. `timeout-minutes` must be a positive integer."; "`GITHUB_TOKEN` expires when a job finishes or after a maximum of 24 hours" ([reusable](https://github.com/github/docs/blob/main/data/reusables/actions/github-token-expiration.md)); on self-hosted runners the token may limit jobs over 24 h.

`ubuntu-slim`: "inside a container rather than a full VM"; "Jobs are capped at 15 minutes"; unprivileged, no Docker-in-Docker ([runners reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), read via WebFetch summary). 1 vCPU, 5 GB RAM, 14 GB disk ([docs source](https://github.com/github/docs/blob/main/data/reusables/actions/single-cpu-table-row.md)). Runner-images issue [#15366](https://github.com/actions/runner-images/issues/15366) reports "ubuntu-slim doesn't seem to have enough hosted nodes" (title only read).

Fleet: 409 of 522 core jobs (78%) have no `timeout-minutes`, so they can burn 360 minutes ([shape:116](../ci-audit/fleet-github-shape.md)). Existing values cluster at 30 (x37), 15 (x19), 5 (x17).

Decision, default `timeout-minutes` by class (rule: about 2x the p95 of the last 30 green runs, rounded to the table; the number's job is to bound a hang, not to police speed):

| Job class | timeout-minutes |
|---|---|
| lint, format, schema check, labeler, `ubuntu-slim` jobs | 10 (slim hard cap 15) |
| unit tests, single-OS build | 30 |
| multi-OS matrix leg, Windows or macOS build, container build | 45 |
| release build with signing and publish, SDK publish | 30 |
| deploy, pages, registry push | 15 |
| anything over 60 | needs a comment naming the measured p95 |

### 4. Matrix

Verified (docs source of [workflow syntax](https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/workflow-syntax.md), [fail-fast reusable](https://github.com/github/docs/blob/main/data/reusables/actions/jobs/section-using-a-build-matrix-for-your-jobs-failfast.md)):

- `fail-fast` "defaults to `true`": one failure cancels all in-progress and queued legs.
- `max-parallel`: "By default ... maximize the number of jobs run in parallel depending on runner availability."
- "An excluded configuration only has to be a partial match"; "All `include` combinations are processed after `exclude`", so include can re-add excluded combos.
- `include` entries never overwrite original matrix values; an entry that cannot be added anywhere becomes a new combination ([run-job-variations](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/run-job-variations)).
- Job-level `continue-on-error: true` keeps the other legs running if that leg fails.
- Matrix job outputs ([source](https://github.com/github/docs/blob/main/data/reusables/actions/jobs/section-defining-outputs-for-jobs.md)): "Ensure that the output name is unique, otherwise the last matrix job that runs and sets the output will override the output value. An output with an empty value is not set, so it does not override a value set by another matrix job."
- Jobs with `strategy.matrix` can call a reusable workflow ([reuse-workflows](https://docs.github.com/en/actions/how-tos/sharing-automations/reuse-workflows)), one call per value.

Decision:

```yaml
strategy:
  fail-fast: false          # you want every leg's verdict; fleet: 88 of 91 jobs already do
  max-parallel: 4           # only on macOS-heavy matrices (macOS cap 5 on Free/Pro/Team)
  matrix:
    os: [ubuntu-26.04, windows-2025, macos-26]
```

`fail-fast: true` stays only when a single failure makes remaining legs pointless and expensive (e.g. shards of one build). Required-check naming: matrix legs surface as `job (leg)` names; do not rename legs after branch protection is set.

### 5. Runner labels: pinned versus `-latest`, with dated facts

Conflict 13 settled by primary sources:

- Changelog [2026-09-17](https://blog.github.com/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration/): "This migration will roll out gradually between October 19 and November 19, 2026." `ubuntu-latest` moves from 24.04 to 26.04.
- Tracking issue [#14748](https://github.com/actions/runner-images/issues/14748) (opened 2026-09-17): "rolled out over a period of several weeks beginning October 19, 2026. We plan to complete the migration by November 19, 2026." The issue lists 26.04.1 LTS, kernel 7.0.0-1012-azure, default Java 17 -> 25.
- PR [#15381](https://github.com/actions/runner-images/pull/15381), merged 2026-11-24: a docs-only README fix "move the `ubuntu-latest` YAML label from the Ubuntu 24.04 x64 row to the Ubuntu 26.04 x64 row"; the PR body itself says "the scheduled completion date alone does not verify rollout completion". So 2026-11-24 is the README date, not the switch date.
- Issue [#15233](https://github.com/actions/runner-images/issues/15233) (2026-11-03, title: "Docker build runs out of disk space on ubuntu-latest during Ubuntu 26.04 rollout") shows the label was already flipping for some runs on 2026-11-03.
- Issue [#15505](https://github.com/actions/runner-images/issues/15505) (2026-12-10): standard `ubuntu-latest` is 26.04 but "Large Runners ubuntu-latest stuck on 24.04"; GitHub replied "We will take a look." Status OPEN.
- Docs table staleness: the `supported-github-runners` reusable in github/docs `main` (read 2026-12-11) still links `ubuntu-latest` to `Ubuntu2404-Readme.md` while the runner-images README maps it to 26.04. Docs lag the README.

Verdict: rollout window 2026-10-19 to 2026-11-19 (scheduled; PR text and README date 2026-11-24 mark confirmation), a given repository flipped at some point inside it. Complete for standard x64 runners as of 2026-12-11 per README and #15505; larger runners UNVERIFIED/lagging.

Other labels (README label table, fetched 2026-12-11, [runner-images](https://github.com/actions/runner-images)):

| Fact | Value | Source date |
|---|---|---|
| `ubuntu-latest` | Ubuntu 26.04 x64 (`ubuntu-26.04`) | README, 2026-12 |
| arm64 | `ubuntu-26.04-arm`, `ubuntu-24.04-arm`, `ubuntu-22.04-arm` | README |
| `ubuntu-slim` | x64 container, 15 min cap | docs 2026-12 |
| `windows-latest` | Windows Server 2025, VS 2026 (`windows-2025`, `windows-2025-vs2026`); `windows-2022` stays VS 2022 | [changelog 2026-05-14](https://blog.github.com/changelog/2026-05-14-github-actions-upcoming-image-migrations/): rollout 2026-06-08 to 06-15 |
| `macos-latest` | macOS 26 arm64 (`macos-26`); Intel `macos-26-intel`/`-large` | same changelog: migration began 2026-06-15, 30 days |
| `macos-14` | retired 2026-11-02 (Actions) | [#13518](https://github.com/actions/runner-images/issues/13518) |
| `ubuntu-22.04` | deprecation began 2026-09-17, retire 2027-04-17, brownouts 03-23, 03-30, 04-06, 04-13 (2027) | [#14254](https://github.com/actions/runner-images/issues/14254) |
| `macos-15` | deprecation 2027-08-02, brownouts 2027-11-01..24, retire 2027-11-29 | [#15456](https://github.com/actions/runner-images/issues/15456) |
| image policy | at most 2 GA + 1 beta images; deprecation of the oldest starts when a new OS reaches GA; announce -> dated deprecation -> brownouts -> removal | README "Image Deprecation Policy" |
| `-latest` migration | "gradual and happens over 1-2 months" | README |
| Beta/deprecated images | excluded from SLA | docs, runners reference |

Note `xcode-27` is a README label for macOS arm64 images ("Xcode 27"); `-large`/`-xlarge` suffixes are macOS only.

Resolution of CS-CI-02 (versioned labels only) versus SH-CI-15 (documents `-latest`) into one rule:

1. Release, publish, deploy, signing, and any job whose output a consumer installs: pinned exact label (`ubuntu-26.04`, `windows-2025`, `macos-26`).
2. Everything else: pinned too by default (a bump is a reviewable one-line diff, not a surprise on a random Tuesday), but `-latest` is allowed where the job only calls hosted APIs and uses no OS toolchain (labeler, `gh` calls), prefer `ubuntu-slim` there.
3. A scheduled canary workflow (weekly) runs the main test job on `ubuntu-latest`, `windows-latest`, `macos-latest` with `continue-on-error`-style reporting (open an issue on failure), so the next flip is seen before it hits release jobs. Bump pins when the canary has been green for a week after an announced flip, and always before a pinned image's brownout dates.
4. Track retirements via the runner-images pinned announcement issues; put the retirement date in a comment next to a pin that is within one release of removal.

Cost of pinning: the fleet floats 435 of 522 core jobs on `ubuntu-latest` (83%), 28 pinned ([shape:136](../ci-audit/fleet-github-shape.md)); the 26.04 flip changed default Java 17 to 25 and systemd and kernel, which is exactly the breakage the changelog warns about ("may break builds").

### 6. New step keywords and `snapshot` (docs source, 2026-12)

| Keyword | Effect | Composite action |
|---|---|---|
| `background: true` | run `run` or `uses` step asynchronously; max 10 concurrent per job, extras queue; outputs and env only after a `wait`/`wait-all`; failure surfaces at the next `wait`; implicit `wait-all` before post-job cleanup | "You cannot use `background` on steps inside a composite action. A composite action can itself run as a background step, but it cannot declare background steps internally." |
| `wait: id` or `[ids]` | block until named background steps finish; always runs, no `if` | not stated: UNVERIFIED |
| `wait-all:` | block for all active background steps; no arguments; always runs, no `if` | not stated: UNVERIFIED |
| `cancel: id` | SIGTERM, then SIGKILL after a short grace period; always runs, no `if` | not stated: UNVERIFIED |
| `parallel:` (list) | shorthand: every step background, implicit `wait` at the end | "You cannot use `parallel` inside a composite action." |
| `jobs.<id>.snapshot` | generate a custom image; "Each job that includes the snapshot keyword creates a separate image"; each successful run creates a new image version | n/a (larger-runner feature: see [custom images](https://docs.github.com/en/actions/how-tos/manage-runners/larger-runners/use-custom-images), not fetched) |

Correct:

```yaml
steps:
  - id: server
    run: ./serve
    background: true
  - run: ./test
  - cancel: server      # always runs; stop the server before the job ends
```

Incorrect: `background: true` on a step inside `action.yml` `runs.using: composite`; `if:` on `wait-all`; reading a background step's output before a `wait`. Runner minimum version for these keywords and GA date: UNVERIFIED (no changelog read).

### 7. Local experiment (scratch: `.agents/research/ci-gha-workflow/scratch/gha-concurrency-cost/`)

Planted fixtures in `fx/.github/workflows/`: `caller.yml`+`callee.yml` (shared group, `ubuntu-26.04`), `deploy-bad.yml` (`cancel-in-progress: true`, no timeout, `ubuntu-latest`), `queue-max.yml` (`queue: max` + `cancel-in-progress: true`, `ubuntu-slim`), `queue-ok.yml` (`queue: max`, `macos-26`), `bg.yml` (`background`/`wait`/`wait-all`, `ubuntu-26.04`, matrix `macos-26`, `windows-2025-vs2026`). Outputs: `actionlint.out`, `zizmor-pedantic.out`, `zizmor-regular.out`.

actionlint 1.7.12 (`~/.local/bin/actionlint .github/workflows/*.yml`):

| Planted | actionlint says | Real or staleness |
|---|---|---|
| `runs-on: ubuntu-26.04` | `label "ubuntu-26.04" is unknown` [runner-label] | staleness (label real per README) |
| `ubuntu-slim`, `macos-26`, `windows-2025-vs2026` | no complaint | known |
| `queue: max` | `unexpected key "queue" for "concurrency" section. expected one of "cancel-in-progress", "group"` | staleness (docs list `queue`) |
| `queue: max` + `cancel-in-progress: true` | same unknown-key error only; the documented combination error is not detected | missing check |
| `background:` / `wait:` / `wait-all:` | `unexpected key "background"`; `step must run script with "run" ... or "uses"` | staleness |
| caller `uses: ./.github/workflows/callee.yml` | `could not read reusable workflow file` | harness artefact: fixture dir is not a git root |
| job with no `timeout-minutes`, deploy with `cancel-in-progress: true`, shared group | nothing | no such rule exists |

Fix for the label complaint (verified): `.github/actionlint.yaml` with `self-hosted-runner: labels: [ubuntu-26.04, ubuntu-26.04-arm, macos-26-intel]` removes the label error; the keyword errors remain (no config can silence them except `ignore:` patterns). Evidence of staleness: latest release v1.7.12 is 2026-03-30; `main` last commit read 2026-04-19; open issues [#682](https://github.com/rhysd/actionlint/issues/682) (opened 2026-06-12, ubuntu-26.04), [#657](https://github.com/rhysd/actionlint/issues/657) (`queue`), #742 (closed, "Add ubuntu-26.04 and ubuntu-26.04-arm runner labels", fix not yet in a release as of 2026-12-11), and #719 asks whether the author is inactive.

zizmor 1.33.1 (`zizmor --offline --persona pedantic --format plain`): findings were `anonymous-definition` x5 (info), `excessive-permissions` x2 on the callee without a `permissions:` block (warning), `self-repository` x1 (help, suggests `$/...` for `./...`). `concurrency-limits` (introduced v1.16.0, pedantic only per [docs](https://docs.zizmor.sh/audits/)) did not fire on any planted workflow, including `deploy-bad.yml`: it fired only on a workflow with no `concurrency` ("insufficient job-level concurrency limits", `nocc/n.yml`) and did not fire on `cancel-in-progress: false` (`nocc/n2.yml`). zizmor has no audit for timeouts or runner labels. So zizmor cannot tell a deploy group from a CI group: the cancel-versus-queue rule needs a human or a grep. The `self-repository` suggestion for `./` is the `$/` syntax actionlint 1.7.12 rejects (conflict 11); not adopted here.

### 8. Fleet evidence

Top-level `concurrency` on 122 of 201 workflows; `cancel-in-progress` literal false 88, true 14, expression 20; job-level concurrency 13; `queue` 0 uses ([shape:112-114](../ci-audit/fleet-github-shape.md)). Deploy-class groups use `false` (grimoire-lore `publish.yml:40-42`, [shape:237](../ci-audit/fleet-github-shape.md)). 78% of jobs lack timeouts (finding 3); `strategy` 91 jobs, `fail-fast: false` 88.

## Normative guidance candidates

1. Every workflow that runs on `pull_request` has a top-level `concurrency` with group `${{ github.workflow }}-${{ github.head_ref || github.run_id }}` and `cancel-in-progress: true`. Why: stale PR runs waste minutes; `head_ref` is undefined off PRs. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -L -E '^concurrency:'` lists offenders; `grep -E 'github\.head_ref' ` without `|| github.run_id` is a violation.
2. Deploy, publish, release, pages and registry-push workflows or jobs use `cancel-in-progress: false` or `queue: max`, never `true`. Why: cancelling a half-done publish leaves partial state. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -E 'cancel-in-progress: *true'` then read each hit's job: none may publish or deploy.
3. Never combine `queue: max` with `cancel-in-progress: true`. Why: validation error on github.com. Verify: grep both keys in the same `concurrency:` block (read heuristic); actionlint 1.7.12 does not catch it.
4. Use `queue: max` only when every queued run must execute in order (ordered migrations, per-commit deploy); default collapse is fine for "deploy latest". Verify: reviewer asks whether intermediate commits matter; limit 100 pending.
5. Concurrency group names are case-insensitive and repo-wide: build them from `${{ github.workflow }}` plus an identity, or a deliberate shared fixed string for a lock across workflows. Verify: grep `group:` values; two fixed strings differing only by case are a bug.
6. A caller and its reusable callee must not set the same concurrency group value; the callee leaves `concurrency` unset unless prefixed distinctly. Why: callee's `github.workflow` is the caller's name, so the caller is cancelled. Verify: grep `concurrency:` in files containing `workflow_call:`; compare with callers.
7. Every job sets `timeout-minutes` as a positive integer from the class table (10 / 30 / 45 / 30 / 15), 360 never relied upon. Why: default is 360 min and 78% of fleet jobs lack it. Verify: for each `runs-on:` job without `timeout-minutes:` (jobs that only `uses:` a reusable workflow are exempt: the key is not allowed on the call job). Quick grep: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -c -E '^ +timeout-minutes:'` versus `grep -c -E '^ +runs-on:'`; counts must match per file.
8. Jobs on `ubuntu-slim` set `timeout-minutes` at most 15 and avoid Docker and privileged operations. Why: hard 15-minute cap, unprivileged container. Verify: grep `ubuntu-slim` and check the same job's timeout and absence of `docker`.
9. Steps that wait on network, servers, or external polling carry their own `timeout-minutes`. Why: one hung step otherwise consumes the job budget. Verify: read heuristic on `curl`, `sleep`, wait-for loops.
10. Test matrices set `strategy.fail-fast: false`; `true` needs a comment. Why: default `true` cancels sibling legs and hides failures. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -l -E '^ +matrix:'` then each file greps `fail-fast:`.
11. Matrix job outputs use unique names per leg or are aggregated in a downstream job; never rely on the last leg. Verify: read heuristic on `outputs:` in jobs with `strategy`.
12. Keep matrices under 256 jobs; use `max-parallel` on macOS-heavy matrices (macOS cap 5 on Free/Pro/Team). Verify: count combos by reading `include`/`exclude` (include is applied after exclude).
13. Runner labels: release, publish, deploy and toolchain-sensitive jobs pin an exact versioned label (`ubuntu-26.04`, `windows-2025`, `macos-26`); `-latest` appears only in the canary workflow or jobs that use no OS toolchain. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -E 'runs-on: *[a-z]+-latest'`; each hit must be the canary file or a documented exception.
14. Keep a scheduled canary workflow that runs the primary test job on `ubuntu-latest`, `windows-latest`, `macos-latest` weekly and files an issue on failure. Verify: file exists with `schedule:` and the three labels.
15. A pinned label within 90 days of a published retirement date (ubuntu-22.04: 2027-04-17; macos-15: 2027-11-29) is bumped or carries a dated comment. Verify: grep `ubuntu-22.04|macos-15|macos-14` and compare against the facts table; macOS 14 is already retired and must not appear.
16. Do not use `background`, `wait`, `wait-all`, `cancel` or `parallel` steps inside a composite action's steps; a composite may be invoked as a background step. Why: documented restriction. Verify: grep those keys in `action.yml` files with `using: composite`.
17. Lint config: pin actionlint, add new runner labels under `self-hosted-runner.labels` in `.github/actionlint.yaml` with a comment dating the staleness, and record each suppressed keyword (`queue`, `background`) as a known false positive. Never "fix" a lint error by removing a valid keyword. Verify: config file lists labels; CI log shows no unexplained `[syntax-check]` on those keys.
18. Date facts: any workflow comment or doc quoting an image migration carries its date and source URL (facts rows). Verify: read heuristic.

## AI-agent angle

- Uses `${{ github.ref }}` alone for a PR group (works, but cancels per merge ref and collides across workflows without `github.workflow`). Check: grep `group:` lines lacking `github.workflow`.
- Writes `${{ github.head_ref }}` with no fallback, so push-triggered runs share an empty-ish group. Check: grep `head_ref` without `run_id`.
- Sets `cancel-in-progress: true` on deploy workflows copied from CI templates. Check: rule 2 grep.
- Believes `cancel-in-progress: false` queues every run (it keeps only one pending). Check: ask whether intermediate commits matter; use `queue: max`.
- Omits `timeout-minutes` or invents 360/720; trained on pre-2026 examples where `ubuntu-latest` meant 22.04/24.04. Check: rule 7 counts; grep `ubuntu-24.04` and `ubuntu-latest` against the label policy.
- "Fixes" actionlint errors on `queue`, `ubuntu-26.04`, `background` by deleting the keyword. Check: diff review for removed keys.
- Puts `timeout-minutes` or `runs-on` on a job that calls a reusable workflow. Check: `actionlint` reports the key; reviewer greps `uses:` jobs.
- Assumes a matrix output merges (it is last-writer-wins). Check: rule 11.
- Hallucinates `concurrency.max-queued`, `queue: fifo` or `max-pending`. Check: only `single` and `max` exist.

## Contested / evolving

- Pinned versus `-latest`: GitHub's README advises pinning to avoid unplanned migrations; the fleet floats 83%. Trend 2026: more image flips per year (Windows VS 2026 in June, macOS 26 in June-July, Ubuntu 26.04 in Oct-Nov), so pinning plus canary is rising. Depends on: how often you can afford a bump PR versus a surprise break.
- Large-runner `-latest` lag (issue #15505 open 2026-12-10): which image `-latest` means on larger runners differs from standard runners; UNVERIFIED beyond the issue.
- `queue: max` and the new step keywords sit behind `actions-nga` docs gating; GA dates not confirmed (UNVERIFIED). Lint tools lag; trend: actionlint maintenance is questioned (issue #719).
- Whether actionlint support lands soon: PR for `ubuntu-26.04` labels is merged in `main` per issue #742 closure but unreleased: UNVERIFIED (I did not read the merge commit).

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | Workflow syntax reference (read via fetch plus docs source) | 2026-12 | Primary: concurrency, timeout, strategy, step keywords |
| https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/workflow-syntax.md | Docs source of the same page | main, 2026-12 | Exact text of background/wait/parallel/snapshot |
| https://github.com/github/docs/blob/main/data/reusables/actions/actions-group-concurrency.md | Concurrency semantics reusable | 2026-12 | `queue`, case-insensitive, FIFO |
| https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency | Concurrency how-to | 2026-12 | Templates, head_ref fallback |
| https://docs.github.com/en/actions/reference/limits | Usage limits | 2026-12 | 6 h, 35 d, 256, macOS caps |
| https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/reusing-workflow-configurations.md | Reusable workflow keyword list and caller/callee note | 2026-12 | Shared-group cancels caller |
| https://github.com/github/docs/blob/main/data/reusables/actions/github-token-expiration.md | Token expiry | 2026-12 | 24 h |
| https://github.com/github/docs/blob/main/data/reusables/actions/jobs/section-defining-outputs-for-jobs.md | Job outputs and matrix warning | 2026-12 | Last-writer-wins |
| https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/run-job-variations | Matrix how-to | 2026-12 | include/exclude semantics |
| https://docs.github.com/en/actions/reference/runners/github-hosted-runners | Hosted runner reference | 2026-12 | ubuntu-slim 15 min cap |
| https://github.com/actions/runner-images | README label table and deprecation policy | 2026-12-11 | Label mapping, policy |
| https://blog.github.com/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration/ | Changelog | 2026-09-17 | Rollout 10-19 to 11-19 |
| https://blog.github.com/changelog/2026-05-14-github-actions-upcoming-image-migrations/ | Changelog | 2026-05-14 | Windows VS 2026, macOS 26 |
| https://github.com/actions/runner-images/issues/14748 | ubuntu-latest announcement | 2026-09-17 | Software diff table |
| https://github.com/actions/runner-images/pull/15381 | README fix PR | merged 2026-11-24 | Settles conflict 13 |
| https://github.com/actions/runner-images/issues/15505 | Large-runner lag report | 2026-12-10 | Current state |
| https://github.com/actions/runner-images/issues/13518 | macOS 14 retirement | 2026-11-02 | Retirement dates |
| https://github.com/actions/runner-images/issues/14254 | Ubuntu 22.04 deprecation | 2026-09-17 to 2027-04-17 | Brownouts |
| https://github.com/actions/runner-images/issues/15456 | macOS 15 deprecation | 2027-11-29 | Dates |
| https://docs.zizmor.sh/audits/ | zizmor audit index | 1.33.x era | `concurrency-limits` semantics |
| https://github.com/rhysd/actionlint/issues/682 | actionlint ubuntu-26.04 request | 2026-06-12 | Staleness evidence |
