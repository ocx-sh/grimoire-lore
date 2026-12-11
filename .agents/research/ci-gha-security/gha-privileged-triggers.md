---
title: Privileged triggers after the 2026 defaults (pull_request_target, workflow_run, issue_comment, repository_dispatch)
topic: gha-privileged-triggers
agent: gha-privileged-triggers (ci-gha-security, wave 1)
model: sonnet
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers when the four privileged GitHub Actions triggers may be used as of 2026-12, the 2025-12-08 source-ref change,
  the 2026-06-18 / 2026-07-20 checkout v7 guard and its backport, the public-repo default block, artifact poisoning
  for workflow_run consumers, and fork / Dependabot expectations. Local experiments: actionlint 1.7.12, zizmor 1.33.1, act 0.2.99.
  Not covered: expression injection in general (gha-untrusted-input), pin vs lock policy (gha-pin-or-lock), cache scoping (gha-cache-artifact-trust).
---

# Privileged triggers after the 2026 defaults

## Contents
1. Summary
2. Findings (1 default block, 2 blocked run, 3 2025-12-08 change, 4 checkout guard and backport, 5 what the guard misses, 6 workflow_run and artifacts, 7 issue_comment, 8 repository_dispatch, 9 fork and Dependabot, 10 experiment, 11 fleet shapes)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Default to `pull_request`. Use `pull_request_target` only as a data-reader: base checkout, PR head as data in a subdirectory, nothing executed, `permissions: {}` at top.
- On a public repo, a `pull_request_target` workflow needs an applicable Actions event policy that explicitly allows it; the default block was scheduled for enforcement 2026-12-02. I could not observe enforcement directly (see 1).
- A blocked run is a failed run with an error annotation; the workflow does not execute. Private and internal repos are unaffected.
- Since 2025-12-08 `pull_request_target` takes workflow file and checkout from the default branch; `GITHUB_REF` / `GITHUB_SHA` are default-branch values; environment branch rules match the execution ref.
- `actions/checkout` v7 refuses fork PR code under `pull_request_target` and under `workflow_run` of a `pull_request*` event. Opt-out input: `allow-unsafe-pr-checkout: true`.
- The guard was backported to floating majors v2-v6 (new tags v2.8.0, v3.7.0, v4.4.0, v5.1.0, v6.1.0). v1 got nothing. Older patch tags (v4.3.1, v5.0.1, v6.0.3) lack it.
- The guard does not cover `git fetch`, `gh pr checkout`, downloaded artifacts, `issue_comment`, or a custom checkout script. Treat it as a net, never as the control.
- A `workflow_run` consumer treats the artifact as data: size cap, symlink refusal, head-SHA check, never execute, never extract into the workspace.
- `issue_comment` bots: check the commenter's repository permission via API, never `author_association` alone; pin the exact head SHA; never run PR code with a write token.
- Dependabot PRs are treated as fork PRs: read-only `GITHUB_TOKEN`, no secrets (Dependabot secrets store aside).
- actionlint 1.7.12 catches none of these patterns. zizmor 1.33.1 flags the trigger, not the shape; it misses the head-checkout and the artifact-execute cases.
- Every use needs a justification comment and a `# zizmor: ignore[dangerous-triggers]` only when the data-reader conditions hold.

## Findings

### 1. Is the public-repo default block enforced as of 2026-12-11 (conflict 5)

Quoted from the [2026-11-02 changelog](https://blog.github.com/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/): "Starting December 2, 2026, GitHub Actions will block `pull_request_target` events by default in all public repositories" unless an Actions event policy explicitly allows them. Original date was 2026-11-02; brownouts 2026-11-09 and 2026-11-16, 16:00-18:00 UTC each. Scope: public repositories on Free, Team and Enterprise Cloud; not GHES; private and internal repos unaffected.

The [securely-using page](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target) (fetched 2026-12-11): "GitHub provides a default event policy that blocks the `pull_request_target` event in public repositories." and "On December 2, 2026, GitHub will enforce the default policy for affected repositories". It still shows the default policy in **evaluate** mode ("workflow runs continue, but you can use policy insights to identify runs that would be blocked after enforcement"). The [control-workflow-execution page](https://docs.github.com/en/actions/how-tos/administer/control-workflow-execution) says the same: "The policy is enforced on December 2, 2026." (fetch summary; future tense).

Verdict: the schedule is enforcement from 2026-12-02, and the two official pages fetched 9 days later still read in future tense. I found no post-date primary statement that enforcement went live, and I cannot observe a public repo's settings. Status: **scheduled and documented, not observed**. The rule to write is the same either way: assume blocked on public repos. A private repo does not see the block, so "works in my private repo" proves nothing. (Supersedes the stale "evaluate mode" claim in the fetched docs; the sec scout's doubt stands only as unobservable.) Third-party recap: [Socket](https://socket.dev/blog/github-to-block-pull-request-target) also reports evaluation mode and Dec 2 enforcement, and does not confirm brownouts took place.

Re-allow: create or update an applicable **Actions event policy** (Settings > Actions > Policies, "Restrict events" protection, status Active or Evaluate) that "explicitly allows `pull_request_target`"; policies can be scoped to workflow file paths, so one workflow can be allowed without the trigger repo-wide ([control-workflow-execution](https://docs.github.com/en/actions/how-tos/administer/control-workflow-execution), [2026-06-18 workflow execution protections](https://blog.github.com/changelog/2026-06-18-control-who-and-what-triggers-github-actions-workflows/): "Event rules control which events are permitted."). The default "Does not replace an applicable event policy that you have already configured." A fork-heavy security-sensitive repo should allow-list by file and treat that file as high-risk ([Wiz](https://www.wiz.io/blog/github-actions-security-pwn-request-reckoning)).

Consequence for agents: a generated `pull_request_target` workflow in a public repo is dead on arrival unless the owner also creates a policy. Prefer `pull_request` + `workflow_run`, which needs no policy.

### 2. What a blocked run looks like

[Changelog 2026-11-02](https://blog.github.com/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/) (via fetch summary, exact string not reproduced): blocked attempts "will create failed runs with an error annotation; the workflows won't execute." Review blocked or would-be-blocked runs on the **Policy insights** page. The exact annotation text is UNVERIFIED (no source prints it). A required status check fed by such a workflow therefore reports a failed run, not "skipped".

### 3. The 2025-12-08 change

[Changelog 2025-11-07](https://blog.github.com/changelog/2025-11-07-actions-pull_request_target-and-environment-branch-protections-changes/): "These changes will take effect on 12/8/2025."
- "The workflow file and checkout commit will always be taken from the repository's default branch", whatever the PR's base branch.
- "`GITHUB_REF` for `pull_request_target` will resolve to the default branch." `GITHUB_SHA` is the latest default-branch commit.
- Environment branch rules evaluate against the execution ref: `refs/pull/<n>/merge` for `pull_request`, `pull_request_review`, `pull_request_review_comment`; the default branch for `pull_request_target`. Existing branch filters may stop matching.
Experiment: act 0.2.99 does not model this (probe printed `ref=refs/heads/main` only because the local HEAD was main; `scratch/.../out/act-probe.txt`). Do not use act to validate ref semantics.

Correct vs incorrect:
```yaml
# wrong: assumes GITHUB_SHA is the PR code
on: pull_request_target
steps:
  - run: echo "testing $GITHUB_SHA"        # default-branch commit since 2025-12-08
# right: name the PR head explicitly, as data, and decide what reads it
  - run: echo "head $HEAD_SHA"
    env: { HEAD_SHA: "${{ github.event.pull_request.head.sha }}" }
```

### 4. Checkout v7 guard and backport (conflict 6)

[Changelog 2026-06-18](https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/) (summarised by fetch; mechanics confirmed in source below):
- v7 refuses fork PR code in `pull_request_target`, and in `workflow_run` only when `workflow_run.event` is a `pull_request*` event, when `repository:` resolves to the fork, or `ref:` is `refs/pull/<n>/head|merge`, or `ref:` resolves to the fork PR head/merge SHA. Same-repo PRs and `pull_request` unchanged.
- Opt-out: `allow-unsafe-pr-checkout: true`, "named so it is easy to spot in review and static analysis".
- Backport: editor's note 2026-07-15 moved enforcement for backported versions from 2026-07-16 to **Monday 2026-07-20**; "v1 ... will not receive the change"; floating major tags (`@v4`) pick it up; "Workflows pinned to a specific SHA, minor, or patch version aren't affected by the backport", they need Dependabot or their own upgrade.

Source check, `actions/checkout` (clone at `~/.cache/research-lang/exemplars/ci/gh-checkout`, HEAD f548e57, 2026-07-20; guard in [`src/unsafe-pr-checkout-helper.ts`](https://github.com/actions/checkout/blob/main/src/unsafe-pr-checkout-helper.ts), input in [`action.yml`](https://github.com/actions/checkout/blob/main/action.yml)). The guard throws `Refusing to check out fork pull request code from a '<event>' workflow` only if: event is `pull_request_target` or `workflow_run`; the PR head repo id differs from the base repo id (fork); and (repository matches the fork's full name, or ref matches `^refs/pull/[0-9]+/(?:head|merge)$`, or the resolved commit equals the payload head or merge SHA). Under `workflow_run` of event `pull_request_target`, `head_sha` is skipped because it is the base SHA.

Tags measured with `curl -s https://raw.githubusercontent.com/actions/checkout/<tag>/action.yml | grep -c allow-unsafe-pr-checkout` (2026-12-11):

| tag | has guard input | note |
|---|---|---|
| v1 | 0 | excluded |
| v2.8.0, v3.7.0, v4.4.0, v5.1.0, v6.1.0 | 1 | new backport patch releases; floating v2..v6 point at them (`git ls-remote --tags`: v4=11d5960a=v4.4.0, v5=fbc6f399=v5.1.0, v6=d23441a4=v6.1.0, v7=3d3c42e5=v7.0.1) |
| v4.3.1, v5.0.1, v6.0.3 | 0 | pre-backport patch tags |
| v7.0.0, v7.0.1 | 1 | |

So: a floating major gets the guard silently; an exact-SHA pin gets it only if it points at a post-backport patch (v2.8.0 ... v7.x). A SHA pin of an older patch, or any `v4.3.1`-style tag, does not. The shi/fai statements ("SHA pins do not get it", "SHA, minor and patch excluded") are right in direction; the grain is "the pinned commit must be a post-backport release", not "SHA vs tag". Hand to `gha-pin-or-lock`: the minimum acceptable pin for a repo that has any privileged trigger is the SHA of v7.0.1 (or v6.1.0 / v5.1.0 / v4.4.0 where a runner or Node constraint holds). A repository that wants no floating tags still gets the guard by bumping the SHA.

Caveat found in fleet source (derived from the helper code, not run): a gate that checks out `github.event.pull_request.head.sha` at v7.0.1 without `allow-unsafe-pr-checkout` throws on fork PRs (head repo id differs; commit matches the payload head SHA). The data-reader pattern therefore needs the flag, and the flag is then the audit marker. The fleet's [validate.yml](/home/mherwig/dev/ocx-sh/grimoire-lore/.github/workflows/validate.yml) lines 88-94 omit it: it fails closed on fork PRs. Treat as a finding to verify before claiming it works for outside contributors.

### 5. What the guard does not cover

[Changelog](https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/) and the [securely-using page](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target) ("This protection only covers fork pull request refs"): a `run:` using `git fetch` or `gh pr checkout`; other event types such as `issue_comment` ("further hardening may come"); downloaded artifacts; checkouts of unrelated repos through `repository:`; any custom script. [Wiz](https://www.wiz.io/blog/github-actions-security-pwn-request-reckoning): `issue_comment` bot workflows "remain fully exploitable with checkout v7"; the workflow_run root cause is that the privileged workflow "never checks out fork code; it downloads it". Script injection needs no checkout at all.

### 6. workflow_run consumers and artifact poisoning

[Events reference](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows): "The workflow started by the `workflow_run` event is able to access secrets and write tokens"; "This event will only trigger a workflow run if the workflow file exists on the default branch."; "You can't use `workflow_run` to chain together more than three levels of workflows."; it fires "regardless of the conclusion of the previous workflow". [Security Lab](https://securitylab.github.com/resources/github-actions-preventing-pwn-requests/) (2021-08-03, example updated 2026-06-17): untrusted code runs under `pull_request`; the privileged `workflow_run` job handles write access; "Artifacts resulting from untrusted PR data are themselves untrusted"; code comment "do not extract in the workspace dir that may contain executable scripts"; label gating "is still prone to a race condition".

Worked good shape (described without names; two repos in the fleet, see `ci-audit/fleet-github-posture.md:55-59,233-234`): a comment-posting consumer with `permissions: {}` at top and job-level `actions: read` + `pull-requests: write`; `if:` on `workflow_run.event == 'pull_request'`; resolve the PR by matching head SHA and head repo against the open PR list and require exactly one; refuse if the PR is closed or its head moved on; read artifact size from the API and refuse over 100 MB; download into `mktemp -d -p "$RUNNER_TEMP"`; require the expected file and refuse symlinks (`[ -L ]`); validate every line of the file against an allow-list of shapes before posting; concurrency keyed on head repo and branch with `cancel-in-progress: false`. A second repo's PR gate uses `pull_request_target` with `permissions: {}`, the base checkout, the PR head in `pr-tree/`, `persist-credentials: false`, `--ignore-scripts`, no cache, and a comment explaining why it is safe.

Wrong vs right (fixtures: `scratch/gha-privileged-triggers/wrong/wr-exec.yml`, `right/wr-data.yml`):
```yaml
# wrong: write token, unzips and runs attacker artifact content
- run: unzip -o pr-build.zip && bash ./report.sh
# right: size cap, symlink refusal, text only, posted via --body-file
- run: |
    [ "${size:-0}" -le 1048576 ] || exit 0
    [ -f "$dir/summary.md" ] && [ ! -L "$dir/summary.md" ] || exit 0
    gh pr comment "$pr" --body-file "$dir/summary.md"
```
Note `actions/download-artifact` with `run-id` extracts into the workspace by default; extract into `$RUNNER_TEMP` instead (UNVERIFIED for 2026 action defaults; I did not fetch its README).

### 7. issue_comment

Events reference: "By default, all activity types trigger workflows that run on this event." and it runs from the default branch only. A PR comment event runs in the base repo context with write-capable token. [Wiz](https://www.wiz.io/blog/github-actions-security-pwn-request-reckoning) recommends: check the commenter's repository permission rather than relying on `author_association`; check out the exact head SHA and "abort if the PR was updated after the comment was posted"; validate arguments against a strict allowlist. Security Lab does not discuss `issue_comment`. zizmor `dangerous-triggers` flags it "as of v1.31.0" ([docs](https://docs.zizmor.sh/audits/)). Safe twin (`right/ic-perm.yml`): gate on the collaborator permission API, `permissions: {}` at top, and dispatch the unprivileged `pull_request` workflow instead of checking out PR code. Needing to run PR code from a comment is a design smell: re-run the `pull_request` workflow.

### 8. repository_dispatch

Events reference: "This event will only trigger a workflow run if the workflow file exists on the default branch." All activity types run by default. Payload (`client_payload`) is attacker-shaped if the sender is an automation fed by external data. Treat `github.event.client_payload.*` like PR titles (env indirection, validation). Sender token needs repo write; scope it to the receiving repo. Fleet receivers (3): `ci-audit/fleet-github-posture.md:68`.

### 9. Fork and Dependabot expectations

Events reference: "Workflows triggered by Dependabot pull requests are treated as though they are from a forked repository"; "With the exception of `GITHUB_TOKEN`, secrets are not passed to the runner"; "The `GITHUB_TOKEN` has read-only permissions in pull requests from forked repositories." Also "Workflows don't run in forked repositories by default." Consequence: fork and Dependabot `pull_request` jobs must pass with a read token and no secrets; any step needing a secret is skipped with an `if:` that tests the context, not the actor name. Do not "fix" a red Dependabot run by switching to `pull_request_target`. Wiz note: "Require approval for all external contributors" does not apply to `pull_request_target`, because the workflow definition is trusted.

### 10. Local experiment (actionlint, zizmor, act)

Fixtures: `scratch/gha-privileged-triggers/{wrong,right}/*.yml`; raw output in `scratch/gha-privileged-triggers/out/`. Versions: actionlint 1.7.12, zizmor 1.33.1 (pip `--target ~/.cache/research-lang/ci-tools/zizmor-pkg`), act 0.2.99. Commands: `actionlint wrong/*.yml right/*.yml`; `zizmor --offline --no-progress --collect all --pedantic --format plain wrong/*.yml` (without `--collect all` or explicit files, zizmor collected nothing because the scratch dir sits under a gitignore).

| fixture | actionlint | zizmor 1.33.1 |
|---|---|---|
| wrong/prt-build (PRT + head checkout + build, `contents: write`, `checkout@v4`) | clean | `dangerous-triggers` error, `excessive-permissions`, `unpinned-uses`, `artipacked`. No head-checkout finding: **miss** |
| wrong/wr-exec (workflow_run unzip + bash artifact) | clean | `dangerous-triggers`, `excessive-permissions` x2. Executing the artifact: **miss** |
| wrong/ic-assoc (issue_comment, `author_association`, `gh pr checkout`) | clean | `dangerous-triggers`, `template-injection` (low-value hit on `issue.number`). The `author_association` trust and `gh pr checkout`: **miss** |
| right/prt-data (v7.0.1 SHA pins, `allow-unsafe-pr-checkout: true`) | clean | `dangerous-triggers` (still flagged) and `error[unsafe-checkout]` on the opt-in line |
| right/wr-data | clean | no finding at the trigger with an inline `# zizmor: ignore[dangerous-triggers] <reason>`; only pedantic notes |
| right/ic-perm | clean | `dangerous-triggers` (no inline ignore in this fixture) |

Takeaways: (a) actionlint is blind to all of it; (b) zizmor reports the trigger regardless of safety, so every legitimate use needs a reasoned ignore; (c) the audit the brief calls `dangerous-checkout` is reported by the 1.33.1 binary as `unsafe-checkout` and fires only on the opt-in `allow-unsafe-pr-checkout: true`, not on a vulnerable `ref: ...head.sha` checkout; the zizmor audits page I fetched names it `dangerous-checkout` ("added v1.33.0") and I could not read its section (page truncated). Trust the binary, and name both in rules. (d) The residual patterns need a reviewer or the greps in the guidance below.

act: `act pull_request_target -e payload.json -P ubuntu-latest=-self-hosted` accepts a crafted fork payload (`head.repo.fork=true`, attacker SHA) and runs the job (`out/act-probe.txt`), so act can exercise injection payloads, but it does not model the checkout guard, the default block, the default-branch ref change, or the artifact path; it was not used to run the vulnerable build because checkout needs a real remote.

### 11. Fleet shapes

`ci-audit/fleet-github-shape.md:59-62`: 3 `pull_request_target`, 5 `workflow_run`, 12 `issue_comment` core (110 mirror) workflows; zizmor `dangerous-triggers` fires on 14 core (`:231`). All three PRT workflows are data-readers with a justification comment (`fleet-github-posture.md:55-57`). Contrib: 110 mirrored `claude.yml` `issue_comment` workflows are the unchecked tail; they need the commenter-permission check, not `author_association`.

## Normative guidance candidates

1. Rule: Use `pull_request` for any job that builds, tests or runs PR code. Why: it runs unprivileged for forks. Verify: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -l 'pull_request_target'` returns only files carrying rule 2's justification.
2. Rule: `pull_request_target` is allowed only as a data-reader: base checkout, PR head in a subdirectory, no step executes, imports, installs or `cd`s into that subdirectory, top-level `permissions: {}`, job `contents: read`, no cache, and a comment stating why it is safe. Why: the trigger carries secrets and a write-capable token. Verify: `grep -E 'pull_request_target'` hit, then reading heuristic: every `run:` / `uses:` after the PR-head checkout takes `pr-tree` only as an argument to a tool in the base tree.
3. Rule: On a public repo, ship the Actions event policy request (owner action) with any `pull_request_target` workflow; do not assume it runs. Why: default block enforced from 2026-12-02. Verify: PR description or workflow comment names the policy; Settings > Actions > Policies lists the file.
4. Rule: Never pass `ref:`/`repository:` of the PR head to a checkout in `pull_request_target` or `workflow_run` of a PR, unless `allow-unsafe-pr-checkout: true` sits beside a "data only" comment. Why: the guard refuses it otherwise; the flag is the audit marker. Verify: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E 'head\.(sha|ref|repo)|refs/pull/'` each hit in a privileged trigger has the flag and comment; `zizmor` shows `unsafe-checkout` / `dangerous-checkout`.
5. Rule: A privileged trigger pins `actions/checkout` to a commit at or after v7.0.0 (or v6.1.0, v5.1.0, v4.4.0, v3.7.0, v2.8.0), never v1 or the pre-backport patches. Why: older commits lack the guard. Verify: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E 'actions/checkout@'` then compare each SHA/tag with the table in finding 4 (conflict handed to `gha-pin-or-lock`).
6. Rule: Never rely on the guard: no `git fetch`, `gh pr checkout`, `git checkout refs/pull`, or `curl` of PR content in a privileged job. Why: uncovered paths. Verify: `grep -n -E 'gh pr checkout|git fetch.*pull/|refs/pull/'` in privileged workflows returns nothing.
7. Rule: A `workflow_run` consumer must: check `workflow_run.event`, `conclusion` and head repo with `if:`; set top-level `permissions: {}` and grant per job the least; resolve the PR by head SHA and head repo; require the PR open and the head SHA unchanged; cap artifact size; download into `$RUNNER_TEMP`; refuse symlinks; never execute or source the content; never extract into the workspace; post only validated text. Why: artifact poisoning. Verify: reading checklist plus `grep -n -E 'unzip|tar |bash \./|source |sh -c|eval ' ` on files with `workflow_run` finds nothing that touches the artifact path.
8. Rule: The `workflow_run` workflow file lives on the default branch and its trigger carries `# zizmor: ignore[dangerous-triggers] <reason>` stating the data-only use. Why: zizmor cannot tell safe from unsafe. Verify: `zizmor --offline --collect all .` shows no unsuppressed `dangerous-triggers`.
9. Rule: `issue_comment` handlers authorise by `gh api repos/$REPO/collaborators/$ACTOR/permission` (admin, write or maintain), never `author_association` alone; no PR code runs with a write token; re-run the unprivileged `pull_request` workflow instead. Why: association is a label, not a permission, and checkout v7 does not cover this event. Verify: `grep -n 'author_association'` in `issue_comment` workflows returns nothing without the permission API call beside it.
10. Rule: Do not use `GITHUB_SHA` or `GITHUB_REF` in `pull_request_target` to mean the PR code; name `github.event.pull_request.head.sha` through `env:`. Why: 2025-12-08 default-branch semantics. Verify: `grep -n -E 'GITHUB_(SHA|REF)|github\.(sha|ref)\b'` in PRT files; each hit is explained.
11. Rule: Environment deployments reached from PR events: branch rules must match `refs/pull/<n>/merge` or the default branch, not the PR head. Why: evaluated against the execution ref. Verify: environment settings review; `grep -n 'environment:'` in PR-triggered files.
12. Rule: Never pass `${{ github.event.* }}` text from comments, titles, branch names or `client_payload` into `run:`; use `env:`. Why: injection needs no checkout (route to `gha-untrusted-input`). Verify: `zizmor` `template-injection` clean.
13. Rule: Fork and Dependabot PR jobs must pass with a read-only token and no secrets; guard secret steps with `if: env.X != ''` via an env mapping, never `github.actor == 'dependabot[bot]'`. Why: Dependabot is treated as a fork. Verify: run the job from a fork; `grep -n 'github.actor'`.
14. Rule: `repository_dispatch` receivers validate `client_payload` against an allowlist before use and take the minimum permissions. Why: payload is sender-controlled data. Verify: reading heuristic on each receiver.
15. Rule: A `workflow_run` chain is at most one hop; do not chain a third level. Why: platform cap of three levels and a growing trust surface. Verify: `grep -l 'workflow_run'` files' `workflows:` targets are themselves not `workflow_run`-triggered.

## AI-agent angle

- Trained idiom: `pull_request_target` + `actions/checkout` with `ref: ${{ github.event.pull_request.head.sha }}` + build, for "run CI on forks with secrets". Wrong since 2025-12-08 and refused by v7; the agent must write the two-workflow split. Check: grep rule 4/6.
- Agents add `allow-unsafe-pr-checkout: true` to silence the v7 error without reading the risk. Check: any flag without a "data only" comment fails review; `unsafe-checkout` finding.
- Agents write `author_association == 'MEMBER'` or `OWNER` as an authorisation gate in `issue_comment`. Check: rule 9 grep.
- Agents unzip an artifact into the workspace and run its script in `workflow_run`. Check: rule 7 grep; no tool catches it (zizmor and actionlint missed it here).
- Agents assume `GITHUB_SHA` is the PR head under `pull_request_target`. Check: rule 10.
- Agents "fix" a red Dependabot job with `pull_request_target`. Check: rule 13.
- Agents pin an old SHA for checkout and believe v7's guard protects them. Check: rule 5 against the tag table.
- Agents trust a private-repo test of a PRT workflow. Check: confirm the repo visibility; rule 3.

## Contested / evolving

- Enforcement status of the default block is documented as scheduled for 2026-12-02 but unobserved here; watch the securely-using page for the "evaluate" wording to change. Trend: stricter.
- Whether to forbid `pull_request_target` outright (Wiz: move to `pull_request` unless secrets are needed) or allow data-readers (GitHub: "only ever inspected as data and never executed"). This document allows the data-reader with conditions; a repo that does not need fork secrets forbids it.
- Checkout guard scope may widen to `issue_comment` ("further hardening may come in future releases", [changelog](https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/)); do not rely on that.
- zizmor audit naming (`unsafe-checkout` in the 1.33.1 binary vs `dangerous-checkout` on the docs page) may be a docs lag or a rename; unresolved.
- Workflow execution protections: public preview 2026-06-18, GA reported 2026-09-17 (UNVERIFIED: only a search-result title, I did not fetch it).

## Sources

| URL | what | date | why |
|---|---|---|---|
| https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target | GitHub docs, PRT security, default policy | fetched 2026-12-11 | primary: default block, guard limits |
| https://blog.github.com/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/ | changelog | 2026-11-02 | primary: enforcement date, brownouts, blocked runs |
| https://blog.github.com/changelog/2025-11-07-actions-pull_request_target-and-environment-branch-protections-changes/ | changelog | 2025-11-07, effective 2025-12-08 | primary: ref and environment changes |
| https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/ | changelog with 2026-07-15 editor's note | 2026-06-18 | primary: guard, backport |
| https://github.com/actions/checkout (README, action.yml, src/unsafe-pr-checkout-helper.ts; raw tag tests) | source | v7.0.1, main f548e57 2026-07-20 | primary: exact guard logic, tag set |
| https://securitylab.github.com/resources/github-actions-preventing-pwn-requests/ | GitHub Security Lab article | 2021-08-03, updated 2026-06-17 | primary: two-workflow pattern |
| https://www.wiz.io/blog/github-actions-security-pwn-request-reckoning | vendor research | 2026 | residuals: workflow_run, issue_comment |
| https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | events reference | 2026-12 | primary: workflow_run, dispatch, Dependabot |
| https://docs.github.com/en/actions/how-tos/administer/control-workflow-execution | policy how-to | 2026-12 | primary: event policy |
| https://blog.github.com/changelog/2026-06-18-control-who-and-what-triggers-github-actions-workflows/ | changelog | 2026-06-18 | primary: event and actor rules |
| https://socket.dev/blog/github-to-block-pull-request-target | news recap | 2026-11 | corroboration only |
| https://docs.zizmor.sh/audits/ | zizmor audit catalog | 1.33.x | lint names and versions |
| https://github.com/nektos/act | act 0.2.99 run locally | 2026 | event simulation limits |
| /home/mherwig/dev/ocx-sh (fleet-github-posture.md:55-59,233-234; fleet-github-shape.md:59-62,231) | repo-local audit | 2026-12 | fleet evidence |
| /home/mherwig/dev/ocx-sh/grimoire-lore/.github/workflows/validate.yml | worked data-reader gate | 2026-12 | shape source |
| /home/mherwig/dev/ocx-sh/website/.github/workflows/lighthouse-comment.yml | worked workflow_run consumer | 2026-12 | shape source |
| https://github.blog/changelog/2026-09-17-workflow-execution-protections-in-github-actions-generally-available/ | search-result title only, not fetched | 2026-09-17 | UNVERIFIED GA claim |
