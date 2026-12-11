---
title: "Scheduled GitHub Actions workflows: silent cron death, drift and the 60-day disable"
topic: ci-gha-workflow
agent: gha-schedule (wave 2 deep dive)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 13
scope: |
  Covers how a `schedule` workflow fails silently (delay, drop, 60-day disable, default-branch-only, actor, forks, reusable files), the `timezone` key, fleet measurements, a planted-fixture lint experiment, and the detection pattern an author adds.
  Not covered: general timeouts (see GHA-FLOW-12/28), concurrency, workflow security beyond schedule. Hosted behaviour (real delay, drop rate, what counts as "activity") is NOT MEASURED: no hosted runs were allowed.
---

# Scheduled workflows: silent cron death (GHA-FLOW schedule rows, provisional ids S1-S9)

## Table of contents
1. Summary
2. Findings (1 platform rules, 2 timezone, 3 disable, 4 actor, 5 forks/reusable/branch, 6 fleet, 7 lint experiment, 8 detection pattern, 9 dispatch and minute)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary
- A schedule fires only from the workflow file on the default branch, on its latest commit. A cron on any other branch never fires.
- Shortest interval is 5 minutes. Runs can be delayed at high load ("start of every hour"), and queued runs may be dropped with no run, no error, no notification.
- Never use minute `0`. Pick a fixed off-peak minute (not `0`, `15`, `30`, `45`) per workflow.
- In a public repository GitHub auto-disables schedules after 60 days with no "repository activity". The docs do not define activity. The state becomes `disabled_inactivity` in the REST API.
- As of 2026-12, `timezone:` (IANA string) exists on `on.schedule` entries. Added 2026-03-19. Default is still UTC. Omit it unless local wall-clock time matters.
- The actor of a scheduled run is the user who last changed the `cron` line (or who changed the default branch, or reactivated it). Org removal does not stop the run; deactivation under Enterprise Managed Users does.
- A `schedule:` key in a `workflow_call` file fires on its own if that file is on the default branch; it is then a standalone scheduled run, not a call. Do not mix: keep the schedule in a thin caller.
- Every schedule needs `workflow_dispatch` beside it, so the run can be tested and re-run by hand.
- A dead schedule produces nothing. The only reliable detection is an external or opposite-polarity signal: failure issue for failed runs, plus a heartbeat/staleness check for runs that never happened.
- actionlint 1.7.12 catches invalid cron, too-frequent cron, bad `timezone`. Nothing (actionlint, zizmor 1.33.1) catches `0 * * * *`, missing dispatch, missing timeout, missing failure signal, or schedule in a `workflow_call` file. Those need a grep.
- Fleet: 182 scheduled workflows; 0 of 1493 are `disabled_inactivity`; 18 of 32 core ones have no failure signal and 24 of 32 have a job with no `timeout-minutes` (Findings 6).

## Findings

### 1. Platform rules (fetched 2026-12-11)
From the `schedule` section of [events-that-trigger-workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows):
- "Scheduled workflows will only run on the default branch." and "This event will only trigger a workflow run if the workflow file exists on the default branch."
- "Scheduled workflows run on the latest commit on the default branch."
- "The shortest interval you can run scheduled workflows is once every 5 minutes."
- "The `schedule` event can be delayed during periods of high loads of GitHub Actions workflow runs." "High load times include the start of every hour." "If the load is sufficiently high enough, some queued jobs may be dropped." "To decrease the chance of delay, schedule your workflow to run at a different time of the hour."
- "Notifications for scheduled workflows are sent to the user who last modified the cron syntax in the workflow file."
Drop and delay rates: NOT MEASURED. Experiment that would settle it: a throwaway public repo with 20 workflows on `0 * * * *` vs `7 * * * *` for 7 days, comparing `created_at` vs expected time via `gh api .../actions/runs`. Not allowed here (hosted run).

### 2. `timezone` key
[workflow-syntax `on.schedule`](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): "By default, scheduled workflows run in UTC." "You can optionally specify a timezone using an IANA timezone string for timezone-aware scheduling." Example `timezone: "America/New_York"`. DST note: for DST zones, "during DST spring-forward transitions, scheduled workflows in skipped hours advance to the next valid time." Changelog: [2026-03-19, "Timezone support for scheduled workflows"](https://blog.github.com/changelog/2026-03-19-github-actions-late-march-2026-updates/): "You can now specify an IANA timezone on your cron schedules instead of being locked to UTC."
Correct:
```yaml
on:
  schedule:
    - cron: "23 3 * * *"
      timezone: "Europe/Berlin"   # IANA name; omit for UTC
```
Incorrect: `timezone: "CET"`, `timezone: "UTC+1"`, `timezone: "Not/AZone"` (not IANA). actionlint 1.7.12 validates it (experiment 7: `invalid timezone "Not/AZone" ... must be a valid IANA timezone name`) and rejects unknown keys (`unexpected key "bogus" ... expected one of "cron", "timezone"`). Older guidance ("no timezone, convert to UTC by hand") is historical-only since 2026-03-19. Non-DST-safe sub-case: with `timezone` the fixed minute advice below still applies.

### 3. The 60-day disable
[disable-and-enable-workflows](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows): "In a public repository, scheduled workflows are automatically disabled when no repository activity has occurred in 60 days." The page does not say what counts as activity (verified: no definition). Re-enable: Actions tab, workflow, "Enable workflow", or `gh workflow enable WORKFLOW`. The REST schema lists `state` values `active`, `deleted`, `disabled_fork`, `disabled_inactivity`, `disabled_manually` and `PUT /repos/{owner}/{repo}/actions/workflows/{workflow_id}/enable` returns 204 ([REST workflows](https://docs.github.com/en/rest/actions/workflows)). Only classic PAT/OAuth `repo` scope is documented for that endpoint; whether `GITHUB_TOKEN` with `actions: write` may call it is UNVERIFIED. Per a user report in [community 184653](https://github.com/orgs/community/discussions/184653), GitHub sends a "will be disabled soon" email (to the actor, UNVERIFIED) and the UI shows "This scheduled workflow is disabled because there hasn't been activity in this repository for at least 60 days." Private repositories: the docs sentence is scoped to public repositories, so no 60-day rule is documented for them.
Third-party keepalives ([gh-workflow-immortality](https://github.com/PhrozenByte/gh-workflow-immortality)) work by force-enabling workflows through the REST API "so that the workflow's inactivity counter is reset" (README claim, UNVERIFIED by GitHub). Dummy-commit keepalives also exist (community claim only).
GitHub's terms ([Additional Product Terms, Actions](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features)) do not mention scheduled workflows or keepalives. They prohibit "Any activity that places a burden on our servers, where that burden is disproportionate to the benefits provided to users" and misuse may bring "termination of jobs, restrictions". So: a keepalive that makes one API call per month is not named as prohibited; a workflow that commits every few days purely to defeat the timer is a gray area (spammy history). Record as UNVERIFIED: no GitHub statement permits or forbids either.
Fleet reality ([scratch/gha-schedule/states*.txt]): `gh api repos/OWNER/REPO/actions/workflows` over 1493 workflows in 114+38 non-archived public repos: 1492 `active`, 1 `disabled_manually`, 0 `disabled_inactivity`, 0 `disabled_fork`. Active repos are not exposed; the risk is dormant repos.

### 4. Which identity runs a scheduled job
Same page, actor paragraph. The actor is whoever last changed the `cron` string: "a user who changes the default branch of the repository, which changes the branch on which scheduled workflows run, becomes `actor` for those scheduled workflows"; for a deactivated schedule, a write-permission user who commits a `cron` change reactivates it and becomes the actor. Leaving the org: removal "will not prevent scheduled workflows ... which had that user as their `actor` from running" on non-EMU enterprises; with Enterprise Managed Users the scheduled workflows stop if the IdP deprovisions the last actor, and the account status (suspended/deleted), not org membership, decides. The token inside the job is still `GITHUB_TOKEN`; the actor only affects `github.actor`, notification mail and attribution. Consequences: never gate logic on `github.actor` in a schedule; never hardcode a human into a notify path; failure mail goes to a person who may have left, which is why a failure issue (Finding 8) beats email.

### 5. Forks, reusable files, non-default branch
- Non-default branch: never fires (quote above). A cron edited on a feature branch is inert until merged.
- Reusable workflow: the docs say nothing about a `schedule` key in a `workflow_call` file. The [reuse page](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows) only requires `on` to include `workflow_call`. NOT MEASURED: whether such a file also fires standalone. Experiment: put both triggers in a default-branch file in a scratch repo and watch `gh run list`. By the general rule ("the workflow file exists on the default branch") it is a normal schedule candidate, so treat it as a standalone scheduled run with `inputs` unset; this is an inference, flagged UNVERIFIED. Fleet: 8 of 32 core scheduled files also declare `workflow_call`, so this is real, not hypothetical. Defaults for unset `inputs.*` then apply; a `required: true` input will be empty. Keep the schedule in a caller.
- Forks: the `schedule` section does not mention forks (verified). The REST enum has `disabled_fork`, which shows the platform disables workflows in forks. A community report ([181236](https://github.com/orgs/community/discussions/181236)) shows forks' scheduled workflows needing manual re-enable and being disabled again, attributed to `github-staff`, closed unanswered, state `disabled_manually`. Rule: guard every schedule job with `if: github.repository == 'OWNER/REPO'` so a fork that does enable it does not burn minutes or push artifacts (this is a community inference; the guard cost is nil).

### 6. Fleet evidence (read-only; scratch `fleet-measure.txt`, `measure.py`)
Baseline: `.agents/research/ci-audit/fleet-github-shape.md:59-63` (150 contrib, 33 core). Re-count over `/home/mherwig/dev/{ocx-contrib,ocx-sh,grimoire-rs}` excluding `.agents`, `node_modules`, `target`: 182 workflow files with a `cron:` (150 contrib + 28 ocx-sh + 4 grimoire-rs); 150 + 32 YAML-parsed.
| Metric | contrib (150) | core (32) |
|---|---|---|
| Missing `workflow_dispatch` | 0 | 2 |
| Cron minute `0` | 3 | 8 |
| Cron minute in {0,15,30,45} | 15 | 8 |
| Wildcard/step minute (`*/15`, `17 * * * *`) | 0 | 1 `*/15` |
| `timezone:` used | 0 | 0 |
| Some job without `timeout-minutes` | 150 | 24 |
| No failure-signal keyword (`gh issue`, `create-issue`, slack, notify, discord, webhook, workflow_run) | 0 (all have a `notify` job to Discord) | 18 |
| Also `workflow_call` | 0 | 8 |
Caveats: the contrib `notify` job is conditional (`has_new == 'true' && (any_new_green || any_red)`): when `discover` itself fails or the schedule never runs, nothing is sent. So even the best fleet pattern has no dead-schedule detection. Heuristic keyword match, not semantic. Contrib files are generated (`ocx-mirror`), so a fix belongs in the generator.
Distribution detail: contrib crons are spread (`50 3-23/6`, `34 4-23/6`, ...), good; core clusters at `0 0 * * *` (3), `0 4 * * *` (2), `17 4 * * 1`. Example worth fixing: `ocx-sh/index/.github/workflows/render-deploy.yml` runs `*/15 * * * *` (allowed; minute 0 and 15 coincide with peak).

### 7. Local experiment (actionlint 1.7.12, zizmor 1.33.1, 2026-12-11)
Fixtures: `scratch/gha-schedule/fx/.github/workflows/` (w1..w11, r1 right), plus `w12-tz-bogus.yml`. Commands: `actionlint FILE`; `zizmor --offline --no-progress [--persona pedantic] --format plain DIR`; `grep-checks.sh`. Output saved: `actionlint.out`, `zizmor.out`, `zizmor-pedantic.out`, `grep-checks.out`.
| Fixture | actionlint | zizmor (default and pedantic) | grep-checks.sh |
|---|---|---|---|
| w1 `61 3 * * *` | caught: `end of range (61) above maximum (59)` [events] | silent | not needed |
| w2 6 fields | caught: `expected exactly 5 fields, found 6` | silent | n/a |
| w3 `0 * * * *` | silent | silent | caught (minute 0) |
| w4 no `workflow_dispatch` | silent | silent | caught |
| w5 `*/1 * * * *` | caught: `shortest interval is once every 5 minutes` | silent | n/a |
| w6 `@daily` | caught: `parser does not accept descriptors` | silent | n/a |
| w7 `timezone: Europe/Berlin` | accepted (valid) | silent | n/a |
| w12 bad timezone and unknown key | caught both | not run | n/a |
| w8 `schedule:` empty | caught: `must be sequence node` [syntax-check] | silent | n/a |
| w9 no timeout, no failure signal | silent | silent | caught (both greps) |
| w10 `workflow_call` + `schedule` | silent | silent | caught |
| r1 right (`23 3`, dispatch, timeout, alert job) | clean | clean | clean (only the no-signal grep matches generic wording; r1 contains `gh issue`, so it passes) |
zizmor has no schedule audit: it only emits `anonymous-definition` (info) in pedantic. Conclusion: use actionlint for syntax/interval/timezone; grep for the five policy checks.

### 8. Detection pattern (decision)
A dead schedule has three modes: job fails (visible only to one actor's mail), run delayed/dropped (no artefact), workflow disabled (no artefact). Decision:
1. **Failure issue (required)**: an `alert` job with `if: failure() && github.event_name == 'schedule'`, `needs:` all scheduled jobs, `permissions: issues: write`, that opens or comments on one issue (`gh issue create`/`gh issue comment`) naming the run URL. Not email: the recipient is the last cron editor (Finding 4). See `scratch/gha-schedule/fx/.github/workflows/r1-right.yml`.
2. **Heartbeat / staleness (required for anything whose silence is harmful)**: the scheduled job writes an observable freshness marker (release, tag, cache entry, published artifact, or an external dead-man's-switch ping) and a second, independent check (a different workflow on a different trigger such as `push`/`pull_request`, or an external monitor) fails if the marker is older than 2 periods. A schedule cannot reliably watch itself: if it is disabled, so is its watcher.
3. **Keepalive (conditional)**: only for public repos expected to be dormant over 60 days. Prefer one monthly API call that enables the workflow (`gh workflow enable`) from a separate scheduled file; do not commit solely to reset the timer. Terms: no GitHub text names keepalives allowed or forbidden (Finding 3). That the enable call resets the counter and works with `GITHUB_TOKEN` is UNVERIFIED. The keepalive file is itself a schedule; list it under the same detection.
Which of these GitHub's terms allow: failure issue and heartbeat are ordinary Actions use; keepalive is unaddressed (gray); a high-frequency dummy-commit loop is the one that risks the "disproportionate burden" clause.

### 9. `workflow_dispatch` and the minute
Dispatch with every schedule: yes. Reason: the only way to test a schedule without waiting is `gh workflow run`, and a dispatch-less schedule that fails cannot be re-run with different inputs; 2 of 32 core workflows lack it. Caveat: `workflow_dispatch` also only works from a workflow file on the default branch for first registration (documented behaviour: the file must exist on the default branch to be dispatched from the UI, not re-verified here). Minute advice: the docs' own reason is that "High load times include the start of every hour"; minute `0` is the peak, hence `0 * * * *` is the worst case, but `0 0 * * *` and `0 4 * * *` hit the same second-of-hour peak. Pick a minute from 1-59 excluding 0, 15, 30, 45 (human round numbers also cluster), fixed per workflow, not random per run.

## Normative guidance candidates
Ids are provisional; the consolidator assigns GHA-FLOW numbers.
1. **S1 (MUST)** Every `schedule` cron uses a minute that is not `0`, `15`, `30` or `45`, and no `*/N` step that lands on those. Rationale: the docs name the start of the hour as high load, delay and drop. Verify: `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -n -E "cron:[[:space:]]*['\"]?(0|00|15|30|45|\*/[0-9]+)[[:space:]]"` returns nothing.
2. **S2 (MUST)** Every file with `schedule:` also has `workflow_dispatch:`. Rationale: manual test and rerun. Verify: `grep-checks.sh` first block; i.e. for each `grep -l -E '^[[:space:]]*schedule:'` file, `grep -q -E '^[[:space:]]*workflow_dispatch:'`.
3. **S3 (MUST)** `schedule:` never appears in a file that also declares `workflow_call:`; the schedule lives in a thin caller. Rationale: such a file may fire standalone with unset inputs (UNVERIFIED, inferred). Verify: file with both greps matching.
4. **S4 (MUST)** Run actionlint on every workflow; it covers invalid cron, <5 min interval, `@` descriptors and non-IANA `timezone`. Rationale: those are the only schedule errors a linter catches (experiment 7). Verify: `actionlint` exit 0, CI step present.
5. **S5 (MUST)** Every scheduled workflow has a failure signal: an `alert` job with `if: failure() && github.event_name == 'schedule'` that files an issue (or posts to a monitored channel). Rationale: mail goes to the last cron editor, who may have left. Verify: reviewer greps `failure\(\)` and `gh issue|create-issue|webhook` in each schedule file.
6. **S6 (MUST)** Every job in a scheduled workflow sets `timeout-minutes` (GHA-FLOW-12 applies; GHA-FLOW-28 extends). Rationale: a hung scheduled run holds a non-cancelling concurrency group and blocks the next tick silently. Verify: for each schedule file `grep -q timeout-minutes`, and per-job count equals job count (GHA-FLOW-12's `grep -H -c` recipe).
7. **S7 (SHOULD)** Anything whose silence is harmful has a heartbeat: a freshness marker plus an independent checker that fails when older than 2 periods. Rationale: delayed, dropped and disabled runs produce no failure. Verify: reviewer finds the marker producer and the checker in a different workflow or external monitor.
8. **S8 (SHOULD)** In a public repo expected to be dormant over 60 days, add a monthly keepalive that calls `gh workflow enable` (not a commit). Do not add one otherwise. Rationale: 60-day auto-disable; terms silent. Verify: reviewer reads the repo's commit frequency; `gh api repos/OWNER/REPO/actions/workflows --jq '.workflows[]|select(.state=="disabled_inactivity")|.path'` is empty.
9. **S9 (SHOULD)** Guard scheduled jobs with `if: github.repository == 'OWNER/REPO'` (or `github.event.repository.fork == false`). Rationale: forks carry copied schedules. Verify: grep `github.repository ==` or `fork == false` in schedule files.
10. **S10 (MUST NOT)** Never write `timezone:` as an offset or abbreviation; use an IANA name only, and note that default is UTC. Verify: actionlint (S4); `grep -n 'timezone:'`.
11. **S11 (MUST NOT)** Never rely on a cron edit on a non-default branch or on `github.actor` inside a scheduled job. Verify: reviewer reads for `github.actor` in files with `schedule:`.

## AI-agent angle
- Writes `cron: '0 * * * *'` or `'0 0 * * *'` as the default. Check: S1 grep.
- Adds `schedule:` and omits `workflow_dispatch`. Check: S2.
- Believes schedules run on any branch or the PR branch; tests a cron by pushing a feature branch. Check: reviewer reading S11.
- Converts local time to UTC by hand and writes a "UTC+1" comment because "GitHub has no timezone"; trained data predates 2026-03-19. Check: actionlint accepts `timezone`; do not "fix" it away.
- Uses `@daily`, `@hourly`, a 6-field Quartz cron or `*/1`. Check: actionlint (caught).
- Puts `schedule:` into the reusable file because "it runs nightly". Check: S3.
- Claims failure emails reach the team; relies on "notifications". Check: S5.
- Adds a keepalive that commits a dummy file every day. Check: S8 reviewer reading.
- Hardcodes `timeout-minutes` only on a build job and forgets the `alert` job; check S6.

## Contested / evolving
- What counts as "repository activity": undefined in the docs (2026-12). Community says commits count; UNVERIFIED for issues, pushes, runs, API enable. Settle by a scratch public repo with a manual date clock: not possible (60 days), so the practical test is the `disabled_inactivity` state.
- Keepalive legitimacy: no GitHub text; third-party tools exist since 2021-ish. Trend: GitHub added the "will be disabled soon" mail and per-workflow "prevent from being disabled" action (community report, 2025-2026).
- `timezone` is 9 months old (2026-03-19); DST edge behaviour documented only as "advance to the next valid time" for spring-forward; fall-back double run is undocumented here (UNVERIFIED).
- Whether GITHUB_TOKEN may enable workflows; whether a schedule key in a `workflow_call` file fires standalone: NOT MEASURED, experiments named above.

## Sources
| URL | What | Era | Why |
|---|---|---|---|
| https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | `schedule` event reference (primary) | 2026-12 | default branch, delay/drop, actor |
| https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows | 60-day disable, re-enable (primary) | 2026-12 | exact sentence, no activity definition |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | `on.schedule` and `timezone` (primary) | 2026-12 | timezone present |
| https://blog.github.com/changelog/2026-03-19-github-actions-late-march-2026-updates/ | changelog: timezone support (primary) | 2026-03-19 | date of change |
| https://docs.github.com/en/rest/actions/workflows | REST state enum and enable endpoint (primary) | 2026-12 | `disabled_inactivity`, `disabled_fork` |
| https://raw.githubusercontent.com/rhysd/actionlint/main/docs/checks.md | actionlint schedule checks (primary tool doc) | 1.7.x | what the linter covers |
| https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows | reusable workflows (primary) | 2026-12 | silent on schedule in callee |
| https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features | Actions terms (primary) | 2026-12 | keepalive legality |
| https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow | triggering workflows (primary) | 2026-12 | checked for fork/schedule text: none |
| https://github.com/orgs/community/discussions/181236 | forks' schedules re-disabled | 2025-2026 | fork behaviour report (community) |
| https://github.com/orgs/community/discussions/184653 | auto-disable warning/email text | 2025-2026 | disabled-state wording (community) |
| https://github.com/PhrozenByte/gh-workflow-immortality | keepalive via re-enable | third-party | mechanism claim (UNVERIFIED) |
| `.agents/research/ci-audit/fleet-github-shape.md:59-63` and fleet scratch `fleet-measure.txt` | fleet counts | 2026-12 | local evidence |
