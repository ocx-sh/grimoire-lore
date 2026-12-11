---
title: "GitHub Actions failure corpus: landscape scout"
corpus: GitHub Actions postmortems, advisories, security research, and documented non-security footguns
agent: gha-failures
model: sonnet
date_researched: 2026-12-11
sources_count: 36
---

# GitHub Actions failure corpus: landscape scout

Scope: discover questions, not answer them. Every row below is a topic an expert must command. Claims link to pages that were fetched and read. Rows marked (search) rest on search results only and need a primary fetch before authoring.

## What was surveyed

Fetched and read (primary or near-primary):

- tj-actions/changed-files compromise: https://www.stepsecurity.io/blog/harden-runner-detection-tj-actions-changed-files-action-is-compromised
- reviewdog to tj-actions chain (Unit 42): https://unit42.paloaltonetworks.com/github-actions-supply-chain-attack/
- Ultralytics injection and cache poisoning (zizmor author): https://blog.yossarian.net/2024/12/06/zizmor-ultralytics-injection
- ArtiPACKED (Unit 42): https://unit42.paloaltonetworks.com/github-repo-artifacts-leak-tokens/
- Adnan Khan, cache poisoning: https://adnanthekhan.com/2024/05/06/the-monsters-in-your-build-cache-github-actions-cache-poisoning/
- Adnan Khan, Clinejection (Feb 2026): https://adnanthekhan.com/posts/clinejection
- Adnan Khan, blog index: https://adnanthekhan.com/
- GitHub Security Lab, pwn requests: https://securitylab.github.com/resources/github-actions-preventing-pwn-requests/
- GitHub Security Lab, untrusted input: https://securitylab.github.com/resources/github-actions-untrusted-input/
- GitHub blog, catching workflow injections: https://blog.github.com/security/vulnerability-research/how-to-catch-github-actions-workflow-injections-before-attackers-do/
- Unit 42, 2026 npm campaign timeline: https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/
- Semgrep, WFX Phantom (Nov 2026): https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/
- Wiz, pwn request reckoning: https://www.wiz.io/blog/github-actions-security-pwn-request-reckoning
- GitHub changelog, checkout v7 pwn-request defaults (2026-06-18): https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/
- GitHub 2026 Actions security roadmap: https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/
- InfoQ, workflow lockfiles GA (2026-10-28): https://www.infoq.com/news/2026/11/github-actions-lockfiles-ga
- GitHub changelog, image migrations (2026-05-14): https://blog.github.com/changelog/2026-05-14-github-actions-upcoming-image-migrations
- GitHub changelog, Node 20 removed (2026-09-24): https://blog.github.com/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/
- Docs, workflow syntax (two reads, offsets 0 and 100000): https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
- Docs, metadata syntax: https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax
- Docs, expressions: https://docs.github.com/en/actions/reference/workflows-and-actions/expressions
- Docs, contexts: https://docs.github.com/en/actions/reference/workflows-and-actions/contexts
- Docs, events that trigger workflows: https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows
- Docs, GITHUB_TOKEN: https://docs.github.com/en/actions/concepts/security/github_token
- Docs, dependency caching: https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching
- Docs, workflow commands: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands
- Docs, secure use: https://docs.github.com/en/actions/reference/security/secure-use
- Docs, reusable workflows (two pages): https://docs.github.com/en/actions/reference/workflows-and-actions/reusable-workflows and https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations
- actions/upload-artifact README: https://github.com/actions/upload-artifact
- zizmor audit catalogue: https://docs.zizmor.sh/audits/

Search-only (not fetched; verify before use):

- 2026 npm worm and Megalodon coverage: https://thehackernews.com/2026/05/github-actions-supply-chain-attack.html (HTTP 403 on fetch)
- SHA-pinning bypass: https://thehackernews.com/2026/11/hackers-found-way-around-github-sha.html (403)
- SHA pinning enforcement policy (2025-08-15): https://github.blog/changelog/2025-08-15-github-actions-policy-now-supports-blocking-and-sha-pinning-actions/
- Required-check troubleshooting: https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks
- Cache service shutdown: https://github.blog/changelog/2025-03-20-notification-of-upcoming-breaking-changes-in-github-actions/
- Pricing postponement: https://resources.github.com/actions/2026-pricing-changes-for-github-actions/
- Limits page (256 matrix jobs): https://docs.github.com/en/actions/reference/limits

## Candidate topics

Priority is for the project shape: published rules and skills that agents apply to any team's CI, with GitHub Actions the first target. "Covered" refers to the ALREADY COVERED list in the brief.

| slug | topic (question) | why it matters | source | covered? | priority |
|---|---|---|---|---|---|
| expression-injection | Which `${{ }}` contexts carry attacker text, and how do you keep them out of `run:`, `script:` and composite-action shells? | Root cause of Ultralytics and most pwn requests; branch names, titles, commit messages and emails all count | [Security Lab untrusted input](https://securitylab.github.com/resources/github-actions-untrusted-input/), [Ultralytics](https://blog.yossarian.net/2024/12/06/zizmor-ultralytics-injection) | partial (shell rule covers quoting, not contexts) | high |
| env-indirection-limits | Is the intermediate-`env` fix enough, and where does it still fail (templated action inputs, `github-script`, AI prompts)? | GitHub says env mapping "won't make the input trusted"; `gajira-comment` double-evaluated templates | [GitHub blog](https://blog.github.com/security/vulnerability-research/how-to-catch-github-actions-workflow-injections-before-attackers-do/), [Security Lab](https://securitylab.github.com/resources/github-actions-untrusted-input/) | no | high |
| pull-request-target-rules | When is `pull_request_target`, `workflow_run` or `issue_comment` safe, and what is the two-workflow split? | Entry point of TanStack (May 2026), reviewdog chain, Ultralytics | [Security Lab pwn requests](https://securitylab.github.com/resources/github-actions-preventing-pwn-requests/), [Unit 42 chain](https://unit42.paloaltonetworks.com/github-actions-supply-chain-attack/) | no | high |
| checkout-v7-guard | What does checkout v7 (and the July 2026 backport) refuse, what does it not, and what must a SHA-pinned consumer do? | SHA/minor/patch pins do NOT receive the backport; `issue_comment`, `git`, `gh` untouched | [changelog 2026-06-18](https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/), [Wiz](https://www.wiz.io/blog/github-actions-security-pwn-request-reckoning) | no | high |
| pwn-request-residuals | Which pwn-request patterns still work after the 2026 defaults? | Artifact poisoning via `workflow_run`, non-ephemeral self-hosted state, custom checkout, `allow-unsafe-pr-checkout` | [Wiz](https://www.wiz.io/blog/github-actions-security-pwn-request-reckoning) | no | high |
| token-permissions | What is the minimal `permissions:` block per job, and what do unlisted keys become? | Setting any key zeros the rest; `permissions: {}` is valid; fork and Dependabot downgrades; reusable workflows can only downgrade | [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), [reusable workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/reusable-workflows) | no | high |
| action-pinning-policy | SHA pin, tag, immutable release or lockfile: which reference form for third-party and own actions in late 2026? | tj-actions moved every tag; lockfile GA 2026-10-28 supersedes SHA pinning per GitHub; pins also skip security alerts | [StepSecurity](https://www.stepsecurity.io/blog/harden-runner-detection-tj-actions-changed-files-action-is-compromised), [secure use](https://docs.github.com/en/actions/reference/security/secure-use), [InfoQ](https://www.infoq.com/news/2026/11/github-actions-lockfiles-ga) | no | high |
| workflow-lockfile | How do `.github/workflows/actions.lock`, `gh actions-lock` and the "Require lockfile" policy work, and what do they not prove? | New in late 2026; locks transitive composite deps; auto-merged Dependabot PRs pass malicious change straight in | [InfoQ](https://www.infoq.com/news/2026/11/github-actions-lockfiles-ga), [roadmap](https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/) | no | high |
| pin-bypass-impostor | How do impostor commits, fork-network SHAs and `ref-confusion` defeat a SHA pin, and how do you verify a pin? | A SHA from a fork looks legitimate upstream; zizmor has `impostor-commit`, `ref-confusion`, `ref-version-mismatch` | [zizmor audits](https://docs.zizmor.sh/audits/), search: [THN 2026-11](https://thehackernews.com/2026/11/hackers-found-way-around-github-sha.html) | no | medium |
| transitive-action-risk | How does a compromise two layers down (composite inside composite) reach you? | reviewdog/action-setup compromised tj-actions/eslint-changed-files, then changed-files | [Unit 42](https://unit42.paloaltonetworks.com/github-actions-supply-chain-attack/) | no | high |
| cache-poisoning | Who can write to the Actions cache, and which workflows must never restore it? | Ultralytics, TanStack, Clinejection and Angular (2026) chain cache poisoning into publish credentials | [Khan 2024](https://adnanthekhan.com/2024/05/06/the-monsters-in-your-build-cache-github-actions-cache-poisoning/), [Clinejection](https://adnanthekhan.com/posts/clinejection), [Unit 42 npm](https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/) | no | high |
| cache-mode-keyword | What do `cache-mode` `read`/`write`/`write-only`/`none` do, and which triggers get read-only default-branch caches? | New keyword; a blocked restore is a silent cache miss, so builds slow down unseen | [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), [caching](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching) | no | medium |
| cache-keys-and-thrash | How do you write keys and `restore-keys` so hits are exact and the 10 GB LRU does not thrash? | Prefix match restores newest; `cache-hit` is true only on exact key; failed jobs save nothing; PR caches scope to the merge ref | [caching docs](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching) | no | high |
| release-without-cache | Should release and publish jobs restore any cache at all? | Khan: caching makes SLSA L3 build integrity unachievable; Cline removed `actions/cache` from publish | [Khan 2024](https://adnanthekhan.com/2024/05/06/the-monsters-in-your-build-cache-github-actions-cache-poisoning/), [Clinejection](https://adnanthekhan.com/posts/clinejection) | partial (release skills cover signing, not cache) | high |
| ai-agent-in-workflow | What tools and triggers may an LLM agent get inside a workflow that reads issue or PR text? | Clinejection: issue title became a prompt, agent ran `npm install` on attacker code; directly relevant to a fleet of agents | [Clinejection](https://adnanthekhan.com/posts/clinejection), search: [Simon Willison](https://simonwillison.net/2026/Mar/6/clinejection/) | no | high |
| persist-credentials-artifacts | Why set `persist-credentials: false`, and what may be uploaded as an artifact? | ArtiPACKED: token in `.git/config` leaked via uploaded checkout dir; v4 artifacts downloadable mid-run | [Unit 42 ArtiPACKED](https://unit42.paloaltonetworks.com/github-repo-artifacts-leak-tokens/), [zizmor](https://docs.zizmor.sh/audits/) | no | high |
| oidc-trusted-publishing-scope | How narrowly must OIDC subjects and trusted-publisher bindings be scoped (workflow, environment, protected branch)? | Red Hat and AsyncAPI waves: whole-repo bindings let unreviewed branches publish with valid provenance | [Unit 42 npm](https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/), [Ultralytics](https://blog.yossarian.net/2024/12/06/zizmor-ultralytics-injection) | partial (release skills cover provenance) | high |
| provenance-not-trust | What does valid provenance prove, and what does it not? | TanStack publishes carried valid attestations from a compromised pipeline | [Unit 42 npm](https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/) | partial | medium |
| secrets-scoping | Environment secrets, `secrets: inherit`, per-secret use, and the 2026 scoped-secrets roadmap: how little should a job see? | `overprovisioned-secrets` and `secrets-inherit` audits; scoped secrets in preview; nightly and prod shared tokens in Cline | [zizmor](https://docs.zizmor.sh/audits/), [roadmap](https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/), [Clinejection](https://adnanthekhan.com/posts/clinejection) | no | high |
| leftover-workflows-and-bots | How do you audit stale workflows, bot accounts and protection-bypass rights after an incident? | WFX Phantom reused month-old GhostAction workflows; forged statuses matched required checks by name | [Semgrep](https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/) | no | medium |
| required-check-binding | How do you pin required checks to a specific app and avoid name-matching? | Forged success statuses satisfied the merge gate | [Semgrep](https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/) | no | medium |
| egress-and-runner-hardening | Which egress controls and runner types (ephemeral, groups) apply? | StepSecurity caught the gist call by egress; WFX used Telegram; L7 firewall is roadmap (6-9 months from announcement) | [StepSecurity](https://www.stepsecurity.io/blog/harden-runner-detection-tj-actions-changed-files-action-is-compromised), [secure use](https://docs.github.com/en/actions/reference/security/secure-use), [roadmap](https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/) | no | medium |
| path-filter-required-check | How do path filters, required checks and skipped jobs interact, and what is the pass-through pattern? | Skipped workflow leaves checks Pending and blocks merge; skipped job counts as success; `merge_group` needs its own trigger | [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), search: [troubleshooting](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks) | no | high |
| gate-job-needs-always | How does an aggregate "all green" gate job handle failed, skipped and cancelled `needs`? | A failed dependency skips dependents silently; `always()` also runs on cancel, `!cancelled()` is the usual form | [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), [expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions) | no | high |
| concurrency-groups | How do you write concurrency groups that cancel stale PR runs but never a deploy? | Case-insensitive names; groups must be unique across workflows; `head_ref` undefined off PRs; caller and callee sharing a group cancels itself; new `queue:` key | [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), [reusable workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations) | no | high |
| matrix-failfast-limits | What do `fail-fast`, matrix naming and the 256-job cap do to required checks and artifacts? | fail-fast defaults true; matrix upload-artifact names collide; per-matrix output last-writer-wins | [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), [upload-artifact](https://github.com/actions/upload-artifact), search: [limits](https://docs.github.com/en/actions/reference/limits) | no | medium |
| timeouts-and-cost | Which `timeout-minutes` and artifact `retention-days` defaults are safe, and what does a hung job cost? | Max 360 per step; `always()` on fetch steps can hang a cancelled run; retention default 90 days; 2026 per-minute price changes | [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), [upload-artifact](https://github.com/actions/upload-artifact), search: [pricing](https://resources.github.com/actions/2026-pricing-changes-for-github-actions/) | no | medium |
| expression-coercion | Which comparisons and truthiness rules surprise (string "false", case-insensitive compare, NaN, `fromJSON`)? | Mismatched types coerce to numbers; string compare ignores case; `fromJSON(env.x)` is the standard cast | [expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions) | no | medium |
| context-availability | Which context may appear in which key (`secrets` in `if`, `matrix` in `runs-on`, `env` in `concurrency`)? | Silent empty string on unknown property; `steps.<id>.outcome` vs `conclusion` | [contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts) | no | medium |
| composite-action-footguns | What breaks inside composite actions (`shell` required, no `INPUT_*` env, `required:` unenforced, no `secrets` context, no `pre`/`post`)? | The fleet's own unit of reuse; each gap is a silent defect | [metadata syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax), [contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts) | no | high |
| reusable-workflow-limits | What are the nesting, call-count, env, permission and ref-rerun rules of reusable workflows? | 10 levels, 50 unique calls; `env` does not cross; re-run-failed reuses the first SHA but re-run-all does not for non-SHA refs | [reusable workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations) | no | high |
| workflow-call-inputs | How are `workflow_call` and `workflow_dispatch` inputs typed and defaulted (strings, `options` only on `choice`, 25 inputs)? | Unset defaults to `false`/`0`/`""`; undeclared input is an error | [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | no | high |
| token-triggered-events | Why does a push or PR made with `GITHUB_TOKEN` not start workflows, and what are the exceptions? | Classic "bot PR has no CI"; only `workflow_dispatch` and `repository_dispatch` fire; PR events become approval-required | [GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token) | no | medium |
| schedule-and-workflow-run | What are the schedule drift, 60-day auto-disable, default-branch-only and `workflow_run` chain-depth (3) rules? | Public repos lose cron after 60 idle days; `workflow_run` fires on any conclusion; skipped `requested` on re-run | [events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) | no | medium |
| artifact-v4-semantics | What changed from artifacts v3 to v4+ (immutable, unique names, hidden files excluded, 500 cap, no permissions kept)? | Matrix uploads fail on same name; tar for executable bits; mid-run downloads enabled ArtiPACKED | [upload-artifact](https://github.com/actions/upload-artifact), [Unit 42](https://unit42.paloaltonetworks.com/github-repo-artifacts-leak-tokens/) | no | medium |
| shell-defaults-traps | What differs between implicit and explicit `shell: bash`, `sh`, `pwsh`, `cmd` (`-e`, `pipefail`, `ErrorActionPreference`)? | Implicit bash has no pipefail; `cmd` does not fail fast; Windows default is pwsh | [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | partial (shell rules cover shell, not the runner default) | medium |
| env-file-commands | How do you write multiline outputs and avoid `GITHUB_ENV`/`GITHUB_PATH` injection? | Delimiter must not appear in value; `add-mask` limits; output caps 1 MB/job, 50 MB/run; empty outputs unset | [workflow commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands), [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), [zizmor `github-env`](https://docs.zizmor.sh/audits/) | partial | medium |
| runner-label-drift | How do `-latest` labels, retired images and arm64 maintenance changes break pipelines? | `windows-latest` moved to VS 2026 (June 2026), `macos-latest` to macOS 26; macOS 13 retired | [image migrations](https://blog.github.com/changelog/2026-05-14-github-actions-upcoming-image-migrations), search: endoflife.date | no | medium |
| node-runtime-deadlines | How do you detect JS actions still on `node20` after the Sept 2026 removal? | Node 20 is gone with no opt-out; actions that did not republish fail | [changelog 2026-09-24](https://blog.github.com/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/) | no | medium |
| static-analysis-stack | Which linters (actionlint, zizmor, CodeQL for Actions, Scorecards) catch which classes? | zizmor has about 40 audits, incl. `cache-poisoning`, `artipacked`, `template-injection`; actionlint is installed here | [zizmor](https://docs.zizmor.sh/audits/), [secure use](https://docs.github.com/en/actions/reference/security/secure-use) | no | high |
| background-steps | How do the new `background`, `wait`, `wait-all`, `cancel` step keywords behave? | New since 2025; max 10 concurrent; composites cannot declare them; agents trained earlier do not know them | [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | no | low |
| incident-response-runbook | After a compromised action, what do you rotate, delete and search? | Delete leaked logs, search all repos including indirect use, rotate everything; GitHub search is incomplete | [StepSecurity](https://www.stepsecurity.io/blog/harden-runner-detection-tj-actions-changed-files-action-is-compromised), [Unit 42 npm](https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/) | no | medium |
| dependabot-cooldown | Should action and package updates wait a cooldown before merge? | Cooldown, `ignore-scripts` and 24-72 h delay named as defenses; auto-merge defeats the lockfile | [Unit 42 npm](https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/), [zizmor](https://docs.zizmor.sh/audits/), [InfoQ](https://www.infoq.com/news/2026/11/github-actions-lockfiles-ga) | no | medium |
| self-hosted-runner-state | What leaks between jobs on a non-ephemeral self-hosted runner? | Local caches and tools persist across trust levels | [Wiz](https://www.wiz.io/blog/github-actions-security-pwn-request-reckoning), [secure use](https://docs.github.com/en/actions/reference/security/secure-use) | no | low |

## Surprises

1. **SHA pinning is no longer the top answer.** GitHub's own secure-use page now says a lockfile supersedes SHA pinning for adopters ([secure use](https://docs.github.com/en/actions/reference/security/secure-use)); lockfiles went GA 2026-10-28 ([InfoQ](https://www.infoq.com/news/2026/11/github-actions-lockfiles-ga)). Advice written from 2025 memory ("pin to SHA") is incomplete.
2. **The checkout v7 guard skips exactly the careful.** The backport reaches floating major tags only; SHA, minor and patch pins are untouched ([changelog](https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/)). Pinning and the guard conflict.
3. **Valid provenance came from a poisoned pipeline.** TanStack's 84 malicious publishes carried attestations, via cache poisoning plus an OIDC token pulled from runner memory ([Unit 42](https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/)).
4. **An AI triage bot was the entry point.** Clinejection started with an issue title in an agent prompt ([Khan](https://adnanthekhan.com/posts/clinejection)). Directly relevant to a project that ships agent config.
5. **Any workflow can write the cache, even one that never uses `actions/cache`** ([Khan](https://adnanthekhan.com/posts/clinejection)). A new `cache-mode` key exists, but explicit `write` on low-trust triggers undoes it ([workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)).
6. **Required checks can be forged by name.** WFX Phantom posted success statuses under required check names ([Semgrep](https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/)).
7. **New workflow keywords the model may not know:** `cache-mode`, `concurrency.queue`, schedule `timezone`, `background`/`wait`/`wait-all`/`cancel` steps ([workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)).
8. **Composite `required: true` inputs are not enforced** and composites have no `secrets` context ([metadata syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax), [contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)).
9. **`always()` runs on cancellation**; docs steer to `!cancelled()` ([expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions)).
10. **Contradiction with project context:** the brief treats pinning and immutable releases as the policy to fetch. I found no first-party fetched page on immutable releases for Actions consumers (search only: GA Oct 2025, opt-in by maintainers). Needs a dedicated fetch.
11. **Unresolved date conflicts:** the self-hosted runner fee was announced then postponed (search only); old cache service shutdown dates differ between two GitHub notices. Do not ship dates from this file for either.

## Sources

| URL | what it is | date/era |
|---|---|---|
| https://www.stepsecurity.io/blog/harden-runner-detection-tj-actions-changed-files-action-is-compromised | tj-actions/changed-files incident, CVE-2025-30066 | 2025-03 |
| https://unit42.paloaltonetworks.com/github-actions-supply-chain-attack/ | reviewdog to tj-actions chain | 2025-03 |
| https://blog.yossarian.net/2024/12/06/zizmor-ultralytics-injection | Ultralytics injection and cache poisoning | 2024-12 |
| https://unit42.paloaltonetworks.com/github-repo-artifacts-leak-tokens/ | ArtiPACKED | 2024 |
| https://adnanthekhan.com/2024/05/06/the-monsters-in-your-build-cache-github-actions-cache-poisoning/ | cache poisoning research (Jan 2025 update) | 2024-05 |
| https://adnanthekhan.com/posts/clinejection | Clinejection | 2026-02 |
| https://adnanthekhan.com/ | blog index (Angular cache poisoning 2026-03-03, Safe{Wallet} 2025-02) | 2026 |
| https://securitylab.github.com/resources/github-actions-preventing-pwn-requests/ | pwn request guidance | evergreen |
| https://securitylab.github.com/resources/github-actions-untrusted-input/ | untrusted input list | evergreen |
| https://blog.github.com/security/vulnerability-research/how-to-catch-github-actions-workflow-injections-before-attackers-do/ | workflow injection classes | 2025 |
| https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/ | 2026 npm campaign timeline | 2026-03 to 07 |
| https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/ | WFX Phantom | 2026-11 |
| https://www.wiz.io/blog/github-actions-security-pwn-request-reckoning | residual pwn-request patterns | 2026 |
| https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/ | checkout v7 guard | 2026-06-18, backport 2026-07-20 |
| https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/ | 2026 security roadmap | 2026 |
| https://www.infoq.com/news/2026/11/github-actions-lockfiles-ga | lockfiles GA | 2026-10-28 |
| https://blog.github.com/changelog/2026-05-14-github-actions-upcoming-image-migrations | image label migrations | 2026-05/06 |
| https://blog.github.com/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/ | Node 20 removal | 2026-09-23 |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | workflow syntax reference | 2026-12 |
| https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax | action metadata reference | 2026-12 |
| https://docs.github.com/en/actions/reference/workflows-and-actions/expressions | expressions reference | 2026-12 |
| https://docs.github.com/en/actions/reference/workflows-and-actions/contexts | contexts reference | 2026-12 |
| https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | events reference | 2026-12 |
| https://docs.github.com/en/actions/concepts/security/github_token | GITHUB_TOKEN concepts | 2026-12 |
| https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching | caching reference | 2026-12 |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands | workflow commands | 2026-12 |
| https://docs.github.com/en/actions/reference/security/secure-use | secure use reference | 2026-12 |
| https://docs.github.com/en/actions/reference/workflows-and-actions/reusable-workflows | reusable workflows | 2026-12 |
| https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations | reusing configurations | 2026-12 |
| https://github.com/actions/upload-artifact | upload-artifact README | 2026-12 |
| https://docs.zizmor.sh/audits/ | zizmor audit catalogue (last 10 audits named only) | 2026-12 |
| https://thehackernews.com/2026/05/github-actions-supply-chain-attack.html | worm coverage (search only, 403) | 2026-05 |
| https://thehackernews.com/2026/11/hackers-found-way-around-github-sha.html | pin bypass (search only, 403) | 2026-11 |
| https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks | required checks (search only) | 2026 |
| https://github.blog/changelog/2025-03-20-notification-of-upcoming-breaking-changes-in-github-actions/ | cache service shutdown (search only) | 2025-03 |
| https://resources.github.com/actions/2026-pricing-changes-for-github-actions/ | pricing postponement (search only) | 2026 |
