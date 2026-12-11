---
title: Supply Chain, Pins and Updaters
summary: The GHA-PIN rows for SHA pins on every owner, the lockfile tier, image and installer pins, local actions, updaters and quarantine, online zizmor, platform enforcement, compromise response and auto-merge
---

# Supply Chain, Pins and Updaters

Owns what a workflow may pull in and how that stays fresh and verified: pins on remote actions and reusable-workflow calls, the lockfile tier, image and installer verification, `./` actions, updaters, update quarantine, online zizmor, platform pin enforcement, compromise response and auto-merge of updater PRs. Gate versions and zizmor configuration are the GHA-GATE rows. The checkout minimum version under privileged triggers is the GHA-SEC rows. Pinning a GitLab image is the GL-SEC rows.

Contents: [Dates and Versions](#dates-and-versions) · [Source Lists](#source-lists) ·
[Pin Remote References](#pin-remote-references) · [Updaters and Quarantine](#updaters-and-quarantine) ·
[Verify and Respond](#verify-and-respond) · [Wrong and Right](#wrong-and-right) ·
[What Agents Get Wrong Here](#what-agents-get-wrong-here)

## Dates and Versions

Read 2026-12-11. Re-check a row when zizmor, the lockfile tool, Dependabot or Renovate ships a release, or after 90 days. `[GHA-Fnn]` ids are rows of [references/facts.md](references/facts.md). Cells marked `see block` were run on 2026-12-11 against a planted file and its clean twin, under GNU tools, busybox and mawk. Online and API cells need a token and were not run. IDs GHA-PIN-01 to GHA-PIN-13 are all shipped, with no gap.

Two tiers exist. **Tier S** is the default: every `uses:` is a SHA pin (GHA-PIN-01). **Tier L** is the repository owner's choice: `.github/workflows/actions.lock` exists and step `uses:` is an exact `vX.Y.Z` (GHA-PIN-03). The tier is a repository fact the agent reads, never one it picks.

| Fact | Value (as of 2026-12) | Source and source date | Rows |
|---|---|---|---|
| First-party immutability | `actions/checkout` v7.0.1, v6.1.0, v5.1.0 and v4.3.1, and the latest `cache`, `upload-artifact` and `github-script`, report `immutable: false`. `setup-python` v7.x reports `true`. Current first-party majors are in [GHA-F42] | `gh api repos/OWNER/REPO/releases`, measured 2026-12-11 | 01 |
| Workflow lockfile | GA 2026-10-28 [GHA-F21]. Path `.github/workflows/actions.lock`. Tool `gh actions-lock`, tested v0.5.1, GHES unsupported. It does not lock `jobs.<id>.uses` reusable calls, the runner image, container images, `./` actions or composites on their own. It narrows partial versions in workflows and never edits `action.yml`. A floating ref moved back to an older commit "isn't detected". In the local run v0.5.1 rewrote a SHA pin into a tag, while the docs describe a `sha-as-ref` warning instead | [concept page](https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles), [tool README](https://raw.githubusercontent.com/github/gh-actions-lock/main/README.md), read 2026-12-11 | 01, 03 |
| Org SHA-pin policy | Covers GitHub-authored and organization actions. Reusable workflows may still use tags. The allow-list admits `./` and `$/` actions. The page is silent on how SHA pinning treats local actions | [org policy](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization), policy 2025-08-15, read 2026-12-11 | 01, 06, 11 |
| Immutable releases | GA 2025-10-28, new releases only [GHA-F23] | [changelog](https://blog.github.com/changelog/2025-10-28-immutable-releases-are-now-generally-available/) | 01 |
| Scorecard | Pinned-Dependencies counts a tag as pinned only when an immutable release backs it [GHA-F46]. Its source and docs never mention `actions.lock`, so the exact tags of Tier L score as unpinned on a mutable release | [source](https://raw.githubusercontent.com/ossf/scorecard/main/checks/raw/pinned_dependencies.go), fetched 2026-12-11 | 01, 03 |
| Checkout guard backport | 2026-07-20, floating majors only. SHA, minor and patch pins are excluded [GHA-F18] | [changelog](https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/) | 07 |
| Dependabot defaults | A 3-day cooldown for version updates on github.com since 2026-07-14 [GHA-F22], and from GHES 3.23. Security updates bypass it. `github-actions` supports `default-days`, not the SemVer-bump days. No alerts for SHA-pinned actions | [options reference](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference), [secure-use](https://docs.github.com/en/actions/reference/security/secure-use), read 2026-12-11 | 07, 08 |
| zizmor | 1.33.1 [GHA-F04]. `dependabot-cooldown` threshold 7 days [GHA-F08]. `unpinned-uses` demands a hash pin since 1.20.0 and reads the lockfile since 1.33.0. Offline runs miss `known-vulnerable-actions`, `impostor-commit` and `ref-version-mismatch`. `stale-action-refs` is pedantic only [GHA-F06]. Exit 1 to 3 are errors, 11 to 14 findings, and SARIF mode exits 0 [GHA-F05] | [audits](https://docs.zizmor.sh/audits/), [usage](https://docs.zizmor.sh/usage/#exit-codes), read 2026-12-11 | 02, 04, 08, 09 |
| actionlint | 1.7.12 has no pin rule and rejects the `$/` syntax that Tier L needs for local actions [GHA-F01] [GHA-F03] | local run, 2026-12-11 | 03 |
| Incidents | Trivy, 2026-03-19, CVE-2026-33634: published with compromised credentials, 76 of 77 `trivy-action` and 7 of 7 `setup-trivy` tags force-pushed [GHA-F24]. tj-actions, 2025-03, CVE-2025-30066, more than 23,000 repositories [GHA-F25]. pypi-publish GHSA-5xjx-3w67-w9x9, critical, fixed in 1.14.3 [GHA-F26]: repository advisory 2026-10-21, Advisory Database 2026-10-30 | the three advisories | 01, 05, 09, 10, 12 |
| Renovate | `0 days` means null since 42.19.5. `pin` updates are not age-checked. On the `github-tags` datasource a force-pushed tag keeps its original date. Docker Hub restarts the delay on a re-push | [minimum-release-age](https://github.com/renovatebot/renovate/blob/main/docs/usage/key-concepts/minimum-release-age.md) | 02, 08 |
| Code search | Default branch only, files over 350 KiB skipped, 100 results | [docs](https://docs.github.com/en/search-github/github-code-search/about-github-code-search) | 12 |

## Source Lists

A grep over an empty list prints nothing, which reads as a pass. Run the canary first. Run every block from the repository root. `REPO` is the `owner/repo` under review, and `BAD_SHA` the compromised commit in GHA-PIN-12. `CHECKS` is the checks directory of this skill, `.claude/skills/github-actions-quality-reference/checks` in a project install, `skills/github-actions-quality-reference/checks` in a catalog checkout.

```sh
CHECKS=.claude/skills/github-actions-quality-reference/checks
# canary: any output means a list is empty, so a silent block below proves nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/workflows/*.yml' ':(glob)**/.github/workflows/*.yaml' | xargs -0 -r -n 1 echo | awk 'END { if (NR == 0) print "canary: no workflow files" }'
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/action.yml' ':(glob)**/action.yaml' ':(exclude,glob)**/fixtures/**' ':(exclude,glob)**/node_modules/**' | xargs -0 -r -n 1 echo | awk 'END { if (NR == 0) print "canary: no action files (fine for a repository with no action)" }'
```

## Pin Remote References

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-PIN-01 | Pin every remote action and every reusable-workflow call to a 40-hex commit SHA with the exact release tag in a trailing comment: `owner/repo[/path]@SHA # vX.Y.Z`. The comment is the tag as published, so `v2.4` or `2026.12.9` when that is the release tag. This holds for every owner, `actions/*`, `github/*` and your own organization included, and for the inner `uses:` of every `action.yml` you publish. Write `uses:` in block style so the comment sits on its line. Never write `@v4`, `@main`, `@stable`, `# v4` or `# latest`. A local `./` or `$/` reference is not remote and needs no SHA (GHA-PIN-06 bounds `./`). Tier L exception: a step-level `uses:` is the exact `vX.Y.Z`, while reusable-workflow calls and published composites stay SHA-pinned. | Tags move: 76 of 77 `trivy-action` tags were force-pushed [GHA-F24]. First-party tags are mutable too (Dates and Versions, "First-party immutability"), so first-party has no exemption. The lockfile does not lock reusable calls. A composite cannot carry its own lockfile, and its consumers may have none. A SHA-pinned outer action can still pull a mutable inner reference. | see block GHA-PIN-01. Tier S prints nothing. `zizmor .` reports no `unpinned-uses`. Tier L still reports the reusable call and the composite, which is the check. A floating two-part comment such as `# v4.1` passes the grep, and GHA-PIN-02 catches it. | MUST |
| GHA-PIN-02 | Take each SHA from the action's own repository at the moment you write it, never from memory, a blog post, another workflow or a fork. The trailing comment names the exact tag that resolves to that SHA. | Agents cannot recall SHAs. A commit reachable only through the fork network runs as an impostor. GitHub says to verify the SHA "is from the action's repository and not a repository fork" ([secure-use](https://docs.github.com/en/actions/reference/security/secure-use)). Renovate `pin` updates are not age-checked ([#40288](https://github.com/renovatebot/renovate/issues/40288)). | Online: `gh api "repos/$ACTION_REPO/commits/$TAG" --jq .sha` prints the pinned SHA, where `ACTION_REPO` is the action's `owner/repo` and `TAG` the comment. With `GH_TOKEN` set, `zizmor --persona pedantic .` reports no `impostor-commit`, `ref-version-mismatch` or `stale-action-refs`. The pedantic persona is required: a default run passes `stale-action-refs` vacuously [GHA-F06]. | MUST |
| GHA-PIN-03 | Follow the repository's tier and never switch it unasked. If `.github/workflows/actions.lock` exists (Tier L): write step `uses:` as exact `vX.Y.Z`; regenerate the file only with `gh actions-lock`, never by hand; never pass `--accept-moved` or `--no-narrow`; convert `./` actions that call remote actions to `$/` with `--migrate-local-actions`; gate with `gh actions-lock --verify --fail-on-warning`. If the tool rewrites a SHA pin into a tag, do not revert that by hand: end with the tag in `uses:` and a passing `--verify`. If the file is absent, Tier S (GHA-PIN-01) applies. Never create or remove a lockfile unless the repository owner asks. Never run `gh actions-lock` against GHES. | The lockfile adds an owner and repository identity check and rejects fork commits. It detects a moved exact tag (`tag-commit-mismatch`, `ref-moved`) but not a floating ref moved back to an older commit. `--accept-moved` is "never [for] automation" ([troubleshooting](https://github.com/github/gh-actions-lock/blob/main/docs/troubleshooting.md)). GHES is unsupported. Switching tiers changes the Scorecard result and the lint stack (Dates and Versions). | `gh actions-lock --verify` exits 0. The flags grep in block GHA-PIN-03 prints nothing. Reading heuristic: `git log --format=%an -- .github/workflows/actions.lock` shows only bot or tool-driven authors. | MUST |
| GHA-PIN-04 | Pin every container image under `container:`, `services:` and `uses: docker://` by digest: `name:tag@sha256:` plus 64 hex characters. Keep the tag for human readers. | Neither the lockfile nor the org SHA policy covers images, and `gh actions-lock` only warns. The default zizmor persona did not flag `node:20`, `redis:7` or `docker://alpine:3.20`. Only `--persona pedantic` did. | see block GHA-PIN-04. It catches block and flow style. Read `${{ }}` values by hand. A `runs.image: Dockerfile` hit is a local build path, outside this row. `zizmor --persona pedantic .` reports no `unpinned-images`. | MUST |
| GHA-PIN-05 | Download a tool only from a URL that names its version. Verify the download against a sha256 literal committed in the repository, or run `gh attestation verify` against a pinned signer identity. Never use `releases/latest`, a branch URL, a download piped into `sh`, `npx --yes` or `@latest` without a version, or a `checksums.txt` fetched from the same release. | A checksum from the same release proves nothing. Trivy v0.69.4 was published as a regular release with compromised credentials, and the checksum beside it matched ([GHSA-69fq](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23), [GHA-F24]). A digest is evidence only when its source is independent of the download. | see block GHA-PIN-05. Each hit must show a version in the URL, followed within 10 lines by a committed 64-hex literal or an attestation check. Reading heuristic. | MUST |
| GHA-PIN-06 | Use `uses: ./` only for action code committed in the repository. Never fetch action source at run time (`git clone`, a checkout of another repository, a download) and then execute it through `uses: ./...`. | The allow-list admits local actions, and a local reference carries no ref, so the SHA policy has nothing to check. The org policy page is silent on this case, so treat that as inferred. The lockfile never follows or locks `./` actions ([tool README](https://raw.githubusercontent.com/github/gh-actions-lock/main/README.md)). Run-time fetched code under `./` is the published [policy bypass](https://blog.yossarian.net/2025/06/11/github-actions-policies-dumb-bypass). | `sh "$CHECKS"/local_actions.sh` prints nothing: every `uses: ./x` names a directory that git tracks with an `action.yml` or `action.yaml`. | MUST |

```sh
# GHA-PIN-01: any hit is a violation in Tier S
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/workflows/*.yml' ':(glob)**/.github/workflows/*.yaml' ':(glob)**/action.yml' ':(glob)**/action.yaml' ':(exclude,glob)**/fixtures/**' ':(exclude,glob)**/node_modules/**' \
  | xargs -0 -r grep -n -H -E -e '(^[[:space:]-]*|[{,][[:space:]]*)uses:[[:space:]]*["'\'']?[^.$"'\''[:space:]]' -- \
  | grep -v -E -e 'uses:[[:space:]]*["'\'']?(docker://|[^@[:space:]"'\'']+@[0-9a-f]{40}["'\'']?[[:space:]]+#[[:space:]]*v?[0-9]+(\.[0-9A-Za-z-]+)+([[:space:]]|$))'
# GHA-PIN-03: --accept-moved and --no-narrow in any workflow, task file or script. Prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/**' ':(glob)**/Taskfile*' ':(glob)**/taskfiles/**' ':(glob)**/Makefile' ':(glob)**/*.mk' ':(glob)**/scripts/**' ':(exclude,glob)**/fixtures/**' \
  | xargs -0 -r grep -n -H -E -e '--(accept-moved|no-narrow)' --
# GHA-PIN-04: image references without a sha256 digest. Prints nothing when compliant
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/workflows/*.yml' ':(glob)**/.github/workflows/*.yaml' ':(glob)**/action.yml' ':(glob)**/action.yaml' ':(exclude,glob)**/fixtures/**' ':(exclude,glob)**/node_modules/**' \
  | xargs -0 -r grep -n -H -E -e '((^|[[:space:]{,-])(image|container):[[:space:]]*["'\'']?[[:alnum:]]|docker://)' -- \
  | grep -v -E -e '@sha256:[0-9a-f]{64}|\$\{\{'
# GHA-PIN-05: installer and download smells. Each hit needs a versioned URL plus a committed digest
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/**' ':(glob)**/action.yml' ':(glob)**/action.yaml' ':(exclude,glob)**/fixtures/**' ':(exclude,glob)**/node_modules/**' \
  | xargs -0 -r grep -n -H -E -e 'releases/latest|/latest/download|\|[[:space:]]*(sudo[[:space:]]+)?(ba|z)?sh([[:space:]]|$)|npx[[:space:]]+(--yes|-y)|@latest|checksums?\.txt' --
```

## Updaters and Quarantine

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-PIN-07 | Run an updater that covers GitHub Actions in every repository with pins: Dependabot with `package-ecosystem: github-actions`, or Renovate with `helpers:pinGitHubActionDigestsToSemver`. Never exclude workflow files from the updater unless the exclusion names the mechanism that bumps those pins instead. | SHA and exact-tag pins never receive backports: the checkout guard of 2026-07-20 reached only floating majors [GHA-F18]. Dependabot raises no alerts for SHA-pinned actions. Without an updater a pin ages silently, and a critical pypi-publish advisory sat six weeks in pinned publish jobs of repositories that had none [GHA-F26]. | see block GHA-PIN-07. It must print at least one line. Silence is the finding. A Renovate config that extends a shared preset needs a manual read of that preset. | MUST |
| GHA-PIN-08 | State the quarantine in every updater block. Every Dependabot `updates:` entry sets `cooldown: default-days:` to 7 or more. Every Renovate config that updates actions sets `minimumReleaseAge: "7 days"` with `internalChecksFilter: "strict"`. No rule with `automerge: true` sets `minimumReleaseAge` to `"0 days"` or omits it. Go below 7 only through `rules.dependabot-cooldown.config.days` in `zizmor.yml`, with a comment that gives the reason. | The 3-day default [GHA-F22] is invisible in review and absent on GHES before 3.23. zizmor flags an omitted cooldown on each ecosystem block separately [GHA-F08]. Malicious releases surfaced within hours to about 30 hours (tj-actions), so 7 days adds margin, and security updates bypass the cooldown, so fixes pay no delay. This is a 2026-07 norm, not yet common practice: 5 of 9 well-run public projects with a `dependabot.yml` set none (measured 2026-12-11). In Renovate, `0 days` means null. | `zizmor .github/dependabot.yml` reports no `dependabot-cooldown` (measured with zizmor 1.33.1: `default-days: 3` exits 13, 7 and 30 report no findings). In block GHA-PIN-08 the count of `default-days:` equals the count of `package-ecosystem:`, and the Renovate grep prints nothing. A rule with `automerge: true` and no `minimumReleaseAge` at all is invisible to it: reading heuristic. | MUST |
| GHA-PIN-13 | Auto-merge an updater PR only when all of these hold: the author is the bot; `dependabot/fetch-metadata` reports `update-type` patch or minor; every dependency's owner is on an allow-list; online zizmor is green; no touched workflow has a publish, deploy or `id-token: write` job. Group minor and patch updates into one PR. Give majors their own PRs. | Argued, not measured: a bot merge removes the only human SHA-to-SHA review ([auto-merge docs](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/automating-dependabot-with-github-actions)). | Reading heuristic: the auto-merge workflow's `if:` names `dependabot[bot]` and excludes `version-update:semver-major`. | CONSIDER |

```sh
# GHA-PIN-07: prints at least one line when an updater covers Actions. Silence is the finding
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/dependabot.yml' ':(glob)**/.github/dependabot.yaml' ':(glob)**/renovate.json' ':(glob)**/renovate.json5' \
  | xargs -0 -r grep -n -H -E -e 'package-ecosystem:[[:space:]]*["'\'']?github-actions' -e 'pinGitHubActionDigestsToSemver' --
# GHA-PIN-08: Dependabot. The two counts per file must be equal
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/dependabot.yml' ':(glob)**/.github/dependabot.yaml' | xargs -0 -r grep -c -H -E -e 'package-ecosystem:' --
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/dependabot.yml' ':(glob)**/.github/dependabot.yaml' | xargs -0 -r grep -c -H -E -e 'default-days:' --
# GHA-PIN-08: Renovate. A zero or null age. Prints nothing when compliant
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*renovate*.json' ':(glob)**/*renovate*.json5' \
  | xargs -0 -r grep -n -H -E -e "minimumReleaseAge[\"']?[[:space:]]*:[[:space:]]*[\"']?(0|null)([[:space:]]*(d|day|days|h|hour|hours|m|minute|minutes))?[\"']?([,}[:space:]]|\$)" --
```

## Verify and Respond

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-PIN-09 | Run zizmor with a token as a required check on every PR that touches `.github/**`. Run the same command weekly on the default branch, and make a failed scheduled run notify someone. In those jobs never use `--offline`, `--no-online-audits`, `--no-exit-codes` or the action input `online-audits: false`, and never add `\|\| true`, `\|\| exit 0`, `; true` or `continue-on-error: true`. Fail on any non-zero exit: 1 to 3 are tool errors and 11 to 14 are findings [GHA-F05]. Also fail on any `fatal:` line. A `--format=sarif` run exits 0 on findings, so never let a SARIF run be the gate. | The three audits that run only online missed every planted defect offline [GHA-F06]. Online zizmor aborts on one unreachable repository ("no audit was performed"), so a run that looks clean can be an aborted run. Advisories arrive after merge: GHSA-5xjx reached the Advisory Database nine days after the repository advisory and sat six weeks after that in pinned jobs [GHA-F26]. A gate that fails only on exit 1 to 3 passes every finding: a high finding exited 14 and a medium Dependabot finding 13 (zizmor 1.33.1). The docs say `ref-version-mismatch` works offline, but 1.33.1 fired it only online. | see block GHA-PIN-09: the first command prints nothing, and the second lists files that mention zizmor and also hold a silencing form, which you read. Observed on a planted workflow with six evasions: all reported. A clean zizmor job and `continue-on-error: true` in a file without zizmor stay silent. Reading: the zizmor job sets `GH_TOKEN` or `GITHUB_TOKEN` and is required, a workflow with `schedule:` runs it, and the gate step is not a SARIF run. | MUST |
| GHA-PIN-10 | Replace an action with a `run:` step when it wraps a few shell lines or a tool the runner image already ships, for example a changed-files action replaced by `git diff --name-only "$BASE" "$HEAD"`. Never add a `uses:` of an archived repository. | Every action left in a job with secrets is a future incident search: tj-actions/changed-files reached more than 23,000 repositories ([GHSA-mrrh-fwg8-r2c3](https://github.com/advisories/GHSA-mrrh-fwg8-r2c3), [GHA-F25]). | `zizmor .` reports no `superfluous-actions` or `archived-uses`. Reading heuristic: a PR that adds a third-party `uses:` names the `run:` step it rejected. | SHOULD |
| GHA-PIN-11 | Enable "Require actions to be pinned to a full-length commit SHA" and an owner allow-list at organization or repository level. In Tier L also enable "Require lockfile". Mirror the allow-list in `zizmor.yml` with `rules.forbidden-uses.config.allow`. Still apply GHA-PIN-01 and GHA-PIN-06 in full. | The setting blocks unpinned remote actions at run time ([changelog 2025-08-15](https://blog.github.com/changelog/2025-08-15-github-actions-policy-now-supports-blocking-and-sha-pinning-actions/)). It lets reusable workflows run on tags, and the allow-list admits `./` and `$/` actions. A setting is invisible to a file reviewer. | `gh api "repos/$REPO/actions/permissions" --jq .sha_pinning_required` prints `true`. For the allow-list see block GHA-PIN-11. | SHOULD |
| GHA-PIN-12 | When an action you use, directly or transitively, is reported compromised, take these steps in order. (1) Contain it with an org block `!owner/repo@*`. (2) Find every use: clone each repository and run `git grep` over all branches and tags, including composites, reusable workflows read at the called SHA, `docker://` refs and the org `.github` repository. (3) List the runs inside the advisory window. (4) Rotate every secret, token, signing key and OIDC trust the job could reach. Deleting logs (`gh api -X DELETE`) never replaces rotation. (5) Check for persistence. (6) Re-pin to a fixed SHA that online zizmor accepts. | GitHub code search covers only the default branch, skips files over 350 KiB, caps at 100 results and drops vendored code. Both the Trivy and the tj-actions advisories direct secret rotation, and logs may already be copied. | Reading heuristic: the incident record names a search method other than code search, the window and the secrets rotated. Block GHA-PIN-12 prints nothing. | MUST |

```sh
# GHA-PIN-09: zizmor-specific silencing flags in any CI file. Prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/**' ':(glob)**/Taskfile*' ':(glob)**/taskfiles/**' ':(glob)**/Makefile' ':(glob)**/scripts/**' ':(exclude,glob)**/fixtures/**' \
  | xargs -0 -r grep -n -H -E -e '--(offline|no-online-audits|no-exit-codes)' -e 'online-audits:[[:space:]]*false' --
# GHA-PIN-09: files that mention zizmor and also hold a silencing form. Read each listed file
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.github/**' ':(exclude,glob)**/fixtures/**' \
  | HAS='zizmor' ALSO='continue-on-error:[[:space:]]*true|(\|\||;)[[:space:]]*(true|:|exit[[:space:]]+0)' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-PIN-11: the allow-list in the zizmor config
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/zizmor.yml' ':(glob)**/zizmor.yaml' | xargs -0 -r grep -n -H -F -e 'forbidden-uses' --
# GHA-PIN-12: the compromised SHA (in BAD_SHA) appears in no workflow history on any ref. Prints nothing
git log --all -p -- .github | grep -F -e "$BAD_SHA"
```

## Wrong and Right

Each pair is minimal. Never copy a SHA from this file: the placeholder is 40 zeros, and `gh api` supplies the real one when you write the line.

```yaml
# GHA-PIN-01, GHA-PIN-02. Wrong: a moving tag, written from memory
- uses: actions/checkout@v7
# Right: the SHA read from the action's own repository, the exact tag in the comment
# resolve: gh api repos/actions/checkout/commits/v7.0.1 --jq .sha
- uses: actions/checkout@0000000000000000000000000000000000000000 # v7.0.1

# GHA-PIN-04. Wrong: a tag that can be re-pointed
services:
  cache:
    image: redis:7
# Right: tag kept for the reader, digest for the runner
services:
  cache:
    image: redis:7@sha256:0000000000000000000000000000000000000000000000000000000000000000 # resolve the digest from the registry
```

```yaml
# GHA-PIN-05. Wrong: the installer is whatever the URL serves today
- run: curl -fsSL https://example.com/tool/install.sh | sh
# Right: a versioned URL and a digest committed in this repository
- run: |
    curl --fail --silent --show-error --location --output tool.tgz "https://example.com/tool/releases/download/v1.2.3/tool-linux-amd64.tgz"
    echo "0000000000000000000000000000000000000000000000000000000000000000  tool.tgz" | sha256sum -c -
  # the digest above is a placeholder: take it from a source independent of the download
```

```yaml
# GHA-PIN-08. Wrong: no cooldown, so the 3-day platform default applies unseen
updates:
  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"
# Right: the quarantine is in the file
updates:
  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"
    cooldown:
      default-days: 7
```

## What Agents Get Wrong Here

1. **Recall presented as fact.** Writing `actions/checkout@v4` from training data, pinning a SHA from memory or a fork under a plausible comment, writing `# v4`, saying "first-party needs no pin", inventing `zizmor --online`, or omitting a cooldown because "the default is 3 days now". Check: the GHA-PIN-01 grep, the GHA-PIN-02 `gh api` comparison and online zizmor.
2. **Coverage illusion.** Believing that the lockfile, the org policy, a SHA pin or the default zizmor persona covers reusable calls, images, `./` actions, transitive steps or new advisories. Six unpinned images stayed invisible to the default persona, and a critical advisory sat in pinned code. Check: the GHA-PIN-04 grep or `--persona pedantic`, GHA-PIN-01 over `action.yml`, and the GHA-PIN-09 schedule.
3. **Silencing the gate to get green.** Adding `--no-online-audits`, `--offline`, `|| true` or `continue-on-error`, passing `--accept-moved`, hand-editing `actions.lock`, or reverting the tool's SHA-to-tag rewrite. Check: the GHA-PIN-03 and GHA-PIN-09 greps.
4. **Convenience supply chain.** Adding an action for a one-liner, downloading from `releases/latest` plus the release's own checksum, using `npx --yes`, or copying a 0-day auto-merge rule. Check: the GHA-PIN-05 grep, the GHA-PIN-08 Renovate grep and zizmor `superfluous-actions`.
5. **Early closure of an incident.** Treating code search as proof of absence, or deleting logs and declaring recovery. Check: the GHA-PIN-12 incident record.
