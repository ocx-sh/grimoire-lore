---
title: "Verifying GitHub Actions pins and keeping them fresh without admitting a same-day malicious release"
topic: gha-dependency-updates
agent: gha-dependency-updates (group ci-gha-supply-chain, wave 1)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 23
scope: >
  Covers proving that an action pin is genuine and current (zizmor online and offline audits, Dependabot and Renovate
  cooldown, grouping, auto-merge), the incident evidence (Trivy 2026-03, tj-actions 2025-03, WFX Phantom 2026-11),
  the compromised-action runbook, and the vet/delete/allow-list rule. Does not cover token permissions, privileged
  triggers, cache trust or reusable-workflow design (sibling dives), nor GitLab.
---

# Verifying GitHub Actions pins and keeping them fresh

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [A SHA pin proves nothing until the SHA is checked](#1-a-sha-pin-proves-nothing-until-the-sha-is-checked)
   2. [The zizmor audit set, with versions and offline behaviour](#2-the-zizmor-audit-set-with-versions-and-offline-behaviour)
   3. [Local experiment: planted workflow](#3-local-experiment-planted-workflow)
   4. [Local experiment: dependabot.yml variants (conflict 9)](#4-local-experiment-dependabotyml-variants-conflict-9)
   5. [Cooldown: what the 2026-07-14 default changes](#5-cooldown-what-the-2026-07-14-default-changes)
   6. [Renovate: minimumReleaseAge and its blind spots](#6-renovate-minimumreleaseage-and-its-blind-spots)
   7. [Incident evidence (conflict 10)](#7-incident-evidence-conflict-10)
   8. [Online audits: PR gate or schedule](#8-online-audits-pr-gate-or-schedule)
   9. [Grouping and auto-merge](#9-grouping-and-auto-merge)
   10. [Vetting: delete, allow-list, or pin](#10-vetting-delete-allow-list-or-pin)
   11. [Incident-response runbook](#11-incident-response-runbook)
   12. [Fleet evidence](#12-fleet-evidence)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- A full-SHA `uses:` is only a pin; whether the SHA is genuine, current and unvulnerable is a separate check that needs online lookups.
- Offline zizmor (1.33.1) missed `known-vulnerable-actions`, `impostor-commit` and `ref-version-mismatch` in the planted fixtures; online mode caught all three (section 3).
- Online zizmor fails closed: one `uses:` naming a nonexistent repo aborts every audit ("fatal: no audit was performed"). Treat that as a failure, not as clean.
- Run online audits on every PR that touches `.github/**` AND on a weekly schedule; the schedule is the only thing that catches an advisory published after merge (GHSA-5xjx-3w67-w9x9 hit two pinned fleet repos for about six weeks).
- Dependabot has applied a 3-day default cooldown to version updates since 2026-07-14 on github.com (GHES from 3.23); security updates bypass it.
- Still write an explicit `cooldown: default-days: 7` for the `github-actions` ecosystem: zizmor flags an omitted cooldown as "implicit default-days (less than 7)" and passes it only after you lower `rules.dependabot-cooldown.config.days` to 3.
- The decided minimum is 7 days; 3 days is accepted only with a documented zizmor override and only for repositories with no publish, deploy or secret-bearing job.
- Cooldown does not stop a retag: Renovate ages a digest update against the original release date, so a force-pushed tag can pass `minimumReleaseAge` immediately.
- Group `github-actions` minor and patch updates into one PR; never group or auto-merge majors.
- Auto-merge only when update type is patch or minor, the owner is on an allow-list, and the online zizmor gate is green.
- Delete a dependency rather than pin it when the work is a few lines of `run:` or a tool already on the runner image (zizmor `superfluous-actions`).
- Enforce at the org: allow-list plus "Require actions to be pinned to a full-length commit SHA" (only 1 of 134 fleet repos has it on).
- On compromise: find uses (including transitive and other repos), delete run logs via the REST endpoint, rotate every secret the job could reach, then check for persistence.
- GitHub code search misses non-default branches, files over 350 KiB, vendored/generated files and caps at 100 results; use it as a first pass, never as proof of absence.
- WFX Phantom (2026-11) was stolen-token abuse, not a compromised action; pinning was irrelevant, branch protection and token scope were not.

## Findings

### 1. A SHA pin proves nothing until the SHA is checked

- GitHub's own advice: "When selecting a SHA, you should verify it is from the action's repository and not a repository fork" ([secure-use](https://docs.github.com/en/actions/reference/security/secure-use)).
- Dependabot alerts do not cover SHA pins: "Dependabot only creates alerts for vulnerable actions that use semantic versioning and will not create alerts for actions pinned to SHA values" (same page). A SHA-pinned vulnerable action is therefore silent in the Dependabot alert UI; only a scanner that resolves SHA to version (zizmor online) sees it.
- Observed in the fleet: 6701 of 6729 external `uses:` were SHA-pinned (99.6%), yet zizmor online found 2 critical-advisory hits, 47 comment/SHA mismatches, 18 untagged commits and 6 orphaned-branch pins (`.agents/research/ci-audit/fleet-github-posture.md:24,28`).
- A moved tag only hurts tag-pinned users: for Trivy the advisory says "Pin GitHub Actions to full, immutable commit SHA hashes" and that "SHA pinning to a safe commit" avoids the setup-trivy exposure ([GHSA-69fq-xp46-6x23](https://github.com/advisories/GHSA-69fq-xp46-6x23)). The residual risk is the pin created or bumped inside the window, see section 7.

### 2. The zizmor audit set, with versions and offline behaviour

Source: [zizmor audits](https://docs.zizmor.sh/audits/), [usage](https://docs.zizmor.sh/usage/), [release notes](https://docs.zizmor.sh/release-notes/). Latest release read: 1.33.1 (the installed one). The page marks "Works offline" per audit; my observed offline behaviour differs for one (section 3).

| Audit | Since | Docs: offline? | Persona | What it detects / config |
|---|---|---|---|---|
| `impostor-commit` | 0.1.0 | no | regular | "commits within a repository Git's network that are not present on the repository itself"; 1.26.0 dropped its auto-fix; 1.33.0 lockfile-aware |
| `ref-confusion` | 0.1.0 | no | regular | symbolic refs that are ambiguous between branch and tag; fix "Switch to hash-pinned actions" |
| `ref-version-mismatch` | 1.14.0 | yes (docs) | regular; missing comment only pedantic | hash pin whose `# vX` comment does not match the pinned commit; unsafe auto-fix |
| `stale-action-refs` | 1.7.0 | no | pedantic | pinned SHA that "doesn't point to a Git tag" |
| `known-vulnerable-actions` | 0.1.0 | no | regular | GitHub Advisories match; since 1.26.0 `rules.known-vulnerable-actions.config.allow: [GHSA ids]`, none by default |
| `dependabot-cooldown` | 1.15.0 | yes | regular | missing/short cooldown; `rules.dependabot-cooldown.config.days`, default 7; 1.18.0 made 7 the default threshold; 1.28.0 "aware of GitHub's new three-day default cooldown"; 1.33.0 reads `semver-*-days` |
| `dependabot-execution` | 1.15.0 | yes | regular | `insecure-external-code-execution: allow`; fix is `deny` or omit |
| `superfluous-actions` | 1.23.0 | yes | regular | actions duplicating runner tools, e.g. `dtolnay/rust-toolchain` -> `rustup toolchain install 1.93.1`, `softprops/action-gh-release` -> `gh release create` |
| `typosquat-uses` | 1.26.0 | yes, "low confidence" offline | regular | repository reference resembling a popular one |
| `archived-uses` | 1.19.0 | yes | regular | `uses:` of archived repositories |
| `forbidden-uses` | 1.6.0 | yes | opt-in, "does nothing" by default | `rules.forbidden-uses.config.allow` or `.deny` repo patterns, e.g. `actions/*`, `github/codeql-action/*`; does not see `docker://` or impostor commits |
| `unpinned-uses` | 0.4.0 | yes | regular | default blanket `"*": hash-pin`; config `rules.unpinned-uses.config.policies` as `pattern: hash-pin` or `ref-pin` |

- Operating modes: offline (default when no `GH_TOKEN`/`GITHUB_TOKEN`/`ZIZMOR_GITHUB_TOKEN`), online, and "online sans audits" (`--no-online-audits`: fetches remote repos but skips connectivity-requiring audits) ([usage](https://docs.zizmor.sh/usage/)). The fleet's `task workflows:lint` runs `--no-online-audits`, so the three online audits run nowhere in fleet CI (`fleet-github-posture.md:169`).
- Exit codes: 0 clean, 11 informational, 12 low, 13 medium, 14 high; 1 audit error, 2 argument error, 3 no inputs ([usage](https://docs.zizmor.sh/usage/)). A CI gate must treat 1, 2 and 3 as failures too.
- A config-level allow-list exists in zizmor (`forbidden-uses`) and at GitHub (org policy, section 10).

### 3. Local experiment: planted workflow

Tools: zizmor 1.33.1, actionlint 1.7.12 (`scratch/gha-dependency-updates/versions.txt`). Fixture: `scratch/gha-dependency-updates/planted/.github/workflows/ci.yml`:

```yaml
# vulnerable range (<= 1.14.2): GHSA-5xjx-3w67-w9x9; SHA is genuine v1.14.2
- uses: pypa/gh-action-pypi-publish@dc37677b2e1c63e2034f94d8a5b11f265b73ba33 # v1.14.2
# genuine v1.14.3 SHA with a wrong comment
- uses: pypa/gh-action-pypi-publish@7245906fb61fa33a13554f9d5fb856fe61758086 # v1.14.1
- uses: actions/checkout@f548e57e544e1ff5a4c46bf1e1b8685f8e4a348a # v4.2.2   # real tag commit, see below
- uses: actions/setup-python@v5
- uses: dtolnay/rust-toolchain@stable
- uses: softprops/action-gh-release@v2
```

Commands: `zizmor --offline planted` and `zizmor --gh-token "$(gh auth token)" planted` (token from `gh auth token`; run 2026-12-11). Observed audit counts:

| Audit | `--offline` | online |
|---|---|---|
| `known-vulnerable-actions` (error) | 0 | 1 |
| `ref-version-mismatch` (warning) | 0 | 2 |
| `unpinned-uses` (error) | 3 | 3 |
| `superfluous-actions` (info) | 1 | 1 |
| `--persona=pedantic` online adds | - | `stale-action-refs` 1, `concurrency-limits`, `anonymous-definition` |

Raw: `out-planted-offline.txt`, `out-planted-online.txt`, `out-planted-pedantic.txt`, `full-planted-online.txt`.

Further observations:
- `f548e57e...` is the tip of many forks of `actions/checkout`, but `compare/main...f548e57e` returns `identical`, so it is a real tag commit and `impostor-commit` correctly stayed silent. A genuine impostor needs a commit reachable only through the fork network. I used an open fork pull-request head, `actions/checkout@4fba4c42afb21f2bb198a9da39b42fd97dc0d3e9` (`impostor/.github/workflows/ci.yml`; linted only, never run): offline reported only `artipacked`; online added `error[impostor-commit]: commit with no history in referenced repository` and a `ref-version-mismatch` (`out-impostor-online.txt`).
- Offline did NOT report `ref-version-mismatch` although the audit page marks it offline-capable; in 1.33.1 it needed the API to resolve the tag. Do not rely on the docs column.
- A nonexistent repo (`actions/chekout@v4`) makes online zizmor abort: `fatal: no audit was performed ... 'ref-confusion' audit failed ... can't access actions/chekout` (`typo/`). Offline, the same file yields only `unpinned-uses`.
- `typosquat-uses` fired offline (auditor persona) for owner typos `actoins/checkout` and `action/checkout` but not for repo-name typos `actions/checkuot`, `actions/setup-pythn` (`typo2/`). Do not count on it for repo-name typos.
- Exemplar: `~/.cache/research-lang/exemplars/ci/gh-checkout` (actions/checkout at f548e57, 2026-07-20) online and offline both gave 79 findings, 21 `unpinned-uses` (its own self-references) and 2 `dependabot-cooldown`; online added nothing because nothing there is SHA-pinned. The other `gh-*` exemplar directories named by the grounding audit were not present on disk, so only this clone was linted (UNVERIFIED for the rest).

### 4. Local experiment: dependabot.yml variants (conflict 9)

Fixtures `depA`, `depB`, `depC` (`scratch/gha-dependency-updates/depX/.github/dependabot.yml`), `zizmor --offline`:

| Variant | Content | Result |
|---|---|---|
| depA | `github-actions`, weekly, no `cooldown` | `warning[dependabot-cooldown]` "insufficient implicit default-days (less than 7)" |
| depB | `cooldown.default-days: 7` plus `groups.actions` (minor, patch) | "No findings to report" |
| depC | `default-days: 3`; second `pip` updater without cooldown and `insecure-external-code-execution: allow` | `error[dependabot-execution]` (high) + 2x `dependabot-cooldown` (3 findings) |
| depA with `zizmor.yml` `rules.dependabot-cooldown.config.days: 3` | | "No findings" (`out-dependabot-days3.txt`) |
| depC with days: 3 | | only `dependabot-execution` remains |

Settlement of conflict 9: the 3-day default does not remove the need for an explicit `cooldown`. zizmor still flags a config without `cooldown` at its default threshold of 7 days (1.33.1, observed); 1.28.0 only made it understand the 3-day default so you can accept it by lowering the threshold. The changelog also does not make the default permanent: it can be changed by GitHub, is absent on GHES before 3.23, and is invisible to a reviewer. Decided minimum: `default-days: 7` (section 5).

### 5. Cooldown: what the 2026-07-14 default changes

- Changelog 2026-07-14: Dependabot "waits until a new release has been available on its registry for at least three days before opening a version update pull request", "across all supported ecosystems on github.com", GHES from 3.23; override or opt out with `cooldown`; "Security updates still open immediately" ([changelog](https://blog.github.com/changelog/2026-07-14-dependabot-version-updates-introduce-default-package-cooldown/)).
- Options reference: `default-days` (3 when omitted); `semver-major-days`, `semver-minor-days`, `semver-patch-days` only for SemVer-aware managers, and `github-actions` supports `default-days` but not the semver options; `include`/`exclude` up to 150 items with wildcards, `exclude` wins ([options reference](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference)).
- Rationale and limits: a review of 21 incidents found malicious versions "pulled within hours"; cooldown "does little against dormant backdoors, maintainer sabotage, or a compromised build system"; the post does not address Actions or SHA pins ([GitHub blog](https://blog.github.com/security/supply-chain-security/the-case-for-a-cooldown-why-dependabot-now-waits-before-issuing-version-updates/)).
- Why 7 and not 3: detection times in section 7 are 2 h (chalk/debug on npm), 12 h (trivy-action), about 30 h (tj-actions, 2025-03-14 ~16:00 UTC to GitHub restoring clean tags 2025-03-15 22:00 UTC). 3 days covers those; 7 adds margin for an incident found over a weekend and matches zizmor's default and the fleet Renovate presets (`fleet-github-posture.md:170`). Cost: a 4-day extra delay for non-security Actions bumps; security updates are unaffected.

Correct:

```yaml
version: 2
updates:
  - package-ecosystem: github-actions
    directory: /
    schedule: { interval: weekly }
    cooldown:
      default-days: 7
    groups:
      actions-minor-patch:
        patterns: ["*"]
        update-types: [minor, patch]
```

Incorrect (zizmor `dependabot-cooldown`; relies on the invisible default):

```yaml
  - package-ecosystem: github-actions
    directory: /
    schedule: { interval: weekly }
```

Cover EVERY updater in the file: depC shows a second ecosystem without cooldown is a separate finding.

### 6. Renovate: minimumReleaseAge and its blind spots

- `minimumReleaseAge` waits per separate version, adds a `renovate/stability-days` pending status, needs a datasource with release timestamps, and `0 days` equals null since Renovate 42.19.5 ([config options source](https://github.com/renovatebot/renovate/blob/main/docs/usage/configuration-options.md)). With `automerge` it opens PRs immediately and merges only after the age passes.
- To suppress PR creation instead of only blocking the merge: `minimumReleaseAge: "7 days"` plus `prCreation: "not-pending"` and `internalChecksFilter: "strict"` (same source; if CI runs only on `pull_request`, also `internalChecksAsSuccess: true`).
- `helpers:pinGitHubActionDigests` = `packageRules: [{matchDepTypes: [action, workflow], pinDigests: true}]` ([presets-helpers](https://docs.renovatebot.com/presets-helpers/)); `helpers:pinGitHubActionDigestsToSemver` adds a regex versioning so the `# vX.Y.Z` comment is maintained.
- Blind spots, from the minimum-release-age concept page ([source](https://github.com/renovatebot/renovate/blob/main/docs/usage/key-concepts/minimum-release-age.md)): `pin` updates are not aged ("Not yet supported", renovatebot/renovate#40288). For `digest` updates, "Datasources whose timestamps reflect when the matched version was first released (such as `github-tags` for digest-pinned GitHub Actions) cannot detect re-published content. If an existing tag is force-pushed to new commits, the digest update ages against the original release date, so it may pass Minimum Release Age immediately." The page notes `github-releases` carries a creation timestamp while `github-tags` uses `committedDate`.
- Consequence: the first pin of a floating tag freezes whatever the tag resolves to now, unaged, and a retag looks old. Combine with section 8 (online `impostor-commit` and `ref-version-mismatch`) and a human check of the first pin.

### 7. Incident evidence (conflict 10)

| Date | Incident | Facts | What SHA-pinned users experienced | Source |
|---|---|---|---|---|
| 2026-03-19/23 | Trivy ecosystem, CVE-2026-33634, CVSS v4 9.4 | "76 of 77 version tags in trivy-action were force-pushed to malicious commits. All 7 setup-trivy tags (v0.2.0 through v0.2.6) were replaced." Exposure: trivy v0.69.4 about 3 h, trivy-action about 12 h (03-19 to 03-20), setup-trivy about 4 h, Docker Hub v0.69.5/6 about 10 h. Fixed: trivy-action 0.35.0, setup-trivy 0.2.6 | Advisory: pin to a safe commit; a pin that ran the then-malicious setup-trivy inside its window was still hit | [GHSA-69fq-xp46-6x23](https://github.com/advisories/GHSA-69fq-xp46-6x23) |
| 2025-03-14/15 | tj-actions/changed-files, CVE-2025-30066, over 23,000 repos | Starts about 16:00 UTC 03-14; GitHub removed the action 03-15 14:00 UTC, restored 22:00 UTC; "most" tags moved to commit `0e58ed86...`; affected <= 45.0.7, fixed 46.0.1; secrets dumped from runner memory into logs; commit forged author "renovate" | Not stated by StepSecurity; GHSA: tagged refs "are safe to use" now and "Update any workflow that pins the malicious commit SHA" | [StepSecurity](https://www.stepsecurity.io/blog/harden-runner-detection-tj-actions-changed-files-action-is-compromised), [GHSA-mrrh-fwg8-r2c3](https://github.com/advisories/GHSA-mrrh-fwg8-r2c3) |
| 2024-11 to 2025-03 | Chain behind tj-actions | leaked spotbugs PAT (2024-12-06 via `pull_request_target`), reviewdog/action-setup `v1` overwritten 2025-03-11, tj-actions tags replaced 2025-03-14 16:57 UTC | n/a | [Unit 42](https://unit42.paloaltonetworks.com/github-actions-supply-chain-attack/) |
| 2026-11-10/12 | WFX Phantom | 4,837 stolen accounts probed 61,764 repos; at least 1,800 repos ran the payload; payload reverted its commit within 12 s and deleted the run; OIDC tokens exchanged for AWS/GCP/Azure sessions | Not an action compromise; pins irrelevant; bots that bypass branch protection were the path | [Semgrep](https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/) |
| 2026-10-30 | GHSA-5xjx-3w67-w9x9 (pypi-publish, emSign CA), critical 9.3, `<= 1.14.2`, fixed 1.14.3, no CVE | a vulnerability, not a compromise | pinned `dc37677b` (v1.14.2) sat open about six weeks in two fleet repos | [GHSA](https://github.com/advisories/GHSA-5xjx-3w67-w9x9), `fleet-github-posture.md:30-34` |

Settlement of conflict 10: Trivy is **76 of 77** `trivy-action` tags plus all 7 `setup-trivy` tags, CVE-2026-33634. The "75 to 76" figure is off by at most one; v0.69.4 is the trivy binary release, not a tag count. "About 12 h" is the trivy-action window only; the other components had 3, 4 and 10 h windows. The advisory's text on which older pins were risky could not be read unambiguously, so I assert only "pins that loaded the malicious setup-trivy inside its window were hit".

### 8. Online audits: PR gate or schedule

Decision: BOTH.
- PR gate: online zizmor on any PR that changes `.github/**`, because `impostor-commit`, `ref-version-mismatch` and `known-vulnerable-actions` only work online and a new pin is the moment an impostor or wrong SHA enters.
- Scheduled (weekly, plus `workflow_dispatch`): the same command on the default branch, because advisories arrive after merge and no PR triggers the gate for an unchanged workflow. Dated example: GHSA-5xjx published 2026-10-30, found only by a manual online run (`fleet-github-posture.md:30-34,169`).
- Token: the `GITHUB_TOKEN` environment variable is enough for public actions; a private action repo needs a token that can read it. Treat exit codes 1/2/3 as failures (fail-closed), and a failed scheduled run must raise an issue or notification or it is invisible.
- Pin zizmor itself and run `actionlint` separately. The `zizmorcore/zizmor-action` interface was not verified here (UNVERIFIED).

```yaml
- run: zizmor --min-severity medium .   # token in env makes it online
  env:
    GH_TOKEN: ${{ github.token }}
```

```yaml
# incorrect: silently skips three audits in CI
- run: zizmor --no-online-audits .
```

### 9. Grouping and auto-merge

- Dependabot `groups`: `patterns`, `update-types` (`minor`/`patch`/`major`), `exclude-patterns` (wins over `patterns`), `applies-to` defaults to version updates ([options reference](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference)). One group of minor+patch keeps PR volume down; majors stay separate PRs so a breaking diff is read alone.
- Auto-merge machinery: `dependabot/fetch-metadata` outputs `update-type` (for example `version-update:semver-patch`), `gh pr merge --auto --merge "$PR_URL"`, gated by `github.event.pull_request.user.login == 'dependabot[bot]'` ([GitHub docs](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/automating-dependabot-with-github-actions)). A grouped PR mixes dependencies, so evaluate per PR, not per dependency.
- Decided auto-merge conditions (all must hold): author is the bot; update type is patch or minor; every dependency in the PR is on the owner allow-list (own org, `actions/*`, `github/*`); the cooldown has elapsed (implicit: the PR exists); required checks are green including online zizmor; the diff touches only `uses:` pin lines and their comments.
- Never auto-merge: majors; actions outside the allow-list; any PR touching a workflow with a publish, deploy or `id-token: write` job unless a human reviewed the SHA-to-SHA compare.
- Whether Dependabot rewrites the `# v1.2.3` comment on a SHA bump is UNVERIFIED here; zizmor `ref-version-mismatch` is the check either way.

### 10. Vetting: delete, allow-list, or pin

- Delete rule (decided): replace the action with a `run:` step when its job is at most about five shell lines, or when the runner image already ships the tool. zizmor `superfluous-actions` enumerates cases (`rustup toolchain install 1.93.1`, `gh release create`) ([audits](https://docs.zizmor.sh/audits/)). A changed-files filter, the tj-actions case, is `git diff --name-only "$BASE" "$HEAD"` or `gh pr diff --name-only`: no third-party code in the secret path. Each deleted action removes one entry from every future incident search.
- Allow-list at GitHub: org Settings > Actions > General, "Allow OWNER, and select non-OWNER, actions and reusable workflows", up to 1000 entries, `*` wildcards, `!` prefix to block (final precedence), and "Require actions to be pinned to a full-length commit SHA" (reusable workflows can still use tags). With lockfiles the policy checks locked SHAs, so tag entries like `actions/checkout@v6` will not match ([org doc](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization); [2025-08-15 changelog](https://blog.github.com/changelog/2025-08-15-github-actions-policy-now-supports-blocking-and-sha-pinning-actions/): "any workflow that attempts to use an action that isn't pinned will fail"). Fleet state: 1 of 134 repos enforces it (`fleet-github-posture.md:26`). A block entry `!owner/repo@*` is also the fastest containment (section 11).
- Allow-list in the lint: zizmor `forbidden-uses` allow mode, for example `rules.forbidden-uses.config.allow: ["actions/*", "github/codeql-action/*", "<own-org>/*"]` ([audits](https://docs.zizmor.sh/audits/)). Opt-in; does nothing by default.
- Vetting checklist before a new third-party action is added: (1) it cannot be a `run:` step; (2) the repo is not archived (`archived-uses`); (3) the publisher is on the allow-list or has a second maintainer; (4) the source was read, since GitHub says "always audit the source code of the action" ([secure-use](https://docs.github.com/en/actions/reference/security/secure-use)); (5) the SHA resolves to a tagged commit on the action's own repo (`impostor-commit`, `stale-action-refs`); (6) prefer a publisher with immutable releases: an immutable release's tag "is locked to a specific commit, cannot be changed, and cannot be deleted while the release exists" ([immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases)). The page does not say whether releases published before immutability was enabled are covered.

### 11. Incident-response runbook

Checklist, citable by `ci-review` as runbook GHA-IR. Scope: an action or its transitive dependency is reported compromised.

1. **Fix the window and the bad SHAs.** Read the advisory: start and end UTC, malicious commits, fixed version (Trivy per component; tj-actions 03-14 about 16:00 to 03-15 22:00 UTC).
2. **Contain.** Add org allow-list entry `!owner/repo@*` (blocks SHA pins too) and `gh workflow disable` the affected workflows.
3. **Find every use.**
   - Direct: `gh search code 'owner/repo' --owner <org> --limit 100` per spelling, then `git grep -nI -i -e 'owner/repo'` over a fresh clone of every repo, ALL branches and tags (`git grep ... $(git for-each-ref --format='%(refname)' refs/heads refs/tags)`).
   - Transitive: composite `action.yml` files and reusable workflows in your org and in others' that your repos call; read the called repo's tree at the called SHA, not its default branch.
   - Other forms: `docker://` refs, vendored copies, workflow templates, Renovate/Dependabot PR branches, the org `.github` repository.
   - GitHub code search misses ([docs](https://docs.github.com/en/search-github/github-code-search/about-github-code-search)): non-default branches ("only support searching for code on the default branch"), "files over 350 KiB", "vendored and generated code", files with "more than one line over 4096 bytes", unindexed "very large repositories", and it caps at "100 results (5 pages)". Forks and archived repos: the page is silent (UNVERIFIED), so clone them.
4. **Establish exposure.** `gh run list --workflow <file> --created '<start>..<end>'` per repo; which job ran the action; which secrets and `id-token` it could reach. Include fork and `pull_request_target` runs.
5. **Delete leaked logs** (write access; never a substitute for rotation): `gh api -X DELETE repos/OWNER/REPO/actions/runs/RUN_ID/logs` deletes all logs of a run; `DELETE .../actions/runs/RUN_ID` deletes the run ([REST](https://docs.github.com/en/rest/actions/workflow-runs); a run is deletable when completed or older than two weeks, [doc](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/delete-a-workflow-run)). Public logs may already be copied.
6. **Rotate** everything the job could read in the window: repository, environment and org secrets; long-lived PATs and deploy keys; package-registry tokens (PyPI, npm, crates, OCI); signing keys; GitHub App private keys; cloud credentials and sessions minted through OIDC (revoke sessions and review trust policies, since WFX changed AWS trust policies and Azure federated credentials). `GITHUB_TOKEN` expires with the job. Semgrep: a rotated token is "a worthless token".
7. **Look for persistence.** New or modified workflows and branches, bot commits, unexpected public repositories (Trivy: `tpcp-docs-`), gaps in run numbers (WFX), changed OIDC trust, new deploy keys, caches written in the window (delete them).
8. **Remediate.** Move to the fixed version at a SHA that online zizmor accepts, or delete the dependency (section 10); keep the org block until then.
9. **Record.** Window, repos searched and how, secrets rotated, evidence for or against exfiltration.

### 12. Fleet evidence

- 99.6% SHA-pinned, 1 of 134 enforced by GitHub, 8 of 23 core repos with no Renovate or Dependabot config (`fleet-github-posture.md:24-28`).
- `dependabot-cooldown`: 11 hits (`fleet-github-shape.md:188`); of 17 exemplar repos with `dependabot.yml`, 7 set `cooldown` (`github-exemplars.md:102`).
- Renovate presets use `minimumReleaseAge: 7 days` and `helpers:pinGitHubActionDigests`, but the `copier` manager rule sets `automerge: true` and `minimumReleaseAge: "0 days"` for conventions tags (`fleet-github-posture.md:170`): a published tag becomes an auto-merging PR in every adopter. That violates rule 8 below for that manager.

## Normative guidance candidates

1. **Every third-party `uses:` is a full 40-hex SHA with a `# vX.Y.Z` comment of the tag it points to.** Rationale: tags move (Trivy 76 of 77). Verify: `git ls-files -z '.github' | xargs -0 -r grep -nE 'uses: *[^./ ][^@ ]*@' | grep -vE '@[0-9a-f]{40}( |$)'` returns only `docker://`-free exceptions that are justified, and zizmor `unpinned-uses` is clean.
2. **Run zizmor ONLINE (token present) as a required check on every PR touching `.github/**`.** Rationale: `impostor-commit`, `known-vulnerable-actions`, `ref-version-mismatch` missed offline (section 3). Verify: `git ls-files -z '.github' | xargs -0 -r grep -nE 'zizmor'` shows no `--no-online-audits` or `--offline` in a required job, and the job sets `GH_TOKEN` or `GITHUB_TOKEN`.
3. **Run the same online zizmor weekly on the default branch.** Rationale: advisories post-date merges (GHSA-5xjx, six weeks). Verify: a workflow with a `schedule:` trigger and a zizmor step exists (`grep -nE 'cron:'` in it).
4. **Treat zizmor exit codes 1, 2, 3 and any `fatal:` line as failure.** Rationale: a nonexistent repo aborts all online audits (section 3). Verify: the zizmor step has no `|| true` and no `continue-on-error: true`.
5. **Every updater block in `dependabot.yml` sets `cooldown.default-days` of at least 7.** Rationale: zizmor flags the implicit default; detection windows reach about 30 h. Verify: `zizmor .github/dependabot.yml` reports no `dependabot-cooldown`, or the count of `default-days` equals the count of `package-ecosystem`.
6. **A repo may lower the threshold to 3 only via `rules.dependabot-cooldown.config.days: 3` in `zizmor.yml`, with a comment, and only if no job holds publish, deploy or OIDC authority.** Rationale: explicit and reviewable. Verify: `grep -n 'days:' .github/zizmor.yml` plus a reviewer check of the jobs.
7. **Group github-actions minor and patch only; majors are separate PRs.** Rationale: a breaking diff is read alone. Verify: any `groups:` under `github-actions` has `update-types` without `major`.
8. **No Renovate rule that automerges sets `minimumReleaseAge` to `"0 days"` or omits it.** Rationale: Renovate ages digest bumps from the original release date. Verify: `git ls-files -z 'renovate*' '.github/renovate*' | xargs -0 -r grep -nE 'minimumReleaseAge.*0 days'` returns nothing.
9. **Auto-merge only for: bot author, `update-type` patch or minor, allow-listed owners, online zizmor green.** Rationale: section 9. Verify: the auto-merge workflow `if:` contains `dependabot[bot]` and excludes `semver-major`; a reviewer reads it.
10. **The first pin of a tag is verified by hand:** `gh api repos/O/R/commits/vX --jq .sha` must equal the SHA, and online zizmor must not report `impostor-commit` or `ref-version-mismatch`. Rationale: Renovate `pin` updates are unaged (#40288). Verify: the reviewer runs the command; CI runs zizmor.
11. **The org policy "Require actions to be pinned to a full-length commit SHA" is on, with an allow-list.** Rationale: 1 of 134 repos has it. Verify: `gh api repos/O/R/actions/permissions --jq .sha_pinning_required` prints `true`.
12. **Delete before pin:** a new `uses:` whose job is at most five shell lines, or a runner-provided tool, is rejected. Rationale: smaller attack surface. Verify: zizmor `superfluous-actions` is clean and the PR names the replaced `run:`.
13. **No `uses:` of an archived repository.** Verify: zizmor `archived-uses` is clean.
14. **`insecure-external-code-execution` is absent or `deny`.** Verify: zizmor `dependabot-execution` is clean.
15. **Prefer a `forbidden-uses` allow-list in `zizmor.yml` naming the trusted owners.** Verify: `grep -n 'forbidden-uses' .github/zizmor.yml`.
16. **Do not rely on Dependabot alerts for SHA-pinned actions;** the vulnerability gate is zizmor online. Verify: rule 2 passes.
17. **Follow runbook GHA-IR (section 11) in order; delete logs AND rotate secrets, never only one.** Verify: the incident record lists window, repos searched (including a non-default-branch clone search) and secrets rotated.
18. **Never conclude "no use found" from GitHub code search alone.** Rationale: default branch only, 350 KiB, 100 results. Verify: the record names a second method (`git grep` on clones).
19. **A SHA bump merged during a published compromise window is re-checked against the advisory's malicious SHA list** (tj-actions: `0e58ed86...`). Verify: `git log -p -- .github | grep -F <bad-sha>` returns nothing.

## AI-agent angle

| Characteristic mistake | Why | Smallest mechanical check |
|---|---|---|
| Writes `uses: actions/checkout@v4` (tag) and calls it pinned | training data predates pinning norms | `unpinned-uses`; rule 1 grep |
| Pins a SHA copied from memory or from a fork, with a plausible but wrong `# v` comment | SHAs cannot be recalled | zizmor online `impostor-commit`, `ref-version-mismatch`; rule 10 `gh api` check |
| Believes a SHA pin is secure forever | ignores advisory drift | scheduled online zizmor (rule 3) |
| Writes `dependabot.yml` with no `cooldown` because "the default is now 3 days" | true, but zizmor flags it and the margin is thin | `zizmor .github/dependabot.yml` |
| Adds `--no-online-audits` to make the lint pass offline | hides three audits | rule 2 grep |
| Adds `|| true` after a zizmor step | silences exit codes | rule 4 grep |
| Puts majors into the Dependabot group | convenience | rule 7 |
| Adds a new action for a one-liner (`softprops/action-gh-release`, a changed-files action) | habit | `superfluous-actions`; rule 12 |
| Sets Renovate `automerge: true` with `minimumReleaseAge: "0 days"` | copies the fleet pattern | rule 8 grep |
| Invents zizmor flags such as `--online` | the real switches are a token env var or `--gh-token`, and `--offline` | run `zizmor --help` |
| Claims code search proves absence | ignores its limits | rule 18 |
| Deletes logs and declares recovery | logs are copies and secrets stay valid | rule 17 |

## Contested / evolving

- **Default 3-day cooldown versus explicit 7:** GitHub chose 3 and says other tools do the same; zizmor still defaults to 7 as of 1.33.1. I keep 7 for repos with publish authority and 3 only by documented override. Revisit if zizmor's default moves.
- **Cooldown efficacy for Actions:** the GitHub post does not discuss Actions, and tag force-pushes (Trivy, tj-actions) defeat release-age logic on tag-based datasources (Renovate page). Cooldown mitigates new malicious releases, not retags. Immutable releases are the structural fix; their coverage of old tags is unverified as of 2026-12.
- **Lockfiles:** zizmor 1.32.0 added experimental workflow-lockfile support and the GitHub SHA policy checks locked SHAs for lockfile workflows. Evolving as of 2026-12; not covered by this guidance.
- **Online audits in PR gates versus token scope:** practice differs on private action repos; I decide on gate plus schedule.
- **Auto-merge of minor bumps:** contested; the decision is allow-list scoped and should be revisited after the first compromise involving an allow-listed owner.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.zizmor.sh/audits/ | zizmor audit reference | 1.33.1, 2026-12 | exact audit semantics, config keys (primary) |
| https://docs.zizmor.sh/release-notes/ | zizmor release notes | through 1.33.1 | cooldown history 1.18/1.28/1.33 (primary) |
| https://docs.zizmor.sh/usage/ | modes, exit codes, personas | 1.33.1 | online/offline rules (primary) |
| https://blog.github.com/changelog/2026-07-14-dependabot-version-updates-introduce-default-package-cooldown/ | default cooldown changelog | 2026-07-14 | conflict 9 (primary) |
| https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference | Dependabot `cooldown`, `groups` | 2026 | option semantics (primary) |
| https://blog.github.com/security/supply-chain-security/the-case-for-a-cooldown-why-dependabot-now-waits-before-issuing-version-updates/ | rationale for cooldown | 2026 | detection-time data, limits |
| https://github.com/advisories/GHSA-69fq-xp46-6x23 | Trivy advisory | 2026-03 | conflict 10 (primary) |
| https://github.com/advisories/GHSA-mrrh-fwg8-r2c3 | tj-actions advisory | 2025-03 | CVE-2025-30066 (primary) |
| https://github.com/advisories/GHSA-5xjx-3w67-w9x9 | pypi-publish advisory | 2026-10-30 | planted range (primary) |
| https://www.stepsecurity.io/blog/harden-runner-detection-tj-actions-changed-files-action-is-compromised | tj-actions incident write-up | 2025-03 | timeline |
| https://unit42.paloaltonetworks.com/github-actions-supply-chain-attack/ | root-cause chain | 2025-03 | PAT chain |
| https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/ | WFX Phantom | 2026-11-12 | token-theft contrast |
| https://docs.github.com/en/actions/reference/security/secure-use | GitHub secure-use guide | 2026 | SHA-pin and Dependabot-alert sentences (primary) |
| https://github.com/renovatebot/renovate/blob/main/docs/usage/configuration-options.md | Renovate `minimumReleaseAge` source | 2026 (42.x) | semantics (primary) |
| https://github.com/renovatebot/renovate/blob/main/docs/usage/key-concepts/minimum-release-age.md | Renovate age concept page | 2026 | retag blind spot (primary) |
| https://docs.renovatebot.com/presets-helpers/ | Renovate pin presets | 2026 | preset definitions (primary) |
| https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases | immutable releases | 2026 | tag lock semantics (primary) |
| https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization | org allow-list and SHA policy | 2026 | enforcement (primary) |
| https://blog.github.com/changelog/2025-08-15-github-actions-policy-now-supports-blocking-and-sha-pinning-actions/ | SHA-pin policy changelog | 2025-08-15 | dates the control (primary) |
| https://docs.github.com/en/search-github/github-code-search/about-github-code-search | code search limits | 2026 | runbook search gaps |
| https://docs.github.com/en/rest/actions/workflow-runs | delete run and logs endpoints | 2026 | runbook (primary) |
| https://docs.github.com/en/actions/how-tos/manage-workflow-runs/delete-a-workflow-run | delete runs doc | 2026 | eligibility |
| https://docs.github.com/en/code-security/dependabot/working-with-dependabot/automating-dependabot-with-github-actions | Dependabot auto-merge workflow | 2026 | fetch-metadata pattern |

Local evidence: `scratch/gha-dependency-updates/` (fixtures `planted/`, `impostor/`, `typo/`, `typo2/`, `depA`, `depB`, `depC`, `cfg3/`; outputs `out-*.txt`, `full-planted-online.txt`, `ex-gh-checkout-{online,offline}.json`, `versions.txt`, `renovate-opts.md`, `mra.md`). Fleet files: `.agents/research/ci-audit/fleet-github-posture.md`, `fleet-github-shape.md`, `github-exemplars.md`.
