---
title: "CI topic map: 9 scouts and 5 audits deduplicated, wave 1 selected (29 dives in 10 groups)"
program: ci
phase: 3
model: claude-opus-5-5
date: 2026-12-11
wave: "1 selected, backlog for 2"
candidates_deduplicated: 125
inputs:
  - .agents/research/ci-frame.md
  - .agents/research/ci-topic-map/scratch/brief.md
  - .agents/research/ci-topic-map/gha-canonical.md
  - .agents/research/ci-topic-map/gha-codified-security.md
  - .agents/research/ci-topic-map/gha-failures.md
  - .agents/research/ci-topic-map/gha-recent-shifts.md
  - .agents/research/ci-topic-map/gitlab-canonical.md
  - .agents/research/ci-topic-map/gitlab-components-practice.md
  - .agents/research/ci-topic-map/gitlab-functions.md
  - .agents/research/ci-topic-map/gitlab-recent-shifts.md
  - .agents/research/ci-topic-map/cross-platform-practice.md
  - .agents/research/ci-audit/catalog-inventory.md
  - .agents/research/ci-audit/fleet-github-posture.md
  - .agents/research/ci-audit/fleet-github-shape.md
  - .agents/research/ci-audit/github-exemplars.md
  - .agents/research/ci-audit/gitlab-exemplars.md
  - .claude/skills/research-lang/references/wave-plan.md
  - .claude/skills/research-lang/references/rule-distillation.md
---

# CI topic map (phase 3)

## How to read this

- **Every row is a question.** Rows merge scout candidates by mechanism, not
  by title. `sources` keeps every scout slug that fed the row as
  `scout:slug`. Scout keys: `can` gha-canonical, `sec` gha-codified-security,
  `fai` gha-failures, `shi` gha-recent-shifts, `glc` gitlab-canonical, `glp`
  gitlab-components-practice, `glf` gitlab-functions, `gls`
  gitlab-recent-shifts, `xp` cross-platform-practice.
- Audit keys: [cat] `ci-audit/catalog-inventory.md`, [pos]
  `ci-audit/fleet-github-posture.md`, [shape] `ci-audit/fleet-github-shape.md`,
  [ghx] `ci-audit/github-exemplars.md`, [glx] `ci-audit/gitlab-exemplars.md`.
- **Coverage** is against the catalog as audited in [cat]: *covered* (a
  published row answers it for any repository), *partial* (rows touch it,
  usually language-bound and loaded on the wrong glob, ids named),
  *uncovered* (zero rows; [cat] "Gaps").
- **Priority** is judged against this project: published, team-agnostic
  agent rules for GitHub Actions, GitLab CI/CD Components and GitLab
  Functions, grounded in the measured fleet and exemplars. It is not a
  judgement of CI in general.
- **Dive** names the wave-1 dive that owns the row, or `deferred`.

[cat]: ci-audit/catalog-inventory.md
[pos]: ci-audit/fleet-github-posture.md
[shape]: ci-audit/fleet-github-shape.md
[ghx]: ci-audit/github-exemplars.md
[glx]: ci-audit/gitlab-exemplars.md
[frame]: ci-frame.md

Contents: The map (11 areas) · Scout conflicts · Artifact set (revised) ·
Selected for wave 1 · Deferred

## The map

### GitHub Actions: trust boundaries and secrets

| slug | question | sources | coverage | priority | dive |
|---|---|---|---|---|---|
| gha-untrusted-input | Which `${{ }}` contexts carry attacker text, and how is it kept out of `run:`, `actions/github-script`, templated action inputs and agent prompts, given env indirection "won't make the input trusted"? | can:expr-injection, sec:expr-injection, fai:expression-injection, fai:env-indirection-limits, xp:gha-expression-injection | partial: SH-CI-07/08/23/24 own shell in `run:`; PY-GATE-05 has no attacker set; nothing on `github-script` or action inputs | high: every scanner flags it; 56 core and 900 contrib `template-injection` High ([shape]); the shared `actions/reusable-workflows` check-dist carries it ([ghx] §2) | gha-untrusted-input |
| gha-bot-conditions | Why is `github.actor == 'dependabot[bot]'` spoofable and what replaces it? | sec:unsafe-bot-checks | uncovered | medium: auto-merge flows; zizmor `bot-conditions` is checkable | gha-untrusted-input |
| gha-env-file-injection | How do untrusted values written to `$GITHUB_ENV`/`$GITHUB_PATH`/`$GITHUB_OUTPUT` inject, and what delimiter and size rules apply? | sec:env-file-injection, can:action-io-limits, fai:env-file-commands | partial: SH-CI-09/10 | medium: zizmor `github-env` 3 core hits; one secret-to-`GITHUB_ENV` site ([pos] §4) | gha-untrusted-input |
| gha-privileged-triggers | When are `pull_request_target`, `workflow_run` and `issue_comment` safe after the 2026-12-02 public-repo default block and the 2025-12-08 source-ref change, and what is the two-workflow split? | can:pr-target-workflow-run, sec:prt-default-block, sec:pwn-request, fai:pull-request-target-rules, fai:pwn-request-residuals, shi:pr-target-default-block, shi:pr-target-source-ref, xp:gha-prt-default-block, xp:gha-fork-pr-secrets, can:fork-pr-secrets | partial: rust CI-14 only, loaded on Cargo files ([cat] smell 3) | high: enforcement is 9 days old; agents still teach the old pattern; fleet has 3 PRT, 5 `workflow_run`, 122 `issue_comment` workflows ([pos] §2) | gha-privileged-triggers |
| gha-checkout-v7-guard | What does `actions/checkout` v7 and its 2026-07-20 backport refuse, what does it miss (`git fetch`, `gh pr checkout`, `issue_comment`), and why do SHA pins not receive it? | sec:checkout-v7-guard, fai:checkout-v7-guard, shi:checkout-v7-fork-guard | partial: rust CI-14 | high: pinning and the guard conflict; checkout sits on 7 refs in the fleet ([pos] §9) | gha-privileged-triggers |
| gha-artifact-poisoning | Does a privileged `workflow_run` treat downloaded PR artifacts as data only? | sec:artifact-poisoning, fai:pwn-request-residuals | uncovered | medium: residual after the 2026 defaults; fleet `lighthouse-comment.yml` is the worked good case ([pos] §2) | gha-privileged-triggers |
| gha-required-check-forgery | How are required checks bound to an app so a forged status or a stale workflow cannot satisfy them? | fai:required-check-binding, fai:leftover-workflows-and-bots | uncovered | medium: WFX Phantom 2026-11; settings, partly checkable | gha-run-gates |
| gha-token-permissions | What is the least `permissions:` block (root `{}` versus `contents: read`, per-job grants, new scopes `attestations`, `artifact-metadata`, `models`), and what do unlisted scopes become? | can:token-permissions, sec:token-perms, fai:token-permissions, xp:gha-token-permissions, shi:artifact-metadata-perm | partial and conflicting: rust CI-01 `{}`, GRADLE-CI-10 `contents: read`, CS-CI-08 R6 ([cat] duplicates) | high: 450 contrib jobs run on a repo-default write token ([pos] §4); the catalog contradicts itself | gha-token-secrets-oidc |
| gha-secrets-scoping | How little should a job see: `secrets: inherit`, `toJSON(secrets)`, env-scoped secrets, and the scoped-secrets roadmap? | can:secrets-inherit-scoping, sec:secrets-scope, fai:secrets-scoping, shi:scoped-secrets | uncovered | high: roadmap removes implicit passing; 7 `secrets: inherit` in core ([pos] §4) | gha-token-secrets-oidc |
| gha-oidc-trust | How are cloud and registry trust conditions written on OIDC claims (`sub`, `job_workflow_ref`, the immutable subject for repos created after 2026-07-15), and is `id-token: write` confined to the publish job? | can:oidc-trust, sec:oidc-trusted-publish, fai:oidc-trusted-publishing-scope, fai:provenance-not-trust, xp:oidc-federation-both | partial: seven language-specific trusted-publishing rows ([cat] duplicates) | high: TanStack published valid provenance from a poisoned pipeline; fleet publishes in the build job twice ([pos] smell 3) | gha-token-secrets-oidc |
| gha-environments | What do environments gate (reviewers, branch and tag policies, wait timers), which rules are plan-limited, and when is an environment decoration only? | can:env-protection | uncovered | medium: 14 of 41 fleet environments gate nothing ([pos] §4) | gha-token-secrets-oidc |
| gha-artipacked | When must `persist-credentials: false` be set, does checkout v6+ still leak, and what may be uploaded? | sec:artipacked, fai:persist-credentials-artifacts | partial: rust CI-03 only | high: 1,459 contrib and 54 core `artipacked` ([shape]) | gha-cache-artifact-trust |
| gha-cache-trust | Which triggers may write which cache under `cache-mode` (`read`, `write`, `write-only`, `none`), and must release jobs restore any cache? | can:cache-poisoning-mode, sec:cache-poisoning, fai:cache-poisoning, fai:cache-mode-keyword, fai:release-without-cache, shi:cache-mode-keyword, shi:cache-poisoning-keys, xp:gha-cache-poisoning-cache-mode | partial: BZL-CACHE-01, GRADLE-CI-03, rust CI-09 | high: new keyword unknown to models; actionlint 1.7.12 rejects it; 43 privileged jobs restore a cache ([pos] §6) | gha-cache-artifact-trust |
| gha-ai-agents-in-workflows | Which triggers, tokens and tools may an LLM agent get inside a workflow that reads issue or PR text (Claude Code action, gh-aw, Copilot setup steps)? | sec:prompt-injection-agents, fai:ai-agent-in-workflow, xp:agentic-workflow-injection, shi:agentic-workflows, shi:copilot-setup-steps | uncovered | high: this project ships agent config; Clinejection started at an issue title; fleet runs 122 `claude.yml`, one with `--allowedTools '*'` ([pos] smell 13) | ci-agents-in-pipelines |
| gha-self-hosted | When is a self-hosted runner acceptable (ephemeral, JIT, never on public PR triggers), and what persists between jobs? | can:self-hosted-risk, sec:self-hosted-runner-risk, fai:self-hosted-runner-state, shi:selfhosted-runner-versions | partial: one telemetry fact | low: 0 self-hosted jobs in 2,799 ([pos] §1) | deferred |
| gha-egress | Is runtime egress control (harden-runner, the roadmap L7 firewall) worth a rule, and what does it miss off Linux? | sec:egress-control, fai:egress-and-runner-hardening, shi:egress-firewall | uncovered | low: roadmap item, vendor tool, paid on private repos | deferred |
| gha-org-policy | What do org controls add (SHA-pinning policy, allow and block lists, event policies, "Actions may approve PRs", CODEOWNERS on `.github/`), and what bypasses them (local `uses: ./`)? | sec:sha-pin-policy-org, sec:codeowners-workflows, sec:pr-approve-restrict, can:sha-enforce-policy, can:policy-driven-exec, shi:sha-pin-policy, shi:policy-driven-execution, xp:actions-policy-bypass | partial: github-presence | medium: settings not files; 1 of 134 repos enforces SHA pinning ([pos] §0); pinning policy part is in gha-pin-or-lock | gha-pin-or-lock (SHA policy only); rest deferred |
| gha-legacy-commands | Which legacy mechanisms still appear (`ACTIONS_ALLOW_UNSECURE_COMMANDS`, `set-output`, debug enabling)? | sec:debug-and-insecure, can:deprecated-cmds-quirks | partial: SH-CI-09 | low: scanners catch it | deferred |

### GitHub Actions: supply chain

| slug | question | sources | coverage | priority | dive |
|---|---|---|---|---|---|
| gha-pin-or-lock | In late 2026 is a reference a 40-hex SHA, a tag on an immutable release, or a `.github/workflows/actions.lock` entry, and what does each leave unprotected (reusable-workflow calls, transitive composite steps)? | can:pin-policy-2026, can:lockfile-actions-lock, sec:action-pinning, sec:workflow-lockfile, fai:action-pinning-policy, fai:workflow-lockfile, shi:workflow-lockfiles, shi:sha-pin-limits, xp:gha-lockfile-vs-sha-pin | partial: eight language rows, three exemptions, two severities ([cat] smell 1) | high: GitHub now ranks the lockfile above SHA pins; the catalog's MUST is half-stale and self-contradicting | gha-pin-or-lock |
| gha-transitive-actions | How does a compromise two layers down (a composite inside a composite, an unpinned installer) reach a SHA-pinned caller? | fai:transitive-action-risk, shi:sha-pin-limits | uncovered | high: reviewdog to tj-actions; the Trivy advisory names a SHA-pinned action pulling unpinned `setup-trivy` | gha-pin-or-lock |
| gha-immutable-releases-consumer | Can a consumer rely on a tag whose publisher uses immutable releases, and does Scorecard count it as pinned? | can:immutable-releases, sec:immutable-releases, shi:immutable-releases-for-actions | partial: CH-GH-10 covers Releases, not action consumption | high: changes "tags are mutable", the premise of every pin row | gha-pin-or-lock |
| gha-unpinned-artifacts | Are container images, `curl \| sh` installers and `releases/latest` downloads inside workflows pinned by digest or in-repo checksum? | [pos] §9, [shape] zizmor `unpinned-images` | uncovered | medium: 6 unpinned images and 3 `latest` downloads in write-token jobs ([pos] smell 9) | gha-pin-or-lock |
| gha-pin-verification | How is a pin verified: impostor and fork-network commits, `ref-confusion`, `ref-version-mismatch`, stale refs, known-vulnerable actions that Dependabot alerts skip for SHA pins? | sec:imposter-commit, sec:pin-comment-drift, sec:known-vuln-actions, fai:pin-bypass-impostor | uncovered | high: a critical advisory sat six weeks in two fleet publish jobs; 47 comment mismatches; online audits run nowhere in fleet CI ([pos] §0, §7) | gha-dependency-updates |
| gha-update-cadence | What cooldown, grouping and auto-merge policy do Dependabot (default 3-day cooldown since 2026-07-14) and Renovate need for actions? | sec:dependabot-cooldown, fai:dependabot-cooldown, shi:dependabot-cooldown, shi:dependabot-groups-actions | partial: GRADLE-CI-12, NIX-INP-11 | high: 8 of 23 core repos have no updater; 0-day automerge from an unprotected trust root ([pos] smell 6) | gha-dependency-updates |
| gha-action-vetting | Should a workflow use a third-party action at all (superfluous, typosquat, archived, unverified creator)? | sec:action-source-vet | uncovered | medium: cheapest supply-chain cut; zizmor audits exist | gha-dependency-updates |
| gha-incidents-runbook | What did tj-actions (2025-03), Trivy (2026-03), Ultralytics, TanStack and WFX Phantom teach, and what does a responder rotate, delete and search? | can:supply-chain-incidents, sec:trivy-class-incident, shi:tag-hijack-incident, xp:actions-supply-chain-incidents, fai:incident-response-runbook | partial: CS-CI-08 cites tj-actions | medium: evidence for the pin rows plus one runbook | gha-dependency-updates |

### GitHub Actions: run control and expressions

| slug | question | sources | coverage | priority | dive |
|---|---|---|---|---|---|
| gha-needs-if | What does `needs` do on a failed, skipped or cancelled dependency, and when is `always()`, `!cancelled()` or `failure()` right? | can:if-failed-needs, fai:gate-job-needs-always | partial: PY-TEST-08, CS-CI-03, language-bound | high: fleet uses `always()` twice as often as `!cancelled()` ([shape]) | gha-run-gates |
| gha-required-checks | How do path filters, skipped jobs, required checks and `merge_group` interact, and what is the always-run aggregate gate? | can:path-filter-required-checks, fai:path-filter-required-check, xp:path-filter-required-check, xp:merge-queue-triggers | partial: rust CI-11 merge queue only | high: a filtered-out workflow blocks merge; 0 catalog rows | gha-run-gates |
| gha-token-no-retrigger | Why does a push or PR made with `GITHUB_TOKEN` start no workflow, and what are the exceptions? | can:token-no-retrigger, fai:token-triggered-events | uncovered | medium: "release PR has no CI"; the catalog's own announce PR depends on it ([pos] §8) | gha-run-gates |
| gha-concurrency | How are groups named so runs do not cancel each other, when must `cancel-in-progress` be off, and when is `queue: max` right? | can:concurrency-groups, can:concurrency-queue-max, fai:concurrency-groups, xp:gha-concurrency, sec:concurrency-limits | uncovered: 0 rows ([cat] gaps) | high: 11 of 49 core publish workflows lack it ([pos] §6); `queue:` is new | gha-concurrency-cost |
| gha-timeouts | What `timeout-minutes` does every job set, given the 360-minute default and a 24-hour token? | can:timeouts, fai:timeouts-and-cost | partial: CS-CI-03 numbers, PY-TEST-07 | high: 78 to 80 percent of fleet jobs have none ([shape], [pos] §4) | gha-concurrency-cost |
| gha-matrix | What do `fail-fast` (default true), `max-parallel`, include/exclude order, matrix output collisions and the 256-job cap do? | can:matrix-failfast-limits, fai:matrix-failfast-limits | partial: CS-CI-03 | medium: fleet already 97 percent `fail-fast: false` | gha-concurrency-cost |
| gha-runner-labels | Pin a runner label or float `-latest` (ubuntu-26.04, windows VS 2026, macOS 26 as of 2026-12), and how are image retirements tracked? | can:runner-labels-pinning, fai:runner-label-drift, shi:ubuntu-latest-26, shi:image-deprecation-cadence, shi:arm64-hosted, xp:runner-image-node-deadlines | partial and conflicting: CS-CI-02 versioned only, SH-CI-15 documents `-latest` | high: stale-era knowledge; 83 percent of jobs float ([shape]) | gha-concurrency-cost |
| gha-limits-keywords | Which hard limits and recent keywords (`queue`, `background`/`wait`/`cancel` steps, `snapshot`, schedule `timezone`) does an author need? | can:hosted-runner-limits, fai:background-steps, shi:background-steps, shi:reusable-limits | partial: telemetry facts | medium: facts-table material | gha-concurrency-cost |
| gha-expressions | Which coercion and truthiness traps bite (`'false'` truthy, case-insensitive compare, NaN, `fromJSON`), and which context is legal in which key? | can:expr-coercion, can:context-availability, fai:expression-coercion, fai:context-availability | uncovered | high: silent wrong branch; actionlint catches only part | gha-expressions-yaml |
| gha-unsound-conditions | Which `if:` forms never fire or always fire (block-scalar `if: \|`, `contains()` on a string, `a && '' \|\| b`)? | sec:unsound-conditions | uncovered | high: security checks that silently do nothing; zizmor audits exist | gha-expressions-yaml |
| gha-yaml-filters | Which YAML and filter-glob traps break workflows (anchors since 2025-09-18, `on` as boolean, `*` versus `**`, leading `*`/`!` quoting, the 3,000-file diff cap)? | can:filter-glob-pitfalls, shi:yaml-anchors, sec:yaml-anchors-actionlint, xp:yaml-footguns | uncovered | medium: the HANDOFF records a `: ` rejection by `grim build` | gha-expressions-yaml |
| gha-schedule | What silently kills `schedule` (default branch only, 60-day disable, top-of-hour delay, DST, `timezone`) and `workflow_run` chains (depth 3)? | can:schedule-trigger, fai:schedule-and-workflow-run | uncovered | medium: 150 scheduled contrib workflows | deferred (next) |
| gha-shell-defaults | What differs between implicit and explicit `shell:` on each OS? | fai:shell-defaults-traps | covered: SH-CI-01/02/05/13/14 | low: route to shell-quality | deferred |
| gha-check-run-edit | Can a workflow still rewrite an Actions check-run conclusion? | shi:check-run-status | uncovered | low: closed since 2025-03-31 | deferred |

### GitHub Actions: cache, artifacts, runtimes

| slug | question | sources | coverage | priority | dive |
|---|---|---|---|---|---|
| gha-cache-keys | How are keys and `restore-keys` built (hashFiles, prefix order, 512-char key, 7-day eviction, 10 GB LRU, PR merge-ref scope), and when does a cache thrash? | can:cache-keys-limits, fai:cache-keys-and-thrash, xp:cache-key-design | partial: rust CI-09, NIX-GATE-14; TEL-CI-10 and TEL-BUILD-01 read as opposed ([cat]) | high: speed and cost; one row must reconcile the two telemetry rows | gha-cache-artifact-trust |
| gha-artifacts | What do artifacts v4+ change (immutable, unique names, hidden files excluded, mid-run download, up/down major pairing), and what retention applies? | can:artifact-retention-immutability, fai:artifact-v4-semantics, shi:artifact-action-majors, xp:artifact-retention | uncovered: 0 rows | medium: 43 core uploads without `retention-days` ([shape]) | gha-cache-artifact-trust |
| gha-cache-backend | Which `actions/cache` majors still work after the legacy cache service shutdown? | shi:cache-backend-v2 | uncovered | low: facts row | gha-cache-artifact-trust |
| gha-node-runtime | Which `runs.using` is valid (`node24`; Node 20 removed 2026-09-23, opt-out gone), and how is a stale action found? | can:js-action-runtime, fai:node-runtime-deadlines, shi:node24-runtime | uncovered | high for authors: `node20` actions fail; slsa still ships 8 ([ghx]) | gha-action-authoring |
| gha-pricing | What do the 2026 hosted price cut and postponed self-hosted fee mean for design? | shi:pricing-2026, xp:runner-cost-engineering | uncovered | low: dates conflict, vendor claims | deferred |
| gha-arm32 | Are ARM32 runner actions retired? | shi:arm32-retire | uncovered | low: headline only | deferred |

### GitHub Actions: reuse units

| slug | question | sources | coverage | priority | dive |
|---|---|---|---|---|---|
| gha-reusable-workflows | What is a reusable workflow's contract (typed `workflow_call` inputs, defaults, declared secrets and outputs, permission downgrade only, env not crossing, 10 levels and 50 calls) and how is it referenced and re-run? | can:reusable-wf-limits, can:reusable-wf-ref-versioning, can:input-typing-defaults, sec:reusable-wf-contract, fai:reusable-workflow-limits, fai:workflow-call-inputs, shi:reusable-limits | uncovered: 5 mentions, 0 rows ([cat] gaps) | high: a core reuse unit; stale limits in training data; 37 untyped dispatch inputs ([shape]) | gha-reusable-workflows |
| gha-composite-actions | What breaks in composite actions (`shell:` per step, no `secrets` context, `required:` unenforced, outputs need `value`, no `pre`/`post`, `github.action_path`)? | can:composite-action-rules, fai:composite-action-footguns | partial: SH-CI-06 | high: the fleet's reuse unit; 16 of 17 return no outputs ([shape]) | gha-action-authoring |
| gha-js-docker-actions | When is a JavaScript or Docker action right, and what do `pre`/`post`, `GITHUB_STATE`, committed `dist/` and a check-dist job require? | can:docker-action-rules, can:action-pre-post-state, [ghx] §1-2 | uncovered | medium: 16 of 16 JS exemplars commit `dist/`, 13 check it ([ghx]) | gha-action-authoring |
| gha-self-repository-ref | What is the `$/` self-repository `uses:` syntax (July 2026), when does `./` resolve against the caller, and which tools accept it? | sec:local-action-self-ref, shi:self-repo-action-ref | uncovered | medium: zizmor flags 652 exemplar uses; actionlint rejects it ([ghx] §8) | gha-action-authoring |
| gha-unit-release | How is an action or reusable workflow versioned and released (immutable releases, immutable-actions publish, moving major tags by workflow, draft-first, `deprecationMessage`)? | [ghx] §4, sec:immutable-releases, shi:immutable-releases-for-actions | partial: CH-GH-10 | high: 0 rows; conventions repo has no major tag and pins untagged commits ([pos] §7) | gha-unit-test-release |
| gha-unit-testing | How is a reuse unit tested before release (local reference, OS matrix, assert steps, generated scenario workflows, `act`)? | xp:reuse-unit-testing, [ghx] §3 | uncovered | high: 0 files; an untested shared unit breaks every consumer | gha-unit-test-release |
| gha-generated-workflows | When a generator owns workflow files, what drift guard, banner and lint coverage keep them honest? | [shape] generated, [pos] smell 4 | uncovered | medium: 65 percent of fleet workflow files are generated and skip lint | deferred (next) |
| gha-org-templates | Can workflow templates live in a private `.github` repository? | shi:non-public-templates | uncovered | low | deferred |

### GitHub Actions: tooling

| slug | question | sources | coverage | priority | dive |
|---|---|---|---|---|---|
| gha-lint-stack | What do actionlint, zizmor (personas, online audits), CodeQL for Actions, poutine and octoscan each catch on planted defects, and which false positives come from tool staleness? | sec:actionlint-typecheck, sec:lint-stack, sec:pedantic-personas, sec:scorecard-as-gate, fai:static-analysis-stack, xp:ci-linters | partial: SH-CI-21 pins actionlint 1.7.12 and zizmor 1.30.1 | high: the Gate of the rule; 85 percent of exemplar actionlint hits are staleness ([ghx] §8) | gha-lint-calibration |
| gha-slsa-levels | What does SLSA Build L2/L3 take on Actions, and does caching rule it out? | sec:slsa-build-levels | partial: release skills | low: provenance belongs to the release skills | deferred |

### GitLab: components and inputs

| slug | question | sources | coverage | priority | dive |
|---|---|---|---|---|---|
| gl-inputs-contract | How do `type`, `default`, `options`, `regex` and input `rules` (18.7) make a safe contract, and when does an input lose its type? | glc:glci-inputs-typing, glc:glci-inputs-regex-quote, glp:input-typing-defaults-regex, gls:inputs-evolution | uncovered: 0 files | high: 59 percent of 1,260 exemplar inputs untyped; `regex` near unusable ([glx] §2) | gl-inputs-contract |
| gl-input-functions | Which interpolation functions (`expand_vars`, `truncate`, `split`, `default`, `posix_escape`) are safe in which order, and which limits bite (3 functions, 1 KB, 1 MB, 20 versus 500 inputs)? | glc:glci-inputs-functions, glc:glci-inputs-limits, glc:glci-inputs-array, glp:input-interpolation-functions-limits, gls:inputs-injection-escaping, gls:inputs-limits-gotchas | uncovered | high: agents reach for `posix_escape` as an injection fix; the docs say it is not one | gl-inputs-contract |
| gl-inputs-vs-variables | When are `spec:inputs` (component or pipeline-level, 17.11) right instead of CI/CD variables, and what do inputs not do? | glc:glci-pipeline-inputs, glp:inputs-vs-variables, gls:inputs-vs-variables, xp:gl-inputs-vs-variables | uncovered | high: GitLab recommends inputs since 17.7; variables fail silently empty | gl-inputs-contract |
| gl-spec-header | How is the `spec:` header laid out (`---` separator, empty `inputs` error, file-scoped resolution, `include:inputs`)? | glp:spec-header-and-separator | uncovered | high: mechanical and checkable | gl-inputs-contract |
| gl-three-syntaxes | When is `$[[ ]]`, `$VAR`, `${{ }}` (Functions) and `rules:if` each evaluated, and which belongs where? | glc:glci-interp-vs-var, glf:functions-expression-two-syntaxes, gls:functions-expression-contexts, glf:functions-vs-gha-expressions | uncovered | high: mixing them yields silent literals; GitHub habits make it worse | gl-component-design (components), gl-functions-run-local (Functions) |
| gl-component-layout | What is a valid component project (`templates/x.yml` or `templates/x/template.yml`, README, LICENSE, own pipeline) and which limits apply (100 components, 256 KiB spec, no `spec:include`)? | glc:glci-component-layout, gls:component-publish-rules, xp:gl-spec-limits | uncovered | high: wrong layout means no Catalog listing | gl-component-design |
| gl-component-hygiene | Which keywords must a component avoid (global `default`, top-level `image`, fixed stage and job names, literal hosts), and how do job names collide on merge? | glc:glci-component-hygiene, glp:component-name-collisions-and-globals, gls:component-merge-collisions | uncovered | high: a component merges into every consumer; exemplars expose `stage` (46 of 82) and `job_name`/`as` (36) ([glx] §2) | gl-component-design |
| gl-component-context | Where does `$[[ component.* ]]` (GA 18.7) work, and does it fail inside input defaults (issue 601160)? | glc:glci-component-context, glp:component-context-interpolation, gls:component-context | uncovered | medium: 0 exemplar uses; opentofu still hand-syncs a `version` input | gl-component-design |
| gl-rules-as-input | How does a component let consumers set `rules` without breaking its default? | glp:rules-exposed-via-inputs | uncovered | medium: 18 exemplar files; FIXME on null defaults | gl-component-design |
| gl-mr-rules-from-include | Why do MR pipelines not start when `merge_request_event` rules arrive only through an include or component? | glc:glci-mr-rules-in-include | uncovered | high: a component cannot ship "run on MR" alone | gl-rules-workflow |
| gl-breaking-changes | What counts as a breaking change for a component (new required input, tighter validation, new nodes consumers override, runner or tier requirement)? | glp:component-breaking-change-taxonomy | uncovered | high: semver honesty is the consumer's only protection | gl-component-design |
| gl-component-versions | How do `@sha`, tag, branch, `~latest` and partial semver resolve (pre-releases excluded), and what should a consumer pin? | glc:glci-component-versioning, glp:component-version-pinning, gls:component-version-pinning, xp:gl-component-versioning | uncovered | high: 0 exemplar READMEs show a SHA though the docs rank it first ([glx] §3) | gl-component-consume |
| gl-component-release | What must a tag pipeline satisfy to publish (`release:` keyword not the Releases API, semver tag, README, description, one template), and which release image is current? | glc:glci-component-release, glp:component-release-gates, gls:component-publish-rules | uncovered | high: 15 of 24 exemplars release; images split `cli:latest` versus untagged `release-cli` | gl-component-test-release |
| gl-component-testing | How does a component test itself (`include` at `$CI_COMMIT_SHA`, jobs-API assertion, child-pipeline matrix over examples)? | glc:glci-component-test, glp:component-self-test-pipeline, gls:component-test-before-release | uncovered | high: the only supported pre-release route; 11 of 19 official repos use it | gl-component-test-release |
| gl-readme-drift | How is README input documentation kept equal to the spec? | [glx] §4 | uncovered | medium: 21 percent of input names absent from README; generated READMEs drift 0 | gl-component-test-release |
| gl-catalog-trust | What do verified-creator tiers, analytics and usage details tell a consumer? | glc:glci-catalog-trust, glp:component-analytics-and-deprecation, gls:catalog-trust-analytics | uncovered | low: informational | gl-component-consume |
| gl-cross-instance | How does a self-managed instance consume a gitlab.com component (mirror, re-release, `$CI_SERVER_FQDN`)? | glp:component-cross-instance | uncovered | medium: 24 literal-host README lines ([glx] §3) | gl-component-consume |
| gl-tbc-override-model | Which override model (variables plus hidden `.base` jobs, `!reference` hooks) suits a template library? | glp:tbc-override-and-adaptive-design | uncovered | low: one community's convention | deferred |

### GitLab: pipeline authoring

| slug | question | sources | coverage | priority | dive |
|---|---|---|---|---|---|
| gl-rules-only-except | Why `rules` over `only`/`except` (deprecated, no removal date), and why never both in one pipeline? | glc:glci-rules-vs-onlyexcept, glp:rules-vs-only-except, gls:rules-vs-only-except, xp:gl-rules-vs-only | uncovered | high: training data is full of `only:`; 0 exemplar uses | gl-rules-workflow |
| gl-duplicate-pipelines | How do branch and MR pipelines duplicate, and how do `workflow:rules` and `$CI_OPEN_MERGE_REQUESTS` stop it? | glc:glci-workflow-dup, glp:duplicate-pipelines-workflow-rules | uncovered | high: the commonest GitLab cost bug; Checkov CKV_GITLABCI_2 | gl-rules-workflow |
| gl-rules-changes | When is `rules:changes` always true (new branch, tag, schedule), and what do `compare_to` and the limits do? | glc:glci-rules-changes, glp:rules-changes-semantics, xp:gl-rules-changes | uncovered | high: path filters are the GitLab twin of the required-check trap | gl-rules-workflow |
| gl-manual-jobs | What does `when: manual` do to later rules and pipeline status (`allow_failure`, `manual_confirmation`)? | glc:glci-rules-manual | uncovered | medium | gl-rules-workflow |
| gl-include-merge | In what order do includes merge (last wins, main file last), and why do arrays (`script`, `rules`) replace instead of merge? | glc:glci-include-order, glp:include-merge-order, gls:include-merge-order, xp:gl-include-merge | uncovered | high: silent command loss in every consumer | gl-include-merge-dag |
| gl-include-limits | What limits and variable scopes apply to `include` (150 files, 30 s, `rules:exists` against the source project, `include:cache`)? | glc:glci-include-limits, glc:glci-include-rules, glp:include-limits-and-variables | uncovered | medium | gl-include-merge-dag |
| gl-yaml-reuse | When are `extends`, anchors and `!reference` right, and how do hashes merge versus arrays replace and `null` unset? | glc:glci-yaml-reuse | uncovered | high: 150 `extends` and 149 `!reference` in exemplars ([glx] §2) | gl-include-merge-dag |
| gl-yaml-quoting | Which YAML and quoting traps bite (octal `012345`, colon in `script`, `\|` versus `>`, `$` expansion, `variables: {}`)? | glc:glci-yaml-quoting, glp:yaml-footguns | partial: SH-CI-28/29 own the shell side | high: checkable with a parser | gl-include-merge-dag |
| gl-needs-dag | How do `needs`, stages, `optional`, `needs: []` and `dependencies` interact, and what fails pipeline creation? | glc:glci-needs-dag, glp:needs-vs-stages | uncovered | high | gl-include-merge-dag |
| gl-matrix | What are the `parallel:matrix` limits and `$[[ matrix.X ]]` rules (18.6)? | glc:glci-matrix | uncovered | medium | gl-include-merge-dag |
| gl-downstream | How do child, dynamic child and multi-project pipelines pass inputs and variables (`trigger:inputs`, `strategy: mirror` versus `depend`, depth 2)? | glc:glci-downstream, glp:child-pipeline-limits-and-vars, xp:gl-child-pipelines | uncovered | medium: exemplars test through child pipelines | deferred (next) |
| gl-artifacts-reports | What do `artifacts:reports`, `expire_in`, keep-latest and `artifacts:access` guarantee? | glc:glci-artifacts, glp:artifacts-reports-traps | uncovered | medium | deferred (next) |
| gl-cancel-timeout-retry | How do `workflow:auto_cancel`, `interruptible`, `resource_group`, `timeout` and `retry:when` (deprecations in 19.1) combine so deploys are never cancelled? | glc:glci-interruptible-cancel, glc:glci-retry-deprecations, glp:interruptible-timeout-retry, gls:retry-when-deprecations, gls:default-timeout-manual-confirm | uncovered | medium: the GitLab twin of gha-concurrency | deferred (next) |
| gl-merge-trains | What do merge trains require, and what breaks bot merges? | xp:gl-merge-trains | uncovered | low: Premium | deferred |
| gl-lint-reality | What do CI Lint, simulation, the lint API, `glab ci lint`, gitlab-ci-local and scanners (Checkov 3 checks, KICS) prove and miss? | glc:glci-lint-simulate, glp:pipeline-linting-reality, glp:ci-config-scanners | uncovered | high: the Gate of the GitLab rule; Lint was not run by any worker ([glx]) | gl-lint-calibration |
| gl-runner-image-defaults | What does an untagged job run on, and what fails on platform or `pull_policy` mismatch (Runner 19.1+, 19.5)? | glc:glci-runner-image-pin, glp:image-platform-and-pull-policy, gls:hosted-runner-defaults, gls:runner-security-changes | uncovered | medium | gl-cache-image-supply-chain |
| gl-docker-builds | When is DinD, socket binding or a daemonless builder right? | glp:dind-and-build-tooling | uncovered | low: build tooling, not pipeline authoring | deferred |
| gl-removals | Which keywords, templates, executors and API fields were removed or scheduled (Pages `publish`, Docker Machine 20.0, Terraform templates, size limits 19.6)? | gls:pages-keyword, gls:removed-templates, gls:removed-api-fields, gls:docker-machine-removal, gls:shell-executor-removals, gls:pipeline-zero-downtime-limits, gls:variable-size-limits, gls:cache-artifact-symlinks | uncovered | low: facts-table rows | deferred |

### GitLab: security

| slug | question | sources | coverage | priority | dive |
|---|---|---|---|---|---|
| gl-job-token | What may `CI_JOB_TOKEN` reach and push (allowlist, push off by default, JWT format default date), and what breaks? | glc:glci-job-token, glp:job-token-allowlist, gls:job-token-allowlist-push, gls:job-token-jwt-format, gls:job-token-registry-regression, xp:gl-job-token-allowlist | uncovered: 0 files | high: least privilege; the JWT date is disputed | gl-tokens-oidc |
| gl-id-tokens | How are `id_tokens` and cloud trust written (`aud`, `sub` with `ref_protected`, `project_id` over path, claims added 18.4 to 19.7), and what can a fork MR spoof (issue 548165)? | glc:glci-id-tokens, glp:id-token-oidc-claims, gls:id-token-claims-exchange, xp:oidc-federation-both | uncovered | high: OIDC rows are GitHub-only today | gl-tokens-oidc |
| gl-variables | What is the real variable precedence, what does masking guarantee, and who may set pipeline variables (`no_one_allowed` default)? | glc:glci-variable-precedence, glc:glci-variable-masking, glp:variables-precedence-and-masking, gls:variable-precedence-masking, glc:glci-pipeline-var-lockdown, gls:pipeline-variable-restriction | partial: SH-CI-29 quoting | high | gl-variables-secrets-forks |
| gl-secrets-delivery | Native Secrets Manager (GA 19.5, paid) or external providers, and how are secrets delivered to jobs? | glc:glci-secrets-manager, glp:secret-delivery-patterns, gls:native-secrets-manager | uncovered | medium | gl-variables-secrets-forks |
| gl-fork-mr | What do fork MR pipelines see, and what does "run in parent project" expose? | glc:glci-fork-mr, glp:fork-mr-secrets | uncovered | high: the GitLab twin of gha-privileged-triggers | gl-variables-secrets-forks |
| gl-cache-trust | How are cache keys and the protected/unprotected split set so a Developer cannot poison a cache (issue 494478)? | glc:glci-cache-keys, glp:cache-key-and-poisoning, gls:cache-keys-protected | uncovered | high | gl-cache-image-supply-chain |
| gl-supply-chain | How are images, tools and includes pinned (digests, `include:integrity`, no variables in image refs, no `:latest`)? | glc:glci-supply-chain, glc:glci-include-integrity, glp:include-source-trust, glp:image-and-tool-pinning, glp:component-supply-chain-hygiene, gls:include-integrity-cache | uncovered | high: 19 `:latest` and 0 digest defaults in official components ([glx] §2) | gl-cache-image-supply-chain (images, cache); gl-component-consume (includes) |
| gl-pipeline-policies | How do pipeline execution policies inject and override jobs, and what breaks consumers? | glc:glci-ppe, glp:policy-enforced-pipelines, gls:pipeline-execution-policies | uncovered | low: org governance, Ultimate | deferred |
| gl-protected-envs | How do protected environments and approvals gate deploys? | glc:glci-protected-env | uncovered | low | deferred |
| gl-dependency-proxy | How are Docker Hub limits avoided through the dependency proxy? | gls:dependency-proxy-auth | uncovered | low | deferred |

### GitLab Functions

| slug | question | sources | coverage | priority | dive |
|---|---|---|---|---|---|
| glf-status | What is the feature called, how mature is it (Experiment as of 2026-12), and may an agent recommend it for production? | glf:functions-name-maturity, gls:functions-name-maturity, glc:glci-functions-status, glp:gitlab-functions-status, xp:gl-functions-rename, glf:functions-job-keyword-docs-stale, glf:functions-breaking-0x | uncovered: 0 files | high: owner focus; every keyword was renamed; the keyword reference is stale | gl-functions-status-adoption |
| glf-vs-components | When is a Function right and when a Component, and how do they combine? | glf:functions-vs-components | uncovered | high: the core design decision for GitLab reuse | gl-functions-status-adoption |
| glf-run-keyword | Why does `run:` exclude `script`/`before_script`/`after_script`, and how is a job migrated incrementally? | glf:functions-no-script-with-run, gls:functions-run-keyword, glf:functions-migration-from-script | uncovered | high | gl-functions-status-adoption |
| glf-runner-requirements | Which runner version, executor and flag run functions (18.9 for OCI, `FF_USE_NATIVE_STEPS`, manual step-runner install), and what must the image contain? | glf:functions-runner-requirements, glf:functions-image-requirements, glf:functions-multi-platform | uncovered | high: docs eras disagree | gl-functions-status-adoption |
| glf-actions-bridge | Is `action:` (GitHub Actions via action-runner) a migration path? | glf:functions-github-actions-compat | uncovered | high: deprecated, pinned to `main`, tempting for GitHub-first teams | gl-functions-status-adoption |
| glf-file-layout | What does `func.yml` look like (two documents, identifiers, input types incl. `struct`), and what does the schema lack (`description`, `options`, `regex`)? | glf:functions-file-layout, glf:functions-input-types | uncovered | high | gl-functions-run-local |
| glf-contexts-types | Why is `${{ env.CI_COMMIT_SHA }}` empty, how are job variables read (`vars`), and what are Moa's type rules? | glf:functions-job-vars-not-env, glf:functions-moa-pitfalls | uncovered | high: the biggest porting trap | gl-functions-run-local |
| glf-outputs-env | How do outputs, `export_file`, `delegate`, `steps.<n>.outputs` and env precedence flow? | glf:functions-outputs-export, glf:functions-env-precedence, gls:functions-env-precedence-outputs | uncovered | high | gl-functions-run-local |
| glf-security | What can a function read (job variables, `CI_JOB_TOKEN`, files), can `${{ }}` inject into a `script` step, and what does `exec` argv change? | glf:functions-security-model, glf:functions-expression-injection, glf:functions-results-file-secrets, glf:functions-masking, glf:functions-exec-no-shell | uncovered | high: no sandbox; injection is empirically unverified | gl-functions-run-local |
| glf-failure-semantics | What happens on a step failure; is there any conditional or always-run cleanup? | glf:functions-failure-semantics | uncovered | medium | gl-functions-run-local |
| glf-testing | How is a function tested before release when the docs have no testing section? | glf:functions-testing | uncovered | high | gl-functions-run-local |
| glf-local-ref | How do relative `./` references resolve, and can one repo ship and use a function? | glf:functions-local-reference | uncovered | medium | gl-functions-run-local |
| glf-references | How is a function referenced immutably (OCI full semver or digest, explicit registry), and why must Git and dynamic references be avoided? | glf:functions-oci-reference-pinning, glf:functions-git-ref-deprecated, glf:functions-oci-short-ref-ambiguity, glf:functions-dynamic-ref, gls:functions-reference-sources | uncovered | high: a short ref silently falls back to deprecated Git | gl-functions-publish-pin |
| glf-publish | How is a function built, versioned and published to OCI (builtins, rc tags, no overwrite, the annotation-tag requirement)? | glf:functions-publish-pipeline, glf:functions-oci-tag-must-exist | uncovered | high: the release path of the third reuse unit | gl-functions-publish-pin |
| glf-registry-auth | How does a function pull from a private registry (`DOCKER_AUTH_CONFIG`, silent anonymous fallback)? | glf:functions-private-registry-auth | uncovered | medium | gl-functions-publish-pin |
| glf-catalog | Is there a catalog of functions? | glf:functions-catalog | uncovered | low: none found | gl-functions-publish-pin |
| glf-cache-artifacts | How do functions interact with `cache:`, `artifacts:`, `services:`? | glf:functions-cache-artifacts-interplay | uncovered | low: undocumented | deferred |

### Cross-platform

| slug | question | sources | coverage | priority | dive |
|---|---|---|---|---|---|
| ci-ai-authored-ci | How do LLMs characteristically get CI wrong (stale majors, invented inputs, missing permissions, timeouts and concurrency, GitHub syntax in GitLab), measured on cold drafts? | xp:ai-authored-ci | uncovered | high: the audience of this project; the scouts found no measurement | ci-agent-authoring-failures |
| ci-local-execution | What do act and gitlab-ci-local execute faithfully, what do they skip, and when is a local run evidence? | xp:ci-linters, glp:pipeline-linting-reality | uncovered | medium-high: feeds testing steps in three skills and ci-diagnose | ci-local-execution |
| ci-thin-pipeline | When does "thin CI, logic in a task runner" hold, can one unit serve two platforms, and where does it break (secrets, caching, OIDC)? | xp:one-unit-two-platforms, xp:thin-ci-limits, xp:portable-pipeline-tools | uncovered | medium: shapes the skills, not the rules | deferred (next) |
| ci-platform-migration | What differs between GitHub and GitLab when porting (isolation, checkout, artifacts, services, tokens), and what do importers leave manual? | xp:gh-gl-semantic-mismatch, xp:gha-importer-limits | uncovered | low-medium: migration is contrast only ([frame]) | deferred |
| ci-flaky-policy | When retry a job, retry a test, or quarantine? | xp:flaky-test-policy | uncovered | medium: search-only sources | deferred (next) |
| ci-release-trigger-shape | Tag push, release PR or dispatch: which structure, with which ancestry check and environment gate? | xp:release-trigger-shape | partial: per-language release skills | medium: 8 of 9 fleet tag releases skip the ancestry check ([pos] §6) | deferred (next) |
| ci-detection | How does a tool decide it runs in CI? | [cat] four definitions | partial: four conflicting rows | low here: not pipeline authoring; owner item | deferred (owner) |

## Scout conflicts

Each row: the fact in dispute, both sides, how to settle it, and the wave-1
dive that owns the settlement. A dive quotes the primary source verbatim.

| # | Fact in dispute | Side A | Side B | Settle by | Owner dive |
|---|---|---|---|---|---|
| 1 | Is `cache-mode` a real keyword, and what does it default to per trigger? | shape, shi, can, fai: GA 2026-09-10, values `read`/`write`/`write-only`/`none`, low-trust triggers default to read (shape read the changelog through a search summary only) | cat: cannot say whether real; actionlint 1.7.12 rejects it ("unexpected key"); zizmor 1.33.1 silent | Quote the workflow-syntax `cache-mode` section and the 2026-09-10 changelog; check actionlint `main` for support | gha-cache-artifact-trust (lint side: gha-lint-calibration) |
| 2 | What the workflow lockfile covers | secure-use (sec, fai, can): lockfile "supersedes SHA pinning", locks transitive composite steps | xp and SW-GATE-23: reusable-workflow `uses:` still needs a full SHA; roadmap planned a `dependencies:` section, shipped form differs | Quote the lockfile concept page and GA changelog; run `gh actions-lock` on a scratch repo if the extension exists | gha-pin-or-lock |
| 3 | Does the "require full-length SHA" policy apply to local `./` actions? | can (snippet): reports disagree | xp (yossarian 2025-06): allowed-actions policy does not restrict local actions | Fetch the 2025-08-15 changelog and the allowed-actions docs; quote | gha-pin-or-lock |
| 4 | First-party actions on tags | CS-CI-08 R7: `actions/*` may sit on a version tag; PY-GATE-06 SHOULD, third-party only | GRADLE-CI-09: "including first-party"; Scorecard counts immutable-release tags as pinned | Decide one policy from the pin dive's evidence; name which catalog rows it supersedes | gha-pin-or-lock |
| 5 | Is the `pull_request_target` default block enforced now? | shi: enforcement 2026-12-02 (moved from 11-02), brownouts 11-09 and 11-16; rust CI-14 asserts it | sec: docs still said "evaluate mode", enforcement after the date unconfirmed; xp: search only | Quote the 2026-11-02 changelog and the current securely-using page; state what a public repo sees today | gha-privileged-triggers |
| 6 | Which pins receive the checkout v7 guard backport | shi: floating `@v4` majors get it silently, SHA pins do not | fai: SHA, minor and patch pins excluded (same direction, different grain); rust CI-14 says "checkout v7 refuses" without the pin caveat | Quote the 2026-06-18 changelog backport paragraph; list the majors and tags moved | gha-privileged-triggers |
| 7 | Root token block: `{}` or `contents: read` | rust CI-01 and 125 of 201 fleet workflows: `permissions: {}` | GRADLE-CI-10: start from `contents: read`; CS-CI-08 R6: top or every job; Scorecard docks a missing top-level block | Read Scorecard Token-Permissions scoring and the workflow-syntax permissions table; decide one form | gha-token-secrets-oidc |
| 8 | Does checkout v6+ still leak the token (artipacked)? | cat (rust CI-03): v6 moved the token to a file under `$RUNNER_TEMP` | zizmor still reports 1,459 contrib and 54 core `artipacked`; sec: lower severity on v6+ | Read checkout's v6 release notes and zizmor's `artipacked` page; plant both and run zizmor | gha-cache-artifact-trust |
| 9 | Dependabot cooldown default | shi: default 3-day cooldown for version updates since 2026-07-14 | sec and zizmor: `dependabot-cooldown` flags a config without `cooldown` (min 7 days); 11 fleet hits | Quote the 2026-07-14 changelog and zizmor's audit text; run zizmor on a config without `cooldown` | gha-dependency-updates |
| 10 | Trivy 2026-03 incident facts | sec: 75 to 76 tags force-pushed, v0.69.4 (search) | shi: 76 of 77 tags, about 12 h, CVE-2026-33634 | Fetch GHSA-69fq-xp46-6x23 and quote counts and CVE | gha-dependency-updates |
| 11 | The `$/` self-repository syntax | sec (zizmor): GitHub supports it as of July 2026; shi: runner 2.335/2.338 accept it | can: "must be verified in a second source"; actionlint 1.7.12 rejects it; 2 of 24 exemplars use it | Quote GitHub docs or changelog and the runner release note; test actionlint `main` | gha-action-authoring |
| 12 | Reusable-workflow limits | can: 10 levels, 50 unique per top-level file | fai: 50 unique calls; shi: 50 workflows per run (was 20) | Quote the reusing-workflow-configurations limits and the 2025-11-06 changelog | gha-reusable-workflows |
| 13 | `ubuntu-latest` = 26.04, since when | cat (SH-CI-15): since 2026-11-24, runner-images PR 15381 | shi: gradual 2026-10-19 to 11-19, completion unconfirmed | Fetch the 2026-09-17 changelog and the runner-images README label table | gha-concurrency-cost |
| 14 | Do composite `required: true` inputs get enforced? | fai: not enforced | [ghx]: exemplars rarely use `required: true`; no measurement | Plant a composite with a required input, call it without the input under `act`, record | gha-action-authoring |
| 15 | Artifact retention changes | xp: retention changes landed 2026-10-01 | fai: upload-artifact default 90 days | Quote the 2026-10-01 changelog and the upload-artifact README | gha-cache-artifact-trust |
| 16 | zizmor `template-injection` High on `secrets.*` and `github.actor` in `run:` | zizmor: High (56 core, 900 contrib) | pos: masked secret and login-charset actor, hygiene not exploit | Read zizmor's audit text on the classes; decide whether a rule treats them as MUST or SHOULD | gha-untrusted-input |
| 17 | TEL-CI-10 versus TEL-BUILD-01 on cache keys | TEL-CI-10: every run-scoped cache key includes the attempt | TEL-BUILD-01: never put a per-run value into a build cache-key input | State the CI cache-key rule both can point at (run-scoped scratch versus build cache) | gha-cache-artifact-trust |
| 18 | actionlint is current | SH-CI-21 pins actionlint 1.7.12 as the gate | [ghx]: latest release 2026-03-30 predates `ubuntu-26.04`, `$/`, `cache-mode`; 85 percent of exemplar hits are staleness | Check releases and `main`; decide pin, config (`self-hosted-runner.labels`, ignores) or build from `main` | gha-lint-calibration |
| 19 | step-runner latest version | glx: CHANGELOG top v0.47.0 | glf: v0.46.0 released 2026-11-27, v0.47.0 unreleased at fetch | Query the releases API and tags; record both | gl-functions-status-adoption |
| 20 | Functions runner requirements | glf (README): `FF_USE_NATIVE_STEPS`, docker and docker-autoscaler only, not for production | glx (runner install page): helper binary on most executors, manual step-runner on Shell, SSH, Kubernetes, VirtualBox, Parallels, Custom, Instance and Windows Docker; tutorial: no flag, Runner 18.9 for OCI | Quote the install page, tutorial, README and runner feature-flag page; confirm by a local run | gl-functions-status-adoption |
| 21 | Functions spec fields and undeclared inputs | glx: schema has no `description`, `options`, `regex`; caller inputs not in spec are silently dropped | glf: input types `string, number, boolean, array, struct` from docs; no statement on dropping | Read `schema/v1/*.json` and run a function with a misspelt input | gl-functions-run-local |
| 22 | When `run:` arrived and what it needs | gls: introduced 17.3, flag removed 17.5, Runner 17.1+ | glf: keyword reference text is stale (`step:`, 17.1) and not authoritative | Quote both pages; state which a rule cites | gl-functions-status-adoption |
| 23 | Pipeline input limit | glc, glp: 20 inputs per pipeline (inputs page) | glc: 500 per section (YAML page), pipeline-level limit behind a flag | Quote both pages; test with gitlab-ci-local or lint where possible | gl-inputs-contract |
| 24 | Input `regex:` usability | glc: regex must not be wrapped in `/` | glx: 20+ regex lines commented out in opentofu citing gitlab-org/gitlab#477707 (empty strings rejected) | Fetch #477707 status; lint planted inputs | gl-inputs-contract |
| 25 | `$[[ component.* ]]` inside input defaults | docs: component context GA 18.7 | glp: issue 601160, literal text passes through, 11 silent scheduled failures | Fetch 601160 status; test where possible | gl-component-design |
| 26 | `include:integrity` | gls: introduced 17.9 | glp: not found in any page read; glc: listed, detail unread | Quote the `include:integrity` section of the YAML reference | gl-component-consume |
| 27 | Job-token JWT default | gls: planned default, no milestone, not mandatory in 19.0 | glc: search snippet claims a 19.0 breaking change | Quote the job-token page and the 19.0 breaking-changes entry | gl-tokens-oidc |
| 28 | Release image for the `release:` keyword | glx: `gitlab-org/cli:latest` per secret-detection comment (glab replaced release-cli) | glx: ruby and markdownlint still use untagged `release-cli` | Quote the `release` keyword docs on required tooling; decide the image and its pin | gl-component-test-release |
| 29 | `trigger:strategy: depend` | glc, glp: discouraged ("not recommended") in favour of `mirror` | glx: ruby, markdownlint and opentofu tests depend on it | Quote the downstream page; decide for component self-tests | gl-component-test-release |
| 30 | Secrets Manager tier | glc: GA 19.5 as a paid add-on via GitLab Credits | gls: GA 19.5, Premium/Ultimate plus credits, Runner 19.0+; a snippet said "Limited availability" | Quote the secrets-manager page and the GA post | gl-variables-secrets-forks |

## Artifact set (revised)

The frame's set holds, with three changes: the GitHub rule also loads on
Dependabot config, Functions lives inside the GitLab rule instead of being a
third rule, and the authoring skills are one per reuse unit, three in all.

### Rules

| Rule | Loads on (`paths`) | Body | Depth skill |
|---|---|---|---|
| `github-actions-quality` | `**/.github/workflows/*.yml`, `**/.github/workflows/*.yaml`, `**/action.yml`, `**/action.yaml`, `**/.github/workflows/actions.lock` (path confirmed by gha-pin-or-lock), `**/.github/dependabot.yml`, `**/.github/dependabot.yaml` | the Gate (actionlint and zizmor, pinned versions and config from gha-lint-calibration), about 20 non-negotiables, task routing table, Severity, Siblings | `github-actions-quality-reference` |
| `gitlab-ci-quality` | `**/.gitlab-ci.yml`, `**/.gitlab-ci.yaml`, `**/.gitlab/ci/**/*.yml`, `**/templates/*.yml`, `**/templates/*/template.yml`, `**/func.yml`, `**/step.yml` | the Gate (gl-lint-calibration), about 20 non-negotiables of which 3 to 5 are Functions rows under an Experiment banner, routing table, Severity, Siblings | `gitlab-ci-quality-reference` |

Glob notes. Every glob is underwritten by a platform requirement: GitHub
reads workflows only from `.github/workflows/` and actions only from
`action.y(a)ml`; the CI/CD Catalog requires `templates/<name>.yml` or
`templates/<name>/template.yml`; step-runner's default filenames are
`func.yml` and the deprecated `step.yml`. `.gitlab/ci/**` is convention, not
structure: a local include elsewhere (`ci/*.yml`) is missed, so the index
carries a subject-worded pointer ("editing a file a `.gitlab-ci.yml`
includes? this rule applies") and `ci-review` reads includes. The
`templates/*.yml` glob also matches Helm charts written as `.yml`; the cost is
a spurious load, not a miss, and in the fleet it matches 0 files (52 fleet
files under `templates/ci/` sit one level deeper). Measured co-load on a
workflow file today: `shell-quality`, `telemetry-quality`, `dotnet-build`,
109,474 B ([cat] contradiction 3); the new rule makes four.

**GitLab Functions lives in `gitlab-ci-quality`, not in its own rule.**
(1) The consumer side, a `run:` job, sits in `.gitlab-ci.yml`, which the
GitLab rule already loads on; a separate Functions rule would not load where
most Functions mistakes are made, the `$[[ ]]` versus `${{ }}` boundary.
(2) The feature is Experiment as of 2026-12 with 0.x step-runner releases
that break in minor versions; one depth file is cheaper to keep current than
a rule, its reference skill, a docs page and a publish entry. (3) Measured
adoption is near zero: the exemplar audit found only gitlab-org-owned
functions and no function catalog ([glx] §7). A second rule needs "a
genuinely different glob" (rule-distillation); `func.yml` is different, but
the shared consumer surface outweighs it. Promote Functions to its own rule
when GitLab labels it Beta and the depth file passes 15 rows.

### Support skills

`skills/github-actions-quality-reference/`: `SKILL.md`, `untrusted-input.md`,
`triggers.md`, `tokens-and-oidc.md`, `supply-chain.md`,
`cache-and-artifacts.md`, `run-control.md` (needs, gates, required checks,
concurrency, timeouts, matrix, runners), `expressions-and-yaml.md`,
`reusable-workflows.md`, `actions.md` (composite, JavaScript, Docker,
runtime, `$/`), `releasing-units.md` (test, version, release),
`agents-in-workflows.md`, `lint-stack.md`; `references/facts.md` (dated
versions, limits, enforcement dates, refresh 30 to 90 days); `checks/`
(scripts each dive's verification needs, `--self-test` plus `fixtures/`).

`skills/gitlab-ci-quality-reference/`: `SKILL.md`, `inputs.md`,
`components.md`, `catalog-release.md`, `consuming-components.md`,
`rules-and-workflow.md`, `includes-and-reuse.md`, `tokens-and-secrets.md`,
`supply-chain.md`, `functions.md` (Experiment banner, adoption gate),
`lint-and-local.md`; `references/facts.md`; `checks/`.

### Procedure skills

| Skill | Use when | Fed by |
|---|---|---|
| `ci-review` | reviewing a pipeline diff or a whole CI setup on either platform; runs the Gate, reads triggers, tokens, pins and reuse contracts, ranks findings | every group; ci-testing; ci-cross-platform |
| `ci-diagnose` | a red, slow, skipped or never-started pipeline on either platform: gather logs, classify, reproduce locally | ci-gha-workflow, ci-gitlab-pipelines, ci-testing (local execution) |
| `github-action-author` | creating, testing, versioning and releasing a composite, JavaScript or Docker action or a reusable workflow | ci-gha-reuse, ci-gha-supply-chain, ci-testing |
| `gitlab-component-author` | creating, testing and releasing a CI/CD Catalog component | ci-gitlab-components, ci-gitlab-pipelines, ci-testing |
| `gitlab-function-author` | creating, testing and publishing a GitLab Function; opens with the Experiment gate and refuses to make it a production default without the user's consent | ci-gitlab-functions |

**One `ci-review` and one `ci-diagnose` for both platforms, not one per
platform.** (1) The trigger phrases are platform-neutral ("review this
pipeline", "why is CI red"); two descriptions would split one intent and
cost about 100 tokens each in every session ([cat] authoring numbers).
(2) The procedure is the same shape on both platforms (gate, trust and
trigger read, token scope, pins, reuse contract); only commands and rule ids
differ, and those go in `references/github.md` and `references/gitlab.md`
inside each skill. (3) The measured precedent holds one review skill across
every language at 499 of 500 lines by citing ids instead of restating rows
(`telemetry-review`, [cat] set shape). Authoring skills stay per unit,
because their triggers ("write a GitHub Action" versus "publish a GitLab
component") and procedures (committed `dist/` and moving major tags; the
Catalog `release:` job; OCI publish builtins) share nothing.

### Bundle

`bundles/ci-essentials.toml`: rules `github-actions-quality`,
`gitlab-ci-quality`; skills `ci-review`, `ci-diagnose`,
`github-action-author`, `gitlab-component-author`, `gitlab-function-author`.
Reference skills arrive through `grim.requires`.

### ID prefixes

[cat] measured `GHA` and `GL` free as stems in rules, skills, docs, bundles
and README. Every family below starts with one of them, so none collides
with the 281 prefixes listed there (bare `CI`, `SH-CI`, `TEL-CI`, `GH`,
`CH-GH`, `PIPE`, `RUN`, `INP`, `ACT` included). The author reruns the [cat]
grep for `GHA-` and `GL-` before landing, because the validator does not
catch cross-set collisions ([cat] "ID prefixes").

| Prefix | Content | Fed by group |
|---|---|---|
| `GHA-SEC` | untrusted input, privileged triggers, checkout guard, artifact poisoning, env files, bot conditions, credential persistence | ci-gha-security |
| `GHA-TOK` | `permissions:`, secrets scope, OIDC trust, environments | ci-gha-security |
| `GHA-CACHE` | `cache-mode`, cache keys, artifacts, retention | ci-gha-security |
| `GHA-PIN` | pin or lock, immutable releases, transitive actions, image and installer pins, verification, update cadence, vetting | ci-gha-supply-chain |
| `GHA-FLOW` | needs and `if:`, aggregate gates, required checks, concurrency, timeouts, matrix, runner labels, expressions, YAML | ci-gha-workflow |
| `GHA-UNIT` | reusable workflows, composite, JavaScript and Docker actions, testing and releasing a unit | ci-gha-reuse |
| `GHA-AGENT` | agents running inside workflows | ci-cross-platform |
| `GHA-GATE` | the lint gate, tool versions and config | ci-testing |
| `GL-INPUT` | `spec:inputs`, interpolation functions, inputs versus variables | ci-gitlab-components |
| `GL-COMP` | component layout, hygiene, context, breaking changes | ci-gitlab-components |
| `GL-CAT` | testing, releasing and consuming components, version pins, includes trust | ci-gitlab-components |
| `GL-FLOW` | rules, workflow, includes, YAML reuse, needs | ci-gitlab-pipelines |
| `GL-SEC` | job token, ID tokens, variables, forks, cache, images | ci-gitlab-security |
| `GL-FUNC` | GitLab Functions | ci-gitlab-functions |
| `GL-GATE` | the GitLab lint and local-run gate | ci-testing |
| `GHA-F01…`, `GL-F01…` | dated facts in each `references/facts.md` (the `[A-Z]+-F[0-9]+` form) | all |

Skills define no rows; they cite these ids.

### Relation to existing rows (owner decisions)

The new rule owns GitHub Actions hardening; the language sets keep only what
is language-specific. Proposed fates, decided in consolidation and applied
only with the owner's consent, because they edit other sets:

| Existing id | Proposed fate | Why |
|---|---|---|
| rust CI-01, CI-02, CI-03, CI-06, CI-11, CI-14 | replace with a pointer to `GHA-*` | general Actions hardening loaded on Cargo files; invisible on a workflow edit ([cat] smell 3) |
| GRADLE-CI-09, -10; GO-REL-12; SW-GATE-23; NIX-GATE-12; PY-GATE-05, -06; CS-CI-08 R6, R7 | pointer to `GHA-PIN` and `GHA-TOK` | eight copies, three exemptions, two severities ([cat] smell 1) |
| SH-CI-07, -08, -23, -24 | keep; `GHA-SEC` cites them for shell | they own shell in `run:` and are correct |
| SH-CI-21 (gate pin actionlint 1.7.12, zizmor 1.30.1) | superseded by `GHA-GATE`, which points back for shell lint | one gate, current versions |
| TEL-CI-10, TEL-BUILD-01 | keep; `GHA-CACHE` states the shared cache-key rule and both point at it | conflict 17 |
| `dotnet-build` glob `.github/**/*.y*ml` | narrow to the .NET files it governs | a fourth co-loading rule on every workflow and Dependabot file ([cat] smell 2) |

## Selected for wave 1

Selection order, applied in turn: uncovered first; leverage for an agent
authoring or reviewing CI; where agents demonstrably get it wrong (stale
training data); where a rule can be checked. Result: 10 groups, 29 dives.
GitLab Functions has 3 dives, one running a real function locally. Both
platforms have a dedicated lint-calibration dive against planted wrong and
right files, and most other dives lint their own fixtures.

| group | dive | label | why it is in wave 1 |
|---|---|---|---|
| ci-gha-security | gha-untrusted-input | Attacker-controlled contexts and every sink they reach | top vulnerability class; env indirection limits unknown to models; partial coverage is shell-only |
| ci-gha-security | gha-privileged-triggers | Privileged triggers after the 2026 defaults | enforcement 9 days old; checkout guard conflicts with pinning; catalog row on the wrong glob |
| ci-gha-security | gha-token-secrets-oidc | Least token, scoped secrets and OIDC trust | catalog self-contradicts on the root block; 450 contrib jobs on a write default |
| ci-gha-security | gha-cache-artifact-trust | `cache-mode`, cache keys, credential persistence and artifacts | new keyword the linter rejects; 1,513 `artipacked`; two telemetry rows to reconcile |
| ci-gha-supply-chain | gha-pin-or-lock | SHA pin, immutable tag or lockfile in late 2026 | the most-restated catalog rule is half-stale; owner must pick one policy |
| ci-gha-supply-chain | gha-dependency-updates | Verifying pins and keeping them fresh | live critical advisory in fleet publish jobs; online audits run nowhere |
| ci-gha-workflow | gha-run-gates | Failure propagation, aggregate gates and required checks | 0 rows; path filters block merges; forged statuses |
| ci-gha-workflow | gha-concurrency-cost | Concurrency, timeouts, matrix and runner labels | 0 concurrency rows; 80 percent of jobs without timeouts; runner era facts |
| ci-gha-workflow | gha-expressions-yaml | Expression coercion, unsound conditions and YAML traps | silent wrong branches; scanner coverage partial; checkable by fixtures |
| ci-gha-reuse | gha-reusable-workflows | The reusable-workflow contract | 0 rows; stale limits in training data |
| ci-gha-reuse | gha-action-authoring | Composite, JavaScript and Docker actions in 2026 | the fleet's reuse unit; Node 20 gone; `$/` unknown to tools |
| ci-gha-reuse | gha-unit-test-release | Testing and releasing an action or reusable workflow | 0 rows; feeds `github-action-author` |
| ci-gitlab-components | gl-inputs-contract | `spec:inputs` as a typed, validated contract | 0 rows; 59 percent untyped in exemplars; `posix_escape` trap |
| ci-gitlab-components | gl-component-design | Component layout, hygiene and context | merges into every consumer; breaking-change taxonomy |
| ci-gitlab-components | gl-component-test-release | Self-test and Catalog release | the only supported test route; feeds `gitlab-component-author` |
| ci-gitlab-components | gl-component-consume | Consuming components: versions, pins, includes trust | 0 exemplar READMEs pin a SHA; `include:integrity` disputed |
| ci-gitlab-pipelines | gl-rules-workflow | `rules`, `workflow:rules`, duplicates and changes | training data full of `only:`; duplicate pipelines; MR rules from includes |
| ci-gitlab-pipelines | gl-include-merge-dag | Include merge, YAML reuse and `needs` | silent array replacement; parser-checkable traps |
| ci-gitlab-security | gl-tokens-oidc | Job token and ID tokens | 0 rows; JWT date disputed; fork `sub` report |
| ci-gitlab-security | gl-variables-secrets-forks | Variables, masking, secrets and fork MRs | precedence and masking misunderstood; fork exposure |
| ci-gitlab-security | gl-cache-image-supply-chain | Protected caches, images and runner defaults | `:latest` defaults; poisoning report open |
| ci-gitlab-functions | gl-functions-status-adoption | Name, maturity, runner support and the adoption gate | owner focus; every keyword renamed; docs eras disagree |
| ci-gitlab-functions | gl-functions-run-local | A real function run locally: syntax, contexts, outputs, security | the only way to settle injection and dropped inputs |
| ci-gitlab-functions | gl-functions-publish-pin | Publishing and referencing functions on OCI | Git fallback trap; release path of the third unit |
| ci-testing | gha-lint-calibration | What actionlint and zizmor catch versus a reading rule | defines `GHA-GATE`; tool staleness measured |
| ci-testing | gl-lint-calibration | What GitLab lint, schema and gitlab-ci-local catch | no worker has linted GitLab yet; defines `GL-GATE` |
| ci-testing | ci-local-execution | act and gitlab-ci-local fidelity | testing steps of three skills; `ci-diagnose` reproduction |
| ci-cross-platform | ci-agents-in-pipelines | LLM agents inside CI on both platforms | this project ships agent config; Clinejection; 122 fleet `claude.yml` |
| ci-cross-platform | ci-agent-authoring-failures | How agents write CI wrong, measured | the "AI-agent angle" of every rule, from measurement not anecdote |

The commissions are in
[`ci-topic-map/scratch/wave1.json`](ci-topic-map/scratch/wave1.json), one
object per dive, handed to the worker verbatim after the dive contract.

## Deferred

The wave-2 backlog. **Next** marks the ones to commission first.

| slug | reason | next |
|---|---|---|
| gl-cancel-timeout-retry | deploy safety on GitLab (`interruptible`, `resource_group`, `retry:when` deprecations 19.1, removal 20.0); twin of gha-concurrency | next |
| gl-downstream | child and multi-project pipelines; component self-tests rely on them; `strategy` decision waits on conflict 29 | next |
| ci-release-trigger-shape | 8 of 9 fleet tag releases skip ancestry; structure only, the ecosystem release skills own content | next |
| gha-generated-workflows | 65 percent of fleet workflow files are generated and skip lint; a pattern rule for generators | next |
| ci-thin-pipeline | decides how far skills push logic into task runners; sources were search-only | next |
| gha-schedule | silent cron death; 150 fleet scheduled workflows | next |
| ci-diagnose-signals (new) | log retrieval, rerun semantics, flaky classification per platform for `ci-diagnose`; wave 1 feeds it only indirectly | next |
| gl-artifacts-reports | report semantics in parent and child pipelines; medium | |
| ci-flaky-policy | sources search-only | |
| gha-self-hosted | 0 fleet jobs; relevant to adopters, low here | |
| gha-egress | roadmap and vendor tooling | |
| gha-org-policy (remainder) | event policies, approve setting, CODEOWNERS: settings, not files | |
| gha-legacy-commands | scanners already catch it | |
| gha-shell-defaults | covered by shell-quality | |
| gha-check-run-edit, gha-arm32, gha-pricing, gha-org-templates | low leverage or dates in conflict | |
| gha-slsa-levels | provenance belongs to the release skills | |
| gl-tbc-override-model | one community's convention | |
| gl-merge-trains, gl-pipeline-policies, gl-protected-envs, gl-dependency-proxy | Premium or Ultimate governance; low leverage for authoring | |
| gl-docker-builds | build tooling, not pipeline authoring | |
| gl-removals | facts-table rows; dives add what they meet | |
| glf-cache-artifacts | undocumented; wait for Beta | |
| ci-platform-migration | contrast only per the frame; a `ci-migrate` skill is not in this set | |
| ci-detection | four conflicting catalog definitions; owner item, not pipeline authoring | |

## Wave 2

Phase 6 (iterate), 2026-12-11. Every open question in the ten consolidations
and every Deferred row was sorted into three classes: (a) answerable now by
fetching primary sources or by a local experiment (actionlint, zizmor, act,
gitlab-ci-local, step-runner, CodeQL CLI, Renovate in local mode, gitlab-runner
in docker, and a throwaway GitLab CE container); (b) needs a live run on
github.com or gitlab.com, or a hosted token, which this program does not have:
recorded as **not measured**; (c) owner decision. 18 dives are commissioned
from (a). The commissions are in
[`ci-topic-map/scratch/wave2.json`](ci-topic-map/scratch/wave2.json), handed
to each worker verbatim after the dive contract.

**Local GitLab CE.** Eight dives start their own throwaway `gitlab/gitlab-ce`
19.x container with a docker-executor runner (memory-capped at 6 GB). Each
starts only with 10 GB free, gives the instance 30 minutes to become healthy,
and otherwise falls back to docs plus gitlab-ci-local, marking server claims
UNVERIFIED. This replaces the gitlab.com token for the CI Lint, Catalog,
downstream, retry and Functions questions. It does not replace gitlab.com for
tier defaults or Premium and Ultimate features. A result from a self-managed
CE carries its version and a caveat against gitlab.com 19.7.

### New groups

| Group | Prefix | Feeds | Why new |
|---|---|---|---|
| `ci-diagnose` | none: procedure content | `ci-diagnose` skill (`references/github.md`, `references/gitlab.md`) | No group owned failure signals, log retrieval or re-run semantics; wave 1 fed the skill only indirectly |
| `ci-structure` | none of its own: checkable rows continue `GHA-FLOW-29+` and `GL-FLOW-20+`, numbered at consolidation | `ci-review`, the three authoring skills, `GHA-FLOW`/`GL-FLOW` | Generated workflows, release trigger shape and thin pipelines are cross-platform structure decisions; `ci-gha-workflow` and `ci-gitlab-pipelines` are each single-platform |

### Commissions

| group | dive | label | settles |
|---|---|---|---|
| ci-gitlab-pipelines | gl-downstream | Child and multi-project pipelines: sources, strategy, status and variables | Deferred next; conflict 29; GL-CAT-02/03 file-per-variant; GL-FLOW-10 |
| ci-gitlab-pipelines | gl-cancel-timeout-retry | interruptible, auto-cancel, resource_group, timeout and retry on GitLab | Deferred next; `retry:when` deprecation dates; GL-FLOW-03 interplay |
| ci-gitlab-pipelines | gl-required-checks | Merge gating on GitLab: pipelines must succeed, skipped pipelines and filtered jobs | GL-FLOW-11 open question |
| ci-gitlab-security | gl-protected-envs | Protected environments and deployment approvals as the GitLab deploy gate | Deferred; GL-SEC-05 open question |
| ci-gitlab-security | gl-security-live | Server-side security claims measured on a local GitLab instance | Owner decision 2 (self-managed half); GL-SEC-04/06/13/14 |
| ci-gitlab-components | gl-catalog-live | Catalog publishing, tag forms, version immutability and consumer pins on a real instance | `v1.0.0`/`+build` tags; version immutability; Renovate; `CI_CATALOG_ROOT`; `$CI_SERVER_FQDN` in `remote:` |
| ci-gitlab-functions | glf-runner | A real `run:` job on gitlab-runner with the docker executor | GL-FUNC-10/14 promotion; `vars` scope; multi-arch fallback; v0.47.0 |
| ci-gha-workflow | gha-schedule | Scheduled workflows: silent cron death, drift and the 60-day disable | Deferred next; 150 fleet scheduled workflows |
| ci-gha-workflow | gha-event-payloads | Event payload shape traps: reading the wrong field for the event | ci-cross-platform request: `pull_request.*` under `issue_comment` |
| ci-gha-workflow | gha-keyword-availability | Availability, runner floors and GHES status of the 2025-2026 workflow keywords | `queue`, background steps, `case()` on GHES; `fromJSON('')` from runner source; `-latest` on larger runners |
| ci-gha-security | gha-trust-facts | Unsettled token, OIDC, cache-mode and advisory facts from primary sources | `models` scope, `ref_protected`, scoped secrets, artifact-metadata scope, GHSL-2025-091, EMU charset, cache-mode defaults from source, zizmor checkout audit name |
| ci-testing | gl-lint-live | CI Lint and pipeline simulation on a local GitLab CE: every queued server question | GL-GATE-09; conflicts 23 and 24; every queued CI Lint question from components, pipelines, functions and testing; glab exit codes |
| ci-testing | gha-lint-extend | CodeQL actions queries, zizmor auditor and action-metadata schema against the planted corpus | GHA-GATE-06/10/12; check-jsonschema on `action.yml`; `unpinned-images` on `runs.image` |
| ci-structure | gha-generated-workflows | Generated workflow files: render tests, drift guards and lint of the output | Deferred next; 65 percent of fleet files generated; GHA-GATE-09 |
| ci-structure | ci-release-trigger-shape | Release trigger shape: tag push, release PR or dispatch, with ancestry and gates | Deferred next; 8 of 9 fleet tag releases skip ancestry |
| ci-structure | ci-thin-pipeline | Thin CI with logic in a task runner: where it holds and where it breaks | Deferred next; scout sources were search-only |
| ci-diagnose | ci-diagnose-signals | Diagnosing GitHub Actions runs: signals, logs, classification and re-run semantics | Deferred next (GitHub half) |
| ci-diagnose | ci-diagnose-signals-gitlab | Diagnosing GitLab pipelines: statuses, failure reasons, glab retrieval and retry semantics | Deferred next (GitLab half) |

Class (a), not commissioned (wave-3 backlog): gha-immutable-releases (can
older releases become immutable; the API field for the setting);
ci-local-execution residuals (dummy `-s GITHUB_TOKEN`, cache scope by branch,
service hostnames in `container:`); claude-code-action write-access check and
auto-mode default (source read); gha-copilot-agent firewall scope (docs);
gl-cache 494478 fix content (18.7 security notes); component-body schema that
tolerates `$[[ ]]`; gl-artifacts-reports; ci-flaky-policy beyond what the two
diagnose dives cover; the remaining Deferred rows without "next".

### Not measured (b): needs a hosted run or token

Each is recorded in the owning consolidation as NOT MEASURED with the
experiment that would settle it. Wave-2 dives that touch one of them state the
same.

- **gha-run-gates:** the check state of a `!cancelled()` gate after a manual cancel (Pending, skipped-green or absent); whether `paths:` is ignored on `merge_group` in practice (docs side goes to gha-keyword-availability).
- **gha-reusable-workflows:** the check-run name of a called job (`caller / callee`); whether a callee `permissions:` above the caller ceiling is rejected or clamped.
- **gha-cache-artifact-trust:** hosted confirmation of per-trigger cache `read` defaults, callee `cache-mode` clamping and `ACTIONS_CACHE_MODE` visibility (source-side answers go to gha-trust-facts); whether an upload covering `$RUNNER_TEMP` reaches the checkout v6 credential file.
- **gha-privileged-triggers:** the `pull_request_target` default block observed on a public scratch repository, with its annotation text.
- **gha-token-secrets-oidc:** GCP attribute-condition and AWS `job_workflow_ref` trust conditions against real clouds.
- **gha-expressions-yaml:** `fromJSON('')` on a live runner (source reading goes to gha-keyword-availability).
- **gha-pin-or-lock:** Dependabot lockfile regeneration, version-comment rewrites and "Require lockfile" plan availability on a pushed repository.
- **gha-lint-stack:** zizmor online audits with a fork-PR `github.token` and on private action repositories; the `zizmorcore/zizmor-action` SARIF exit behaviour in a real run.
- **gha-action-authoring:** `INPUT_*` env vars for composite and Docker actions on the hosted runner.
- **gha-unit-test-release:** whether a draft release creates its tag at publish time.
- **gl-tokens-oidc:** a gitlab.com ID token `sub` with `ref_protected` (the CE value comes from gl-security-live); the 19.7 token-exchange contract in use; AWS GitLab.com condition keys against real AWS; GCP CEL `attribute_condition` against a real pool.
- **gl-variables-secrets-forks:** fork-in-parent default per gitlab.com tier (the CE default comes from gl-security-live).
- **Premium and Ultimate features:** protected environments and approvals in use, Secrets Manager, merge trains, pipeline execution policies, external status checks.
- **ci-agents-in-pipelines (GitLab):** a Duo flow on a fork MR description; pipeline-event triggers (18.9 Experiment).
- **gha-copilot-agent:** whether setup steps run inside the integrated firewall, observed.
- **ci-agent-authoring-failures:** the 12-prompt re-run across models and cutoffs, and the A/B with the rules loaded (needs model API access outside this program).

### Owner decisions (c)

Carried from the consolidations; none blocks wave 2.

- **Catalog supersession (edits other sets):** rust CI-01/02/03/06/11/14, GRADLE-CI-09/10/12, GO-REL-11/12, SW-GATE-23, SW-REL-16, NIX-GATE-12, NIX-INP-11, PY-GATE-05/06, PY-PKG-10, TS-PKG-16, REL-06, DN-REL-12, CS-CI-02/03, CS-CI-08 R6/R7, PY-TEST-07/08, SH-CI-15, SH-CI-21, SH-CI-29 scope line, TEL-CI-10 and TEL-BUILD-01 pointers, `dotnet-build` glob narrowing, `ci-gl-extract.py` extracting `run:` bodies.
- **GitHub policy:** confirm SHA pin as default over the lockfile tier (Tier L); whether GHA-PIN-01 stays MUST for every job or only privileged jobs; GHA-PIN-12 runbook placement; GHA-FLOW-12/28 timeout table as normative defaults or "about 2x p95"; GHA-UNIT-17 severity; actionlint exit plan (trigger for a fork); octoscan GHA-AGENT-14 waiting for a tagged release; whether the reference skill ships the hidden-content precheck script.
- **GitLab policy:** GL-CAT-10 SHA pins as MUST; GL-CAT-09 README input-table policy; GL-CAT-08 tag refusal (may the author skill push a tag after approval); minimum GitLab version targeted (gitlab.com current versus self-managed 18.x); GL-SEC-19 digest pins raised to MUST to match GHA-PIN; settings rules (GL-SEC-07/10/11/14/21) in the reference skill only; GL-FUNC-08 same-org pin form; refusal versus warning in `gitlab-function-author`; whether adopters give the MR lint job an `api`-scope token (GL-GATE-09) or accept `NOT RUN`; the MR-mode default of GL-FLOW-03.
- **Test bed:** a gitlab.com project with a token, or a GitHub scratch repository, for the not-measured list above. Wave 2 covers only the self-managed half through local CE.
- **Glob:** accept the spurious `templates/*.yml` load on `skills/telemetry-correlate/templates/otel-close-run.yml` or move that file.
- **Fleet follow-ups (findings only, fleet read-only):** public status of the three `pull_request_target` repositories; `grimoire-lore` `validate.yml:88-94` under checkout v7.0.1; the generator fix for 450 mirror jobs; required checks bound in 36 of 38 repositories; GHSA-5xjx in two release workflows; `copier` 0-day automerge; online zizmor; gate changes (zizmor 1.33.1 pedantic, drop `--no-online-audits`, lint generated files, shellcheck, actionlint shim, `self-repository` disable); conventions local-reference self-test, draft-plus-dispatch release, `v*` tag ruleset and `main` protection; `$/` adoption now or after actionlint #732; one reusable workflow for the `ocx` and `ocx-mirror` release pipelines; mirror `claude.yml` permission check, `--allowedTools '*'` in `ocx` `claude-write.yml`, `--permission-mode default`.
- **ci-detection:** four conflicting catalog definitions (deferred, owner item).
