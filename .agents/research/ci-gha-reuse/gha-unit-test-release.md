---
title: Testing and releasing a GitHub action or reusable workflow (as of 2026-12)
topic: gha-unit-test-release
agent: deep-dive researcher gha-unit-test-release (group ci-gha-reuse, wave 1)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers: minimum test workflow per unit kind (composite, JS, Docker, reusable workflow), act fidelity (local experiment), release shape (draft-first, SHA check, permissions, attest), major-tag policy under immutable releases, SemVer breaking-change list, input deprecation, what the skill refuses.
  Not covered: pin/lock policy for consumers (gha-pin-or-lock, not yet written at this date: only a pointer is given), action metadata authoring (gha-action-authoring), reusable-workflow contract (gha-reusable-workflows). No push or run on github.com was made, so runtime claims about the GitHub side come from docs and exemplar sources, and are marked UNVERIFIED where docs are silent.
---

# Testing and releasing an action or reusable workflow (as of 2026-12)

## Table of contents
1. Summary
2. Findings (1 test shape, 2 act experiment, 3 lint on test and release workflows, 4 immutable releases, 5 immutable-actions packages are dead, 6 major tag policy, 7 release workflow shape, 8 SemVer and breaking changes, 9 deprecation, 10 Marketplace, 11 consumer pin pointer)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary
- Test an action through a local reference (`uses: ./` today, `$/` where the toolchain accepts it) inside a workflow in the SAME repo, on an OS matrix, with an assert step that fails the job. 19 of 24 measured exemplars do ([github-exemplars §3](../ci-audit/github-exemplars.md)).
- Test a reusable workflow by calling it from a sibling workflow in the same repo (`uses: ./.github/workflows/x.yml`) and asserting on its job outputs in a downstream job. Verified under act 0.2.99 (2.2).
- A required gate job (`always()`, `needs` on every test job, fail on `failure|cancelled|skipped`) turns a matrix into one required check.
- `act` is a smoke test for logic only. It ignores `permissions`, `concurrency`, `timeout-minutes`, OIDC and environments ([act not_supported](https://nektosact.com/not_supported.html)); in host mode it ran `macos-latest` and `windows-latest` matrix legs on the Linux host and reported success (2.2). Never count an act run as OS coverage.
- actionlint 1.7.12 statically catches a missing required input and a use of a deprecated input on a local action; act and (per the docs) the runner do not (2.2, [metadata-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax)).
- Release immutably: create a DRAFT release, let a `workflow_dispatch` workflow verify the draft targets `$GITHUB_SHA`, then `gh release edit --draft=false`. Enable "Enable release immutability" on the repository first ([GitHub docs](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/establish-provenance-and-integrity/preventing-changes-to-your-releases)).
- An immutable release's tag "cannot be deleted while the release exists" and the name cannot be reused ([docs](https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/immutable-releases)). So `vMAJOR` must be a plain git tag with NO GitHub release; only `vMAJOR.MINOR.PATCH` tags carry releases.
- Move `vMAJOR` only from the release workflow, after the immutable release is published. Never by hand, never by a dispatch with a free-text target.
- `actions/publish-immutable-action` (ghcr OCI packages) is a dead end: its roadmap item was closed "not planned" on 2025-12-18 and its README still says "not ready for public use" ([roadmap 592](https://github.com/github/roadmap/issues/592), [README](https://github.com/actions/publish-immutable-action)). Do not add it to a new publisher.
- Breaking change (new MAJOR): new required input, removed or renamed input or output, changed output meaning, runtime bump (`node20` to `node24`), dropped OS or runner label, narrower `permissions` need raised, changed default. Deprecate an input first with `deprecationMessage`.
- The skill refuses to release when the test workflow did not run green on the exact release SHA.

## Findings

### 1. The minimum test workflow per unit kind
Measured practice: 19 of 24 exemplars call the action under test through a local reference, 16 of 24 run an OS matrix, setup-uv asserts the installed version in a matrix of input/expected pairs (`gh-setup-uv/.github/workflows/test.yml:105-150`, [github-exemplars §3](../ci-audit/github-exemplars.md)). I read the clone (HEAD 2026-12-05): its OS leg is

```yaml
  test-default-version:
    runs-on: ${{ matrix.os }}
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest, macos-15, windows-latest]
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with: { persist-credentials: false }
      - id: setup-uv
        uses: $/
```
and the input matrix compares `uv --version` with `expected-version` and exits 1 on mismatch (`test.yml:100-150`). checkout's `check-dist.yml` rebuilds `dist/` and fails on `git diff` (`gh-checkout/.github/workflows/check-dist.yml`, quoted above in structure: `npm ci`, `npm run build`, `git diff --ignore-space-at-eol dist/ | wc -l`).

Minimum per kind (decision):

| Unit | Minimum test | Without it |
|---|---|---|
| Composite action | local-ref step with `id`, OS matrix (ubuntu, macos, windows; `fail-fast: false`), one assert step per output and per behavior-changing input | silent shell/path differences per OS |
| JavaScript action | same, plus `check-dist` (rebuild, `git diff --exit-code dist/`) and the unit tests | consumers run stale `dist/` |
| Docker action | same on Linux only (Docker actions need a Linux runner; UNVERIFIED in docs read, standard GitHub constraint), plus an image-build step | broken image on tag |
| Reusable workflow | a sibling `test.yml` job with `uses: ./.github/workflows/<callee>.yml` and `with:`, a downstream `needs` job asserting `needs.<job>.outputs.*` | callee interface drifts unnoticed |
| Any | one `all-tests-passed` gate: `if: always()`, `needs: [every test job]`, fail on `failure`, `cancelled`, `skipped` | a skipped matrix passes the required check |

A negative test matters: break the action, expect the assert to fail. Observed: with the output text changed the job exited `::error::got 'bye ci'`, `Job failed` (`scratch/gha-unit-test-release/act-negative.txt`).

Right (assert fails the job) versus wrong (prints only):
```yaml
# WRONG: proves it ran, not that it is right
- uses: ./
- run: echo "${{ steps.run.outputs.greeting }}"
# RIGHT: value via env (no expression injection), explicit failure
- id: run
  uses: ./
  with: { who: ci }
- env:
    GOT: ${{ steps.run.outputs.greeting }}
  run: test "$GOT" = "hello ci" || { echo "::error::got '$GOT'"; exit 1; }
```

### 2. Local experiment: act 0.2.99 on a composite action and a reusable workflow
Repo under `scratch/gha-unit-test-release/repo/` (composite `action.yml` with a required input `who`, a deprecated input `old-name`; `reusable.yml`; `test.yml`; `release.yml`). Tools: act 0.2.99 (`~/.cache/research-lang/ci-tools/act/act --version`), actionlint 1.7.12, zizmor 1.33.1, host mode (`-P ubuntu-latest=-self-hosted`, no image pulls). Caveat: `act-test.txt` and `act-release.txt` were run through a zsh invocation whose `-P` mapping did not take effect and so used act's default `node:16-buster-slim` container (the `gh: command not found` result is for that image, not for a GitHub runner); `act-matrix.txt`, `act-negative.txt`, `act-dep.txt` were re-run from a bash script with the host-mode mapping (no `docker pull` lines). Raw output: `act-test.txt`, `act-matrix.txt`, `act-negative.txt`, `act-dep.txt`, `act-release.txt`.

| Probe | Result | Verdict |
|---|---|---|
| Local `./` composite + assert on Linux | `Job succeeded`, `greeting=hello ci` | faithful |
| Reusable workflow called with `uses: ./.github/workflows/reusable.yml` and output consumed by a downstream job | `workflow/reusable-greet/greet` ran, `assert-workflow` `Job succeeded` | faithful (outputs flow) |
| Matrix `os: [ubuntu, macos, windows]` with all three labels mapped to `-self-hosted` | all three legs `Job succeeded` on the Linux host | MISLEADING: no macOS/Windows executed |
| Assert fails when action is broken | `Job failed`, exit 1 | faithful |
| `uses: ./` in a job with NO `actions/checkout` step | `failed to read 'action.yml' from action './' ... hostexecutor/action.yml: no such file` | needs the checkout step even locally; act short-circuits the checkout (`Success - Main actions/checkout@... [5.9ms]`) |
| Required input `who` omitted | job succeeded, output `hello ` (empty) | not enforced (matches [metadata-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax): "Actions using `required: true` will not automatically return an error"; this also settles scout conflict 14 for the composite case under act) |
| Deprecated input `old-name` passed | no warning in act output | `deprecationMessage` not emulated |
| `release.yml` verify job (`gh release view`) | `gh: command not found`, exit 127 | cannot test GitHub-API steps |
| `permissions`, `environment`, OIDC, `concurrency`, `timeout-minutes` | not executed ([act not_supported](https://nektosact.com/not_supported.html): ignored) | release workflow safety is untestable under act |

actionlint on `dep.yml` (planted: required input missing, deprecated input used) reports, statically:
```
dep.yml:13:15: missing input "who" which is required by action "greet-unit" defined at "./". all required inputs are "who" [action]
dep.yml:15:11: avoid using deprecated input "old-name" in action "greet-unit" defined at "./": old-name is deprecated, use who [action]
```
So the cheap, faithful check for interface drift is actionlint on the callers inside the same repo, not act.

### 3. Lint on the written test and release workflows
`actionlint .github/workflows/*.yml` returned no findings (`AL_OK`, after replacing a placeholder checkout pin with the real `v7.0.1` SHA from `git ls-remote https://github.com/actions/checkout refs/tags/v7.0.1`). `zizmor --offline .` (1.33.1): `14 findings (12 suppressed, 2 unsafe fixes): 0 informational, 2 low, 0 medium, 0 high`; the two low findings are `self-repository` (`./` should be `$/`; actionlint 1.7.12 does not accept `$/`, see topic-map conflict 11, owned by gha-action-authoring). With `--persona=auditor`: `artipacked` on the `move-major` job (checkout with `persist-credentials: true`, needed to push the tag; keep it on that job only and comment why), plus `concurrency-limits`, `undocumented-permissions`, `anonymous-definition` (`scratch/gha-unit-test-release/zizmor.txt`).

### 4. What GitHub immutable releases guarantee (quoted, as of 2026-12)
- "Immutable releases are releases where the assets and associated Git tag cannot be changed after publication"; tag "cannot be deleted while the release exists"; "If you delete the immutable release, you can delete the tag, but you cannot reuse the same tag name"; title and notes stay editable; a release attestation (tag, commit SHA, assets) is generated automatically ([docs](https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/immutable-releases)).
- GA 2025-10-28; setting lives in repository or organization settings; new releases become immutable, existing ones stay mutable unless republished ([changelog](https://github.blog/changelog/2025-10-28-immutable-releases-are-now-generally-available/)). Repository path: Settings, "Releases", "Enable release immutability"; "immutability will only apply to future releases" ([how-to](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/establish-provenance-and-integrity/preventing-changes-to-your-releases)).
- Recommended order: draft, attach all assets, then publish: "This ensures that all assets are in place before the release becomes immutable."
- Verify as consumer or in CI: `gh release verify [<tag>]` — "Verify that a GitHub Release is accompanied by a valid cryptographically signed attestation" ([gh manual](https://cli.github.com/manual/gh_release_verify)).

### 5. Immutable-actions packages (ghcr) are not the path
Seven exemplars still carry `publish-immutable-actions.yml` with `actions/publish-immutable-action@v0.0.4`, `id-token: write`, `packages: write` (e.g. `gh-checkout/.github/workflows/publish-immutable-actions.yml`, HEAD 2026-07-20). But the action's README (read in clone, last commit 2024-10-22) says "This action is **not ready for public use**" and ties it to roadmap item 592, which GitHub closed as "not planned" on 2025-12-18 with the comment "This has been removed from the roadmap for now" while shifting focus to immutable releases ([roadmap 592](https://github.com/github/roadmap/issues/592)). I found no page naming `pkg.actions.githubusercontent.com` (UNVERIFIED: whether any consumer-side resolution through that host exists or is switched off). Decision: new units use immutable RELEASES. Treat the seven exemplars as legacy, not as a pattern to copy. Counting "7 publish immutable actions" in the audit therefore overstates adoption of a live feature.

### 6. Major-tag policy under immutable releases
GitHub's current guidance ([using immutable releases and tags](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/using-immutable-releases-and-tags-to-manage-your-actions-releases)): with immutable releases on, create a GitHub release only for fixed tags such as `v1.0.0`; "If you want to be able to update the Git tag of a release later, do not create a release on GitHub"; "For a major version, update the tag to point to the Git ref of the latest related minor version or patch version"; move with `git tag -f TAG-NAME` and `git push -f --tags`. The release-and-maintain page adds: "If you enable immutable releases for your repository, you cannot use this action [build-and-tag-action] to force push tags tied to releases" ([page](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/release-and-maintain-actions)).

Consequences (decision):
- `v1.2.3`: GitHub release, immutable, never moved.
- `v1`: plain tag, no release, force-moved by the release workflow to the SHA of the newest `v1.x.y`. It is mutable by design: a moved tag cannot be an immutable release; a consumer who needs immutability pins the full SHA or the full `vX.Y.Z` (pin policy: gha-pin-or-lock; not decided here).
- Never create a GitHub release named `v1`: it would lock `v1` and every later `git push --force` fails.
- Do not publish a `vMAJOR.MINOR` tag unless a consumer asks; each floating tag is one more mover.
- Exemplars: harden-runner moves the major via a release-event workflow behind an environment `releaseNewActionVersion` with required approvers (`gh-harden-runner/.github/workflows/release.yml:20-60`, uses `step-security/publish-action` with an `rc` canary first); release-please-action deletes and re-pushes `vMAJOR` and `vMAJOR.MINOR` after `release_created` (`gh-release-please-action/.github/workflows/release-please.yaml:60-76`); checkout's mover is a manual `workflow_dispatch` whose `options:` list is `v5 v4 v3 v2` while checkout is on v7, and which interpolates `${{ github.event.inputs.* }}` straight into `run:` (`gh-checkout/.github/workflows/update-main-version.yml`) — an injection and staleness smell, do not copy. setup-uv publishes no floating major at all (README pins SHAs; [github-exemplars §4](../ci-audit/github-exemplars.md)): the zero-mover option is valid when the consumer population pins SHAs.
- Fleet state: `ocx-sh/conventions` has 17 tags `v0.1.0` to `v0.3.7`, no major tag, consumers pin untagged commits ([fleet-github-posture.md:167](../ci-audit/fleet-github-posture.md)); only `website` verifies a release tag is on `main` (`fleet-github-posture.md:141`). Decision for the fleet unit: tag `vX.Y.Z` releases, add `vMAJOR` only once MAJOR >= 1; at `0.x` (this fleet) no floating tag: every `0.x` minor may break.

### 7. Release workflow shape (decision, from setup-uv `release.yml` plus GitHub docs)
setup-uv (`gh-setup-uv/.github/workflows/release.yml`, HEAD 2026-12-05): `permissions: {}` at workflow level; `workflow_dispatch` with a typed `version` input; job `validate-release` (`contents: write`) rejects a version not matching `^[0-9]+\.[0-9]+\.[0-9]+(-[a-zA-Z0-9.]+)?$`, runs `gh release view "$TAG" --json isDraft,targetCommitish`, fails unless `isDraft` is true and `targetCommitish == $GITHUB_SHA`; `release-gate` and `create-deployment` jobs bind GitHub environments (approval); the `release` job runs `gh release edit "$TAG" --draft=false`; a final job calls a reusable workflow to update docs. All inputs reach shell via `env:`.

My scratch `release.yml` (actionlint clean, zizmor low only) keeps that skeleton and adds the major-tag mover as a separate last job with the only write that needs credentials in the checkout:

```yaml
permissions: {}
jobs:
  verify:   # read-only; draft exists, is draft, targets this exact commit
  publish:  # environment: release; contents: write; gh release edit "$TAG" --draft=false
  move-major:  # needs publish; contents: write; git tag -f "v${VERSION%%.*}" "$GITHUB_SHA"; git push --force origin "refs/tags/$major"
```
Rules behind the shape:
- Dispatch on the release commit, not a free-text ref: `$GITHUB_SHA` is the thing being released; the draft's target must equal it, otherwise a draft prepared on one commit can be published from another.
- Why a draft first: an immutable release freezes tag and assets at publish; a wrong publish cannot be undone (tag name not reusable). The draft is the last mutable point.
- A draft has no tag until published; UNVERIFIED in the docs read (the immutable-releases page was silent on tag creation time). setup-uv's `targetCommitish` check is consistent with the tag being created from that target at publish time.
- Gate publish behind a GitHub environment with required reviewers (setup-uv, harden-runner both do).
- Attestation: immutable releases already produce a release attestation; for built artifacts (binaries, bundles, images) add `actions/attest` with `id-token: write` and `attestations: write` in that job only (install-action grants `attestations: write` for this, `gh-install-action/.github/workflows/release.yml:47`; slsa-generator workflows show `id-token: write # For signing`). A pure composite action has no artifact; skip it, the release attestation covers tag and commit. Verify with `gh release verify v1.2.3`.
- Test gate before release: the release workflow must require that `test.yml` finished green on `$GITHUB_SHA` (e.g. `gh run list --workflow test.yml --commit "$GITHUB_SHA" --status success --json conclusion --jq length` must be >= 1). My scratch release.yml does NOT include this check, which is a gap; setup-uv relies on branch protection and a "release-gate" instead (UNVERIFIED whether its docs workflow or ruleset enforces it).
- Tag creation guard: the fleet's 8 of 9 tag-push release workflows trust whoever pushes `v*` ([fleet-github-posture.md:141](../ci-audit/fleet-github-posture.md)); a dispatch-plus-draft workflow with an environment avoids that. Add a tag ruleset for `v*` as well.

### 8. SemVer for an action and the breaking-change list
GitHub: "You should consider releasing a new major version whenever your changes affect compatibility", "Introduce a new major version tag (for example, `v2`) for changes that will break existing workflows"; patch releases "include necessary critical fixes and security patches" ([manage custom actions](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/manage-custom-actions)). The public interface of an action is `action.yml`: inputs, outputs, `runs`, plus runner and OS support and permissions the caller must grant.

Breaking (MAJOR):
1. new `required: true` input, or an input that becomes mandatory by behavior (a default removed). Note: required is not enforced at runtime, so a missing input becomes a silent empty string (2.2): the break is quiet.
2. removing or renaming an input or output.
3. changing an output's value format, or an input's accepted values, or a default.
4. `runs.using` bump (`node20` to `node24`): needs a newer runner ([metadata-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax) lists `node20`, `node24`). Self-hosted runner versions break.
5. dropping an OS, architecture or runner label.
6. a step now needing more `GITHUB_TOKEN` permissions or a new secret/env.
7. changed side effects (creates a cache, writes files, changes `PATH`).
Minor: new optional input with an inert default, new output, new OS support. Patch: bug fix with an identical interface. A security fix that must change behavior still ships as MAJOR if it can break callers, and the old major gets a patch if consumers need time (UNVERIFIED as docs practice, a project decision).

Reusable workflow: same list for `on.workflow_call` inputs, secrets and outputs; additionally a callee that requests more `permissions` than the caller grants fails and neither actionlint nor zizmor catches it ([gha-reusable-workflows §4](gha-reusable-workflows.md)); count a raised permission as breaking.

### 9. Deprecating an input
`inputs.<id>.deprecationMessage`: "If the input parameter is used, this `string` is logged as a warning message... notify users that the input is closing down and mention any alternatives" ([metadata-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax)). Observed: act prints nothing for it; actionlint 1.7.12 flags callers statically (2.2). Procedure: minor release adds the new input and `deprecationMessage` on the old one, keep honoring both; next MAJOR removes it. A reusable workflow has no `deprecationMessage` for `workflow_call` inputs in the docs read (UNVERIFIED that none exists); document in `description` and the changelog.

### 10. Marketplace
Marketplace needs one `action.yml` at repo root, a unique `name`, 2FA and accepted terms; publishing is "tagging it as a new release and publishing it" ([Marketplace docs](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/publish-in-github-marketplace)). Marketplace is optional for use; a public repo works without it. A Marketplace listing is a distribution choice, not a quality gate.

### 11. What consumers pin to (pointer only)
Pin policy is decided by gha-pin-or-lock (not yet written when this dive finished; cite it once it exists). Facts this dive hands over: publisher on immutable releases means `@vX.Y.Z` is non-movable but `@vMAJOR` is movable by design (6); setup-uv's README shows SHA plus `# v10.4.2` comment; a consumer cannot tell from the ref which kind it is, so a rule must say which ref kind a publisher advertises.

## Normative guidance candidates
1. Every shared action or reusable workflow has a test workflow in the same repo that calls it through a local reference. Why: untested shared units break every consumer. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -E 'uses: *[$.]/'` returns at least one hit per unit.
2. The test job runs on an OS matrix covering every OS the README claims, with `fail-fast: false`. Why: path/shell differences are per OS. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -E 'windows-|macos-'` and `grep -E 'fail-fast: *false'` in the same file.
3. Every output and behavior-changing input has an assert step that exits non-zero, with values passed via `env:`. Why: a printed value tests nothing. Verify: reading heuristic, each `outputs:` key appears in a `test`/`[ ... ]` step or `exit 1`; plant a wrong value and expect red.
4. A reusable workflow is tested from a sibling job with `uses: ./.github/workflows/<name>.yml` (or `$/...` once the linter accepts it) and a `needs`-job asserting its outputs. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -E 'uses: *(\./|\$/)\.github/workflows/'`.
5. One `all-tests-passed` job with `if: ${{ always() }}`, `needs` listing every test job, failing on `failure|cancelled|skipped`, is the only required check. Verify: `grep -E "always\(\)"` in the test file and compare its `needs` with the job list.
6. Do not treat act as test evidence for OS, permissions, `environment`, OIDC, concurrency, timeouts or GitHub-API steps; use it only for fast logic smoke. Why: it ran macOS/Windows legs on Linux and reported success (2.2). Verify: CI (the real runner) must be the gate; `grep -E '\bact\b'` in release gates returns nothing.
7. Run actionlint on callers of local units after every interface change. Why: it catches missing required and deprecated inputs that nothing at runtime enforces. Verify: `actionlint` exit 0 in CI.
8. JavaScript actions: a `check-dist` job rebuilds and fails on `git diff --exit-code dist/`. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -E 'git diff'` near `npm run build`.
9. Enable release immutability on every repository that publishes an action or reusable workflow. Why: tag and assets freeze at publish; tag name is not reusable. Verify: Settings, Releases, "Enable release immutability" (or `gh api repos/OWNER/REPO` once the field is documented; UNVERIFIED API field).
10. Releases are cut as drafts, then published by a dispatch workflow after a check that the draft is a draft and `targetCommitish == $GITHUB_SHA`. Verify: `grep -E 'targetCommitish' .github/workflows/release.yml` and `grep -E 'draft=false'`.
11. The release workflow starts with `permissions: {}`, grants `contents: write` only to the publish and major-tag jobs, uses a protected GitHub `environment` on publish, and routes every input through `env:`. Verify: zizmor 1.33.1 (`excessive-permissions`, `template-injection`) plus `grep -E '^permissions: *\{\}'`.
12. A release proceeds only if the test workflow succeeded on `$GITHUB_SHA`. Verify: release workflow calls `gh run list --workflow <test> --commit "$GITHUB_SHA" --status success` or `needs:` a `workflow_call` of the test workflow.
13. `vMAJOR` is a plain git tag with no GitHub release, moved only by the release workflow after publish; `vX.Y.Z` carries the immutable release. Why: a tag tied to an immutable release cannot move; a release named `v1` would freeze it. Verify: `gh release list --json tagName --jq '.[].tagName'` contains no tag matching `^v[0-9]+$`; `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -E 'git (tag -f|push.*--force)'` only in the release workflow.
14. No manual or free-text dispatch moves a major tag. Verify: `grep -E 'github\.event\.inputs\.[a-z_]+' ` inside any `run:` of a tag-moving workflow returns nothing.
15. Below 1.0 publish no floating major tag; at 1.0+ publish `vMAJOR` only. Verify: `git tag -l 'v[0-9]'` is empty while the highest tag is `v0.*`.
16. Do not use `actions/publish-immutable-action`. Why: roadmap closed "not planned" 2025-12-18, README "not ready for public use". Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -E 'publish-immutable-action'` returns nothing.
17. Treat as MAJOR: new required input, removed/renamed input or output, changed output format or default, `runs.using` bump, dropped OS or label, raised token permission or new secret. Verify: release PR checklist; diff `action.yml` (`git diff vPREV -- action.yml`) and, for each removed or required line, require a MAJOR bump.
18. Deprecate an input in a minor release with `deprecationMessage`, keep both honored, remove in the next MAJOR. Verify: `grep -E 'deprecationMessage' action.yml` for every input listed as removed in the changelog.
19. Attest built artifacts with `actions/attest` (job-level `id-token: write`, `attestations: write`); a pure composite action relies on the release attestation. Verify: `gh release verify vX.Y.Z` exits 0.
20. The skill refuses: releasing without a green test run on the release SHA, releasing from a non-default branch HEAD that is not the draft's target, force-moving `vX.Y.Z`, creating a release named like a major tag, and a hand-run `git push --force` of a tag.

## AI-agent angle
| Characteristic mistake | Mechanical check |
|---|---|
| Moves `v1` by hand or with `git push -f --tags` (the docs' own snippet) from a laptop | rule 13/14: grep release workflow only; ruleset blocking tag updates except by the release bot |
| Creates a GitHub release called `v1` so the tag is "official" (locks it) | `gh release list` has no `^v[0-9]+$` |
| Adds `actions/publish-immutable-action@v0.0.x` because exemplars have it | rule 16 grep |
| Treats act green as OS coverage (matrix of macos/windows runs on Linux host) | rule 6; read `runs-on` of act invocation |
| Adds a "test" that echoes output without asserting | rule 3; plant wrong value |
| Assumes `required: true` fails the step | actionlint on the caller (2.2) |
| Writes `uses: ./` without a checkout step in the test job | `grep` job contains `actions/checkout` before `uses: ./` (act and runner both fail) |
| Interpolates `${{ inputs.version }}` or `github.event.inputs.*` directly into `run:` in the release workflow | zizmor `template-injection` |
| Publishes straight from a release event with no draft check | rule 10 grep |
| Sets `runs.using: node20` by habit | check against current docs: `node24` listed ([metadata-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax)); `grep 'using: node'` |
| Marks a removed input breaking by prose only | rule 17 diff of `action.yml` |

## Contested / evolving
- `./` versus `$/`: zizmor 1.33.1 `self-repository` prefers `$/` (2 low findings in my repo); actionlint 1.7.12 rejects it (topic-map conflict 11, owner gha-action-authoring). Until settled, tests use whichever the pinned linters both accept; trend: `$/`.
- Floating major tags versus none: GitHub still recommends moving `vMAJOR`; setup-uv ships none; with immutable releases the floating tag is the only mutable surface left. Trend: SHA pins plus bot updates reduce floating-tag use (as of 2026-12; pin dive decides).
- Immutable actions (ghcr) versus immutable releases: 2025-12 shift to releases; any later revival of ghcr packages is UNVERIFIED.
- Release immutability applies to ALL releases of a repository (GoReleaser, 2026-04-26, moved off a rolling nightly tag for this reason, per search summary only, UNVERIFIED): a repo that needs a rolling release should not hold an action.
- Attestation scope for composite actions: release attestation only; no separate package signature (as of 2026-12).

## Sources
| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/immutable-releases | Immutable releases concept (primary) | 2026-12 | tag lock, name non-reuse, attestation, draft advice |
| https://blog.github.com/changelog/2025-10-28-immutable-releases-are-now-generally-available/ | GA changelog (primary) | 2025-10-28 | GA date, scope of setting |
| https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/establish-provenance-and-integrity/preventing-changes-to-your-releases | Enable immutability (primary) | 2026-12 | exact setting names, future releases only |
| https://docs.github.com/en/actions/how-tos/create-and-publish-actions/using-immutable-releases-and-tags-to-manage-your-actions-releases | Actions release management with immutable releases (primary) | 2026-12 | floating tags need no release, `git tag -f` |
| https://docs.github.com/en/actions/how-tos/create-and-publish-actions/release-and-maintain-actions | Release and maintain actions (primary) | 2026-12 | build-and-tag-action cannot force-push release tags |
| https://docs.github.com/en/actions/how-tos/create-and-publish-actions/manage-custom-actions | Manage custom actions (primary) | 2026-12 | SemVer and breaking-change guidance |
| https://docs.github.com/en/actions/how-tos/create-and-publish-actions/publish-in-github-marketplace | Marketplace publishing (primary) | 2026-12 | listing requirements |
| https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax | action.yml reference (primary) | 2026-12 | `deprecationMessage`, `node24`, required not enforced |
| https://github.com/actions/publish-immutable-action | Immutable-actions publisher README (primary) | last commit 2024-10-22 | "not ready for public use" |
| https://github.com/github/roadmap/issues/592 | Roadmap item (primary) | closed not planned 2025-12-18 | status of ghcr immutable actions |
| https://cli.github.com/manual/gh_release_verify | `gh release verify` manual (primary) | 2026-12 | verification command |
| https://nektosact.com/not_supported.html | act unsupported list (primary) | 2026-12 | what act ignores |
| https://nektosact.com/usage/index.html | act usage (primary) | 2026-12 | matrix flag, token, secrets |
| https://github.com/nektos/act | act README (primary) | 2026-12 | scope; its README excerpt has no limitation list |
| https://github.com/astral-sh/setup-uv (clone `gh-setup-uv`, `release.yml`, `test.yml`) | exemplar release and test workflows | HEAD 2026-12-05 | draft-first, SHA check, assert matrix |
| https://github.com/actions/checkout (clone `gh-checkout`, `check-dist.yml`, `update-main-version.yml`, `publish-immutable-actions.yml`) | exemplar | HEAD 2026-07-20 | check-dist, manual mover smell, legacy publish |
| https://github.com/step-security/harden-runner and https://github.com/googleapis/release-please-action (clones) | exemplar movers | 2026 | automated major-tag moves |
