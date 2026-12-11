---
title: "SHA pin, immutable tag or lockfile: the one action-reference policy as of 2026-12"
topic: GitHub Actions reference pinning (uses:, container, services, docker://, installers)
agent: gha-pin-or-lock (CI research program, wave 1, group ci-gha-supply-chain)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 20
scope: |
  Covers: what the workflow lockfile, the SHA-pinning policy, the allowed-actions list and immutable
  releases each protect and leave open; one reference policy for third-party, first-party, same-org,
  local and reusable-workflow references; image and installer pins; catalog row dispositions.
  Not covered: Dependabot/Renovate cooldown tuning (gha-dependency-updates), the checkout v7 guard
  itself (gha-privileged-triggers), runner-label pinning (gha-runner-labels), build provenance.
---

# SHA pin, immutable tag or lockfile (as of 2026-12-11)

## Contents

1. Summary
2. Findings (1 lockfile, 2 SHA policy and local actions, 3 immutable releases and first-party, 4 backports, 5 images and installers, 6 local experiment, 7 fleet evidence)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Decision: two tiers, one grain. Tier L (lockfile): commit `.github/workflows/actions.lock`, gate with `gh actions-lock --verify`, write `uses:` as exact `vX.Y.Z` tags. Tier S (no lockfile): every `uses:` a 40-hex SHA with `# vX.Y.Z`. Choose L only on github.com (Free, Team, Enterprise Cloud); GHES is unsupported by the tool.
- GitHub itself ranks the lockfile above SHA pinning: it ["supersedes SHA pinning for repositories that adopt it"](https://docs.github.com/en/actions/reference/security/secure-use). The doc says nothing about first-party exemptions.
- The lockfile does not lock reusable-workflow calls (`jobs.<id>.uses`), container images, or `./` local actions. Those stay hand-pinned (SHA, digest, avoid) in both tiers.
- The org setting "Require actions to be pinned" covers [GitHub-authored and org actions too](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization), but not local `./` and `$/` actions, and leaves reusable workflows referenceable by tag. Lint must cover those gaps.
- First-party `actions/*` get no exemption. Measured 2026-12-11: `actions/checkout` v4.3.1, v5.1.0, v6.1.0, v7.0.1 and `actions/cache`, `upload-artifact`, `github-script` latest releases report `immutable: false`. Scorecard counts a tag as pinned only when its release is immutable, so they fail.
- Immutable-release tags are an acceptable alternative pin only where the consumer verified `immutable: true` for that exact tag; it is MAY, not the default, and zizmor still reports it as unpinned.
- A published composite action must SHA-pin its own inner `uses:`. The consumer's lockfile may not exist, and the Trivy incident ran through a transitive `setup-trivy` reference.
- The comment beside a SHA is the exact release: `# v4.3.1`. Never `# v4`, never `# stable`. zizmor `ref-version-mismatch` checks it online.
- A SHA or exact-tag pin freezes out the checkout v7 guard backport (only floating majors got it). Safety fixes flow through an updater plus a stated minimum version, not through floating refs.
- Images: `image: name:tag@sha256:<digest>` for `container:`, `services:`, `docker://`. The lockfile does not touch them.
- Installers: pin the version in the URL and a sha256 literal committed in the repo from an out-of-band source; never a digest fetched beside the artifact, never `releases/latest`.
- `gh actions-lock` rewrote our SHA pin into a tag (observed v0.5.1). Under Tier L the diff is expected; do not "fix" it back.
- `gh actions-lock --verify` exits non-zero on drift; `--verify-local` is offline coverage only and does not prove provenance.
- zizmor `unpinned-uses` is blanket hash-pin by default since v1.20.0, and ignores lockfile-covered workflows. It still flagged the reusable call and the composite `action.yml` in our experiment.
- Enforcement is rare in practice: 1 of 134 fleet repos sets `sha_pinning_required`, though 99.6% of external `uses:` are SHA-pinned.

## Findings

### 1. What the workflow lockfile locks (conflict 2, settled)

Quoted from the [concept page](https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles):

- Path and format: "The lockfile is defined in a repository at `.github/workflows/actions.lock`." YAML, header comment, `version`, `workflows` map (workflow file to dependency keys), `dependencies` with `ref`, `commit`, `owner_id`, `repo_id`. "Should never be edited by hand."
- Covers: "every action your workflows depend on, including transitive dependencies".
- Not covered: "It doesn't pin calls to reusable workflows (`jobs.<job_id>.uses`)." Their dependencies are covered by the lockfile of the repository that defines the workflow. To pin the call itself, use a full SHA. Also does not control inputs, secrets or the runner image.
- Runtime: once a workflow is onboarded every dependency must be in the lockfile; the locked commit is what runs and what allowed-actions policies check; a commit that exists only in a fork or is no longer reachable from the recorded branch or tag is rejected; `owner_id` and `repo_id` confirm the repository is still the one locked.
- A same-repo reusable workflow, local actions, composite internals, Docker: the concept page is silent on Docker and local; the tool docs answer them below.

GA, plans, policy ([changelog 2026-10-28](https://blog.github.com/changelog/2026-10-28-github-actions-workflow-lockfiles-are-generally-available/), read through the fetch tool's summary, not verbatim): GA on Enterprise Cloud (incl. data residency), Team and Free; `gh actions-lock` generates `.github/workflows/actions.lock`; per-workflow onboarding; Dependabot version updates "also regenerate the matching lockfile entries" in the same PR; "Require lockfile" policy for enterprise, org and repo admins; staleness check without writing, usable in CI. Caveat quoted: "Lockfiles help protect against unexpected dependency changes, but they don't determine whether a dependency is safe." The earlier [public-preview post 2026-10-14](https://blog.github.com/changelog/2026-10-14-github-actions-workflow-lockfiles-in-public-preview/) is historical-only.

Tool facts from the [gh-actions-lock README](https://raw.githubusercontent.com/github/gh-actions-lock/main/README.md), [how-to](https://docs.github.com/en/actions/how-tos/secure-your-work/lock-workflow-dependencies) and [troubleshooting](https://github.com/github/gh-actions-lock/blob/main/docs/troubleshooting.md):

| Command | Effect |
|---|---|
| `gh extension install github/gh-actions-lock` | install (we tested v0.5.1) |
| `gh actions-lock [workflow...]` | onboard or fix, writes the lockfile |
| `gh actions-lock --verify` | CI check, same checks, no writes, checks provenance |
| `gh actions-lock --verify-local` | offline coverage check only, no provenance |
| `--no-fix` | read-only report |
| `--fail-on-warning` | warnings exit 1 for the three read-only modes |
| `--relock` | move `main` or `v4` style refs to current upstream |
| `--accept-moved` | accept rewritten history; "never use it in automation" |
| `--no-narrow` | keep partial versions (`v4`) as written |
| `--migrate-local-actions` / `--ignore-local-actions` | rewrite `./` to `$/`, or skip `./` |

Locked: direct and transitive actions; same-repo `$/` actions "under the SHA in every workflow that reaches them". Not locked: `./` actions (blocking error if they use remote actions), composite actions on their own ("can't carry their own lockfile yet"), cross-repo reusable-workflow calls ([issue 179](https://github.com/github/gh-actions-lock/issues/179)), container images ("a warning", [issue 236](https://github.com/github/gh-actions-lock/issues/236)). A lockfile change that moves a floating ref back to an older commit "isn't detected"; so use exact tags. GHES is unsupported: the tool help says "Supported targets are github.com and GitHub Enterprise Cloud with data residency (*.ghe.com). GitHub Enterprise Server (GHES) is not supported." (observed from `gh actions-lock --help`).

"Require lockfile" ([enforce doc](https://docs.github.com/en/actions/how-tos/administer/enforce-workflow-lockfiles)): "blocks runs of targeted workflows that aren't onboarded to the repository's lockfile, including workflows with no `uses:` dependencies"; a caller is blocked if a called reusable workflow "isn't onboarded in its own repository"; it is "a separate policy from Require actions to be pinned" and both may stay on; "Evaluate mode for policies is only available on GitHub Enterprise Cloud". Plan availability of the policy itself beyond that: UNVERIFIED. Dependabot ignores non-onboarded workflows' lockfile entries ([how-to](https://docs.github.com/en/actions/how-tos/secure-your-work/lock-workflow-dependencies)). The enforce page still labels the feature public preview while the changelog says GA; trust the changelog.

What the lockfile leaves unprotected: reusable-workflow calls, images, `./` actions, the safety of the dependency, and rollback of floating refs. What it adds over a SHA: `owner_id`/`repo_id` identity check, fork-commit rejection, transitive coverage.

### 2. SHA-pinning policy, allowed-actions and local actions (conflict 3, settled)

- [2025-08-15 changelog](https://blog.github.com/changelog/2025-08-15-github-actions-policy-now-supports-blocking-and-sha-pinning-actions/): "The policy will check for a full commit SHA, and any workflow that attempts to use an action that isn't pinned will fail." Blocklist entries prefixed `!` are "evaluated last".
- [Org settings doc](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization): with the setting on, "all actions must be pinned to a full-length commit SHA to be used", "This includes actions from your organization and actions authored by GitHub", and "Reusable workflows can still be referenced by tag". For the allow-list: "local actions (`./` and `$/`) and reusable workflows are allowed".
- Answer to conflict 3: NO, the SHA policy and the allowed-actions list do not constrain local `./` or `$/` actions. The 2025-06 post called this a [bypass](https://blog.yossarian.net/2025/06/11/github-actions-policies-dumb-bypass): a step can `git clone` a disallowed action, then `uses: ./path`. The current docs record it as documented behavior, not a fix.
- Consequence: the platform will not catch a tag on a reusable workflow, nor a tag inside a local composite. Lint it (section 6).

### 3. Immutable releases, Scorecard and first-party actions (conflict 4, settled)

- [GA 2025-10-28](https://blog.github.com/changelog/2025-10-28-immutable-releases-are-now-generally-available/): "Tags for new immutable releases are protected and can't be deleted or moved"; assets can't be added, modified or deleted; signed attestations; opt-in per repo or org; "Existing releases stay mutable unless you republish them". [Docs](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases): the tag is "locked to a specific commit"; tag names stay reserved even after repo recreation. The docs do not discuss action pinning; the protection is the consumer's to check.
- [Scorecard Pinned-Dependencies](https://raw.githubusercontent.com/ossf/scorecard/main/docs/checks.md): "a `uses:` reference to a tag is also treated as pinned when that tag is backed by a published immutable release". The page makes no first-party vs third-party distinction. The code path ([pinned_dependencies.go](https://raw.githubusercontent.com/ossf/scorecard/main/checks/raw/pinned_dependencies.go)) calls `IsReleaseImmutable(owner, repo, tag)` per tag and returns "not pinned" on any lookup error. It ignores SHA-looking refs for this test, local and Docker refs. The doc does not mention `curl | sh`; Dockerfile and image digest pins are covered.
- Measured on 2026-12-11 (`gh api repos/<o>/releases --jq '.[]|.tag_name,.immutable'`, raw in `scratch/gha-pin-or-lock/immutable-check.txt`): `actions/checkout` v7.0.1, v6.1.0, v5.1.0, v4.3.1: false; `actions/upload-artifact` v7.0.2, v7.0.1, v3.2.2: false; `actions/cache` v5.1.0, v6.1.0, v6.0.0: false; `actions/github-script` v9.0.0, v8, v7.1.0: false; `actions/setup-python` v7.1.0 and v7.0.0: true, v6.3.0: false; `aquasecurity/trivy-action` v0.35.0: true.
- Decision: first-party is not exempt. CS-CI-08 R7's exemption fails on evidence (most `actions/*` tags are mutable), and the platform's own pin policy includes GitHub-authored actions. GRADLE-CI-09 ("including first-party") is the correct side. Immutable tags: a consumer MAY use `vX.Y.Z` of a release verified `immutable: true` (Scorecard-clean), but must re-verify per bump, and zizmor `unpinned-uses` still flags it, so the default stays SHA.
- What immutable releases leave unprotected: mutable older releases, publishers who never enable it, repo-level compromise before the release is cut (a malicious release is immutable too), and any dependency inside the action (transitive refs).

### 4. Trivy 2026-03 and the transitive reference

[GHSA-69fq-xp46-6x23](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23): malicious Trivy v0.69.4 published 2026-03-19 (CVE-2026-33634, Critical); "76 of 77 version tags" of `trivy-action` force-pushed; all 7 `setup-trivy` tags (v0.2.0 to v0.2.6) force-pushed; advisory advises "Pin GitHub Actions to full, immutable commit SHA hashes, don't use mutable version tags" and rotating secrets. Exposure windows of about 4 to 12 hours. The advisory says of `trivy-action`: "you would get a safe trivy-action but it would get a malicious setup-trivy", i.e. a SHA-pinned outer action can still pull a mutable inner reference. The advisory does not say how `trivy-action` referenced it; we read the fixed [trivy-action v0.35.0 `action.yaml`](https://raw.githubusercontent.com/aquasecurity/trivy-action/v0.35.0/action.yaml) (line 129): `uses: aquasecurity/setup-trivy@e6c2c5e3... # equivalent to v0.2.4`, SHA-pinned, with a non-exact comment. Older tags (0.31.0, 0.33.1, 0.34.2) returned HTTP 404, so the pre-incident reference form is UNVERIFIED.

Lesson: the lockfile closes this for lockfile consumers (transitive locked); an action author cannot assume consumers have one. Publish composites with their inner `uses:` SHA-pinned.

### 5. Images and installers

- [zizmor `unpinned-images`](https://docs.zizmor.sh/audits/): flags `container.image` "not pinned by either a tag (other than latest) or SHA256"; regular findings for missing tag; pedantic findings for any tag not a digest. In our run the default persona hid all three of `container: node:20`, `services.redis.image: redis:7`, `docker://alpine:3.20`; `--persona pedantic` reported all three as High `unpinned-images` (scratch variants).
- `gh actions-lock` warned on each: "the lockfile pins action commits, not container images; pin it as alpine:3.20@sha256:..." (run log, section 6).
- Scorecard docs: "pin dependencies by hash" for Dockerfiles; multi-arch builds pin the manifest-list digest.
- Installers. The fleet `conventions` setup action holds the principle in code ([`setup/action.yml:194-197`](/home/mherwig/dev/ocx-sh/conventions/.github/actions/setup/action.yml), read-only): "Pinned here, not fetched from the release's own checksums.txt: a digest downloaded beside the artifact it describes verifies that the two arrived together, which is not the property this check is for." A checksum from the same release proves transport integrity only: an attacker who replaces the release replaces both. A digest is evidence only if its source is independent of the download: committed in the repo, or an attestation verified against a pinned identity (`gh release verify` / `gh attestation verify`, not run here).
- Scratch fixtures:

```yaml
# Wrong: mutable tag, latest, same-release checksum
container: node:20
- run: curl -fsSL https://example.org/tool/releases/latest/download/tool.tgz | tar xz
- run: |
    curl -fsSLO "$BASE/tool.tgz"; curl -fsSLO "$BASE/checksums.txt"; sha256sum -c checksums.txt
# Right
container: node:20.18.1@sha256:<64 hex>   # node 20.18.1
- run: |
    curl -fsSL -o tool.tgz "https://example.org/tool/releases/download/v1.4.2/tool_linux_amd64.tgz"
    echo "<64 hex committed in repo>  tool.tgz" | sha256sum -c -
```

### 6. Local experiment (versions: actionlint 1.7.12, zizmor 1.33.1, gh 2.105.0, gh-actions-lock v0.5.1; all on 2026-12-11)

Fixture `variant-original/`: one job with `actions/checkout@v4` (tag), `actions/checkout@<sha> # v4.3.1`, `./.github/actions/inner` (composite calling `actions/setup-node@v4`), `docker://alpine:3.20`, `container: node:20`, `services: redis:7`, plus a reusable-workflow call `slsa-framework/slsa-github-generator/...@v2.1.0`. Files are under `scratch/gha-pin-or-lock/variant-*`.

| Tool and mode | Observed |
|---|---|
| actionlint 1.7.12 | exit 0; no pinning rule at all; rejects `$/...` ("ref is missing", variant-migrated) |
| zizmor default, offline or online | `unpinned-uses` High on `checkout@v4`, `setup-node@v4` inside the composite, and the reusable call; `self-repository` Low on `./`; 5 more suppressed |
| zizmor `--persona pedantic` | adds `unpinned-images` High x3, `stale-action-refs`, `concurrency-limits` |
| zizmor online, unmerged-PR commit pinned (`actions/checkout@a06e3694...`) | `error[impostor-commit]` "uses a commit that doesn't belong to the specified org/repo"; offline: 0 hits, so online + token is required |
| zizmor, SHA `f548e57e...` (a fork's head that equals main) | no impostor finding; `ref-version-mismatch` "tag points to commit 11d5960a3267" for the `# v4` comment |
| `gh actions-lock` (no flag) | fails: "local action ... Nothing was written"; 3 container warnings |
| `gh actions-lock --ignore-local-actions` | wrote lockfile: 2 entries (`actions/checkout@v4.3.1`, `@v4.4.0`); the reusable call, composite internals, images absent. It also REWROTE the file: `checkout@v4` became `@v4.4.0`, and the SHA pin `@34e1148... # v4.3.1` became `@v4.3.1` |
| `gh actions-lock --migrate-local-actions` | `./.github/actions/inner` became `$/.github/actions/inner`; lockfile gained `actions/setup-node@v4` (the composite's inner action, `ref: 'v4'`, narrowing hint "latest: v7.2.0"); `action.yml` left unedited; reusable call still not locked |
| `--verify` / `--verify-local` clean | exit 0 ("All 1 workflow valid" / "complete lockfile coverage") |
| `--verify-local` after adding `setup-python@v5` | exit 1, "1 of 1 workflow failed: 1 not-pinned" |
| `--verify-local --fail-on-warning` | exit 1 while a local-action warning is present |
| zizmor on the lockfile-covered variant | the workflow's own `checkout` findings disappeared; the composite `action.yml` and the reusable call still flagged |

Interpretation: lockfile coverage is workflow-scoped and tag-based; hand-pins in Tier L are still needed for reusable calls and for any `action.yml` you publish. Dependabot regeneration of lockfile entries was not run (needs a pushed repo); it is taken from the [changelog](https://blog.github.com/changelog/2026-10-28-github-actions-workflow-lockfiles-are-generally-available/), UNVERIFIED locally.

### 7. Safety backports and the pin versus checkout-guard tension

[Changelog 2026-06-18](https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/): the guard was backported to "all currently supported major versions" on 2026-07-20 (moved from 07-16; v1 excluded). "Workflows pinned to a floating major tag (e.g. `actions/checkout@v4`) will automatically pick up the change." Pins to "a SHA, minor, or patch version" "aren't affected by the backport and will need to upgrade using Dependabot or through established upgrade processes." A lockfile does not change this: it locks the commit, and `ref-moved` for a floating ref "keeps the locked commit" (troubleshooting doc). So the only path for a safety fix to a pinned fleet is an updater plus a minimum version. Policy: state the minimum release in the rule text (for checkout, `>= v7.0.0` or the backported release of the used major, per gha-privileged-triggers), let the updater open the PR, and treat a pin below the minimum as a finding in workflows with privileged triggers. Dependabot security updates ignoring cooldown: UNVERIFIED (not fetched).

### 8. Fleet evidence (read-only, from [ci-audit/fleet-github-posture.md](../ci-audit/fleet-github-posture.md) section 0 and 9, not re-measured)

6701 of 6729 external `uses:` are SHA-pinned (99.6%); 28 tag refs in 3 repos; 1 of 134 repos has `sha_pinning_required`; 8 of 23 core repos have no bot; 47 comment/SHA mismatches, 2 critical-advisory hits, 18 untagged commits, 6 orphaned-branch pins; `actions/checkout` on 7 distinct refs incl. major-only comments `# v4`; 6 unpinned Docker images; unpinned `curl | sh` of `dist v0.33.0` and `sh.rustup.rs`. Verdict: pinning is solved; pin quality, version comments, and enforcement are not.

## Normative guidance candidates

Severity: MUST = block; SHOULD = warn.

1. MUST pin every `uses:` that names a remote action or reusable workflow to a 40-hex SHA with a trailing exact-release comment `# vX.Y.Z`, whatever its owner (third-party, `actions/*`, `github/*`, same-org), unless the repository is lockfile-onboarded (rule 2). Rationale: tags are mutable (Trivy: 76 of 77 tags moved); `actions/*` releases measured `immutable: false`. Verify: `git ls-files -z '.github/workflows/*' '.github/actions/*' | xargs -0 -r grep -nE '^[[:space:]-]*uses:[[:space:]]+[^./$[:space:]]' | grep -vE 'uses:[[:space:]]+(docker://[^[:space:]]*@sha256:[0-9a-f]{64}|[^@[:space:]]+@[0-9a-f]{40})([[:space:]]+#[[:space:]]+v[0-9]+\.[0-9]+\.[0-9]+.*)?$'` returns nothing; `zizmor --offline .` reports no `unpinned-uses`.
2. SHOULD adopt the lockfile where the repository is on github.com (Free, Team, Enterprise Cloud) and not GHES: commit `.github/workflows/actions.lock`, onboard every workflow, write `uses:` as exact `vX.Y.Z`, and gate with `gh actions-lock --verify --fail-on-warning` as a required check. Rationale: GitHub says it supersedes SHA pinning and adds identity and fork-commit checks. Verify: `test -f .github/workflows/actions.lock` and the CI step; `gh actions-lock --verify-local` exits 0.
3. MUST NOT write major-only or partial refs (`@v4`, `# v4`, `# stable`, `@main`) in either tier. Under Tier L use exact tags only; do not pass `--no-narrow` or `--accept-moved`. Rationale: partial refs move; a lockfile change moving a floating ref backwards "isn't detected". Verify: `git ls-files -z '.github/*' | xargs -0 -r grep -nE '(uses:.*@v[0-9]+[[:space:]]*($|#))|(#[[:space:]]*v[0-9]+[[:space:]]*$)|--(accept-moved|no-narrow)'` is empty; `zizmor --pedantic` has no `ref-version-mismatch`.
4. MUST pin every reusable-workflow call (`jobs.<id>.uses: owner/repo/.github/workflows/x.yml@...`) to a full SHA in both tiers, including when a lockfile exists. Rationale: the lockfile does not lock it and the org SHA policy lets tags through. Verify: rule 1's grep (it covers `uses:` in jobs); `zizmor` shows `unpinned-uses` on the call.
5. MUST pin the inner `uses:` of any composite action you publish (an `action.yml`) to a SHA with exact comment, even in a lockfile repo. Rationale: composites cannot carry their own lockfile; consumers may not have one (Trivy). Verify: rule 1's grep over `action.y*ml`; `zizmor` on the action directory.
6. MUST NOT use `./` local actions that themselves call remote actions in a lockfile repo; use `$/` (run `gh actions-lock --migrate-local-actions`) or inline the steps. SHOULD NOT clone or download action source into the workspace and `uses: ./` it. Rationale: the lockfile never follows `./` and the allow-list never restricts it. Verify: `git ls-files -z '.github/*' | xargs -0 -r grep -nE 'uses:[[:space:]]+\./'` empty, or each hit's `action.yml` has no remote `uses:`.
7. MUST NOT exempt first-party owners from rule 1. A tag on a release is accepted only if `gh api repos/<o>/<r>/releases/tags/<tag> --jq .immutable` prints `true` and the file says so in a comment; default remains SHA. Rationale: measured `immutable: false` on current `actions/checkout`, `cache`, `upload-artifact`, `github-script`; Scorecard counts only immutable tags. Verify: rule 1 grep; for tag exceptions run the `gh api` command named in the adjacent comment.
8. MUST pin images by digest: `container:`, `services:`, `uses: docker://` as `name:tag@sha256:<64 hex>` (tag kept for humans). Rationale: neither the lockfile nor the SHA policy covers images. Verify: `zizmor --persona pedantic .` reports no `unpinned-images`; `git ls-files -z '.github/*' | xargs -0 -r grep -nE '(image|container|docker://)[: ]+[^$[:space:]]+' | grep -vE '@sha256:[0-9a-f]{64}'` empty (review matches by hand for `${{ }}`).
9. MUST NOT download an installer or tool from `releases/latest`, a branch, or `curl | sh` without a pinned version in the URL and a sha256 literal committed in the repo (or an attestation verified against a pinned identity). A checksum fetched from the same release is not a verification. Rationale: same-release digests prove transport only. Verify: `git ls-files -z '.github/*' | xargs -0 -r grep -nE '(releases/latest|\|[[:space:]]*(sh|bash)\b|checksums?\.txt)'` empty or each hit followed within 10 lines by a literal 64-hex.
10. MUST keep a version comment that matches the pinned commit. Verify: `zizmor` online (`GH_TOKEN` set) reports no `ref-version-mismatch`; it flagged `# v4` against a SHA whose tag was `11d5960a3267`.
11. MUST run an updater on every repo with pins (`github-actions` ecosystem of Dependabot or Renovate), so safety fixes arrive as PRs; under Tier L Dependabot also regenerates lockfile entries for onboarded workflows. Rationale: a SHA or exact-tag pin never receives backports (checkout guard 2026-07-20). Verify: `test -f .github/dependabot.yml || test -f renovate.json`; `grep -n github-actions .github/dependabot.yml`.
12. MUST state a minimum version for actions whose fix is security-relevant and re-pin to it in workflows with `pull_request_target`, `workflow_run` or `issue_comment` triggers; checkout minimum per gha-privileged-triggers. Verify: reviewer compares the `# vX.Y.Z` comment to the minimum named in the rule.
13. SHOULD run zizmor online (`--gh-token` or `GH_TOKEN`) once per PR in CI so `impostor-commit` runs; offline zizmor cannot see it. Verify: the CI step passes a token; `zizmor` without it reports 0 impostor findings.
14. SHOULD enable "Require actions to be pinned to a full-length commit SHA" (org or repo) and, when all repos are onboarded, "Require lockfile"; treat both as defense in depth, not the rule, because they skip `./`, `$/` and reusable-workflow tags. Verify: `gh api repos/<o>/<r>/actions/permissions --jq .sha_pinning_required` prints `true`.
15. MUST NOT run `gh actions-lock` (any mode) in a repository on GHES; use Tier S. Verify: remote host is `github.com` or `*.ghe.com`.
16. MUST let `gh actions-lock` own `actions.lock`: never hand-edit; review lockfile diffs because moved refs are not always detected. Verify: `git log --format=%an -- .github/workflows/actions.lock` shows only bot and tool-authored commits, or the diff of every PR touching it is reviewed (named heuristic).

Catalog dispositions (pointers to the single rule `GHA-PIN`; keep a one-line language-specific example only):

| Row | Disposition |
|---|---|
| rust CI-02 | pointer; drop its restated lockfile alternative (state it once, in `GHA-PIN`); keep `# vX.Y.Z` |
| GRADLE-CI-09 | pointer; its "including first-party" is now the rule |
| GO-REL-12 | pointer; add no exception for lint and docs workflows |
| SW-GATE-23 | pointer; its lockfile alternative now also states reusable calls stay SHA (rule 4) |
| NIX-GATE-12 | pointer; NIX-GATE-13 (`install_url` pin) stays, it is an installer pin (rule 9) |
| PY-GATE-06 | pointer; raise SHOULD "third-party" to MUST all owners |
| CS-CI-08 R7 | delete the `actions/*` and `github/*` tag exemption; pointer |

## AI-agent angle

| Mistake | Smallest mechanical check |
|---|---|
| Writes `actions/checkout@v4` or `@v6` from training data | rule 1 grep; `zizmor --offline` `unpinned-uses` |
| Pins a SHA copied from memory or a fork, with an invented comment | online `zizmor` (`impostor-commit`, `ref-version-mismatch`) |
| Writes `# v4` or `# latest` beside the SHA | rule 3 grep |
| Says "first-party actions need no pin" | rule 7; `gh api ... --jq .immutable` |
| Believes the lockfile covers reusable workflows, images and `./` actions | rule 4, 6, 8; `gh actions-lock` prints the warnings |
| Hand-edits `actions.lock` or runs `--accept-moved` in CI | rule 3 and 16 greps |
| Runs `gh actions-lock` on GHES, or is surprised that SHA pins turn into tags | rule 15; read the diff |
| SHA-pins the outer action and ignores its inner `uses:` | rule 5; zizmor over the action dir |
| Pins `image: node:20`, or `curl .../latest | sh` plus the release's own `checksums.txt` | rule 8 and 9 greps; `--persona pedantic` |
| Assumes the org "SHA required" setting makes local and reusable refs safe | rule 14; section 2 quotes |

## Contested / evolving

- Lockfile vs SHA, as of 2026-12: GitHub's own [secure-use](https://docs.github.com/en/actions/reference/security/secure-use) says the lockfile "supersedes SHA pinning"; the feature is 6 weeks old (GA 2026-10-28), the tool is v0.5.x and its README warns that format and flags "may change without notice" (secondhand, from a search summary; not re-read in the README fetch). Trend: lockfile tier becomes default; Tier S remains for GHES and reusable calls. Revisit when reusable-workflow locking ships ([issue 179](https://github.com/github/gh-actions-lock/issues/179)).
- Immutable-release tags as pins: Scorecard accepts them; zizmor 1.33.1 does not; adoption by `actions/*` is partial (setup-python v7 yes, checkout no). Revisit when `actions/checkout` releases become immutable; then rule 7's `immutable: true` path widens.
- Whether `./` and `$/` should be policy-restricted: the 2025-06 post asked for it; docs now call the exemption intended. Trend: unchanged.
- Dependabot cooldown and security-update interaction: owned by gha-dependency-updates.

## Sources

| URL | What | Date | Why |
|---|---|---|---|
| https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles | lockfile concept page (primary) | 2026-12 | scope, path, format, limits |
| https://blog.github.com/changelog/2026-10-28-github-actions-workflow-lockfiles-are-generally-available/ | GA post (primary) | 2026-10-28 | plans, policy, Dependabot |
| https://blog.github.com/changelog/2026-10-14-github-actions-workflow-lockfiles-in-public-preview/ | preview post (primary) | 2026-10-14 | historical |
| https://docs.github.com/en/actions/how-tos/secure-your-work/lock-workflow-dependencies | how-to (primary) | 2026-12 | commands, local workaround |
| https://docs.github.com/en/actions/how-tos/administer/enforce-workflow-lockfiles | Require lockfile policy (primary) | 2026-12 | policy semantics |
| https://raw.githubusercontent.com/github/gh-actions-lock/main/README.md | tool README (primary) | 2026-12 | flags, locked set, limits |
| https://github.com/github/gh-actions-lock/blob/main/docs/troubleshooting.md | tool troubleshooting (primary) | 2026-12 | local-action, image, ref-moved |
| https://docs.github.com/en/actions/reference/security/secure-use | secure use reference (primary) | 2026-12 | pinning hierarchy |
| https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization | org Actions policy (primary) | 2026-12 | local, first-party, reusable |
| https://blog.github.com/changelog/2025-08-15-github-actions-policy-now-supports-blocking-and-sha-pinning-actions/ | SHA policy changelog (primary) | 2025-08-15 | enforcement text |
| https://blog.github.com/changelog/2025-10-28-immutable-releases-are-now-generally-available/ | immutable releases GA (primary) | 2025-10-28 | guarantees |
| https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases | immutable releases docs (primary) | 2026-12 | tag lock, limits |
| https://raw.githubusercontent.com/ossf/scorecard/main/docs/checks.md | Scorecard checks (primary) | 2026-12 | Pinned-Dependencies |
| https://raw.githubusercontent.com/ossf/scorecard/main/checks/raw/pinned_dependencies.go | Scorecard source (primary) | 2026-12 | immutable lookup |
| https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23 | Trivy advisory (primary) | 2026-03 | counts, CVE, remediation |
| https://raw.githubusercontent.com/aquasecurity/trivy-action/v0.35.0/action.yaml | fixed trivy-action (primary) | 2026 | inner SHA pin |
| https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/ | checkout guard (primary) | 2026-06-18 | backport scope |
| https://blog.yossarian.net/2025/06/11/github-actions-policies-dumb-bypass | local-action bypass (secondary) | 2025-06-11 | policy gap |
| https://docs.zizmor.sh/audits/ | zizmor audits (primary) | v1.33.1 era | unpinned-uses, images, impostor |
| /home/mherwig/dev/ocx-sh/conventions/.github/actions/setup/action.yml | fleet installer pin comment (local) | 2026-12 | same-release checksum |
