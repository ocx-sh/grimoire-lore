---
title: Landscape scout - codified GitHub Actions security practice
corpus: zizmor audits, actionlint checks, OpenSSF Scorecard, CodeQL actions pack, poutine, octoscan, harden-runner, GitHub secure-use + 2026 changelog, OpenSSF workflow guide, SLSA
agent: gha-codified-security
model: sonnet
date_researched: 2026-12-11
sources_count: 27
---

## What was surveyed

Fetched (page text read, some truncated at ~100k chars; truncation noted where it limits the list):

- zizmor audit list: https://docs.zizmor.sh/audits/ (all 42 IDs; last 10 read via offset)
- zizmor releases: https://github.com/woodruffw/zizmor/releases
- actionlint checks: https://github.com/rhysd/actionlint/blob/main/docs/checks.md (checks 1-31 read; 32-38 titles only, bodies not read)
- Scorecard checks: https://github.com/ossf/scorecard/blob/main/docs/checks.md
- CodeQL actions queries: https://github.com/github/codeql/tree/main/actions/ql/src/Security (+ CWE-077, 094, 275, 285, 312, 349, 829 subdirs; listings may be partial, "View all files")
- poutine: https://github.com/boostsecurityio/poutine and `opa/rego/rules` listing (13 rules)
- octoscan: https://github.com/synacktiv/octoscan
- harden-runner: https://github.com/step-security/harden-runner
- GitHub secure use: https://docs.github.com/en/actions/reference/security/secure-use
- GitHub pull_request_target: https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target
- GitHub immutable releases: https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases
- Changelogs: lockfiles GA https://blog.github.com/changelog/2026-10-28-github-actions-workflow-lockfiles-are-generally-available/ ; checkout v7 https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/ ; SHA-pinning policy https://blog.github.com/changelog/2025-08-15-github-actions-policy-now-supports-blocking-and-sha-pinning-actions/
- Roadmap: https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/
- OpenSSF guide: https://openssf.org/blog/2024/08/12/mitigating-attack-vectors-in-github-workflows/
- SLSA levels: https://slsa.dev/spec/v1.1/levels
- Search-only (snippets, NOT fetched; used only to locate fetched pages, claims marked "search"): lockfile preview 2026-10-14, pull_request_target default block changelog 2026-11-02, Trivy incident GHSA-69fq-xp46-6x23.

Not reached: poutine per-rule docs, SLSA GitHub-specific generator page, Scorecard version history, harden-runner `disable-sudo`/`allowed-endpoints` inputs (README did not name them).

## Candidate topics

Pri is for the project shape (AI-agent rules/skills, any team). "Cov" = already covered in repo (none of these are; only run-identity/shell/release overlap noted).

| slug | question | why it matters | source | cov | pri |
|---|---|---|---|---|---|
| expr-injection | Is any `${{ }}` expanded inside `run:`/`script:` with attacker-influenced data, and how do you route it through `env:` instead? (zizmor `template-injection`; actionlint check 14; CodeQL `CodeInjectionCritical/Medium.ql`; Scorecard Dangerous-Workflow; octoscan `expression-injection`; poutine `injection`) | Single most-flagged class; flagged by every tool; agents write `run: echo ${{ github.event.pull_request.title }}` by reflex | [zizmor](https://docs.zizmor.sh/audits/), [GitHub](https://docs.github.com/en/actions/reference/security/secure-use) | partial (shell rule covers shell, not injection) | high |
| token-perms | Is `permissions:` set at workflow top to `{}`/`contents: read` and widened per job? (zizmor `excessive-permissions`, `undocumented-permissions`; CodeQL `MissingActionsPermissions.ql`; Scorecard Token-Permissions; poutine `default_permissions_on_risky_events`) | Cheapest blast-radius cut; missing top-level costs Scorecard points even if every job sets its own | [Scorecard](https://github.com/ossf/scorecard/blob/main/docs/checks.md), [OpenSSF](https://openssf.org/blog/2024/08/12/mitigating-attack-vectors-in-github-workflows/) | no | high |
| action-pinning | What is the pinning policy in late 2026: SHA pin, tag, or lockfile? (zizmor `unpinned-uses` default hash-pin since v1.20.0; CodeQL `UnpinnedActionsTag.ql`; Scorecard Pinned-Dependencies; poutine `unpinnable_action`) | Tag moves caused the 2025-26 incidents; policy changed in 2026 (see lockfile) | [zizmor](https://docs.zizmor.sh/audits/), [Scorecard](https://github.com/ossf/scorecard/blob/main/docs/checks.md) | no | high |
| workflow-lockfile | When do you adopt `.github/workflows/actions.lock` instead of in-file SHA pins? (GA 2026-10-28, `gh actions-lock`, per-workflow onboarding, transitive deps, "Require lockfile" policy, Dependabot regenerates entry; zizmor v1.32.0 experimental support, v1.33.0 lockfile-aware `impostor-commit`/`ref-confusion`) | New primitive; GitHub docs say it supersedes SHA pinning for adopters; training data stale | [changelog](https://blog.github.com/changelog/2026-10-28-github-actions-workflow-lockfiles-are-generally-available/), [secure-use](https://docs.github.com/en/actions/reference/security/secure-use) | no | high |
| sha-pin-policy-org | How does an org/enterprise enforce SHA pinning and block bad actions (`!owner/action@ref` entries, "require full SHA" checkbox)? | Enforcement without per-repo lint; block-list is the incident-response lever | [changelog 2025-08-15](https://blog.github.com/changelog/2025-08-15-github-actions-policy-now-supports-blocking-and-sha-pinning-actions/) | no | medium |
| prt-default-block | What happens to `pull_request_target` workflows after the 2026-12-02 default block on public repos, and how do you migrate (`pull_request`, or explicit event policy)? | Enforcement date was 9 days ago; silent failures in public repos; evaluate-mode insights | [GitHub docs](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target) | no | high |
| pwn-request | When is `pull_request_target`/`workflow_run` + checkout of PR code safe (never run it), and what is the two-workflow split? (zizmor `dangerous-triggers`, `dangerous-checkout`; Scorecard Dangerous-Workflow; CodeQL `UntrustedCheckout{Critical,High,Medium}.ql`; poutine `untrusted_checkout_exec`; octoscan `dangerous-checkout`) | Classic root of repo takeover | [OpenSSF](https://openssf.org/blog/2024/08/12/mitigating-attack-vectors-in-github-workflows/) | no | high |
| checkout-v7-guard | What does `actions/checkout` v7 (and backports) refuse by default, what does it NOT cover (`git fetch`, `gh pr checkout`, `issue_comment`), and when is `allow-unsafe-pr-checkout` ever right? | Guard is partial; SHA-pinned workflows do not get it without upgrade | [changelog 2026-06-18](https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/) | no | high |
| cache-poisoning | Which workflows may write/restore caches (release workflows must not restore; privileged triggers must not save)? (zizmor `cache-poisoning` (write detection v1.31.0); CodeQL `CachePoisoningVia{CodeInjection,DirectCache,PoisonableStep}.ql`) | Cache is a write-channel from low- to high-trust jobs; third-party actions cache internally | [OpenSSF](https://openssf.org/blog/2024/08/12/mitigating-attack-vectors-in-github-workflows/) | no | high |
| artifact-poisoning | Are artifacts from a `pull_request` run consumed by a privileged `workflow_run` as data only? (CodeQL `ArtifactPoisoningCritical/Medium.ql`; octoscan `dangerous-action`) | Artifact content is attacker-controlled | [CodeQL CWE-829](https://github.com/github/codeql/tree/main/actions/ql/src/Security/CWE-829) | no | medium |
| artipacked | Does `actions/checkout` persist credentials into a directory later uploaded as an artifact? (zizmor `artipacked`, lower severity on checkout v6+; octoscan `dangerous-artefact`; CodeQL `SecretsInArtifacts.ql`) | Token leak via upload-artifact; fix is `persist-credentials: false` | [zizmor](https://docs.zizmor.sh/audits/) | no | high |
| env-file-injection | Is untrusted data written to `$GITHUB_ENV`/`$GITHUB_PATH`/`$GITHUB_OUTPUT`? (zizmor `github-env`; CodeQL `EnvVarInjection*`, `EnvPathInjection*`; octoscan `dangerous-write`) | Newline injection sets arbitrary env, incl. `LD_PRELOAD`/`PATH` | [OpenSSF](https://openssf.org/blog/2024/08/12/mitigating-attack-vectors-in-github-workflows/) | no | medium |
| imposter-commit | Does the pinned SHA belong to the named repo, not a fork? (zizmor `impostor-commit`, `ref-confusion`) | A SHA pin alone does not prove provenance; network-needing audits | [OpenSSF](https://openssf.org/blog/2024/08/12/mitigating-attack-vectors-in-github-workflows/) | no | medium |
| pin-comment-drift | Is the `# vX.Y.Z` comment next to a SHA correct, and does the SHA point at a tag? (zizmor `ref-version-mismatch`, `stale-action-refs`) | Wrong comments make Dependabot/humans trust the wrong version | [zizmor](https://docs.zizmor.sh/audits/) | no | medium |
| known-vuln-actions | Do any used actions have advisories? (zizmor `known-vulnerable-actions`, poutine `known_vulnerability_in_build_component`/`_platform`, octoscan `known-vulnerability`) | Dependabot alerts only fire for semver refs, not SHA pins | [secure-use](https://docs.github.com/en/actions/reference/security/secure-use) | no | medium |
| dependabot-cooldown | Is `cooldown` set on the github-actions ecosystem, and `insecure-external-code-execution` avoided? (zizmor `dependabot-cooldown` default min 7 days, `dependabot-execution`) | Cooldown is the defence against same-day malicious releases | [zizmor](https://docs.zizmor.sh/audits/) | no | high |
| unsafe-bot-checks | Why is `github.actor == 'dependabot[bot]'` spoofable and what replaces it? (zizmor `bot-conditions`, octoscan `bot-check`, poutine `confused_deputy_auto_merge`) | Auto-merge flows breached by actor spoofing | [zizmor](https://docs.zizmor.sh/audits/) | no | medium |
| secrets-scope | Are secrets passed narrowly (no `secrets: inherit`, no `toJSON(secrets)`, env-scoped, no `fromJSON(secrets.X)`)? (zizmor `secrets-inherit`, `overprovisioned-secrets`, `secrets-outside-env`, `unredacted-secrets`; CodeQL `ExcessiveSecretsExposure.ql`, `UnmaskedSecretExposure.ql`; poutine `job_all_secrets`) | Roadmap says implicit secret inheritance to reusable workflows is going away | [roadmap](https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/) | no | high |
| oidc-trusted-publish | When do OIDC / Trusted Publishing replace long-lived tokens (PyPI, crates.io, RubyGems, cloud)? (zizmor `use-trusted-publishing`; secure-use OIDC) | Removes stored publish secrets; needs `id-token: write` scoped to the publish job | [zizmor](https://docs.zizmor.sh/audits/) | partial (release skills cover signing/provenance, not token model) | high |
| self-hosted-runner-risk | When are self-hosted runners acceptable (ephemeral/JIT, not on public repos, never on PR triggers)? (zizmor `self-hosted-runner`; poutine `pr_runs_on_self_hosted`; octoscan `runner-label`) | Persistent runner = persistent compromise | [secure-use](https://docs.github.com/en/actions/reference/security/secure-use) | no | medium |
| egress-control | Do you need runtime egress control (harden-runner audit then block; native egress firewall planned) and what does it miss on Windows/macOS (audit only)? | Detected tj-actions, Trivy etc. in the wild; private repos need paid tier | [harden-runner](https://github.com/step-security/harden-runner), [roadmap](https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/) | no | medium |
| action-source-vet | Should a workflow use a third-party action at all (zizmor `superfluous-actions`, `forbidden-uses`, `typosquat-uses`, `archived-uses`, `unpinned-tools`; poutine `github_action_from_unverified_creator_used`; octoscan `repo-jacking`)? | Cheapest supply-chain cut: delete the dependency or allow-list it | [zizmor](https://docs.zizmor.sh/audits/) | no | high |
| trivy-class-incident | What does a mass tag-rewrite incident look like and what is the response runbook (Trivy 2026-03-19: v0.69.4, 75-76 tags of trivy-action force-pushed; SHA pins unaffected)? | Concrete 2026 evidence for pin-by-SHA/lockfile; response = rotate secrets | [Aqua GHSA via search, not fetched](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23) | no | medium |
| immutable-releases | Can a consumer rely on an action tag if the publisher uses immutable releases (Scorecard counts such tags as pinned)? How do publishers enable it? | Changes "tags are mutable" assumption for action authors | [immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases), [Scorecard](https://github.com/ossf/scorecard/blob/main/docs/checks.md) | no | high |
| codeowners-workflows | Is `.github/workflows` (and composite actions) behind CODEOWNERS plus rulesets? (Scorecard Branch-Protection; secure-use) | Review gate on the files that hold privilege | [secure-use](https://docs.github.com/en/actions/reference/security/secure-use) | partial (github-presence) | medium |
| pr-approve-restrict | Is "Actions may create/approve PRs" off? | Token self-approval path | [secure-use](https://docs.github.com/en/actions/reference/security/secure-use) | no | low |
| debug-and-insecure | Is `ACTIONS_ALLOW_UNSECURE_COMMANDS`, debug enabling, or `shell: cmd`/pip-install input used? (zizmor `insecure-commands`, `misfeature`; poutine `debug_enabled`; octoscan `unsecure-commands`) | Legacy footguns still found | [zizmor](https://docs.zizmor.sh/audits/) | no | low |
| unsound-conditions | Are `if:` expressions sound: block-scalar trailing newline making `if: |` always true, `contains()` on a string, `a && '' || b` pseudo-ternary? (zizmor `unsound-condition`, `unsound-contains`, `unsound-ternary`; poutine `if_always_true`; octoscan `unsound-condition`) | Security checks that silently never fire; also generic correctness | [zizmor](https://docs.zizmor.sh/audits/) | no | high |
| actionlint-typecheck | What does a static type/shape check catch before runtime (undefined `steps.x.outputs`, `needs` outputs not reachable, matrix props, `runs-on` labels, `workflow_dispatch` input types/defaults, cron validity, shellcheck/pyflakes on `run:`)? (actionlint checks 1-31) | Fast, offline, near-zero false positives; the base layer under zizmor | [actionlint](https://github.com/rhysd/actionlint/blob/main/docs/checks.md) | no | high |
| reusable-wf-contract | Do `workflow_call` inputs have `type:` and typed defaults, and do callers pass only declared inputs/secrets? (actionlint check 31) | Reuse-unit interface correctness | [actionlint](https://github.com/rhysd/actionlint/blob/main/docs/checks.md) | no | high |
| local-action-self-ref | Should a reusable workflow reference its own repo's actions with `./` or `$/` (zizmor `self-repository`, v1.30.0, page dates syntax to July 2026)? | `./` resolves against the caller's workspace in reusable workflows; verify before encoding | [zizmor](https://docs.zizmor.sh/audits/) | no | medium |
| yaml-anchors-actionlint | Does the workflow use YAML anchors (actionlint check 38 "YAML anchors", body not read)? | GitHub added anchor support; verify actionlint/zizmor behavior | [actionlint](https://github.com/rhysd/actionlint/blob/main/docs/checks.md) | no | medium |
| concurrency-limits | Does each workflow set `concurrency` and with cancel-in-progress only on non-deploy jobs? (zizmor `concurrency-limits`, pedantic) | Cost + cancelled-deploy hazard; tool treats absence as finding | [zizmor](https://docs.zizmor.sh/audits/) | no | medium |
| scorecard-as-gate | Which Scorecard checks (Token-Permissions, Pinned-Dependencies, Dangerous-Workflow, Packaging, Signed-Releases, SAST, CI-Tests, Branch-Protection) should gate a repo, and which are noise for non-library repos? | Scores are tier-based and partly count immutable-release tags | [Scorecard](https://github.com/ossf/scorecard/blob/main/docs/checks.md) | no | low |
| slsa-build-levels | What does it take to reach SLSA Build L2/L3 on GitHub Actions (hosted platform, signed provenance, isolation, signing key unreachable from steps)? | Release provenance claim must match the platform; GitHub-specific mapping not fetched | [SLSA](https://slsa.dev/spec/v1.1/levels) | partial (release skills) | medium |
| lint-stack | Which scanners run where (actionlint offline on every push; zizmor with network audits online; CodeQL `actions` for code scanning; poutine/octoscan for org sweeps) and what each uniquely finds? | Overlap is heavy; a layered default avoids duplicate noise | [zizmor](https://docs.zizmor.sh/audits/), [octoscan](https://github.com/synacktiv/octoscan) | no | high |
| prompt-injection-agents | Do workflows run AI agents on untrusted input (issue/PR text) with write tokens or dangerous tools? (octoscan `prompt-injection`) | Directly relevant to an agent-config repo | [octoscan](https://github.com/synacktiv/octoscan) | no | high |
| pedantic-personas | What are zizmor personas (regular/pedantic/auditor) and which findings are signal for a new repo? | Several relevant audits are pedantic/auditor-only (`concurrency-limits`, `self-hosted-runner`, `secrets-outside-env`) | [zizmor](https://docs.zizmor.sh/audits/) | no | low |

## Surprises

- Late-2026 pinning story moved: GitHub's own secure-use page now calls workflow lockfiles "the strongest protection" that supersedes SHA pinning for adopters ([secure-use](https://docs.github.com/en/actions/reference/security/secure-use)); GA 2026-10-28, preview 2026-10-14 ([changelog](https://blog.github.com/changelog/2026-10-28-github-actions-workflow-lockfiles-are-generally-available/)). A "pin everything to SHA" rule is already half-stale. The roadmap (2026-03-26) had planned a `dependencies:` workflow section; shipped form is a separate `.github/workflows/actions.lock`.
- `pull_request_target` is blocked by default on public repos from 2026-12-02 (search snippet + [GitHub docs](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target), which still says "evaluate mode" until that date; enforcement status after the date not confirmed). Enforcement had slipped from 2026-11-02.
- `actions/checkout` v7 (2026-06-18) refuses fork-PR checkouts in `pull_request_target`/`workflow_run`; SHA-pinned workflows do not benefit until upgraded, so pinning delays safety fixes.
- Scorecard counts tags backed by a published immutable release as pinned ([Scorecard](https://github.com/ossf/scorecard/blob/main/docs/checks.md)); contradicts "only SHAs count".
- zizmor default for `unpinned-uses` is hash-pin since v1.20.0; `dangerous-checkout` is new in v1.33.0 (2026-11-22); latest zizmor is v1.33.1 ([releases](https://github.com/woodruffw/zizmor/releases)).
- Dependabot alerts do not fire for SHA-pinned actions (semver only) ([secure-use](https://docs.github.com/en/actions/reference/security/secure-use)): pinning trades alerting for safety.
- harden-runner: Windows/macOS audit-only; no-op (passes silently) on self-hosted without a paid subscription ([README](https://github.com/step-security/harden-runner)).
- Roadmap: callers will stop passing secrets implicitly to reusable workflows; secret management splits from write access. Both break "secrets: inherit" habits. Dated plans only, not confirmed shipped.
- Tool disagreement: zizmor's page marks `known-vulnerable-actions` and `secrets-outside-env` non-configurable in tables yet documents config.
- Not covered by this corpus: actionlint checks 32-38 bodies and poutine rule semantics beyond file names; CodeQL queries may exceed those listed (directory listings partial).

## Sources

| URL | what | date/era |
|---|---|---|
| https://docs.zizmor.sh/audits/ | zizmor audit catalogue (42 IDs, versions added) | current, through v1.33 (2026-11) |
| https://github.com/woodruffw/zizmor/releases | zizmor releases | v1.33.1, 2026-11-22 |
| https://github.com/rhysd/actionlint/blob/main/docs/checks.md | actionlint 38 checks | current |
| https://github.com/ossf/scorecard/blob/main/docs/checks.md | Scorecard checks | current |
| https://github.com/github/codeql/tree/main/actions/ql/src/Security | CodeQL actions query dirs | current |
| https://github.com/github/codeql/tree/main/actions/ql/src/Security/CWE-077 | EnvVar/EnvPath injection queries | current |
| https://github.com/github/codeql/tree/main/actions/ql/src/Security/CWE-094 | CodeInjection queries | current |
| https://github.com/github/codeql/tree/main/actions/ql/src/Security/CWE-275 | MissingActionsPermissions | current |
| https://github.com/github/codeql/tree/main/actions/ql/src/Security/CWE-285 | ImproperAccessControl | current |
| https://github.com/github/codeql/tree/main/actions/ql/src/Security/CWE-312 | secrets exposure queries | current |
| https://github.com/github/codeql/tree/main/actions/ql/src/Security/CWE-349 | cache poisoning queries | current |
| https://github.com/github/codeql/tree/main/actions/ql/src/Security/CWE-829 | artifact poisoning, unpinned tag, untrusted checkout | current |
| https://github.com/boostsecurityio/poutine | poutine README | current |
| https://github.com/boostsecurityio/poutine/tree/main/opa/rego/rules | poutine 13 rule files | current |
| https://github.com/synacktiv/octoscan | octoscan rules | current |
| https://github.com/step-security/harden-runner | harden-runner README | current (incident list undated) |
| https://docs.github.com/en/actions/reference/security/secure-use | GitHub secure-use reference | 2026 (mentions lockfiles) |
| https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target | PRT rules, default policy | 2026, enforcement 2026-12-02 |
| https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases | immutable releases | undated |
| https://blog.github.com/changelog/2026-10-28-github-actions-workflow-lockfiles-are-generally-available/ | lockfile GA | 2026-10-28 |
| https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/ | checkout v7 | 2026-06-18 |
| https://blog.github.com/changelog/2025-08-15-github-actions-policy-now-supports-blocking-and-sha-pinning-actions/ | SHA-pin + block policy | 2025-08-15 |
| https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/ | 2026 roadmap (plans) | 2026-03-26 |
| https://openssf.org/blog/2024/08/12/mitigating-attack-vectors-in-github-workflows/ | OpenSSF workflow guide | 2024-08 |
| https://slsa.dev/spec/v1.1/levels | SLSA Build levels | v1.1 |
| https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23 | Trivy incident advisory (search result only, not fetched) | 2026-03-19 |
| https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2 | PRT block changelog (search result only, not fetched) | 2026-11-02 |
