---
title: Release trigger shape - tag push, release PR, dispatch, GitLab tag pipeline
topic: ci-release-trigger-shape
agent: ci-release-trigger-shape (wave 2, group ci-structure)
model: sonnet
date_researched: 2026-12-11
sources_count: 15
scope: |
  Structure only: which trigger starts a release, and which ancestry check, tag protection, environment gate and tag-creating token each shape needs so an unreviewed commit cannot be released.
  Not covered: what is published, signed or attested per ecosystem (route to the `*-release` skills and `release-notes`), GHA-TOK-05 / GHA-UNIT-19 / GL-CAT-04/06/07 wording (cited, not restated).
  Hosted behaviour (tag ruleset enforcement, environment tag policies, GitLab protected tags) was read from docs, not run: marked NOT MEASURED where it matters.
---

## Table of contents

1. Summary
2. Findings (1 trigger shapes; 2 why a tag is not a review; 3 experiment: GHA ancestry; 4 shallow trap; 5 tag creation tokens; 6 tag rulesets and environments; 7 immutable releases; 8 GitLab twin; 9 fleet evidence; 10 decision table; 11 procedure content)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Choose by who may start a release. Reviewed version-bump PR merged to `main`, then a dispatch or a bot-created tag, is the default; a bare human tag push is acceptable only with a tag ruleset (GitHub) or protected tag (GitLab) AND an ancestry check.
- A tag push is not a review: anyone with write access can tag any commit, including one on an unmerged branch. Under `act push` the naive workflow released `refs/tags/v9.9.9-evil` at an unreviewed branch commit (section 3).
- The ancestry check is `git merge-base --is-ancestor "$GITHUB_SHA" origin/main`, run after a FULL fetch (`actions/checkout` `fetch-depth: 0`). With a shallow clone it fails wrongly for any tag below the tip of `main` (section 4).
- Treat exit code 128 (object missing) as failure. Write `if ! git merge-base ...`, never `[ $? -eq 1 ]`.
- Tags created with `GITHUB_TOKEN` start no `push` workflow, so a tag-triggered release behind release-please, release-plz or changesets silently never runs; use a GitHub App token or PAT for tag creation, or call the release as a `workflow_call`/dispatch from the same run.
- Never "fix" the missing trigger by giving the bot a broad PAT with `contents: write` on all repos: use a short-lived GitHub App installation token scoped to the one repository.
- Add a tag ruleset (`restrict creations`, `restrict updates`, `restrict deletions`) for `v*` so only the release bot or a named role can create a release tag; the fleet has zero tag rulesets.
- Every publishing job names an `environment:` whose deployment policy admits only the release refs (cite GHA-TOK-05); a tag-triggered job is admitted by a tag pattern policy, not by a branch policy.
- Dispatch-driven release is the strongest shape: the workflow itself can refuse any ref except `refs/heads/main`, a bad version, or an existing tag, and creates the tag last (fleet exemplar `ocx-sh/ocx` `release.yml:140-160`).
- Enable immutable releases to make the tag and assets unchangeable after publish. It does not stop a first release from an unreviewed commit; it only freezes whatever was released.
- GitLab: a tag pipeline has `CI_COMMIT_TAG` but no `CI_COMMIT_BRANCH`; protect the tag pattern, run the same ancestry check (`CI_COMMIT_SHA` vs `origin/$CI_DEFAULT_BRANCH`) and mind the 20-commit default `git depth`.
- GitLab tag release pipelines gate on `$CI_COMMIT_TAG =~ $SEMVER_TAG` and the `release:` keyword (cite GL-CAT-04/06/07); add the ancestry job as an early `verify` stage job that the release job follows.
- `workflow_dispatch` is not tag-safe by itself: the input ref is attacker-chosen unless the first step checks `GITHUB_REF == refs/heads/main`.
- Two-step shape (dispatch creates the tag via API with the App token) gives a tag that starts downstream workflows without a human ever pushing a tag.
- Never derive the version from the tag: commit it in the reviewed bump and make the tag only confirm it (fleet `ocx-sh/website`).

## Findings

### 1. The four trigger shapes

| Shape | What starts the run | Who can start it |
|---|---|---|
| A. Tag push (`on: push: tags`) | A `v*` tag pushed to any commit | Anyone with write who may create tags |
| B. Release PR merged by a bot (release-please, release-plz, changesets) | Merge of a bot PR, then the tool creates tag and release | Whoever merges (review gate), bot creates tag |
| C. `workflow_dispatch` | A person or API call with a ref and inputs | Anyone with write; ref and inputs are caller-chosen |
| D. GitLab tag pipeline | A tag push; `CI_COMMIT_TAG` set, `CI_COMMIT_BRANCH` absent | Roles on the protected tag "Allowed to create" list |

GitHub: a `push` run for a tag has `github.ref` = `refs/tags/<tag>` and `github.sha` = the commit pushed ([events: push](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#push), [contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts): "For tags it is `refs/tags/<tag_name>`"). The `tags` filter selects by name only; nothing in the trigger looks at which branch holds the commit. The docs also warn: "Events will not be created for tags when more than three tags are pushed at once" ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#push)); a release workflow must not assume a bulk tag push will fire.

GitLab: `CI_COMMIT_TAG` is "Available only in pipelines for tags"; `CI_COMMIT_BRANCH` is "Not available in merge request pipelines or tag pipelines" ([predefined variables](https://docs.gitlab.com/ci/variables/predefined_variables/)). A tag job therefore cannot ask "which branch am I on"; it must test ancestry itself.

### 2. A tag is not a review

Tag creation is gated only by who may push tags. The tag filter and (on GitLab) the `$CI_COMMIT_TAG =~ $SEMVER_TAG` rule check the NAME, not the commit's provenance. A contributor with write can branch, commit unreviewed code, tag it `v9.9.9` and push; the workflow then runs with the environment's secrets unless something else refuses.

The three independent defences, each necessary for tag-triggered shapes:

1. Who may create the tag: GitHub tag ruleset "Restrict creations" ("only users with bypass permissions can create branches or tags whose name matches the pattern", [rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)), or GitLab protected tag ("To create or delete a protected tag, you must be in the Allowed to create list", [protected tags](https://docs.gitlab.com/user/project/protected_tags/)).
2. Which commit the tag may point at: the ancestry check in the workflow (neither platform's tag protection checks ancestry; the GitLab protected-tags page does not cover it and the rulesets page lists no such rule: UNVERIFIED beyond those pages).
3. Which refs may reach the secrets: the environment deployment policy ([environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments): "Use deployment branches and tags to restrict which branches and tags can deploy to the environment"; required reviewers; "By default, administrators can bypass the protection rules and force deployments").

### 3. Experiment: naive tag release, then the ancestry guard (GHA)

Setup (scratch `.agents/research/ci-structure/scratch/ci-release-trigger-shape/gha/`): `setup.sh` builds a bare `origin.git` and a clone with `main` (c1, c2), a `feature` branch with one unreviewed commit `4f0350c`, tags `v9.9.9-evil` (on the unreviewed commit), `v1.0.0` (tip of main), `v0.9.0` (older, merged main commit). Three workflows, all `on: push: tags: ['v*']`: `release-naive`, `release-guard-shallow`, `release-guard-full`. `run-act.sh` runs `act push -W .github/workflows/<w>.yml -P ubuntu-latest=-self-hosted --env ORIGIN=<origin.git>` with HEAD checked out at each tag. Versions: act 0.2.99 (host mode), git 2.43.0, actionlint 1.7.12 (clean on all three). Checkout is emulated with a `git clone --depth 1` step, because `actions/checkout` was not run locally; the shallow semantics are the point, not the action. Logs: `act-run.log`, `act-old-main.log`.

Naive workflow, tag on unreviewed commit (the failure):

```yaml
on:
  push:
    tags: ['v*']
jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - run: echo "RELEASING $GITHUB_REF at $GITHUB_SHA"
```
Observed: `RELEASING refs/tags/v9.9.9-evil at 4f0350c7...` then `Job succeeded`. The unmerged commit was "released".

Ancestry guard, same tag, full fetch (the fix):

```yaml
- uses: actions/checkout@<sha>   # pin per GHA-SUP rules
  with:
    fetch-depth: 0              # branches and tags, so origin/main exists
    persist-credentials: false
- run: |
    if ! git merge-base --is-ancestor "$GITHUB_SHA" origin/main; then
      echo "::error::$GITHUB_SHA is not on main"; exit 1
    fi
```
Observed: `shallow=false`, `::error::4f0350c... is not on main`, `Job failed` for `v9.9.9-evil`; `guard passed` and `Job succeeded` for `v1.0.0` and `v0.9.0`.

### 4. Shallow-clone trap

Same guard with a depth-1 clone plus `git fetch origin main` (depth 1 stays): `v9.9.9-evil` correctly red, `v1.0.0` (tip) green, but `v0.9.0` (a legitimately merged older main commit) is RED with `shallow=true` and the error "is not on main": the check only knows the tip of `main`. Full-fetch variant: `v0.9.0` green (`act-old-main.log`).

Exit codes of `git merge-base --is-ancestor` (scratch `exit-codes.log`, git 2.43.0): 0 = ancestor, 1 = not, 128 plus `fatal: Not a valid object name` when the commit is missing locally. A guard written `git merge-base ... ; [ $? -eq 1 ] && exit 1` passes wrongly on 128. A guard written `if ! git merge-base ...` fails closed on all non-zero codes. Real `actions/checkout` on a tag push with default `fetch-depth: 1` fetches only the tagged SHA, so `origin/main` does not exist and the check errors (fail-closed by accident, never green): NOT MEASURED on a hosted run (that needs a real repository run; the experiment is a throwaway public repo pushing tag `v0.0.1` on a branch commit with the shallow workflow).

Residual: ancestry is evaluated when the run starts. A later force-push of `main` is a branch-protection problem, not this check's.

### 5. Which token creates the tag, and why `GITHUB_TOKEN` tags start nothing

[GITHUB_TOKEN concepts](https://docs.github.com/en/actions/concepts/security/github_token): "events triggered by the `GITHUB_TOKEN` will not create a new workflow run", except `workflow_dispatch` and `repository_dispatch`. So a tag pushed by a bot using the default token never fires `on: push: tags`.

- [release-please-action](https://github.com/googleapis/release-please-action): `token` defaults to `secrets.GITHUB_TOKEN`; resources so created "will not trigger future GitHub actions workflows"; it recommends a Personal Access Token. Releases are made by merging the Release PR ("simply merge the release PR"). It does not mention GitHub Apps on that page (UNVERIFIED elsewhere).
- [release-plz](https://github.com/release-plz/release-plz): on merge of the release PR it "Creates a git tag named `<package_name>-v<version>`". The README says nothing on tokens; the quickstart (https://release-plz.dev/docs/github/quickstart) uses `GITHUB_TOKEN` and needs "allow GitHub Actions to create and approve pull requests". The dedicated trigger page 404'd (UNVERIFIED whether release-plz documents the PAT/App route).
- [changesets/action](https://github.com/changesets/action): `push-git-tags` ("Whether to create git tags after publish", forced true when `create-github-releases` is true), `github-token` "Defaults to the GitHub-provided token"; "Setting the `GITHUB_TOKEN` environment variable does not configure the action." Via the API, tags are "signed using GitHub's GPG key and attributed to the user or app that owns the `github-token`". It states nothing on downstream-trigger behaviour.

Consequence for the structure:

| Release tool creates tag with | Tag-triggered release workflow runs? | Fix |
|---|---|---|
| `GITHUB_TOKEN` (all three defaults) | No | Pass an App installation token (preferred) or PAT as `token` / `github-token`; or do the publish in the SAME workflow after the tool step (output `release_created`), no tag trigger needed |
| App token or PAT | Yes | Ancestry guard still needed: a human with write can also tag |

Shape B therefore has two valid arrangements: publish in the same workflow gated on the tool's `release_created` output (no second trigger, no extra token), or split with an App token. Prefer the first for a single repo; use the second when the publish needs a different permission set than the bot PR job.

### 6. Tag rulesets and environments

Rulesets apply to tags ([rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)): restrict creations, restrict updates ("only users with bypass permissions can push to ... tags"), restrict deletions (selected by default), block force pushes, require linear history. Bypass lists "can be users with certain roles, specific teams, or GitHub Apps" - put the release bot App in the list, nobody else. Require signed commits is described for branches only. Whether a tag ruleset can require that the tagged commit be on a protected branch: not in the page (UNVERIFIED); do not rely on it.

Environments: deployment branch and tag policies restrict which refs may deploy; "If you are on a GitHub Free, GitHub Pro, or GitHub Team plan, required reviewers are only available for public repositories"; wait timers likewise; "deployment branches and tags are also available for private repositories" on Pro and Team ([environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)). A tag-triggered job needs the environment policy to allow `v*` as a TAG pattern; a branch-only policy blocks the job, and "no policy" admits any ref (GHA-TOK-05). Prevent self-review: "users who initiate a deployment cannot approve the deployment job". NOT MEASURED (needs a hosted run): a tag policy on `v*` and a job from tag `v9.9.9-evil` on a feature commit. Expected from the docs wording: the policy matches the ref name only, so it admits the job. The ancestry guard must run in a job BEFORE the environment job.

### 7. Immutable releases

"releases where the assets and associated Git tag cannot be changed after publication"; the tag "is locked to a specific commit, cannot be changed, and cannot be deleted while the release exists"; an attestation records tag, SHA and assets ([immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases)). The page recommends creating the release as a draft, attaching assets, then publishing. It does not claim to stop a release created from an unreviewed commit: it freezes it. Enable it, but do not count it as an ancestry control. GA date not stated on the page (UNVERIFIED).

### 8. GitLab twin (gitlab-ci-local 4.78.0)

Scratch `.agents/research/ci-structure/scratch/ci-release-trigger-shape/gl/` (`setup.sh`, `gl-run.log`): `main` with c1,c2; `feature` with an unreviewed commit tagged `v9.9.9`; `v1.0.0` on main tip. Pipeline: `workflow:rules: - if: $CI_COMMIT_TAG`, stage `verify` job `ancestry`, stage `release` job `release`, both `rules: - if: $CI_COMMIT_TAG =~ $SEMVER_TAG` (anchored, cite GL-CAT-06). Run: `gitlab-ci-local --variable CI_COMMIT_TAG=<tag> --variable CI_DEFAULT_BRANCH=main --shell-isolation=false`.

```yaml
ancestry:
  stage: verify
  rules:
    - if: $CI_COMMIT_TAG =~ $SEMVER_TAG
  script:
    - git fetch origin "$CI_DEFAULT_BRANCH" --depth=0 2>/dev/null || git fetch --unshallow origin
    - git merge-base --is-ancestor "$CI_COMMIT_SHA" "origin/$CI_DEFAULT_BRANCH" || { echo "not on default branch"; exit 1; }
```
(The planted fixture used a local ref `main` because the scratch repo has no remote; the real-runner form above is NOT MEASURED, since a runner needs a hosted or CE pipeline.) Observed locally: `v9.9.9` -> `ancestry > tag v9.9.9 (58b504f...) is not on main`, `FAIL ancestry`, release job never ran; `v1.0.0` -> `PASS ancestry`, `PASS release`. gitlab-ci-local warns when `CI_DEFAULT_BRANCH` is overridden and, with no remote, emits `fatal: ref refs/remotes/origin/HEAD is not a symbolic ref` (harmless locally).

GitLab facts: new projects default `git depth` 20 ([pipeline settings](https://docs.gitlab.com/ci/pipelines/settings/)); set `0` or empty to fetch all branches and tags. A tag whose commit lies more than 20 commits behind main's tip is not ancestry-checkable on a shallow clone: set `GIT_DEPTH: 0` on the `ancestry` job. `release:` needs `script:`, `glab` on `$PATH` (image `registry.gitlab.com/gitlab-org/cli:latest`, pin it per GL-CAT-04), `tag_name` required; "New tags use the SHA associated with the pipeline" ([yaml release](https://docs.gitlab.com/ci/yaml/)). Protected environments: Developer+ in "Allowed to deploy", approvals under approval rules, admins can use all; the page does not describe branch/tag restriction nor protected tags (UNVERIFIED there; the protected-tag restriction is the control, [protected tags](https://docs.gitlab.com/user/project/protected_tags/)). `CI_COMMIT_REF_PROTECTED` is "true if the job is running for a protected reference": use `rules: - if: $CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"` so an unprotected tag never reaches the release job (rule syntax NOT run; variable definition fetched).

Release creation from a pipeline without a tag push: `release:` with `tag_name` and `ref` creates the tag at the pipeline SHA when it does not exist ("If the tag does not exist ... it is created at the same time as the release"). This is the GitLab form of shape C (scheduled or manual pipeline on the default branch, `rules: if: $CI_PIPELINE_SOURCE == "schedule"` per the docs example).

### 9. Fleet evidence

[fleet-github-posture.md section 6](../ci-audit/fleet-github-posture.md): 9 tag-push release workflows; only `ocx-sh/website` checks `git merge-base --is-ancestor "$GITHUB_SHA" origin/main` (read at `.github/workflows/release.yml` verify job, `fetch-depth: 0`, `persist-credentials: false`, and a version/tag equality check). The other 8 trust any tag pusher; 0 tag rulesets; two repos have no ruleset and an unprotected `main`. 14 of 41 environments unprotected. Dispatch exemplar `ocx-sh/ocx` `release.yml:140-160`: regex version check, `GITHUB_REF != refs/heads/main` refusal, existing-tag refusal; tag created last via `gh release create --target`.

### 10. Decision table: trigger shape by team situation

| Situation | Choose | Why |
|---|---|---|
| Solo or small team, one repo, wants reviewed bumps | B with publish in the same workflow gated on `release_created` | No token juggling; review gate is the release PR |
| Team needs a different permission set or environment for publish than for the bot | B with App-token tag creation, publish workflow on `push: tags` | Tag creation by `GITHUB_TOKEN` starts nothing (section 5) |
| Multi-package or per-registry publish, strict control, audit trail | C dispatch from `main` with ref, version-shape and no-existing-tag checks, tag created last | Workflow itself refuses wrong ref; no human tag push |
| Existing process: engineers tag by hand | A, but add tag ruleset + ancestry check + environment tag policy; plan to move to B or C | A is acceptable only with all three guards |
| GitLab, component or project release | D with protected tag, `CI_COMMIT_REF_PROTECTED`, ancestry job, `GIT_DEPTH: 0` there | Tag pipeline has no branch context |
| GitLab, no human tagging | `release:` with `tag_name`+`ref` from a default-branch pipeline | Tag created at the pipeline SHA |
| Free plan, private repo (no environment reviewers) | C or B; add a CODEOWNERS-reviewed bump PR as the human gate | Environment reviewers unavailable there |

Mandatory guards per shape:

| Guard | A tag push | B release PR | C dispatch | D GitLab tag |
|---|---|---|---|---|
| Ancestry on `origin/main` after full fetch | MUST | MUST if a tag trigger exists; N/A if publish is in the PR-merge run | MUST: `GITHUB_REF == refs/heads/main` | MUST |
| Tag ruleset / protected tag | MUST | SHOULD (limit tag creation to the App) | SHOULD (limit creation to the workflow identity) | MUST protected tag |
| Environment policy | MUST (tag pattern) | MUST (branch `main` or tag) | MUST (branch `main`) | MUST protected environment |
| Tag-creating token | human; n/a | App token if second workflow triggers on the tag | `GITHUB_TOKEN` with `contents: write` when the same run does the publish | job token with release permission |
| Version not derived from tag | MUST | built in | MUST validate input | MUST |

### 11. Procedure content for the authoring skills

1. Ask: who may start a release, and is the commit reviewed? Pick from section 10.
2. Write the trigger, then the verify job FIRST (version shape regex, ancestry, no existing tag), then the publish job `needs: verify`.
3. Checkout in the verify job with `fetch-depth: 0`, `persist-credentials: false`; guard with `if ! git merge-base --is-ancestor "$GITHUB_SHA" origin/main`.
4. Name an `environment:` on the publish job; set tag/branch policy.
5. Create the tag last, by the workflow, after sign and verify (ocx exemplar).
6. If a release tool creates the tag, decide token (App) or same-workflow publish before shipping; test that the second workflow actually starts.
7. GitLab: protected tag, `$CI_COMMIT_TAG =~ $SEMVER_TAG`, ancestry job with `GIT_DEPTH: 0`, release job last (GL-CAT-04/06/07).
8. Route content questions (what to publish, sign) to the `*-release` skills.

Proposed row ids (assigned at consolidation): GHA-FLOW (rows 1-7 below), GL-FLOW (rows 8-9 below).

## Normative guidance candidates

1. GHA-FLOW-a (MUST): A release workflow triggered by tag push runs an ancestry job before any publish job: `if ! git merge-base --is-ancestor "$GITHUB_SHA" origin/main`. Rationale: a tag can point at an unreviewed commit. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -lE 'tags:'` then each file must also match `merge-base --is-ancestor`; list files lacking it.
2. GHA-FLOW-b (MUST): The checkout in the ancestry job uses `fetch-depth: 0`. Rationale: depth 1 makes `origin/main` absent or tip-only (section 4). Verify: in files containing `merge-base --is-ancestor`, `grep -E 'fetch-depth: 0'` must match.
3. GHA-FLOW-c (MUST): Test the ancestry command with `if !`, never by comparing `$?` to 1. Rationale: exit 128 means missing object and must fail. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -nE 'is-ancestor.*;\s*\[ \$\? -eq 1'` returns nothing.
4. GHA-FLOW-d (MUST): A `workflow_dispatch` release refuses a ref other than `refs/heads/main`, a version failing an anchored regex and an existing tag, before publishing. Rationale: the dispatch ref is caller-chosen. Verify: dispatch release files contain `GITHUB_REF` compared with `refs/heads/main` (grep `refs/heads/main`).
5. GHA-FLOW-e (MUST): The tag created by a release bot that must start another workflow uses a GitHub App installation token or PAT, not `GITHUB_TOKEN`; otherwise publish in the same run. Rationale: `GITHUB_TOKEN` events create no runs except `workflow_dispatch` and `repository_dispatch`. Verify: for a workflow with `release-please-action`, `changesets/action` or `release-plz` AND a separate `on: push: tags` workflow in the repo, check `token:` / `github-token:` is not `secrets.GITHUB_TOKEN`; reading heuristic otherwise.
6. GHA-FLOW-f (MUST): Repos with tag-push releases carry a tag ruleset on `v*` with restrict creations, updates and deletions, bypass limited to the release App. Rationale: closes who may tag. Verify: `gh api repos/$R/rulesets` shows `target: tag`; none present = fail (fleet: 0).
7. GHA-FLOW-g (SHOULD): Enable immutable releases and publish via draft then publish. Rationale: freezes tag and assets. Not an ancestry control. Verify: repository setting; reading heuristic.
8. GL-FLOW-a (MUST): A GitLab tag release pipeline has an ancestry job (`git merge-base --is-ancestor "$CI_COMMIT_SHA" "origin/$CI_DEFAULT_BRANCH"`) with `GIT_DEPTH: 0` before the release job, and the release tag pattern is a protected tag. Rationale: default `git depth` is 20; tag pipelines have no branch. Verify: `git ls-files -z '*.gitlab-ci.yml' | xargs -0 -r grep -lE 'release:'` files must also match `is-ancestor`.
9. GL-FLOW-b (SHOULD): Release rules also require `$CI_COMMIT_REF_PROTECTED == "true"`. Rationale: an unprotected tag never reaches release. Verify: grep the release job's `rules:`.

Cite, do not restate: GHA-TOK-05 (environment policy), GHA-UNIT-19, GL-CAT-04/06/07.

## AI-agent angle

| Typical mistake | Mechanical check |
|---|---|
| Writes `on: push: tags: ['v*']` release with no ancestry check ("tag means reviewed") | grep: `tags:` files lacking `is-ancestor` |
| Adds the ancestry check but leaves `actions/checkout` default depth | grep: `is-ancestor` file lacking `fetch-depth: 0` |
| Uses `[ $? -eq 1 ]` or `|| true` around the check | grep patterns in candidate 3; also `is-ancestor.*\|\| true` |
| Release-please/changesets with default `GITHUB_TOKEN` plus a tag-triggered publish workflow, then wonders why it never runs | Candidate 5 check; actually run: tag created by bot must show a workflow run |
| Reaches for a long-lived PAT with all-repo scope | grep `secrets.*PAT` in release workflows; prefer App token |
| Derives the version from `GITHUB_REF_NAME` and publishes it | grep `GITHUB_REF_NAME` feeding version without comparison to file |
| Believes an environment tag policy or immutable releases validates commit provenance | Reading: neither inspects ancestry |
| On GitLab uses `CI_COMMIT_BRANCH` in a tag job (always empty) | grep `CI_COMMIT_BRANCH` in jobs with `CI_COMMIT_TAG` rules |
| Uses `release-cli` image / `release-cli create` (older idiom) | covered by GL-CAT-04 |

## Contested / evolving

- Tag push vs dispatch: tool docs (release-please, release-plz, changesets) default to a tag-and-release-from-merge model; security guidance prefers dispatch from `main` with checks. As of 2026-12 the trend is toward the bot or workflow creating the tag, with tag rulesets and immutable releases hardening it; no source fetched states a single winner.
- GitHub App token vs PAT for the bot: release-please's README says PAT; App tokens avoid a human-owned long-lived secret. The README does not mention Apps (UNVERIFIED whether newer docs do).
- Whether tag rulesets can bind a tag to a protected branch ancestry: not in the fetched docs; if GitHub adds it, the workflow check could move to platform enforcement.
- release-plz documentation on the PAT path: the likely page 404'd; recheck.

## Sources

| URL | What | Date/era | Why |
|---|---|---|---|
| https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets | Ruleset rules incl. tags | read 2026-12-11 | Tag creation/update/deletion restrictions, bypass |
| https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments | Environments: branch/tag policy, reviewers, plan limits | 2026-12-11 | Gate and plan constraints |
| https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases | Immutable releases | 2026-12-11 | What it freezes and does not |
| https://docs.github.com/en/actions/concepts/security/github_token | GITHUB_TOKEN triggering rule | 2026-12-11 | Why bot tags start nothing |
| https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#push | `push` event, tag filter, 3-tag limit | 2026-12-11 | Trigger semantics |
| https://docs.github.com/en/actions/reference/workflows-and-actions/contexts | `github.ref`, `sha`, `ref_protected` | 2026-12-11 | Context values |
| https://docs.github.com/en/actions/security-for-github-actions/security-guides/automatic-token-authentication | Token auth page (does not hold the no-trigger rule) | 2026-12-11 | Confirms the rule lives on the concepts page |
| https://github.com/googleapis/release-please-action | release-please README | 2026-12-11 | Token default and PAT advice |
| https://github.com/release-plz/release-plz | release-plz README | 2026-12-11 | Tag creation behaviour |
| https://release-plz.dev/docs/github/quickstart | release-plz quickstart | 2026-12-11 | Permissions and token use |
| https://github.com/changesets/action | changesets action README | 2026-12-11 | `push-git-tags`, `github-token` |
| https://docs.gitlab.com/user/project/protected_tags/ | GitLab protected tags | 2026-12-11 | Who can create tags |
| https://docs.gitlab.com/ci/yaml/ | GitLab `release:` keyword | 2026-12-11 | tag_name, ref, glab, script |
| https://docs.gitlab.com/ci/pipelines/settings/ | Pipeline settings, git depth 20 | 2026-12-11 | Shallow clone default |
| https://docs.gitlab.com/ci/variables/predefined_variables/ | Predefined variables | 2026-12-11 | CI_COMMIT_TAG / BRANCH / REF_PROTECTED |
| https://docs.gitlab.com/ci/environments/protected_environments/ | GitLab protected environments | 2026-12-11 | Deploy roles, approvals |
| `ci-audit/fleet-github-posture.md` section 6, `ocx-sh/website` release.yml, `ocx-sh/ocx` release.yml | Fleet evidence (local) | 2026-12 | Guard exemplar and gaps |
