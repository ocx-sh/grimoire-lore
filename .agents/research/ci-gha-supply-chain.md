---
title: "GitHub Actions supply chain: pins, locks, verification and update cadence (consolidated)"
topic: ci-gha-supply-chain
model: claude-opus-5-5
consolidates:
  - .agents/research/ci-gha-supply-chain/gha-pin-or-lock.md
  - .agents/research/ci-gha-supply-chain/gha-dependency-updates.md
  - .agents/research/ci-audit/fleet-github-posture.md (sections 0, 7, 9, 10)
  - .agents/research/ci-audit/fleet-github-shape.md (pin styles, zizmor census)
  - .agents/research/ci-audit/github-exemplars.md (pin and cooldown census)
  - .agents/research/ci-audit/catalog-inventory.md (restated pin rows)
date: 2026-12-11
rule_prefix: GHA-PIN
---

# GitHub Actions supply chain (consolidated)

## Verdict

1. **The SHA pin is the default for any team, for every owner.** Pin each remote action and reusable workflow to a 40-hex commit SHA with an exact `# vX.Y.Z` comment. This includes `actions/*`, `github/*` and your own organization. First-party has no exemption: on 2026-12-11 the current `actions/checkout`, `cache`, `upload-artifact` and `github-script` releases reported `immutable: false` ([pin-or-lock §3](ci-gha-supply-chain/gha-pin-or-lock.md)). GitHub's own pin policy also covers GitHub-authored actions ([org policy doc](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization)). CS-CI-08 R7 loses. GRADLE-CI-09 wins.
2. **The workflow lockfile is a tier that the repository owner chooses, not a default that an agent adopts.** GitHub says the lockfile ["supersedes SHA pinning"](https://docs.github.com/en/actions/reference/security/secure-use), and the pin-or-lock dive recommended adoption at SHOULD. We decide against making it the default. The agent follows the tier the repository already has (`.github/workflows/actions.lock` present or absent) and never switches tiers unless asked. We have four reasons:
   - (a) As of 2026-12-11, Scorecard's Pinned-Dependencies source and docs contain no reference to `actions.lock`. The exact-tag refs that Tier L writes therefore score as unpinned on every mutable `actions/*` release (fetched, see Dated facts).
   - (b) actionlint 1.7.12 rejects the `$/` syntax that Tier L needs for local actions.
   - (c) The lockfile leaves reusable-workflow calls unlocked ([concept page](https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles)). It also leaves images, `./` actions and published `action.yml` files unlocked ([tool README](https://raw.githubusercontent.com/github/gh-actions-lock/main/README.md), local run). Hand pins therefore stay in both tiers.
   - (d) GA dates from 2026-10-28 and the tool is v0.5.x.

   The secondhand claim that the README warns the format "may change without notice" is false. The README fetched on 2026-12-11 contains no such sentence, so this decision does not rest on it.
3. **A pin is evidence only after online verification.** Offline zizmor 1.33.1 missed `known-vulnerable-actions`, `impostor-commit` and `ref-version-mismatch` on planted fixtures. The online run caught all three ([dependency-updates §3](ci-gha-supply-chain/gha-dependency-updates.md)). Dependabot alerts skip SHA pins ([secure-use](https://docs.github.com/en/actions/reference/security/secure-use)). Online zizmor is therefore a MUST on PRs and on a weekly schedule. The pin-or-lock dive's SHOULD is overruled by the measured miss, and by a critical advisory that sat six weeks (counted from its Advisory Database entry) in two pinned publish jobs.
4. **Freshness comes from an updater, never from floating refs.** Pins do not receive safety backports. The checkout guard of 2026-07-20 reached only floating majors ([changelog](https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/)). Every repository with pins runs an updater with an explicit quarantine of 7 days. Map conflict 9 is settled: the 3-day Dependabot default since 2026-07-14 is invisible in review and absent on GHES before 3.23, and zizmor still flags it at its threshold of 7.
5. **Images and installers are part of the same rule.** Pin images by digest. Download installers from a versioned URL and check them against a sha256 committed in the repository. A checksum from the same release proves nothing: Trivy v0.69.4 was published as a regular project release with compromised credentials, so a checksum beside it matched it ([GHSA-69fq-xp46-6x23](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23)).
6. **Incident facts are settled (map conflict 10).** In the Trivy incident (2026-03, CVE-2026-33634), 76 of 77 `trivy-action` tags and all 7 `setup-trivy` tags were force-pushed. A SHA-pinned outer action can still pull a mutable inner reference. That is why published composites SHA-pin their own `uses:`.

## The ruleset

Scope: workflow files, `action.y(a)ml`, `.github/workflows/actions.lock`, `.github/dependabot.y(a)ml`, `renovate*.json`. Gate versions and zizmor configuration belong to `GHA-GATE`. The checkout minimum version under privileged triggers belongs to `GHA-SEC`. GitLab images belong to `GL-SEC`.

### GHA-PIN-01 — Pin every remote reference to a SHA with an exact version comment (MUST)

- **Rule.** In every workflow and `action.y(a)ml`, write each remote action and each reusable-workflow call as `owner/repo[/path]@<40-hex SHA> # <tag>`. The comment is the exact tag name as published: `vX.Y.Z`, or a two-part or calver tag (`v2.4`, `2026.12.9`) when that is the release tag. This applies to any owner: `actions/*`, `github/*` and your own organization included. Never write `@v4`, `@main`, `@stable`, `# v4` or `# latest`. Use block style for `uses:`, so the comment sits on the same line.
  - The only exception is a step-level `uses:` in a workflow already onboarded to `actions.lock` (GHA-PIN-03).
  - Reusable-workflow calls and the inner `uses:` of any `action.yml` you publish stay SHA-pinned in both tiers.
- **Rationale.** Tags move: 76 of 77 `trivy-action` tags were force-pushed. `actions/*` tags are mutable (`immutable: false`, as of 2026-12). The lockfile does not lock reusable calls ([concept page](https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles)), and the org policy lets their tags through. Composites "can't carry their own lockfile yet" ([tool README](https://raw.githubusercontent.com/github/gh-actions-lock/main/README.md)), and consumers may have none.
- **Verify.** The following command prints nothing in Tier S. Tested 2026-12-11 on the refuter's wrong and right twins (`scratch/refute-checks/w`, `r`) plus a twin with `# v2.4` and `# 2026.12.9` comments. It goes red on tag refs, a quoted tag ref, a reusable call on a tag, a composite's inner tag, a flow-style `[{uses: 'x/y@v1'}]`, a bare SHA, a SHA with `#v4.1.0` and no space, and a major-only `# v4`. It stays green on the right twin, on two-part and calver comments, and on `# v4.1.0-rc1`. It does not tell a floating two-part tag (`# v4.1`) from an exact one: GHA-PIN-02 catches that.

  ```sh
  git ls-files -z -- '.github/workflows/*.yml' '.github/workflows/*.yaml' '*action.yml' '*action.yaml' | xargs -0 -r grep -nE '(^[[:space:]-]*|[{,][[:space:]]*)uses:[[:space:]]*["'\'']?[^.$"'\''[:space:]]' | grep -vE 'uses:[[:space:]]*["'\'']?(docker://|[^@[:space:]"'\'']+@[0-9a-f]{40}["'\'']?[[:space:]]+#[[:space:]]*v?[0-9]+(\.[0-9A-Za-z-]+)+([[:space:]]|$))'
  ```

  `zizmor .` reports no `unpinned-uses`. In Tier L, zizmor still flags the reusable call and the composite `action.yml`, which is the check.

### GHA-PIN-02 — Resolve every SHA from the action's own repository when you write it (MUST)

- **Rule.** Take each SHA from the action's own repository at the moment you write it. Never take it from memory, a blog post or a fork. The comment names the exact tag that resolves to that SHA.
- **Rationale.** Agents cannot recall SHAs. A commit that is reachable only through the fork network runs as an impostor. GitHub says to verify the SHA "is from the action's repository and not a repository fork" ([secure-use](https://docs.github.com/en/actions/reference/security/secure-use)). Renovate `pin` updates are not age-checked ([#40288](https://github.com/renovatebot/renovate/issues/40288)). The fleet has 47 comment/SHA mismatches and 18 pins on untagged commits.
- **Verify.** `gh api repos/OWNER/REPO/commits/vX.Y.Z --jq .sha` equals the pinned SHA. With `GH_TOKEN` set, `zizmor --persona pedantic .` reports no `impostor-commit`, `ref-version-mismatch` or `stale-action-refs`. The pedantic persona is required: `stale-action-refs` is "a `--pedantic` only audit" ([zizmor audits](https://docs.zizmor.sh/audits/)), so a default run passes it vacuously.

### GHA-PIN-03 — Follow the repository's pin tier and never switch it unasked (MUST)

- **Rule.** If `.github/workflows/actions.lock` exists (Tier L):
  - Write step `uses:` as exact `vX.Y.Z`.
  - Regenerate the lockfile only with `gh actions-lock`. Never hand-edit it.
  - Never pass `--accept-moved` or `--no-narrow`.
  - Convert `./` actions that call remote actions to `$/` with `--migrate-local-actions`.
  - Gate with `gh actions-lock --verify --fail-on-warning`.
  - If the tool rewrites a SHA pin into a tag, do not revert that change by hand. v0.5.1 did so in the local run (as of 2026-12). The docs instead describe a `sha-as-ref` warning that asks you to change the line yourself. Either way, end with the tag in `uses:` and a passing `--verify`.

  If the file is absent, Tier S (GHA-PIN-01) applies. Never create a lockfile, and never remove one, unless the owner asks. Never run `gh actions-lock` against GHES.
- **Rationale.** The lockfile adds an owner and repository identity check and rejects fork commits. It detects a moved exact tag (`tag-commit-mismatch`, `ref-moved`), but a lockfile change that moves a floating ref back to an older commit "isn't detected" ([README](https://raw.githubusercontent.com/github/gh-actions-lock/main/README.md)). `--accept-moved` is "never [for] automation" ([troubleshooting](https://github.com/github/gh-actions-lock/blob/main/docs/troubleshooting.md)). GHES is unsupported (tool help, as of 2026-12). Switching tiers changes the Scorecard result and the lint stack (Verdict 2).
- **Verify.** `gh actions-lock --verify` exits 0. This command prints nothing. Tested 2026-12-11: red on `--accept-moved` in a workflow, a `Taskfile.yml`, a `taskfiles/*.yml` and `--no-narrow` in a `Makefile`; green on a plain `gh actions-lock` task.

  ```sh
  git ls-files -z -- '.github/*' 'Taskfile*' 'taskfiles/*' 'Makefile' '*.mk' 'scripts/*' | xargs -0 -r grep -nE -- '--(accept-moved|no-narrow)'
  ```

  `git log --format=%an -- .github/workflows/actions.lock` shows only bot or tool-driven commits (reading heuristic).

### GHA-PIN-04 — Pin every container image by digest (MUST)

- **Rule.** Write every image under `container:`, `services:` and `uses: docker://` as `name:tag@sha256:<64 hex>`. Keep the tag for human readers.
- **Rationale.** Neither the lockfile nor the SHA policy covers images. `gh actions-lock` only warns. zizmor's default persona did not flag `node:20`, `redis:7` or `docker://alpine:3.20`; only `--persona pedantic` did ([pin-or-lock §5](ci-gha-supply-chain/gha-pin-or-lock.md)).
- **Verify.** The following command prints nothing. It was tested and catches block and flow style. Review `${{ }}` values by hand.

  ```sh
  git ls-files -z -- '.github/workflows/*.yml' '.github/workflows/*.yaml' '*action.yml' '*action.yaml' | xargs -0 -r grep -nE '((^|[[:space:]{,-])(image|container):[[:space:]]*["'\'']?[[:alnum:]]|docker://)' | grep -vE '@sha256:[0-9a-f]{64}|\$\{\{'
  ```

  `zizmor --persona pedantic .` reports no `unpinned-images`.

### GHA-PIN-05 — Download tools from a versioned URL and verify a digest from an independent source (MUST)

- **Rule.** Download a tool only from a URL that names its version. Verify the download against a sha256 literal committed in the repository, or run `gh attestation verify` against a pinned signer identity.
- **Never:**
  - `releases/latest`
  - a branch URL
  - an unversioned `curl | sh`
  - `npx --yes` or `@latest` without a version
  - a `checksums.txt` fetched from the same release
- **Rationale.** Trivy v0.69.4 was a malicious release that a threat actor "used compromised credentials to publish". Any checksum shipped beside it matched it ([GHSA-69fq](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23)). A digest is evidence only when its source is independent of the download.
- **Verify.** Each hit of the following command shows a version in the URL, followed within 10 lines by a committed 64-hex literal or an attestation verification (reading heuristic).

  ```sh
  git ls-files -z -- '.github/*' '*action.yml' '*action.yaml' | xargs -0 -r grep -nE 'releases/latest|/latest/download|\|[[:space:]]*(sudo[[:space:]]+)?(ba|z)?sh([[:space:]]|$)|npx[[:space:]]+(--yes|-y)|@latest|checksums?\.txt'
  ```

### GHA-PIN-06 — Use `uses: ./` only for action code committed in the repository (MUST NOT)

- **Rule.** Never fetch action source at run time (`git clone`, a checkout of another repository, a download) and then execute it through `uses: ./…`.
- **Rationale.** The allowed-actions list admits local actions (`./` and `$/`) ([org policy doc](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization)). A local reference carries no ref, so the SHA-pinning policy has nothing to check; the doc is silent on this case, so treat it as inferred, not documented. Local `./` actions "are never followed or locked" by the lockfile ([tool README](https://raw.githubusercontent.com/github/gh-actions-lock/main/README.md)). Runtime-fetched code under `./` is the published [policy bypass](https://blog.yossarian.net/2025/06/11/github-actions-policies-dumb-bypass).
- **Verify.** The following command prints nothing (tested):

  ```sh
  git ls-files -z -- '.github/workflows/*.y*ml' '*action.y*ml' | xargs -0 -r grep -hoE 'uses:[[:space:]]*\./[^[:space:]"'\''@]+' | sed -E 's/^uses:[[:space:]]*\.\///' | sort -u | while read -r p; do test -n "$(git ls-files -- "$p/action.yml" "$p/action.yaml")" || echo "not committed: $p"; done
  ```

### GHA-PIN-07 — Run an updater that covers GitHub Actions in every repository with pins (MUST)

- **Rule.** Every repository with pins runs an updater that covers GitHub Actions: Dependabot `package-ecosystem: github-actions`, or Renovate with `helpers:pinGitHubActionDigestsToSemver`. Do not exclude workflow files from the updater without naming the mechanism that bumps their pins instead.
- **Rationale.** SHA and exact-tag pins never receive backports: the checkout guard of 2026-07-20 reached only floating majors. Dependabot creates no alerts for SHA-pinned actions. Without an updater a pin ages silently. In the fleet, the GHSA-5xjx hit sat only in repositories without an updater.
- **Verify.** This command finds a config:

  ```sh
  git ls-files -- '.github/dependabot.yml' '.github/dependabot.yaml' 'renovate.json' 'renovate.json5' '.github/renovate.json' '.github/renovate.json5' | head -n 1
  ```

  Then check that Actions are covered. This command prints a line. Tested 2026-12-11: no output on a Dependabot file that covers only `npm` and mentions `# github-actions later` in a comment; one line on a `package-ecosystem: "github-actions"` block.

  ```sh
  git ls-files -z -- '.github/dependabot.yml' '.github/dependabot.yaml' 'renovate.json' 'renovate.json5' '.github/renovate.json' '.github/renovate.json5' | xargs -0 -r grep -nE 'package-ecosystem:[[:space:]]*["'\'']?github-actions|pinGitHubActionDigestsToSemver'
  ```

  A Renovate config that extends a shared preset (`local>org/x`) needs a manual read of that preset.

### GHA-PIN-08 — State the update quarantine explicitly in every updater block (MUST)

- **Rule.** Every Dependabot `updates:` entry sets `cooldown: default-days:` to 7 or more. Every Renovate config that updates actions sets `minimumReleaseAge: "7 days"` with `internalChecksFilter: "strict"`. No rule with `automerge: true` sets `minimumReleaseAge` to `"0 days"` or omits it. Go below 7 only through `rules.dependabot-cooldown.config.days` in `zizmor.yml`, with a comment that gives the reason.
- **Rationale.**
  - The 3-day default is invisible in review and absent on GHES before 3.23 ([changelog](https://blog.github.com/changelog/2026-07-14-dependabot-version-updates-introduce-default-package-cooldown/)).
  - zizmor flags an omitted cooldown, and each ecosystem block separately (depA and depC fixtures).
  - Malicious releases were found within hours to about 30 h (tj-actions), so 7 days adds margin.
  - Security updates bypass the cooldown, so the delay costs nothing on fixes.
  - This is a 2026-07+ norm, not yet exemplar practice: 5 of 9 exemplars with a `dependabot.yml` set no cooldown (refute-checks census, 2026-12-11).
  - In Renovate, `0 days` means null ([config options](https://github.com/renovatebot/renovate/blob/main/docs/usage/configuration-options.md)).
- **Verify.** `zizmor .github/dependabot.yml` reports no `dependabot-cooldown`; observed 2026-12-11 with zizmor 1.33.1: `default-days: 3` exits 13, 7 and 30 report "No findings". The count of `default-days:` equals the count of `package-ecosystem:`. The following command prints nothing. Tested 2026-12-11: red on `"0 days"`, `'0 days'` (JSON5), `"0d"`, `"0 hours"` and `null`; green on `"7 days"` and `"10 days"`. A rule with `automerge: true` and no `minimumReleaseAge` at all is invisible to it (reading heuristic).

  ```sh
  git ls-files -z -- '*renovate*.json' '*renovate*.json5' | xargs -0 -r grep -nE "minimumReleaseAge[\"']?[[:space:]]*:[[:space:]]*[\"']?(0|null)([[:space:]]*(d|day|days|h|hour|hours|m|minute|minutes))?[\"']?([,}[:space:]]|$)"
  ```

### GHA-PIN-09 — Run zizmor online on every workflow PR and weekly, and fail closed (MUST)

- **Rule.** Run zizmor with a token as a required check on every PR that touches `.github/**`. Run the same command weekly on the default branch, and make a failed scheduled run notify someone. Never use `--offline`, `--no-online-audits`, `--no-exit-codes` or the action input `online-audits: false` in those jobs. Never add `|| true`, `; true`, `|| exit 0` or `continue-on-error: true`. Fail on any non-zero exit: 1 to 3 are tool errors, 11 to 14 are findings ([usage, exit codes](https://docs.zizmor.sh/usage/#exit-codes)). Also fail on any `fatal:` line. A `--format=sarif` run exits 0 on findings, so never let a SARIF run be the gate.
- **Rationale.**
  - The three audits that run only online missed every planted defect offline.
  - Online zizmor aborts on one unreachable repository ("no audit was performed"), so a run that looks clean can be an aborted run.
  - Advisories arrive after merge: GHSA-5xjx was published in the repository on 2026-10-21, entered the Advisory Database on 2026-10-30, and sat six weeks after that in the fleet.
  - Observed exit codes on planted fixtures: 14 for a high finding, 13 for a medium Dependabot finding. A gate that fails only on 1 to 3 passes every finding.
  - The docs say `ref-version-mismatch` works offline, but in 1.33.1 it fired only online. Trust the observation.
- **Verify.** This command prints nothing. It scans every file under `.github/` that mentions zizmor. Tested 2026-12-11 on a planted workflow with six evasions: all six reported, including a backslash-continued `--no-online-audits`, `continue-on-error: true`, `; true`, `|| exit 0` and `online-audits: false`. It stays green on a clean zizmor job and on `continue-on-error: true` in a file without zizmor. Read the hits by hand when the same file holds other jobs.

  ```sh
  git ls-files -z -- '.github/*' | xargs -0 -r grep -lZ zizmor | xargs -0 -r grep -nE -- '--offline|--no-online-audits|--no-exit-codes|online-audits:[[:space:]]*false|continue-on-error:[[:space:]]*true|zizmor.*(\|\||;)[[:space:]]*(true|:|exit[[:space:]]+0)'
  ```

  The zizmor job sets `GH_TOKEN` or `GITHUB_TOKEN` and is required. A workflow with `schedule:` runs it. The gate step is not a `--format=sarif` run (reading heuristic).

### GHA-PIN-10 — Delete or reject a dependency before you pin it (SHOULD)

- **Rule.** Replace an action with a `run:` step when it wraps a few shell lines or a tool the runner image already ships, for example a changed-files action replaced by `git diff --name-only "$BASE" "$HEAD"`. Never add a `uses:` of an archived repository.
- **Rationale.** Every action left in a job with secrets is a future incident search: tj-actions/changed-files reached more than 23,000 repositories ([GHSA-mrrh-fwg8-r2c3](https://github.com/advisories/GHSA-mrrh-fwg8-r2c3)).
- **Verify.** zizmor `superfluous-actions` and `archived-uses` report no findings. A PR that adds a third-party `uses:` names the `run:` step it rejected (reading heuristic).

### GHA-PIN-11 — Platform enforcement is defense in depth, not the rule (SHOULD)

- **Rule.** At org or repository level, enable "Require actions to be pinned to a full-length commit SHA" and an allow-list of owners. In Tier L also enable "Require lockfile". Mirror the allow-list in `zizmor.yml` with `rules.forbidden-uses.config.allow`. Still apply GHA-PIN-01 and GHA-PIN-06 in full.
- **Rationale.** The setting blocks unpinned remote actions at run time ([2025-08-15 changelog](https://blog.github.com/changelog/2025-08-15-github-actions-policy-now-supports-blocking-and-sha-pinning-actions/)). It lets reusable workflows run on tags, and the allow-list admits `./` and `$/` actions ([org policy doc](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization)). A setting is invisible to a file reviewer.
- **Verify.** `gh api repos/OWNER/REPO/actions/permissions --jq .sha_pinning_required` prints `true`. This command finds the allow-list:

  ```sh
  git ls-files -z -- '*zizmor.yml' '*zizmor.yaml' | xargs -0 -r grep -n 'forbidden-uses'
  ```

### GHA-PIN-12 — Respond to a compromised action with a full search and secret rotation (MUST)

- **Rule.** When an action you use, directly or transitively, is reported compromised, take these steps in order:
  1. Contain it with an org block `!owner/repo@*`.
  2. Find every use: clone each repository and run `git grep` over all branches and tags, including composites, reusable workflows read at the called SHA, `docker://` refs and the org `.github` repository.
  3. List the runs inside the advisory window.
  4. Rotate every secret, token, signing key and OIDC trust that the job could reach. Deleting logs (`gh api -X DELETE repos/O/R/actions/runs/ID/logs`) never replaces rotation.
  5. Check for persistence.
  6. Re-pin to a fixed SHA that online zizmor accepts.
- **Rationale.** GitHub code search covers only the default branch, skips files over 350 KiB, caps at 100 results, and drops vendored code ([docs](https://docs.github.com/en/search-github/github-code-search/about-github-code-search)). Both the Trivy and the tj-actions advisories direct secret rotation. Logs may already be copied.
- **Verify.** The incident record names a search method other than code search, the window, the secrets rotated, and `git log -p -- .github | grep -F <bad-sha>` printing nothing (reading heuristic). The full runbook is in [dependency-updates §11](ci-gha-supply-chain/gha-dependency-updates.md).

### GHA-PIN-13 — Gate auto-merge of updater PRs (CONSIDER)

- **Rule.** Auto-merge an updater PR only when all of these hold:
  - the author is the bot;
  - `dependabot/fetch-metadata` reports `update-type` patch or minor;
  - every dependency's owner is on an allow-list;
  - online zizmor is green;
  - no touched workflow has a publish, deploy or `id-token: write` job.

  Group minor and patch updates into one PR. Majors get their own PRs.
- **Rationale.** This is argued, not measured: a bot merge removes the only human SHA-to-SHA review ([auto-merge docs](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/automating-dependabot-with-github-actions)).
- **Verify.** The auto-merge workflow's `if:` names `dependabot[bot]` and excludes `version-update:semver-major` (reading heuristic).

### Dated facts

| Fact | Value (as of 2026-12) | URL | Source date |
|---|---|---|---|
| Workflow lockfile GA | Free, Team and Enterprise Cloud; path `.github/workflows/actions.lock`; Dependabot regenerates entries (changelog; not observed locally) | https://blog.github.com/changelog/2026-10-28-github-actions-workflow-lockfiles-are-generally-available/ | 2026-10-28 |
| Lockfile does not lock | `jobs.<id>.uses` and runner image (concept page); container images, `./` actions, composites on their own (tool README, local run) | https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles ; https://raw.githubusercontent.com/github/gh-actions-lock/main/README.md | read 2026-12-11 |
| `gh actions-lock` | tested v0.5.1; GHES unsupported; rewrote a SHA pin into a tag in the local run, while the docs describe a `sha-as-ref` warning instead; narrows partial versions in workflows; never edits action files; floating ref moved backwards "isn't detected"; README has no "may change without notice" sentence | https://raw.githubusercontent.com/github/gh-actions-lock/main/README.md | read 2026-12-11 |
| Org SHA-pin policy | includes GitHub-authored and org actions; reusable workflows may use tags; allow-list admits `./` and `$/`; page silent on SHA-pin treatment of local actions | https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization | 2025-08-15 (policy), read 2026-12-11 |
| Immutable releases GA | new releases only; existing releases stay mutable | https://blog.github.com/changelog/2025-10-28-immutable-releases-are-now-generally-available/ | 2025-10-28 |
| `actions/*` immutability | checkout v7.0.1, v6.1.0, v5.1.0, v4.3.1: false; cache, upload-artifact, github-script latest: false; setup-python v7.x: true | `gh api repos/<o>/<r>/releases` | measured 2026-12-11 |
| Scorecard Pinned-Dependencies | a tag counts as pinned only when backed by an immutable release; source and docs on `main` never mention `actions.lock` | https://raw.githubusercontent.com/ossf/scorecard/main/checks/raw/pinned_dependencies.go | fetched 2026-12-11 |
| Checkout guard backport | 2026-07-20, floating majors only; SHA, minor and patch pins excluded | https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/ | 2026-06-18 |
| Dependabot default cooldown | 3 days for version updates on github.com since 2026-07-14; GHES from 3.23; security updates immediate | https://blog.github.com/changelog/2026-07-14-dependabot-version-updates-introduce-default-package-cooldown/ | 2026-07-14 |
| Dependabot cooldown keys | `github-actions` supports `default-days`, not the SemVer-bump days | https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference | read 2026-12-11 |
| Dependabot alerts | none for SHA-pinned actions | https://docs.github.com/en/actions/reference/security/secure-use | read 2026-12-11 |
| zizmor | 1.33.1; `dependabot-cooldown` threshold 7; `unpinned-uses` blanket hash-pin since 1.20.0; lockfile-aware since 1.33.0; offline misses `known-vulnerable-actions`, `impostor-commit`, `ref-version-mismatch`; `stale-action-refs` pedantic only; exit 1 to 3 errors, 11 to 14 findings, 0 in SARIF mode | https://docs.zizmor.sh/audits/ | read 2026-12-11 |
| actionlint | 1.7.12: no pinning rule; rejects `$/` | local run | 2026-12-11 |
| Trivy compromise | 2026-03-19, CVE-2026-33634; published with compromised credentials; 76 of 77 `trivy-action` and 7 of 7 `setup-trivy` tags force-pushed; windows 3 to 12 h | https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23 | 2026-03 |
| tj-actions compromise | 2025-03-14/15, CVE-2025-30066, more than 23,000 repositories | https://github.com/advisories/GHSA-mrrh-fwg8-r2c3 | 2025-03 |
| pypi-publish advisory | GHSA-5xjx-3w67-w9x9, critical, `<= 1.14.2`, fixed 1.14.3; repository advisory published 2026-10-21, Advisory Database 2026-10-30 | https://github.com/advisories/GHSA-5xjx-3w67-w9x9 | 2026-10-21 / 2026-10-30 |
| Renovate | `0 days` equals null since 42.19.5; `pin` updates not age-checked; with the `github-tags` datasource a force-pushed tag's digest update ages from the original date (Docker Hub restarts the delay on re-push) | https://github.com/renovatebot/renovate/blob/main/docs/usage/key-concepts/minimum-release-age.md | read 2026-12-11 |
| Code search limits | default branch only; 350 KiB; 100 results | https://docs.github.com/en/search-github/github-code-search/about-github-code-search | read 2026-12-11 |

## Applied to the fleet

The fleet is read-only. Violations are findings for the owner. Citations point to `.agents/research/ci-audit/`.

| Rule | Status | Evidence |
|---|---|---|
| GHA-PIN-01 | mostly satisfied, **violated** in 3 repos | 6,701 of 6,729 external refs are SHA-pinned (`fleet-github-posture.md:24`). 28 tag refs, 17 of them in `grimoire-rs/grimoire/.github/workflows/release.yml` including `actions/attest@v4` (`fleet-github-posture.md:25,130`). At least 25 major-only comments (`fleet-github-shape.md:79`). `# v7` on create-pull-request (`fleet-github-posture.md:178`) |
| GHA-PIN-02 | **violated** | 47 `ref-version-mismatch`, 18 `stale-action-refs`, 6 `impostor-commit` (dtolnay `# stable`), 19 conventions refs on untagged commits (`fleet-github-posture.md:28,167,190,223`) |
| GHA-PIN-03 | n/a | no `actions.lock` in the fleet. Tier S is in effect, so nothing to switch |
| GHA-PIN-04 | partly **violated** | services pinned by digest (`fleet-github-shape.md:146`). 6 unpinned images (`fleet-github-posture.md:192`) |
| GHA-PIN-05 | satisfied in `conventions`, **violated** elsewhere | `conventions/.github/actions/setup/action.yml:182-198` pins `junit2otlp` by an in-repo sha256 and states why. `grim` comes from `releases/latest` with a same-release `.sha256` (`grimoire-lore/publish.yml:71`, `pages.yml:129`, `grimoire-rs/index/pages.yml:133`). Other cases: `curl \| sh` of dist and rustup, `npx --yes` publishers, `@latest` npm in `arcana/nox-ci.yml:124-146` (`fleet-github-posture.md:192`) |
| GHA-PIN-06 | satisfied as far as measured | no runtime-fetched local action reported. This rule is a new check |
| GHA-PIN-07 | **violated** | 8 of 23 core repos have no updater (`fleet-github-posture.md:27`). `grimoire/.github/dependabot.yml:9-12` excludes `release.yml` with no other bump path (`:202`) |
| GHA-PIN-08 | satisfied in Renovate presets, **violated** in Dependabot and `copier` | presets use 7 days (`fleet-github-posture.md:172`). 11 `dependabot-cooldown` hits (`:200`). `copier` rule `automerge: true` with `minimumReleaseAge: "0 days"` (`:170`) |
| GHA-PIN-09 | **violated** | `task workflows:lint` runs `--no-online-audits`, and 65% of workflow files skip lint (`fleet-github-posture.md:169`). GHSA-5xjx open about six weeks in `indexbot/release.yml:77` and `ocx-mirror-sdk/release.yml:73` (`:30-34`) |
| GHA-PIN-10 | open | 22 distinct community actions in core, including `softprops/action-gh-release` in release jobs (`fleet-github-posture.md:188`). zizmor names `gh release create` as its replacement |
| GHA-PIN-11 | **violated** | `sha_pinning_required` is set in 1 of 134 repos (`fleet-github-posture.md:26`). Org policy unreadable (403) |
| GHA-PIN-12 | new commitment | no runbook exists |
| GHA-PIN-13 | **violated** for the `copier` manager | 0-day automerge from an unprotected trust root (`fleet-github-posture.md:170,215`) |

## AI-agent failure modes

Ranked by how often the measured fleet and exemplar evidence shows each class.

1. **Recall presented as fact.** The agent writes `actions/checkout@v4` from training data, pins a SHA from memory or a fork with a plausible comment, writes `# v4`, says "first-party needs no pin", invents `zizmor --online`, or omits cooldown because "the default is 3 days now". Evidence: 234 `unpinned-uses` across 13 exemplar repos (`github-exemplars.md:119`), and 47 mismatches plus 28 tag refs in the fleet. **Check:** the GHA-PIN-01 grep, the GHA-PIN-02 `gh api` comparison, and online zizmor.
2. **Coverage illusion.** The agent believes the lockfile, the org policy, a SHA pin or the default zizmor persona covers reusable calls, images, `./` actions, transitive steps or new advisories. Evidence: 6 unpinned images were invisible to the default persona, and a critical advisory sat in pinned code. **Check:** the GHA-PIN-04 grep or `--persona pedantic`, GHA-PIN-01 over `action.yml`, and the GHA-PIN-09 schedule.
3. **Silencing the gate to get green.** The agent adds `--no-online-audits`, `--offline`, `|| true` or `continue-on-error`, passes `--accept-moved`, hand-edits `actions.lock`, or reverts the tool's SHA-to-tag rewrite. **Check:** the GHA-PIN-03 and GHA-PIN-09 greps.
4. **Convenience supply chain.** The agent adds an action for a one-liner, downloads from `releases/latest` plus the release's own checksum, uses `npx --yes`, or copies a 0-day automerge rule. **Check:** the GHA-PIN-05 grep, the GHA-PIN-08 Renovate grep, and zizmor `superfluous-actions`.
5. **Early closure of an incident.** The agent treats code search as proof of absence, or deletes logs and declares recovery. **Check:** the GHA-PIN-12 incident record.

## Open questions

### Needs an owner decision

- **Catalog rows.** Replace rust CI-02, GRADLE-CI-09, GO-REL-12, SW-GATE-23, NIX-GATE-12, PY-GATE-06 and CS-CI-08 R7 with pointers to `GHA-PIN`. This deletes R7's first-party exemption and raises PY-GATE-06 from SHOULD to MUST. Also point GRADLE-CI-12 and NIX-INP-11 at GHA-PIN-07 and GHA-PIN-08. NIX-GATE-13 (installer pin) stays and cites GHA-PIN-05.
- **Tier L as default.** Confirm Verdict 2: the published rule keeps SHA pinning as the default, against GitHub's "supersedes" wording, until Scorecard and actionlint support the lockfile.
- **Runbook placement.** Put GHA-PIN-12's runbook in `github-actions-quality-reference/supply-chain.md` or in `ci-review` references.
- **SHA pins outside privileged jobs.** Exemplars (actionlint, actions/checkout, publish-immutable-action) use tag refs everywhere. GHA-PIN-01 stays MUST for every job (Verdict 1). The owner may scope it to jobs with secrets, publish or `id-token: write` and make it SHOULD elsewhere.
- **Fleet findings to act on.** GHSA-5xjx in two release workflows, the `copier` 0-day automerge, and online zizmor.

### Deserves another research round

- **gha-pin-or-lock, Tier L in practice.** Push a scratch repository and observe Dependabot lockfile regeneration, version-comment rewrites, and the plan availability of "Require lockfile". Watch for a Scorecard or actionlint release that understands `actions.lock` or `$/`.
- **gha-lint-calibration.** Find the `zizmorcore/zizmor-action` interface and token scope for private action repositories, and the exact config for GHA-PIN-09. Settle whether the action's default SARIF upload makes its step exit 0 on findings, and how to gate on it.
- **gha-immutable-releases.** Find whether pre-existing releases can become immutable. Re-measure `actions/checkout` and widen GHA-PIN-01 to immutable tags once both zizmor and Scorecard accept them.
- **ci-agent-authoring-failures.** Measure the failure-class ranking above instead of inferring it from fleet counts.

## Sub-artifacts

- [gha-pin-or-lock.md](ci-gha-supply-chain/gha-pin-or-lock.md): SHA versus immutable tag versus lockfile. Covers what each control leaves open, the local `gh actions-lock` and zizmor experiment, images and installers, and catalog dispositions.
- [gha-dependency-updates.md](ci-gha-supply-chain/gha-dependency-updates.md): online pin verification, Dependabot and Renovate cooldown experiments, incident evidence, auto-merge, vetting, and the compromise runbook.
- `ci-gha-supply-chain/scratch/`: fixtures and raw tool output for both dives.

## Key sources

1. https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles
2. https://blog.github.com/changelog/2026-10-28-github-actions-workflow-lockfiles-are-generally-available/
3. https://raw.githubusercontent.com/github/gh-actions-lock/main/README.md
4. https://docs.github.com/en/actions/reference/security/secure-use
5. https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization
6. https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases
7. https://raw.githubusercontent.com/ossf/scorecard/main/docs/checks.md
8. https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23
9. https://github.com/advisories/GHSA-mrrh-fwg8-r2c3
10. https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/
11. https://blog.github.com/changelog/2026-07-14-dependabot-version-updates-introduce-default-package-cooldown/
12. https://docs.zizmor.sh/audits/
13. https://github.com/renovatebot/renovate/blob/main/docs/usage/key-concepts/minimum-release-age.md
14. https://docs.github.com/en/search-github/github-code-search/about-github-code-search

## Revision log

2026-12-11. Inputs: [refute-facts.md](ci-gha-supply-chain/refute-facts.md) and [refute-checks.md](ci-gha-supply-chain/refute-checks.md). Primary pages were re-fetched (gh-actions-lock README and troubleshooting, the lockfile concept page, the org policy page, the Dependabot options reference, Renovate minimum-release-age, both advisories through `gh api`). Every changed command was re-run on fixtures copied from `scratch/refute-checks/` plus new right twins. No rule ID was renumbered or retired. No rule changed severity.

### Fact lens

- **PIN-03: "tool rewrites a SHA pin into a tag": partly accepted.** Rejected the claim that the docs say the tool never rewrites `uses:`. The quoted sentence is not in the fetched troubleshooting page. "Action files are never edited" refers to `action.yml`, and the docs describe narrowing and rename rewrites in workflows. The local v0.5.1 run did rewrite `@34e1148… # v4.3.1` to `@v4.3.1` (`scratch/gha-pin-or-lock/ci.after-lock-ignore-local.yml`). Accepted that the docs describe a `sha-as-ref` warning instead. The rule now states both, says not to revert by hand, and requires a passing `--verify`. Dated-facts row updated.
- **PIN-03: "isn't detected" unsupported: rejected.** README line 123 reads: "A lockfile change that moves a floating ref (`v4`, `main`) back to an older commit in its history isn't detected". The citation now points at the README, and the rationale adds that moved exact tags are detected (`tag-commit-mismatch`, `ref-moved`).
- **PIN-06 and the org-policy row: "by design" not on the page: accepted.** Quote removed. The page says the allow-list admits `./` and `$/` actions. It is silent on SHA-pin treatment of local actions, so that is marked as inferred. The lockfile claim is now cited to the README ("never followed or locked"). The same correction applies to PIN-11. The rule stays MUST NOT on its own merit.
- **Lockfile scope row, Verdict 2(c), PIN-01 rationale: accepted.** The concept page names only reusable workflows and the runner image. Images, `./` actions and composites are now cited to the tool README (lines 108, 119, 121) and the local run.
- **PIN-02 verify: `stale-action-refs` is pedantic-only: accepted** (zizmor audits.md, `--pedantic` only). The verify now runs `zizmor --persona pedantic .` with `GH_TOKEN`.
- **Dependabot row: `default-days`-only not on the changelog: accepted.** It was confirmed in the Dependabot options reference: GitHub Actions supports default days but not SemVer-bump days. It is now a separate row with that URL.
- **GHSA-5xjx date: accepted.** `gh api` shows repository advisory `published_at` 2026-10-21 and Advisory Database `published_at` 2026-10-30. Verdict 3, PIN-09 and the dated-facts row now say "six weeks from the Advisory Database entry".
- **Trivy "official pipeline": accepted.** The advisory says "used compromised credentials to publish". Verdict 5, PIN-05 and the dated-facts row are reworded. The rule is unchanged: a same-release checksum still matched.
- **Renovate retag ageing overgeneralised: accepted.** Scoped to the `github-tags` datasource. On Docker Hub, a re-push restarts the delay (minimum-release-age.md lines 628 to 633).

### Verification lens

- **PIN-09: wrong exit codes: accepted.** Per zizmor `usage.md`, findings exit 11 to 14 and SARIF mode exits 0. The rule now fails on any non-zero exit, bans `--no-exit-codes`, and bars a SARIF run as the gate. The zizmor-action SARIF behaviour went to another research round.
- **PIN-09: grep misses 5 of 6 evasions: accepted.** The new grep is limited to files that mention zizmor. It reported all 6 on the planted `p9` and stayed silent on a clean twin and on `continue-on-error` in a file without zizmor.
- **PIN-08: Renovate grep misses `'0 days'`, `0d`, `0 hours`: accepted.** The refuter's pattern was adopted. It went red on all variants and on `null`, and green on `7 days` and `10 days`. A rule that omits `minimumReleaseAge` is noted as a reading heuristic.
- **PIN-08: "= 7" literal: accepted.** Changed to "7 or more", matching observed zizmor behaviour (3 exits 13; 7 and 30 report no findings).
- **PIN-08: exemplars without cooldown: noted, severity kept MUST.** The rule rests on the measured zizmor flag and the dated changelog, not on argument. The rationale now says it is a 2026-07+ norm.
- **PIN-01: false red on `# v2.4` and calver, flow style missed: accepted.** The rule now asks for the exact published tag name, and the grep accepts `v?N(.x)+`. Flow style is caught. Red on the `w` twin (10 lines), green on `r` and on a twin with `v2.4` and calver comments. Known limit: a floating `# v4.1` passes the grep, and GHA-PIN-02 catches it.
- **PIN-01: demote outside privileged jobs: rejected as a ruleset change.** Verdict 1 rests on measured mutable first-party releases and on the Trivy tag rewrite, which hit any job. The scoping is listed as an owner decision.
- **PIN-07: second check passes on a comment: accepted.** The grep now anchors on `package-ecosystem: github-actions` or `pinGitHubActionDigestsToSemver`. It printed nothing on `p7` and one line on the right twin. A shared Renovate preset is flagged for manual reading. The gh-release-please-action exemplar violation is noted, and the rule is unchanged.
- **PIN-03: grep scope misses Taskfile and Makefile: accepted.** The pathspec now adds `Taskfile*`, `taskfiles/*`, `Makefile`, `*.mk` and `scripts/*`. It went red on 3 planted hits and green on a clean twin.
- **PIN-04, 05, 06, 10, 11, 12, 13: no refutation.** Left unchanged apart from the PIN-05 and PIN-11 rationale fixes above.

Validation round 1 (2026-12-11). GHA-PIN-01: the version comment comes before `# zizmor: ignore`, Tier L (a `.github/workflows/actions.lock` exists) is named as an exception with a `test -f` tier selector, and a default-branch `pull_request_target` reusable call is excepted. GHA-PIN-02: moving-major comment guidance. GHA-PIN-04: the image-prefix class no longer matches `cache-image:` and skips `image: Dockerfile|./`; a Dockerfile `FROM` digest cell is added. GHA-PIN-05: a new cell for `version:` moving names, snap, brew and apt installs, and curl or wget archives without a checksum. GHA-PIN-07: `pinGitHubActionDigests` without `ToSemver` leaves no version comment. GHA-PIN-08: Dependabot `default-days` below 7 and a Renovate `minimumReleaseAge` check. GHA-PIN-12: a `${BAD_SHA:?}` guard. Each new cell was run on a planted file and its clean twin.

Validation round 2 (2026-12-11). GHA-PIN-01 accepts a component tag in the version comment (`# docker-build-push-image/v0.3.5`, 36 of 56 pins in grafana/shared-workflows; Tier S and Tier L greps), states that an allow-list of same-vendor tags is a recorded decision and not an exception (owner call, flagged), and every pathspec is the root `.github/workflows` (vendored and subtree copies are inert). GHA-PIN-03 allows `--no-narrow` only for a generator-owned file that fails on narrowing (atuin, cargo-dist), names the `gh extension install github/gh-actions-lock --pin v0.5.1` install (v0.5.1 re-fetched 2026-12-11) and the `did not run: gh actions-lock` fallback, and passes the `verify/v0.5.1` component tag. GHA-PIN-04's Dockerfile cell reads only the Dockerfile an `action.yml` `runs.image` names (rust 107 of 204 lines were product images). GHA-PIN-06's check reads a `path:` checkout: this repository is a SHOULD line, another repository a MUST line (changed-files, airflow, grafana). New GHA-PIN-14 (SHOULD): pin the toolchain in a job that signs, attests or publishes (`toolchain: stable`, `check-latest: true`, a `^` range; zoxide, yq). GHA-PIN-12's `BAD_SHA` guard prints `did not run:` instead of exiting the shell.

Validation round 3, fixer gha (2026-12-11). GHA-PIN-05 cell drops comment lines and issue forms, adds process substitution, raw branch URLs and saved mutable-tag downloads, and states the own-installer-test and exact-npm answers; GHA-PIN-01 and 02: a bare-major comment is SHOULD (angular, 132 lines), an untagged repository pins `# <branch> <date>`, a mirror of a blocked action is dropped; GHA-PIN-03 the Gate runs `gh actions-lock --verify` (step 9; aiohttp lockfile omitted the release workflow); GHA-PIN-08 cells for hours and sub-7-day ages, missing `internalChecksFilter` and shared presets.
