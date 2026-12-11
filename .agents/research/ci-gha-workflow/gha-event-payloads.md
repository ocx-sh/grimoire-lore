---
title: "GitHub Actions event payload shape traps: which github.* and github.event.* reads are empty, stale or wrong under the wrong event"
topic: ci-gha-workflow
agent: gha-event-payloads
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 16
scope: |
  Covers which github.event.*, github.sha, github.ref and github.head_ref reads silently return empty, stale or wrong values per event, as of 2026-12, with an act experiment (act v0.2.99, host mode) and an actionlint 1.7.12 / zizmor 1.33.1 pass over 14 planted workflows.
  Does not cover: injection and TOCTOU on PR head (routed to GHA-SEC-01/05/06/08), concurrency/gates (GHA-FLOW-01..28), hosted-runner behaviour of github.sha and github.ref (NOT MEASURED, section 3).
---

# Event payload shape traps (proposed GHA-FLOW-29..)

## Table of contents

1. Summary
2. Findings (1 method, 2 tool result, 3 sha/ref, 4 per-trap, 5 event-to-safe-field table)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- `github.event.pull_request.*` is empty under `issue_comment`; the PR is only `github.event.issue.pull_request` (a URL stub, no head SHA). Fetch the head with `gh api` and pin the SHA.
- `github.sha` and `github.ref` are the default branch for `issue_comment`, `workflow_run`, `schedule`, `repository_dispatch`, `check_suite`, `delete` and (current docs) `pull_request_target`; never treat them as the PR head.
- Under `pull_request` and `pull_request_review`, `github.sha` is the merge commit, not the head; the head is `github.event.pull_request.head.sha`.
- `workflow_run` names its subject in `github.event.workflow_run.head_sha` and `.head_branch`; `.pull_requests` is empty for fork PRs, so never index `pull_requests[0]`.
- `push` to a new branch has `before` all zeros; a branch delete has `head_commit: null` and `github.sha` reverts to the default branch. Branch on `github.event.created` / `.deleted`.
- `pull_request` `closed` fires for unmerged closes; gate with `github.event.pull_request.merged == true`.
- `github.event.inputs.*` is always a string (boolean `false` is truthy); `inputs.*` preserves booleans. Use `inputs.*`.
- Subscribe to `release: types: [published]` to catch releases and prereleases; `created` skips drafts and `prereleased` skips releases published from drafts.
- `merge_group` has no `pull_request` object and no PR number field; read `github.event.merge_group.*`.
- `github.head_ref` and `github.base_ref` exist only on `pull_request` and `pull_request_target`; elsewhere they are the empty string.
- Neither actionlint 1.7.12 nor zizmor 1.33.1 flagged any of the 14 payload reads; zizmor flagged only the 5 dangerous triggers. Every row below needs a grep or reading check.
- The act experiment cannot measure `github.sha` / `github.ref` (act derives them from the local checkout); those rows rest on docs quotes plus a hosted experiment recorded as NOT MEASURED.

## Findings

### 1. Method

Fixtures: `.agents/research/ci-gha-workflow/scratch/gha-event-payloads/` (`wf/` 15 workflows, `ev/` payloads, `run-act.sh`, `out/`). Each workflow prints one read; payloads are hand-built from the documented field names (not copied captures), so they test field presence, not GitHub's runtime. Versions: act v0.2.99 (`~/.cache/research-lang/ci-tools/act/act`), actionlint 1.7.12, zizmor 1.33.1, run 2026-12-11. Command: `./run-act.sh` (uses `-P ubuntu-latest=-self-hosted`).

### 2. Experiment results (out/act-run.txt)

| Trap | Read | Payload | Observed |
|---|---|---|---|
| t01 | `github.event.pull_request.head.sha` under `issue_comment` | issue_comment.json | `probe=[]` |
| t01r | `github.event.issue.pull_request.url` | same | `https://api.github.com/repos/o/r/pulls/7` |
| t02a | `github.head_ref` under `issue_comment` | same | `[]` |
| t03 | `workflow_run.pull_requests[0].number` | fork run, `pull_requests: []` | `[]` |
| t04a | `github.event.before` new branch | push_new.json | `0000000000000000000000000000000000000000` |
| t04b | `github.event.head_commit.id` on delete | `head_commit: null` | `[]` |
| t05 | `pull_request.merged`, closed | unmerged / merged | `false` / `true` |
| t06c | `event.inputs.flag && 'TRUTHY' \|\| 'FALSY'` with `"false"` | string | `event.inputs->TRUTHY inputs->FALSY` |
| t07 | `release.prerelease`, action `created` | release.json | `true` (field exists; trigger semantics NOT tested) |
| t08 | `github.event.pull_request.number` under `merge_group` | merge_group.json | `[]` |
| t09 | `github.head_ref` under `push` / `pull_request_target` | | `[]` / `f` |

act caveat: with a JSON boolean `false` in the payload act gave FALSY for both; real `workflow_dispatch` payloads carry strings, so the string row is the faithful one. Also `github.event.inputs` documented behaviour is quoted in 4.6.

Linters (`out/actionlint.txt`, `out/zizmor.txt`): actionlint reported only `no workflow is configured for "workflow_run" event` (a bare `on: workflow_run`); it types `github.event` as a loose object and unknown properties as `any`, so no payload read errors ([checks.md](https://raw.githubusercontent.com/rhysd/actionlint/main/docs/checks.md)). It does type `github.event.inputs.*` as string. zizmor 1.33.1 gave `33 findings (28 suppressed): 5 high`, all `dangerous-triggers` on the `issue_comment`, `workflow_run` and `pull_request_target` probes; none about a wrong field read. Conclusion: all payload-shape traps are silent in both tools.

### 3. github.sha and github.ref per event (docs quotes)

From [events-that-trigger-workflows](https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/events-that-trigger-workflows.md):
- `issue_comment`, `workflow_run`, `schedule`, `repository_dispatch`, `check_suite`, `delete`: SHA "Last commit on default branch", ref "Default branch".
- `pull_request`, `pull_request_review`: SHA "Last merge commit on the `GITHUB_REF` branch", ref `refs/pull/PULL_REQUEST_NUMBER/merge`. "If a pull request was closed as a result of being merged, it will be the fully qualified `ref` of the branch it was merged into."
- `pull_request_target`: current docs say default branch; a `{% ifversion ghes < 3.20 %}` branch says base branch. UNVERIFIED which applied to github.com before 2026; the ref-description reusable says "`pull_request_target` events have the `ref` from the base branch" ([reusable](https://raw.githubusercontent.com/github/docs/main/data/reusables/actions/ref-description.md)). The two statements disagree (see Contested).
- `push`: "Tip commit pushed to the ref. When you delete a branch, the SHA in the workflow run (and its associated refs) reverts to the default branch of the repository."
- `merge_group`: "SHA of the merge group" / "Ref of the merge group". `release`: "Last commit in the tagged release", `refs/tags/<tag_name>`. `workflow_dispatch`: the branch or tag that received the dispatch.

NOT MEASURED: actual runtime values on a hosted runner. Settling experiment: one workflow with all of those triggers printing `github.sha`, `github.ref`, `github.event_name` to the step summary, triggered once per event in a throwaway repo (needs a hosted run; forbidden here).

### 4. Per-trap findings with wrong and right code

**4.1 issue_comment and the PR.** Wrong:
```yaml
on: issue_comment
steps:
  - uses: actions/checkout@<sha>
    with: { ref: "${{ github.event.pull_request.head.sha }}" }   # empty -> default branch
```
Right: gate on `github.event.issue.pull_request`, then resolve and pin. Security of checking out that head is GHA-SEC-01/05/06/08.
```yaml
if: github.event.issue.pull_request && github.event.comment.author_association == 'MEMBER'
steps:
  - id: pr
    env: { GH_TOKEN: "${{ github.token }}", N: "${{ github.event.issue.number }}", R: "${{ github.repository }}" }
    run: echo "sha=$(gh api "repos/$R/pulls/$N" --jq .head.sha)" >> "$GITHUB_OUTPUT"
```
The webhook page only says `issue` is "The issue the comment belongs to" ([webhooks](https://docs.github.com/en/webhooks/webhook-events-and-payloads)); the `issue.pull_request` stub is the shape in the experiment payload and is UNVERIFIED against a captured delivery. The pull request REST object carries `head.sha` and a nullable `mergeable` ([REST pulls](https://docs.github.com/en/rest/pulls/pulls#get-a-pull-request)).

**4.2 workflow_run.** Subject = `github.event.workflow_run.head_sha` / `.head_branch` / `.head_repository`. `pull_requests` is a plain array: [github/docs#22501](https://github.com/github/docs/issues/22501) (closed 2023-10-31) says it "is reported for workflow runs associated with same-repository pull requests, but is **not** reported for workflow runs associated with forked-repository pull requests", the REST page gives no description of the field ([REST workflow runs](https://docs.github.com/en/rest/actions/workflow-runs#get-a-workflow-run)), and check_suite documents the same: "Pushes to a branch in a forked repository are not detected and return an empty pull_requests array" ([webhooks](https://docs.github.com/en/webhooks/webhook-events-and-payloads)). The workflow_run webhook page itself does not state this (UNVERIFIED for the workflow_run payload; evidence is the REST object it embeds). Wrong: `${{ github.event.workflow_run.pull_requests[0].number }}`. Right: carry the number from the triggering run as a validated artifact, or look it up from `head_sha`; artifact trust is GHA-SEC-routed. A `workflow_run` workflow also needs the file on the default branch and chains at most three levels ([events doc](https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/events-that-trigger-workflows.md)).

**4.3 push.** Docs: `before` is "The SHA of the most recent commit on ref before the push"; `head_commit` is "object or null"; `created`, `deleted` are required booleans ([webhooks](https://docs.github.com/en/webhooks/webhook-events-and-payloads)). The all-zero value is the experiment result. Wrong: `git diff ${{ github.event.before }}..HEAD` (fails on a new branch: unknown revision). Right: `if: ${{ !github.event.created && !github.event.deleted }}` before using `before`; fall back to `git diff-tree` or the default branch. Also "Events will not be created for tags when more than three tags are pushed at once" and `added`/`removed`/`modified` are absent from the commit object (events doc).

**4.4 pull_request closed.** Wrong: `on: { pull_request: { types: [closed] } }` then deploy. Right: `if: github.event.pull_request.merged == true`. Docs recommend the same for `pull_request_target` ("`closed` event type along with a conditional that checks the `merged` value"); the webhooks page: "If merged is false in the webhook payload, the pull request was closed with unmerged commits". Do not rely on the docs note "The `pull_request` webhook event payload is empty for merged pull requests and pull requests that come from forked repositories": it conflicts with the experiment-style payload and the `merged` guidance (see Contested).

**4.5 head_ref.** [contexts](https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/contexts.md): "This property is only available when the event that triggers a workflow run is either `pull_request` or `pull_request_target`." Use `github.head_ref || github.ref_name` for a name that always exists (existing GHA-FLOW-08 uses `|| github.run_id` for concurrency).

**4.6 inputs.** Docs: "the `inputs` context preserves Boolean values as Booleans instead of converting them to strings" ([reusable](https://raw.githubusercontent.com/github/docs/main/data/reusables/actions/inputs-vs-github-event-inputs.md)); max 25 top-level properties on github.com, payload max 65,535 characters. Experiment: `github.event.inputs.flag` = "false" is truthy. Wrong: `if: github.event.inputs.dry_run` Right: `if: inputs.dry_run` (or `github.event.inputs.x == 'true'`). A `workflow_call` caller passing it needs `inputs.*`. Input types were added 2021-11-10 ([changelog](https://blog.github.com/changelog/2021-11-10-github-actions-input-types-for-manual-workflows/)).

**4.7 release.** Docs: `created` = "A draft was saved, or a release or pre-release was published without previously being saved as a draft"; `published` = "A release, pre-release, or draft of a release was published"; `prereleased` = "A release was created and identified as a pre-release"; `released` = "A release was published, or a pre-release was changed to a release". Events doc: no workflow for `created`/`edited`/`deleted` on drafts; "The `prereleased` type will not trigger for pre-releases published from draft releases, but the `published` type will trigger." Rule: use `published`; branch on `github.event.release.prerelease`. `github.ref` is `refs/tags/<tag_name>`, but a release for a tag cut from a non-default branch still runs the workflow file at the tag.

**4.8 merge_group.** "The `merge_group` event is separate from the `pull_request` and `push` events" and a workflow without it never reports the check ([merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)); type `checks_requested` only. The payload carries `merge_group` ("A group of pull requests that the merge queue has grouped together"); `github.event.pull_request` is empty (experiment). Property names `head_sha`, `head_ref`, `base_sha` in my payload are UNVERIFIED (webhooks page fetched only to the group description). The queue branch prefix is `gh-readonly-queue/{base_branch}`. Wrong: `github.event.pull_request.number` for labels or comments. Right: `if: github.event_name == 'pull_request'` around PR-only steps. Parsing a PR number out of the queue ref is UNVERIFIED.

### 5. Event-to-safe-field table (rows are the rule payload)

| Event | PR head SHA | Ref/branch name | What `github.sha` is | Trap if misread |
|---|---|---|---|---|
| `pull_request` | `github.event.pull_request.head.sha` | `github.head_ref` | merge commit | testing merge vs head confusion |
| `pull_request_target` | `github.event.pull_request.head.sha` (untrusted: GHA-SEC) | `github.head_ref` | default branch (docs conflict) | checkout default branch silently |
| `pull_request_review` | `github.event.pull_request.head.sha` | `github.event.pull_request.head.ref` | merge commit | `head_ref` empty |
| `issue_comment` | `gh api repos/$R/pulls/$N --jq .head.sha`, pinned | `gh api ... .head.ref` | default branch | `event.pull_request.*` empty |
| `workflow_run` | `github.event.workflow_run.head_sha` | `.head_branch` | default branch | `pull_requests[0]` empty for forks |
| `push` | `github.sha` (tip; delete reverts to default) | `github.ref_name` | tip commit | `before` zeros, `head_commit` null |
| `release` | `github.sha` | `github.event.release.tag_name` | last commit in tagged release | `created` skips drafts |
| `merge_group` | `github.event.merge_group.head_sha` (name UNVERIFIED) | `.head_ref` | merge group SHA | no `pull_request` object |
| `schedule`, `repository_dispatch`, `check_suite`, `delete` | n/a | default branch | default branch | any PR read is empty |
| `workflow_dispatch` | n/a | `github.ref_name` | tip of dispatched ref | `event.inputs` strings |

## Normative guidance candidates

1. **Never read `github.event.pull_request.*` in a workflow whose triggers include `issue_comment`, `workflow_run`, `merge_group`, `schedule`, `repository_dispatch`, `push` or `workflow_dispatch`, unless that step is guarded by `github.event_name == 'pull_request'`.** Rationale: the object is absent (experiment t01, t08). Verify: `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -l -E 'issue_comment|workflow_run|merge_group'` then in each listed file `grep -n 'github\.event\.pull_request\.'`; every hit sits under an `event_name == 'pull_request'` guard (reading).
2. **Under `issue_comment`, test `github.event.issue.pull_request`, then resolve the head with `gh api repos/$R/pulls/$N --jq .head.sha` and pin that SHA for every later step.** Rationale: no head SHA in the payload; a re-read after a push is a different commit (security detail: GHA-SEC-05/06). Verify: `git ls-files -z WF | xargs -0 -r grep -n -E 'issue\.pull_request|pulls/'` hits in each `issue_comment` file.
3. **Never use `github.sha` or `github.ref` to mean the PR head or a workflow_run subject under `issue_comment`, `workflow_run`, `schedule`, `repository_dispatch`, `check_suite`, `pull_request_target`.** Rationale: default branch (docs table). Verify: `git ls-files -z WF | xargs -0 -r grep -n -E 'github\.(sha|ref)\b'` read per file against its `on:`.
4. **A `workflow_run` consumer reads `github.event.workflow_run.head_sha` and `.head_branch`; never `.pull_requests[0]`.** Rationale: empty for fork PRs. Verify: `git ls-files -z WF | xargs -0 -r grep -n 'workflow_run\.pull_requests'` prints nothing.
5. **Before using `github.event.before`, guard with `!github.event.created`; before using `github.event.head_commit.*`, guard with `!github.event.deleted`.** Rationale: all-zero SHA and null `head_commit` break diffs. Verify: `git ls-files -z WF | xargs -0 -r grep -n -E 'event\.(before|head_commit)'` and each hit has `created`/`deleted` in an `if:` or step script.
6. **A `pull_request: types: [closed]` job that deploys or tags must carry `github.event.pull_request.merged == true`.** Rationale: fires on unmerged closes. Verify: `git ls-files -z WF | xargs -0 -r grep -l -E 'types:.*closed'` then `grep -L 'merged == true'` on the same files prints nothing.
7. **Read `inputs.<name>`, never `github.event.inputs.<name>`, except to compare to the string `'true'`.** Rationale: `"false"` is truthy (experiment t06c). Verify: `git ls-files -z WF | xargs -0 -r grep -n 'github\.event\.inputs'` prints nothing.
8. **Trigger release workflows on `release: types: [published]`; read `github.event.release.prerelease` to branch.** Rationale: `created` skips drafts and `prereleased` skips releases published from drafts. Verify: `git ls-files -z WF | xargs -0 -r grep -n -E 'types:.*(created|prereleased|released)'` in a file with `release:` is justified in a comment.
9. **Every workflow required by a merge queue lists `merge_group: types: [checks_requested]` and reads no `pull_request` field on that path.** Rationale: the queue never sees the check otherwise (GHA-FLOW-05). Verify: `git ls-files -z WF | xargs -0 -r grep -L 'merge_group'` lists no required workflow.
10. **Use `github.head_ref` only in `pull_request`/`pull_request_target` files; elsewhere use `github.ref_name`, or `github.head_ref || github.ref_name`.** Rationale: empty otherwise. Verify: `git ls-files -z WF | xargs -0 -r grep -n 'head_ref' | grep -v -E 'head_ref *\|\|'` hits only in files whose `on:` is pull_request.
11. **To test or build the PR head under `pull_request`, set `ref: ${{ github.event.pull_request.head.sha }}` explicitly or accept the merge commit knowingly.** Rationale: `github.sha` is the merge commit. Verify: reading heuristic on `actions/checkout` steps.
12. **No tool replaces these checks: do not claim actionlint or zizmor catches a wrong-event read.** Verify: the planted fixtures (`scratch/gha-event-payloads/wf/`) stay in the repo as evidence.

## AI-agent angle

- Copies `github.event.pull_request.head.sha` into `issue_comment` or `workflow_run` workflows (compiles, empty at runtime). Check: rule 1 grep.
- Uses `github.event.workflow_run.pull_requests[0].number` as the PR number (works for in-repo PRs in tests, fails on forks). Check: rule 4 grep.
- Writes `if: github.event.inputs.dry_run` or `== true` (string vs bool). Check: rule 7 grep.
- Assumes `github.sha` is the PR head. Check: rule 3 and 11 reading.
- Forgets `merged == true` on `closed`; forgets `merge_group` trigger. Check: rules 6, 9.
- Treats `github.head_ref` as set on `push`. Check: rule 10.
- Writes `release: types: [created]` expecting every release. Check: rule 8.

## Contested / evolving

- `pull_request_target` SHA/ref: events doc source has a GHES `< 3.20` conditional (base branch before, default branch now) and the ref-description reusable still says "base branch"; for a PR into a non-default base these differ. As of 2026-12 treat as unsettled; NOT MEASURED (needs a hosted run).
- The note "The `pull_request` webhook event payload is empty for merged pull requests and pull requests that come from forked repositories" is in the source but contradicts the `merged` field guidance; ambiguous wording, not used.
- `workflow_run.pull_requests` empty for forks: evidence is an issue closed 2023-10-31 and the check_suite note, not a statement on the workflow_run page. Trend: docs still do not define the field semantics.
- act reproduces payload-field reads but not runner-set `github.sha`/`github.ref`; hosted experiment pending.

## Sources

| URL | What | Date/era | Why |
|---|---|---|---|
| https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/events-that-trigger-workflows.md | Events doc source (primary) | main, read 2026-12-11 | SHA/ref per event, notes |
| https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/contexts.md | Contexts doc source (primary) | main | head_ref availability |
| https://raw.githubusercontent.com/github/docs/main/data/reusables/actions/inputs-vs-github-event-inputs.md | inputs vs event.inputs (primary) | main | boolean preservation |
| https://raw.githubusercontent.com/github/docs/main/data/reusables/actions/ref-description.md | github.ref text (primary) | main | pull_request_target ref |
| https://raw.githubusercontent.com/github/docs/main/data/reusables/actions/github_sha_description.md | github.sha text (primary) | main | defers to events table |
| https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/workflow-syntax.md | workflow_dispatch input types (primary) | main | types list |
| https://docs.github.com/en/webhooks/webhook-events-and-payloads | Webhook payloads (primary) | read 2026-12-11 | push, release, check_suite quotes |
| https://docs.github.com/en/rest/actions/workflow-runs#get-a-workflow-run | REST workflow run (primary) | 2026-12 | pull_requests field undocumented |
| https://docs.github.com/en/rest/pulls/pulls#get-a-pull-request | REST pull request (primary) | 2026-12 | head.sha, mergeable |
| https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue | Merge queue doc (primary) | 2026-12 | merge_group trigger |
| https://github.com/github/docs/issues/22501 | docs issue on pull_requests for forks | 2022-12 to 2023-10 | fork evidence |
| https://blog.github.com/changelog/2021-11-10-github-actions-input-types-for-manual-workflows/ | changelog (primary) | 2021-11-10 | input types origin |
| https://raw.githubusercontent.com/rhysd/actionlint/main/docs/checks.md | actionlint checks | 1.7.12 era | github.event loose typing |
| https://docs.zizmor.sh/audits/ | zizmor audits | 1.33.x | dangerous-triggers |
| https://github.com/nektos/act/releases/tag/v0.2.99 | act release | v0.2.99 | experiment tool |
| https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency | concurrency doc, fetched, only template placeholders | 2026-12 | no head_ref example visible |
