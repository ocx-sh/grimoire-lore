---
title: Releases, Tags and Unit Versioning
summary: The GHA-FLOW-50 to 53 release-trigger rows and the GHA-UNIT rows for testing, tagging, drafting, publishing and versioning a shared action or reusable workflow
---

# Releases, Tags and Unit Versioning

Owns cutting a release: which trigger may start it, how a tag proves the commit is reviewed, who may create tags, how a shared action or reusable workflow is tested at the commit under review, and how it is versioned, drafted and published. Tokens and environments are the GHA-TOK rows. Pin policy for consumers is the GHA-PIN rows. The aggregate required-check gate is the GHA-FLOW rows. The lint gate and the limits of `act` as evidence are the GHA-GATE rows.

Contents: [Dates and Versions](#dates-and-versions) · [Source Lists](#source-lists) ·
[Release Trigger Shape](#release-trigger-shape) · [Testing a Unit](#testing-a-unit) ·
[Versioning and Publishing a Unit](#versioning-and-publishing-a-unit) · [Wrong and Right](#wrong-and-right) ·
[What Agents Get Wrong Here](#what-agents-get-wrong-here)

## Dates and Versions

Read 2026-12-11. Re-check a row when GitHub changes releases or rulesets, or after 90 days. `[GHA-Fnn]` ids are rows of [references/facts.md](references/facts.md). Cells marked `see block` were run on 2026-12-11 against a planted file and its clean twin, under GNU tools, busybox and mawk, and the `checks/` scripts ran on the same files. Cells that call `gh api` or `gh release` need a token and were not run. IDs here are GHA-FLOW-50 to 53 and GHA-UNIT-16 and 18 to 22. GHA-UNIT-17 is retired: merged into GHA-GATE-13.

| Fact | Value (as of 2026-12) | Source and source date | Rows |
|---|---|---|---|
| Events from `GITHUB_TOKEN` | Create no workflow run, except `workflow_dispatch` and `repository_dispatch` | [GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token), read 2026-12-11 | FLOW-51 |
| Bulk tag push | No events when more than 3 tags are pushed at once | [push event](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#push), read 2026-12-11 | FLOW-51 |
| `actions/checkout` | Current major v7 [GHA-F42]. `fetch-depth: 0` means "all history for all branches and tags" | [README](https://github.com/actions/checkout), read 2026-12-11 | FLOW-50 |
| Ancestry guard, measured | Under `act`, a planted `v9.9.9-evil` tag at an unmerged commit released with the naive workflow, and the guard stopped it. `v0.9.0` was red at depth 1 and green at full depth. 4 hosted tag-push runs in 2026-11 were green with `fetch-depth: 0` and the `if !` form | measured 2026-11 and 2026-12-11 | FLOW-50 |
| Environment protection | Reviewers and wait timers on Free, Pro and Team plans work in public repositories only. A deployment policy matches the ref name, not the commit's history | [environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments), read 2026-12-11 | FLOW-50 |
| Tag rulesets | Restrict creations, updates and deletions. Bypass by role, team or App. No ancestry rule is documented. Whether a rule can bind a tag to a protected branch is not documented either | [available rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets), read 2026-12-11 | FLOW-53 |
| Immutable releases | GA 2025-10-28, new releases only [GHA-F23]. The tag "cannot be deleted while the release exists" and its name cannot be reused, so a release named `v1` freezes `v1` | [immutable releases](https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/immutable-releases) | UNIT-18, 19 |
| Immutable actions on ghcr | Roadmap item [github/roadmap#592](https://github.com/github/roadmap/issues/592) closed "not planned" on 2025-12-11. The [action's README](https://github.com/actions/publish-immutable-action) says "not ready for public use". Seven of the public exemplars still carry it | checked 2026-12-11 | UNIT-20 |
| act | 0.2.99 [GHA-F12]. In host mode it ran macOS and Windows matrix legs on Linux and reported success, leaked an undeclared inner output and ignored the permission ceiling, concurrency, timeouts, OIDC and environments | [not supported](https://nektosact.com/not_supported.html), measured 2026-12-11 | UNIT-16 |
| Local-reference practice | 19 of 24 public unit repositories test through a local reference and 16 of 24 run an OS matrix. `release-please-action` relies on unit tests and `harden-runner` has no local-reference caller | measured 2026-12-11 | UNIT-16 |

## Source Lists

A grep over an empty list prints nothing, which reads as a pass. Run every block from the repository root, with `CHECKS` set to the checks directory of this skill (`.claude/skills/github-actions-quality-reference/checks` in a project install). `REPO` is the `owner/repo` of the repository under review, `TAG` a release tag and `PREV_TAG` the previous one. Run the canary first.

```sh
CHECKS=.claude/skills/github-actions-quality-reference/checks
# canary: any output means a list is empty, so a silent block below proves nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/workflows/*.yml' ':(glob)**/.github/workflows/*.yaml' | xargs -0 -r -n 1 echo | awk 'END { if (NR == 0) print "canary: no workflow files" }'
```

## Release Trigger Shape

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-FLOW-50 | In a workflow that runs on `push: tags`, run a verify job before any job that holds a publish secret, `id-token: write` or an `environment:`. The verify job checks out with `fetch-depth: 0` and `persist-credentials: false`, and fails unless `git merge-base --is-ancestor "$GITHUB_SHA" origin/main` succeeds. Write the test as `if ! git merge-base --is-ancestor ...; then exit 1; fi`. Never compare `$?` with 1 and never append `true`. The publish jobs `needs:` the verify job. | A tag filter selects by name only, so anyone who may push a tag can release an unmerged commit (Dates and Versions, "Ancestry guard"). With a shallow clone the check is red for any legitimate tag below the tip of `main`. Exit code 128 (object missing) passes a `[ $? -eq 1 ]` guard. An environment policy matches the ref name (GHA-TOK-05), so the ancestry job must run before the environment job, not instead of it. | see block GHA-FLOW-50: it prints nothing. Reading: the publish job's `needs:` names the verify job. The script scopes to `on: push:` tags, so a `tags:` key under `workflow_dispatch` or in docker metadata stays quiet, where a loose `tags:` grep also hits them. It handles block-style `on:` with 2-space indentation. | MUST |
| GHA-FLOW-51 | When a bot or release tool (release-please, release-plz, changesets, a `git push` of a tag in a workflow) creates a tag and another workflow must start on that tag, create the tag with a GitHub App installation token scoped to the repository. Otherwise publish in the same run, gated on the tool's output (for example `release_created`). Never use `GITHUB_TOKEN` for that tag. Never use a long-lived PAT with access to all repositories. | "Events triggered by the `GITHUB_TOKEN` will not create a new workflow run", except `workflow_dispatch` and `repository_dispatch` ([GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token)). All three release tools default to that token, so the tag-triggered publish silently never runs. Pushing more than three tags at once also creates no events (as of 2026-12). | see block GHA-FLOW-51. Run it when block GHA-FLOW-50 lists any file. For each hit read the `token:`, `github-token:` or `GH_TOKEN:` value: `secrets.GITHUB_TOKEN`, `github.token` or no value is a violation unless the same job or run also publishes. Reading heuristic. Then watch that a bot-created tag shows a run. | MUST |
| GHA-FLOW-52 | A `workflow_dispatch` release refuses to publish unless all three hold: `GITHUB_REF` equals `refs/heads/main`, the version input matches an anchored regex, and no tag for that version exists yet. The workflow creates the tag last, after build, sign and verify. | The caller chooses the dispatch ref and the inputs. A refusal inside the workflow is the only guard, so dispatch is the strongest release shape. | see block GHA-FLOW-52: it lists dispatch release files with no `refs/heads/main` check (a name heuristic on `release` or `publish`). Then read each file for the regex and the existing-tag refusals. | MUST |
| GHA-FLOW-53 | A repository whose release starts on a tag push carries a tag ruleset on the release pattern (`v*`) with restrict creations, restrict updates and restrict deletions. Its bypass list holds only the release GitHub App or a named release role. | The ruleset closes who may tag, and GHA-FLOW-50 closes which commit is tagged. Both are needed: neither platform's tag protection checks ancestry (Dates and Versions, "Tag rulesets"). | see block GHA-FLOW-53: the first command prints a name, and the second shows the `creation`, `update` and `deletion` rules and a minimal `bypass_actors`. The setting cannot be read from files. | MUST for tag-push releases, SHOULD otherwise |

```sh
# GHA-FLOW-50: tag-triggered workflows with no ancestry check, no full fetch, or a fail-open test. Prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/workflows/*.yml' ':(glob)**/.github/workflows/*.yaml' \
  | xargs -0 -r awk -f "$CHECKS"/tag_release.awk --
# GHA-FLOW-51: release tools and tag pushes. Read the token on each hit
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/workflows/*.yml' ':(glob)**/.github/workflows/*.yaml' \
  | xargs -0 -r grep -n -H -E -e 'release-please-action|changesets/action|release-plz/action|git push[^#]*(--tags|refs/tags|[[:space:]]v[0-9$])|gh release create' --
# GHA-FLOW-52: dispatch release workflows that never name refs/heads/main. Read each listed file
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/workflows/*.yml' ':(glob)**/.github/workflows/*.yaml' \
  | HAS='^  workflow_dispatch:' ALSO='release|publish' LACKS='refs/heads/main' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-FLOW-53: a tag ruleset exists, then its rules
gh api "repos/$REPO/rulesets" --jq '.[] | select(.target=="tag") | .name'
gh api "repos/$REPO/rulesets/$RULESET_ID"
```

## Testing a Unit

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-UNIT-16 | Give every shared action and reusable workflow at least one executed test at the commit under review. Prefer a workflow in the same repository that calls the unit through a local reference: for an action, `./` after a checkout (move to `$/` only once actionlint resolves it, GHA-UNIT-09), and for a reusable workflow, `uses: ./.github/workflows/CALLEE.yml`. Give each output and each behaviour-changing input an assert step that exits non-zero, with values passed through `env:`. The OS matrix covers every OS the README claims. | An untested shared unit breaks every consumer at once. Only a same-repository caller lets actionlint check the interface statically: missing required inputs, deprecated inputs, undefined outputs. A test through a remote `owner/repo@OLD_SHA` tests the past, not the change. Good projects break a MUST here (Dates and Versions, "Local-reference practice"), so the local reference is the preferred form and the row is SHOULD. An `act` run is a logic smoke test and never evidence for OS coverage, permissions, environments, OIDC, concurrency, timeouts, required-input enforcement, outputs or GitHub-API steps: a claim of "tested" links a GitHub run on the same SHA. | see block GHA-UNIT-16: it returns at least one hit per unit, or the unit names its other executed test. Plant a wrong expected value and expect red. Run `actionlint` with the working directory at the repository root. | SHOULD |

```sh
# GHA-UNIT-16: same-repository callers. At least one hit per unit
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/workflows/*.yml' ':(glob)**/.github/workflows/*.yaml' \
  | xargs -0 -r grep -n -H -E -e 'uses:[[:space:]]+(\./|\$/)' --
```

## Versioning and Publishing a Unit

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-UNIT-18 | Publish a GitHub release only for full `vX.Y.Z` tags. `vMAJOR` is a plain git tag with no release, force-moved only by the release workflow after the `vX.Y.Z` release is published. Never move it from a laptop, or from a dispatch input that takes a free-text target. | An immutable release's tag cannot be deleted while the release exists and its name cannot be reused, so a release named `v1` freezes `v1` (Dates and Versions, "Immutable releases"; [using immutable releases and tags](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/using-immutable-releases-and-tags-to-manage-your-actions-releases)). | see block GHA-UNIT-18: the first command prints nothing, and the second hits only the release workflow. That workflow's tag target is `$GITHUB_SHA` or the published tag, never `${{ github.event.inputs.* }}`. | MUST |
| GHA-UNIT-19 | Cut each release as a draft with release immutability enabled, then publish it from a workflow. Before `gh release edit "$TAG" --draft=false`, the workflow checks three things: `isDraft` is true, `targetCommitish` equals `$GITHUB_SHA`, and the unit's test workflow succeeded on `$GITHUB_SHA`. Put the publish job behind a protected `environment`. | GitHub recommends drafting first, so all assets are in place "before the release becomes immutable" ([preventing changes to releases](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/establish-provenance-and-integrity/preventing-changes-to-your-releases)). A wrong publish cannot be undone. The SHA and test checks come from public project practice (setup-uv `release.yml`), so the row is SHOULD. Immutability freezes a release and does not check provenance (GHA-FLOW-50). | see block GHA-UNIT-19: the grep shows all three checks in one workflow. `gh release verify "$TAG"` exits 0. | SHOULD |
| GHA-UNIT-20 | Do not use `actions/publish-immutable-action` (immutable actions on ghcr). | Its roadmap item was closed "not planned" on 2025-12-11 and its README says "not ready for public use" (Dates and Versions). Immutable releases replaced it. Public exemplars still carry the leftover, so do not copy it. | see block GHA-UNIT-20. It prints nothing. | MUST |
| GHA-UNIT-21 | Release a new MAJOR for any of these interface changes: a new required input, or a default that is removed or changed; an input or output that is removed or renamed; a changed output format or changed accepted input values; a `runs.using` bump; a dropped OS, architecture or runner label; a raised token permission, or a new secret; new side effects (cache, `PATH`, files); a renamed repository or unit path. Deprecate first: in a minor release add the replacement and set `deprecationMessage` on the old input, honouring both. Remove the old input in the next MAJOR. | SemVer honesty is the consumer's only protection. A new required input breaks quietly, because `required` is not enforced (GHA-UNIT-03). GitHub follows no redirects for actions or reusable workflows ([reusing configurations](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations), [manage custom actions](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/manage-custom-actions)). | `git diff "$PREV_TAG" -- action.yml '.github/workflows/'` on the release PR. Every removed key, new `required: true`, changed `default:` or changed `using:` line requires a MAJOR bump. | SHOULD |
| GHA-UNIT-22 | Publish no floating `vMAJOR` tag while the unit is below 1.0. At 1.0 and later, publish `vMAJOR` only. Do not publish `vMAJOR.MINOR` unless consumers ask for it. | Every `0.x` minor may break, so `v0` promises nothing, and each floating tag is one more mutable surface. A public unit with no floating tag at all exists (setup-uv). This is an argued position. | `git tag -l 'v[0-9]'` is empty while the highest tag is `v0.*`. | CONSIDER |

```sh
# GHA-UNIT-18: a release named vN (a bare major) must not exist. Prints nothing
gh release list --limit 1000 --json tagName --jq '.[].tagName' | grep -E -e '^v[0-9]+$'
# GHA-UNIT-18: tag moves in workflows. Hits only in the release workflow
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/workflows/*.yml' ':(glob)**/.github/workflows/*.yaml' \
  | xargs -0 -r grep -n -H -E -e 'git tag -f|git push[^|]*(--force|-f[[:space:]])' --
# GHA-UNIT-19: the three publish checks in one workflow
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/workflows/*.yml' ':(glob)**/.github/workflows/*.yaml' \
  | xargs -0 -r grep -n -H -E -e 'targetCommitish|--draft=false|gh run list .*--commit' --
# GHA-UNIT-20: prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/workflows/*.yml' ':(glob)**/.github/workflows/*.yaml' \
  | xargs -0 -r grep -n -H -F -e 'publish-immutable-action' --
```

## Wrong and Right

Never copy a SHA from this file: the placeholder is 40 zeros, and `gh api` supplies the real one when you write the line.

```yaml
# GHA-FLOW-50. Wrong: a tag push goes straight to publish, so any pushed tag releases
on:
  push:
    tags: ['v*']
jobs:
  publish:
    runs-on: ubuntu-26.04
    steps:
      - run: ./publish.sh
# Right: a verify job proves the tag's commit is on main, and publish needs it
jobs:
  verify:
    runs-on: ubuntu-26.04
    timeout-minutes: 10
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@0000000000000000000000000000000000000000 # v7.0.1
        with:
          fetch-depth: 0
          persist-credentials: false
      - run: |
          if ! git merge-base --is-ancestor "$GITHUB_SHA" origin/main; then
            exit 1
          fi
  publish:
    needs: verify
    runs-on: ubuntu-26.04
    steps:
      - run: ./publish.sh
```

```yaml
# GHA-FLOW-51. Wrong: the default token tags, so the tag-triggered publish never starts
- uses: googleapis/release-please-action@0000000000000000000000000000000000000000 # vX.Y.Z
  with:
    token: ${{ secrets.GITHUB_TOKEN }}
# Right: an App installation token scoped to this repository, or publish in this run on release_created
- uses: googleapis/release-please-action@0000000000000000000000000000000000000000 # vX.Y.Z
  with:
    token: ${{ steps.app-token.outputs.token }}
```

```sh
# GHA-UNIT-19. Wrong: the release is public and immutable at once
gh release create "$TAG" --generate-notes
# Right: a draft first. A later job checks isDraft, targetCommitish and the test run, then publishes
gh release create "$TAG" --draft --generate-notes
gh release edit "$TAG" --draft=false
# GHA-UNIT-22. Wrong below 1.0: a floating tag that promises nothing
git tag -f v0 && git push --force origin v0
# Right: release v0.4.0 and publish no v0
```

## What Agents Get Wrong Here

1. **A name stands in for provenance.** Writing `on: push: tags: ['v*']` and treating the tag as reviewed, or treating an environment tag policy, an anchored SemVer rule or immutable releases as a provenance check. Trusting a `workflow_dispatch` ref. Check: block GHA-FLOW-50, the `refs/heads/main` grep of GHA-FLOW-52.
2. **A default that looks complete.** Leaving checkout at its default depth next to an ancestry check, or tagging with `GITHUB_TOKEN` and waiting for a workflow that never starts. Check: the `fetch-depth: 0` rule of GHA-FLOW-50, the GHA-FLOW-51 token read, and a run on the bot-created tag.
3. **A fail-open exit test.** Writing `is-ancestor ...; [ $? -eq 1 ] && exit 1` or appending `|| true`, so exit 128 (a missing object) passes. Check: block GHA-FLOW-50, then run the guard once on a known-good older tag and once on a planted branch tag.
4. **Release-tag mishandling.** Creating a GitHub release named `v1`, moving `v1` by hand with `git push -f --tags` (the docs' own snippet), interpolating a dispatch input into `git tag`, or publishing straight from a tag push. Check: GHA-UNIT-18 and GHA-UNIT-19, and zizmor `template-injection`.
5. **Stale-era recall.** Adding `actions/publish-immutable-action` because exemplars carry it. Check: GHA-UNIT-20.
6. **Tests that prove nothing.** Echoing an output instead of asserting it, testing through `owner/repo@OLD_SHA`, `uses: ./` without a checkout, and reporting an `act` run as OS coverage. Check: GHA-UNIT-16, with a planted wrong value that must go red.
