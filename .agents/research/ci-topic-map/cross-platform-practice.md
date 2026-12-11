---
title: CI landscape scout - cross-platform practice
corpus: practitioner CI design writing (thin CI, caching, merge queues, OIDC, local testing, migration, AI-authored CI), not platform reference
agent: cross-platform-practice
model: sonnet
date_researched: 2026-12-11
sources_count: 31
---

## What was surveyed

Fetched in full (WebFetch): items marked F in the Sources table. Items marked S were seen only as search-result summaries; claims drawn from them are flagged "(search only)" and need a real fetch before an authoring pass relies on them. Gaps: no fetch of actionlint/zizmor docs beyond search, no GitLab CI-local/act primary docs, no matklad/Hynek/Willison posts, no GitHub immutable-releases page, no `glab ci lint` page, no Importer limits page (current), no GitHub changelog entries before Aug 2026 (page truncated).

## Candidate topics

Already-covered column: yes/partial/no against the brief's ALREADY COVERED list.

| slug | topic (question) | why it matters | source | covered | prio |
|---|---|---|---|---|---|
| gha-lockfile-vs-sha-pin | With workflow lockfiles GA (2026-10-28), is hand SHA-pinning still the rule, and what do lockfiles not cover (reusable-workflow `uses:`)? | Era-defining: pinning advice from training data is stale; agents must know both modes | [lockfile docs](https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles), [secure-use](https://docs.github.com/en/actions/reference/security/secure-use) | no | high |
| gha-prt-default-block | What breaks when `pull_request_target` is blocked by default in public repos (enforcement 2026-12-02), and how is it re-allowed safely? | Landed 9 days ago; workflows silently fail | [changelog](https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/) (search only) | no | high |
| gha-expression-injection | Which `${{ }}` contexts are attacker-controlled, and how do env-var indirection and zizmor `template-injection` close them? | 27 of 49 counted advisories (snapshot) are template injection | [nesbitt](https://nesbitt.io/2026/04/28/github-actions-is-the-weakest-link), [secure-use](https://docs.github.com/en/actions/reference/security/secure-use) | no | high |
| gha-token-permissions | Should every workflow start at `permissions: {}` and grant per job? What defaults apply to pre-2023 repos? | Default write token turned a comment into a release (elementary-data) | [nesbitt](https://nesbitt.io/2026/04/28/github-actions-is-the-weakest-link), [secure-use](https://docs.github.com/en/actions/reference/security/secure-use) | no | high |
| gha-cache-poisoning-cache-mode | Which triggers may write the default-branch cache, and when is `cache-mode` (new 2026-09) needed? | Ultralytics-style poisoning; new keyword unknown to models | [dependency-caching](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching) | no | high |
| cache-key-design | How do keys, `restore-keys` prefix fallback, 7-day eviction and 10 GB cap interact, and when does a cache thrash? | Cost and speed; wrong keys restore stale builds | [dependency-caching](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching) | no | high |
| gha-fork-pr-secrets | What can a fork PR read and write under `pull_request`, `pull_request_target`, `workflow_run`, `issue_comment`? | Root of Trivy, nx, prt-scan incidents | [nesbitt](https://nesbitt.io/2026/04/28/github-actions-is-the-weakest-link), [secure-use](https://docs.github.com/en/actions/reference/security/secure-use) | no | high |
| oidc-federation-both | How are OIDC trust conditions written on each platform (GitHub `sub` incl. immutable subject for repos created after 2026-07-15; GitLab `id_tokens`, `project_id` over path)? | Tokens beat stored secrets; renamed repos break path-based trust | [GH OIDC](https://docs.github.com/en/actions/concepts/security/openid-connect), [GL id_tokens](https://docs.gitlab.com/ci/secrets/id_token_authentication/) | no | high |
| gl-job-token-allowlist | What does the job-token allowlist allow, and when is an ID token the right tool instead? | Cross-project pulls fail on allowlist; default is self only | [ci_job_token](https://docs.gitlab.com/ci/jobs/ci_job_token/) | no | high |
| gl-functions-rename | Is "CI/CD Steps" now "GitLab Functions" (`func:`, `func.yml`, `${{ func_dir }}`) and still experimental? | Brief's third pillar; old `step:` syntax is deprecated | [steps page](https://docs.gitlab.com/ci/steps/) | no | high |
| gl-component-versioning | How do `@1`, `@1.2`, `~latest`, SHA and pre-releases resolve, and which should consumers pin? | Reuse-unit version refs; docs say avoid `~latest` | [components](https://docs.gitlab.com/ci/components/) | no | high |
| gl-inputs-vs-variables | Why prefer `spec:inputs` over variables (missing input errors, undefined variable is empty)? Empty `spec:inputs` error? | Input typing/defaults; common authoring crash | [components](https://docs.gitlab.com/ci/components/) | no | high |
| reuse-unit-testing | How is a reuse unit tested before release on each platform (GitLab: include at `$CI_COMMIT_SHA` plus a check job; GitHub: no equivalent in sources read)? | Untested shared pipeline breaks every consumer | [components](https://docs.gitlab.com/ci/components/) | no | high |
| one-unit-two-platforms | Can ONE unit serve both platforms, or is a shared task-runner entrypoint plus two thin wrappers the only real answer? | Project-shape question; sources agree logic belongs in scripts | [3mdeb](https://blog.3mdeb.com/2026/2026-04-27-stop-rewriting-your-pipelines/) (search only), [prefix.dev](https://prefix.dev/blog/portable-ci-with-pixi) (search only) | no | high |
| thin-ci-limits | When does "thin CI, logic in task runner" stop working (secrets, caching, runner env, OIDC)? | The counter-argument the brief asks for | [search results](https://blog.3mdeb.com/2026/2026-04-27-stop-rewriting-your-pipelines/) (search only) | no | medium |
| gh-gl-semantic-mismatch | What differs in job isolation, artifacts between jobs, checkout, services, matrix, conditionals, tokens when porting? | GitLab's own guide omits checkout, services, tokens | [GL migration](https://docs.gitlab.com/ci/migration/github_actions/) | no | medium |
| gha-importer-limits | What does GitHub Actions Importer leave manual (cross-workflow caching, masked vars, artifact reports)? | Migration contrast only | [Importer](https://docs.github.com/en/actions/tutorials/migrate-to-github-actions/automated-migrations/gitlab-migration) (search only) | no | low |
| path-filter-required-check | How do path-filtered workflows interact with required checks (skipped stays Pending, blocks merge)? | Classic bite; fix is an always-run gate job | [skip runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs) | no | high |
| merge-queue-triggers | Which triggers must carry `merge_group`, and how does queue grouping change failure handling? | Missing trigger blocks all merges | [merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue) | no | high |
| gl-merge-trains | What do merge trains require (MR pipelines, merged-results, Premium) and what breaks bot merges when enforced (405)? | Platform contrast; retry-flaky advice | [merge trains](https://docs.gitlab.com/ci/pipelines/merge_trains/) | no | medium |
| gl-rules-vs-only | Why must `only/except` never mix with `rules`, and how does `workflow:rules` stop duplicate pipelines? | Duplicate pipelines and different defaults | [job rules](https://docs.gitlab.com/ci/jobs/job_rules/) | no | high |
| gl-rules-changes | How do `rules:changes` and `compare_to` behave on new branches and MR pipelines? | Monorepo affected-only builds; page leaves new-branch case open | [job rules](https://docs.gitlab.com/ci/jobs/job_rules/) | no | medium |
| gl-child-pipelines | When use parent-child and dynamic child pipelines, and what do `strategy: mirror/depend` change (reports, status, depth 2)? | Monorepo fan-out; wrong strategy hides failures | [downstream](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/) | no | medium |
| gha-concurrency | When does a new run cancel, replace pending, or queue (`queue: max`)? Why not `cancel-in-progress` on deploys? | Cancelled deploys; group names are case-insensitive | [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | no | high |
| flaky-test-policy | When retry whole jobs versus retry tests, and quarantine to a nightly job? | Whole-job retries hide failures; cost is real | [Gradle](https://blog.gradle.org/how-we-handle-flaky-tests-in-gradle), [GitHub 18x](https://github.blog/engineering/reducing-flaky-builds-by-18x/), [GitLab handbook](https://handbook.gitlab.com/handbook/engineering/infrastructure/engineering-productivity/flaky-tests-management-and-processes) (all search only) | no | medium |
| runner-image-node-deadlines | What changed in 2026: Ubuntu 26 as `latest` (2026-09-17), Node 20 removed (2026-09-23), macOS 14 retired, ARM32 retired? | Pinning runner and Node deadlines; stale in training | [changelog list](https://blog.github.com/changelog/?label=actions) | no | high |
| artifact-retention | What did retention changes (2026-10-01) and artifact expiry UI changes alter? | Cost and "download artifact" failures | [changelog list](https://blog.github.com/changelog/?label=actions) | no | medium |
| runner-cost-engineering | When do third-party runners (Blacksmith, Depot, RunsOn) pay off, and what are vendor-claim limits? | Speed/cost; numbers are vendor-sourced | [search](https://depot.dev/docs/github-actions/overview) (search only) | no | low |
| actions-policy-bypass | Does an allowed-actions policy actually restrict anything (local `uses: ./` bypass)? | False assurance; policy is not a boundary | [yossarian](https://blog.yossarian.net/2025/06/11/github-actions-policies-dumb-bypass) | no | medium |
| ci-linters | What do actionlint, zizmor (personas, audits), `glab ci lint`, gitlab-ci-local, act each catch and miss? | Tooling to gate agent-written CI | [zizmor audits](https://docs.zizmor.sh/audits/) (search only), [gitlab-ci-local](https://raw.githubusercontent.com/firecow/gitlab-ci-local/master/README.md) (search only) | no | high |
| ai-authored-ci | How do LLMs fail at CI authoring (outdated majors, hallucinated plugins/versions, missing permissions/timeouts/concurrency)? | The audience of this project | [SSCGuard](https://arxiv.org/html/2509.20277v1), [gh-actions skill](https://github.com/retlehs/gh-actions) (search only) | no | high |
| agentic-workflow-injection | How does untrusted event text reach agent prompts in Actions that run coding agents? | New attack class for agent-run CI | [arXiv 2605.07135](https://arxiv.org/html/2605.07135v1) (search only) | no | medium |
| portable-pipeline-tools | Is Dagger a safe bet and Earthly not (Earthly Cloud shut 2025-07-16, OSS maintenance mode)? | Contrast for "portable pipeline" advice | [Earthly notice](https://earthly.dev/blog/shutting-down-earthfiles-cloud/) (search only) | no | low |
| release-trigger-shape | Tag-driven versus release-please versus manual dispatch: which pipeline structure, with `environment` approvals? | Structure only; ecosystem pipelines are covered | none read | partial | medium |
| actions-supply-chain-incidents | What did tj-actions, Trivy tag rewrite, nx, Ultralytics teach about mutable tags and imposter commits? | Justifies pin/lock rules with dated cases | [nesbitt](https://nesbitt.io/2026/04/28/github-actions-is-the-weakest-link) | no | medium |
| yaml-footguns | Which YAML traps bite CI (anchors unsupported/supported per platform, `on:` booleans, multiline scalars)? | Not covered by anything read; needs fetch | none | no | medium |
| gl-include-merge | How do same-named jobs from includes merge, and what order wins? | Components doc says jobs merge by name; no ordering rules stated | [components](https://docs.gitlab.com/ci/components/) | no | medium |
| gl-spec-limits | What do the `spec` 256 KiB cap (19.7) and 100-components-per-project limit (18.5) affect? | Authoring ceiling | [components](https://docs.gitlab.com/ci/components/) | no | low |

## Surprises

- Workflow lockfiles went GA 2026-10-28 and docs say SHA pinning is "no longer necessary" for onboarded workflows, yet reusable-workflow `uses:` still needs a full SHA.
- `pull_request_target` is blocked by default in public repos from 2026-12-02. Any rule teaching the old pattern is now wrong.
- `cache-mode` exists (2026-09); low-trust triggers are read-only against the default-branch cache.
- Node 20 is gone (2026-09-23) and `ubuntu-latest` moved to 26; stale-era examples fail.
- GitLab Functions is still labelled experimental, with Git-repository loading deprecated and OCI loading arriving in Runner 18.9.
- GitLab's official migration page (undated) shows `v3` artifact and cache actions and a deploy job without `needs:`; treat it as illustrative only.
- No source found measuring LLM-invented action inputs; the "outdated majors" complaint is from skill authors, not studies.
- A GitHub allowed-actions policy does not restrict local `uses: ./path` actions.

## Sources

| URL | what | date/era | |
|---|---|---|---|
| https://docs.gitlab.com/ci/migration/github_actions/ | GitLab migration guide | undated, 2026 | F |
| https://docs.github.com/en/actions/reference/security/secure-use | GitHub secure-use reference | 2026 | F |
| https://blog.yossarian.net/2025/06/11/github-actions-policies-dumb-bypass | policy bypass post | 2025-06 | F |
| https://docs.github.com/en/actions/concepts/security/openid-connect | OIDC concept | 2026 (mentions 2026-07-15) | F |
| https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching | cache reference | 2026 | F |
| https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs | skipped runs/checks | 2026 | F |
| https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue | merge queue | 2026 | F |
| https://docs.gitlab.com/ci/pipelines/merge_trains/ | merge trains | 2026 | F |
| https://docs.gitlab.com/ci/steps/ | GitLab Functions | 2026 | F |
| https://nesbitt.io/2026/04/28/github-actions-is-the-weakest-link | incident synthesis | 2026-04 | F |
| https://blog.github.com/changelog/?label=actions | Actions changelog Aug-Dec 2026 | 2026 | F |
| https://docs.gitlab.com/ci/secrets/id_token_authentication/ | GitLab id_tokens | 2026 | F |
| https://docs.gitlab.com/ci/jobs/job_rules/ | rules docs | 2026 | F |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | workflow syntax (first 100k chars) | 2026 | F |
| https://docs.gitlab.com/ci/components/ | CI/CD components | 2026 | F |
| https://docs.gitlab.com/ci/pipelines/downstream_pipelines/ | downstream pipelines | 2026 | F |
| https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles | lockfiles | 2026-10 | F |
| https://docs.gitlab.com/ci/jobs/ci_job_token/ | job token | 2026 | F |
| https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/ | PRT block | 2026-11-02 | S |
| https://arxiv.org/html/2509.20277v1 | LLM supply-chain study | 2025-09 | S |
| https://arxiv.org/html/2605.07135v1 | agentic workflow injection | 2026-05 | S |
| https://github.com/retlehs/gh-actions | agent skill for current Actions versions | 2026 | S |
| https://blog.3mdeb.com/2026/2026-04-27-stop-rewriting-your-pipelines/ | Docker + Taskfile portability | 2026-04 | S |
| https://prefix.dev/blog/portable-ci-with-pixi | pixi portable CI | n/d | S |
| https://earthly.dev/blog/shutting-down-earthfiles-cloud/ | Earthly Cloud shutdown | 2025 | S |
| https://docs.zizmor.sh/audits/ | zizmor audits | 2026 | S |
| https://raw.githubusercontent.com/firecow/gitlab-ci-local/master/README.md | gitlab-ci-local | 2026 | S |
| https://blog.gradle.org/how-we-handle-flaky-tests-in-gradle | flaky handling | n/d | S |
| https://github.blog/engineering/reducing-flaky-builds-by-18x/ | flaky handling | n/d | S |
| https://handbook.gitlab.com/handbook/engineering/infrastructure/engineering-productivity/flaky-tests-management-and-processes | GitLab flaky process | n/d | S |
| https://depot.dev/docs/github-actions/overview | vendor runners (claims) | 2026 | S |
