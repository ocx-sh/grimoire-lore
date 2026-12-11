---
title: GitHub Actions canonical docs - landscape scout
corpus: docs.github.com/en/actions reference pages (plus GitHub changelog / blog / runner-images for dated facts)
agent: gha-canonical
model: sonnet
date_researched: 2026-12-11
sources_count: 21
---

## What was surveyed

Pages fetched (WebFetch). Note: the docs pages carry no dates; era facts come from the changelog/blog/InfoQ items. Pages marked "truncated" were read in 100k-char chunks (workflow-syntax read fully in 3 chunks; contexts last 13k chars unread).

- Workflow syntax: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
- Secure use: https://docs.github.com/en/actions/reference/security/secure-use
- Limits: https://docs.github.com/en/actions/reference/limits
- Reusable workflows: https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations
- Metadata syntax: https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax
- Expressions: https://docs.github.com/en/actions/reference/workflows-and-actions/expressions
- Contexts: https://docs.github.com/en/actions/reference/workflows-and-actions/contexts
- Events: https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows
- Dependency caching: https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching
- OIDC concepts: https://docs.github.com/en/actions/concepts/security/openid-connect
- Workflow commands: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands
- Concurrency how-to: https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency
- Deployments and environments: https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments
- Workflow artifacts (concept): https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts
- Immutable releases: https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/immutable-releases
- Runner images: https://github.com/actions/runner-images
- Node 20 removal changelog: https://blog.github.com/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/
- 2026 Actions security roadmap: https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/
- Lockfiles GA (InfoQ): https://infoq.com/news/2026/11/github-actions-lockfiles-ga
- Search-only (snippets, NOT fetched, flagged `[snippet]` below): SHA-pinning enforcement policy, tj-actions CVE-2025-30066, upload-artifact v7, Hacker News "found way around SHA" (403 on fetch).
- NOT surveyed (gap): ARC, larger runners pages, matrix/hosted-runner reference pages, artifact attestations how-to, Dependabot-for-actions, `gh actions-lock` docs.

## Candidate topics

Already-covered column: nothing in the GHA corpus is covered by existing rules; shell-in-run is "partial" where noted.

| slug | topic (question) | why it matters | source | covered? | priority |
|---|---|---|---|---|---|
| expr-injection | Which `github.*` fields are attacker-controlled, and how do I keep them out of `run:` (env var indirection vs action input)? | Top GHA RCE class; agents write `run: echo ${{ github.event.issue.title }}` | [secure-use](https://docs.github.com/en/actions/reference/security/secure-use) | partial (shell-quality covers shell only) | high |
| pin-policy-2026 | What does "pinned" mean in late 2026: full SHA, org-enforced SHA pinning, or a lockfile? | Pinning is now enforceable and lockfiles GA (2026-10-28); advice differs by plan/policy | [secure-use](https://docs.github.com/en/actions/reference/security/secure-use), [InfoQ](https://infoq.com/news/2026/11/github-actions-lockfiles-ga) | no | high |
| lockfile-actions-lock | How do I adopt `.github/workflows/actions.lock` with `gh actions-lock`, verify in CI, keep Dependabot in step? | New mechanism; locks transitive deps incl. composite; once a workflow is onboarded every dep needs an entry | [InfoQ](https://infoq.com/news/2026/11/github-actions-lockfiles-ga) | no | high |
| sha-enforce-policy | What does the "require full-length SHA" policy break (local `./` actions, reusable workflows, failures at job setup not at PR)? | Fails at run time, not merge; local-action behaviour reported inconsistently `[snippet]`; verify before writing | [snippet: Classmethod via search](https://dev.classmethod.jp/en/articles/github-actions-require-sha-pinning/) | no | medium |
| token-permissions | What is the least `permissions:` block, and how do job-level overrides, `{}`, and unspecified-means-none interact? | Setting any permission sets all unspecified to none; new scopes (`attestations`, `artifact-metadata`, `copilot-requests`...) | [workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | no | high |
| pr-target-workflow-run | When is `pull_request_target`/`workflow_run`/`issue_comment` safe, and what is the privilege-separation pattern? | Run from default branch with secrets; never check out PR head; `workflow_run` gets secrets even if trigger lacked them | [events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) | no | high |
| fork-pr-secrets | What do fork and Dependabot PRs get (no secrets, read-only token, approval gate)? | Dependabot follows fork rules; surprise missing secrets | [events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) | no | medium |
| cache-poisoning-mode | How do cache scoping, `cache-mode` (read/write/write-only/none), and low-trust triggers prevent cache poisoning? | New keyword; low-trust triggers default to read; `write` on them reintroduces risk; cache is unsigned | [caching](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching) | no | high |
| cache-keys-limits | How do I build a cache key (hashFiles, restore-keys prefix order, 512-char key limit) and what evicts it (7 days, 10 GB default, 200 uploads/min)? | Immutable entries; wrong key = stale or never-hit cache; budget can go read-only | [caching](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching), [limits](https://docs.github.com/en/actions/reference/limits) | no | high |
| concurrency-groups | How do I name concurrency groups so runs don't cancel each other, and when must `cancel-in-progress` be off (deploys)? | Group names repo-wide and case-insensitive; `head_ref` undefined on push; caller+callee same group cancels caller | [concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency), [reusable](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations) | no | high |
| concurrency-queue-max | When do I use `queue: max` (100 pending) vs default single-pending replacement? | Default silently drops all but newest pending run; max incompatible with cancel-in-progress | [workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | no | medium |
| if-failed-needs | What does `needs` do when a dependency fails/skips, and how do `always()`, `!cancelled()`, `failure()` change it? | Skipped chains; `always()` runs even when cancelled (docs recommend `!cancelled()`); `failure()` must be explicit | [expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions), [workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | no | high |
| path-filter-required-checks | How do path/branch filters interact with required status checks and merge queues? | Filtered-out workflow leaves check Pending and blocks merge; path filters ignored for tag pushes; `merge_group` must be a trigger | [workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), [events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) | no | high |
| filter-glob-pitfalls | Which glob/YAML quoting mistakes break `branches`/`paths` filters? | `*` excludes `/`; `?` is "preceding char" not any char; patterns starting `*`,`[`,`!` need quotes; 3,000-file diff cap | [workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | no | medium |
| matrix-failfast-limits | What do `fail-fast` (default true), `max-parallel`, `include`/`exclude` order, and the 256-job cap do? | Default fail-fast cancels siblings; include after exclude re-adds; matrix outputs collide | [workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | no | medium |
| timeouts | What `timeout-minutes` should every job set (default 360, hosted cap 6 h)? | Hung job burns 6 h of minutes; step max 360; GITHUB_TOKEN expires at 24 h | [workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), [limits](https://docs.github.com/en/actions/reference/limits) | no | high |
| reusable-wf-limits | What are reusable-workflow limits (10 nesting levels, 50 unique per top-level file) and permission/env/secret flow rules? | Callee can only downgrade permissions; caller `env` doesn't pass; `GITHUB_ENV` can't reach caller steps; no redirect on rename | [reusable](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations) | no | high |
| reusable-wf-ref-versioning | How should a reusable workflow be referenced (SHA vs tag vs branch) and what does re-run use? | Re-run-all uses current ref; re-run-failed uses first-attempt SHA for non-SHA refs | [reusable](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations) | no | high |
| secrets-inherit-scoping | When is `secrets: inherit` acceptable, and what is the 2026 "scoped secrets" change? | Inherit is broad; roadmap promises scoped secrets/inheritance control (preview 3-6 mo from 2026-03) | [roadmap](https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/) | no | medium |
| input-typing-defaults | How are `workflow_call`/`workflow_dispatch` inputs typed and defaulted (boolean/number/string; choice/environment dispatch-only; 25 dispatch inputs, 65,535-char payload)? | Unset defaults are `false`/`0`/`""`; undeclared inputs from caller error; `options` only on choice; inputs as strings in `env` | [workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | no | high |
| expr-coercion | What coercion traps exist in `${{ }}` (outputs are strings, NaN, case-insensitive compare, `if: !x` needs wrapping, single quotes only)? | Silent wrong branch; `'false'` string is truthy | [expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions) | no | high |
| context-availability | Which context is usable in which key (no `secrets` in `if`/`runs-on`; `hashFiles` step-only; `env` not in job `if`)? | Commonest "unrecognized named-value" authoring error | [contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts) | no | medium |
| composite-action-rules | What differs for composite actions (shell required, no `secrets` context, inputs via `inputs` ctx, outputs need `value`, `$/` same-repo uses)? | Authoring errors; `$/path@ref`-less syntax is new to me and must be verified in a second source | [metadata](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax) | no | high |
| js-action-runtime | Which `runs.using` is valid now (`node24`; Node 20 removed 2026-09-23)? | Node 20 actions no longer run; opt-out env removed; self-hosted macOS<=13.4 / ARM32 unsupported | [changelog](https://blog.github.com/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/), [metadata](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax) | no | high |
| docker-action-rules | How do Docker actions behave (entrypoint/args, pre/post separate containers, state via STATE_/workspace; Linux-only)? | Boundaries for container-action authors | [metadata](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax), [workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | no | low |
| action-pre-post-state | How do `pre`/`post`, `pre-if`/`post-if`, and `GITHUB_STATE` work? | Cleanup steps; `pre` unsupported for local actions; status fns reflect job not action | [metadata](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax) | no | low |
| action-io-limits | What are output size limits (1 MB/job, 50 MB/run) and env-file rules (`GITHUB_OUTPUT` delimiter injection, `NODE_OPTIONS` not settable, 1 MiB step summary)? | Silent drop of empty/secret outputs; multiline delimiter injection | [workflow-commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands), [workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | partial | medium |
| oidc-trust | How do I write cloud trust conditions on OIDC claims (`sub`, `job_workflow_ref`, `repo_property_*`), given repos created after 2026-07-15 use an immutable default subject format? | Old-format trust policies may not match new repos; `id-token: write` needed | [OIDC](https://docs.github.com/en/actions/concepts/security/openid-connect) | no | high |
| env-protection | What do environments gate (6 rules max, 6 reviewers, wait 1-43,200 min, self-review prevention, admin bypass), and which are plan-limited? | Env secrets only after approval; not isolated on self-hosted; private-repo plan limits | [environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) | no | medium |
| runner-labels-pinning | Should I use `ubuntu-latest` or a pinned label (latest = Ubuntu 26.04, windows 2025, macOS 26 arm64 as of 2026-12)? | `-latest` migrates over 1-2 months; at most 2 GA images supported; `ubuntu-slim` exists | [runner-images](https://github.com/actions/runner-images) | no | high |
| hosted-runner-limits | What are the hard caps (job 6 h, run 35 d, file 500 KB, 50 re-runs, 1,500 events/10 s, 500 queued runs/10 s, cache 10 GB, API 1,000/h GITHUB_TOKEN)? | Capacity planning, failure diagnosis | [limits](https://docs.github.com/en/actions/reference/limits) | no | medium |
| artifact-retention-immutability | How long are artifacts kept and are they mutable (v4 immutable; storage by plan; quota 500 MB-50 GB)? | Name collisions in v4 matrix; storage quota burns; v7 direct single-file upload `[snippet]` | [limits](https://docs.github.com/en/actions/reference/limits), [snippet: upload-artifact](https://www.github.com/actions/upload-artifact/releases) | no | medium |
| schedule-trigger | What breaks `schedule` (default branch only, 60-day inactivity disable in public repos, top-of-hour delay, 5-min minimum, new `timezone`, DST shifts)? | Silent cron death | [events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) | no | medium |
| token-no-retrigger | Why does a `GITHUB_TOKEN` push/PR not trigger workflows (only dispatch events do)? | Common "release PR never runs CI" bug | [events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) | no | medium |
| immutable-releases | How do immutable releases interact with publishing workflows (draft, attach assets, publish; tag cannot be reused)? | Failed release can burn a tag name; roadmap says "immutable releases for publishing workflows" has no date | [immutable releases](https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/immutable-releases), [roadmap](https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/) | partial (release skills cover per-language) | medium |
| self-hosted-risk | When are self-hosted runners acceptable (never for public repos; JIT, groups; `self-hosted` label unsupported by ARC)? | Persistent compromise path | [secure-use](https://docs.github.com/en/actions/reference/security/secure-use), [workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | no | low |
| policy-driven-exec | What do rulesets for who/what can trigger workflows (2026 roadmap) change? | Org-level event blocking, e.g. forbid `pull_request_target`; availability is a relative target, unverified | [roadmap](https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/) | no | low |
| supply-chain-incidents | What did the 2025-2026 incidents (tj-actions/changed-files CVE-2025-30066 rewrote all 361 tags) teach about tags vs SHA? | Evidence for pinning rules; 2026 "SHA bypass" report unverified | [snippet: CISA](https://www.cisa.gov/news-events/alerts/2025/03/18/supply-chain-compromise-third-party-github-action-cve-2025-30066) | no | medium |
| deprecated-cmds-quirks | Which legacy mechanisms to avoid (`pull_request_comment`, `set-output`) and replace with file commands? | Deprecated event is listed; `set-output` status NOT confirmed on the fetched page | [events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows), [workflow-commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands) | no | low |

## Surprises

- Lockfiles exist: `.github/workflows/actions.lock`, GA 2026-10-28, and GitHub's own secure-use page says it "supersedes SHA pinning" for adopters. Pin-by-SHA is no longer the ceiling.
- Node 20 is gone (2026-09-23), not just deprecated; the escape-hatch env var was removed. Any `node20` action fails.
- `cache-mode` is new and defaults to read on low-trust triggers; `pull_request_target` runs can no longer write the default-branch cache.
- `concurrency.queue: max` (100) and `cache-mode` and schedule `timezone` are new keywords unknown to training data.
- Repositories created after 2026-07-15 get an immutable OIDC `sub` (includes owner/repo IDs); name-based trust policies silently mismatch.
- Default `queue: single` replaces the pending run, so intermediate commits are skipped, not queued.
- `ubuntu-latest` is Ubuntu 26.04 now; public repos get 4 CPU/16 GB, private 2 CPU/8 GB.
- `workflow_run` reads secrets even when the triggering run could not.
- Contradiction to verify: SHA-enforcement and local `./` actions (two sources disagree) `[snippet]`.
- Gaps: docs pages are undated; the SHA-bypass article returned 403; ARC and larger runners were not read.

## Sources

| URL | what it is | date/era |
|---|---|---|
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | workflow syntax reference | undated, current 2026-12 |
| https://docs.github.com/en/actions/reference/security/secure-use | secure-use reference | undated, current |
| https://docs.github.com/en/actions/reference/limits | usage limits | undated, current |
| https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations | reusable workflows | undated |
| https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax | action metadata | undated |
| https://docs.github.com/en/actions/reference/workflows-and-actions/expressions | expressions | undated |
| https://docs.github.com/en/actions/reference/workflows-and-actions/contexts | contexts | undated |
| https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | events | undated |
| https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching | caching, cache-mode | undated, 2026 features |
| https://docs.github.com/en/actions/concepts/security/openid-connect | OIDC concept | mentions 2026-07-15 |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands | workflow commands | undated |
| https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency | concurrency | undated |
| https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments | environments | undated |
| https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts | artifacts concept | undated |
| https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/immutable-releases | immutable releases | undated |
| https://github.com/actions/runner-images | runner image list | 2026-12 live |
| https://blog.github.com/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/ | changelog, Node 20 retired | 2026-09-23 |
| https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/ | security roadmap | 2026-03 |
| https://infoq.com/news/2026/11/github-actions-lockfiles-ga | lockfile GA news | 2026-11 (GA 2026-10-28) |
| WebSearch results (CISA CVE-2025-30066, Classmethod SHA enforcement, upload-artifact releases) | search snippets only, not fetched | 2025-2026 |
| https://thehackernews.com/2026/11/hackers-found-way-around-github-sha.html | fetch failed 403 | 2026-11 |
