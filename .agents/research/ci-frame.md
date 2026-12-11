---
title: CI workflows — phase 0 frame
program: ci
date: 2026-12-11
method: research-lang, applied to a configuration domain (authoring, reusing, securing and testing CI pipeline definitions)
status: active
branch: "`ci-workflows` (worktree `~/.herdr/worktrees/grimoire-lore/ocx-lore-duo`)"
---

# CI workflows — the frame

Written before any worker was spawned. Everything below is a hypothesis the
grounding wave may overturn; corrections are appended at the bottom, never
edited into the body.

## The domain and its era

CI pipeline definitions as code, on two platforms and three reuse units:

- **GitHub Actions** — workflow files, reusable workflows, and the three
  action kinds (composite, JavaScript, Docker): authoring, reuse, security,
  testing, release.
- **GitLab CI/CD Components** — `spec:inputs`, `templates/`, the CI/CD
  Catalog, versioning and release, testing a component, consuming one
  through `include: component`. Plain `.gitlab-ci.yml` authoring is in scope
  as far as a component author or consumer needs it.
- **GitLab CI Functions** — the step-level reuse unit (`step.yml`, the
  step runner, the `run:` keyword; introduced as "CI/CD Steps" and renamed).
  Status, syntax and name are fetched, never recalled.

Era: late 2026. All three moved in the last 24 months (action pinning
policy and immutability, runner images and Node runtimes, cache and
artifact back ends, supply-chain incidents; GitLab inputs, catalog,
job-token and ID-token changes, the Functions rename and maturity), and
every worker's training data predates part of that. Keyword names,
maturity levels, versions and defaults are fetched and dated.

## The owner's request (the seed, not the scope)

"Create rules/skills for CI workflows with focus on GitHub Actions, GitLab
CI Components and GitLab CI Functions. Release the new agentic artifacts in
the end." Run with a large worker fan-out.

## Decisions carried into the program

| Decision | Value |
|---|---|
| Scope | The three focus areas above. Other CI systems (Buildkite, CircleCI, Jenkins, Azure Pipelines) only as migration sources or contrast |
| Other repositories | Read-only. The fleet is measured for grounding; public exemplars are cloned under `~/.cache/research-lang/exemplars/ci`. No pull requests, issues or commits elsewhere |
| Release | Granted by the request: merge the program pull request to `main` once CI is green, watch the publish workflow, merge the announce pull request it opens. Stop and report if CI is red twice on one SHA for a non-infrastructure reason |
| Already covered | CI run identity and trace context (`telemetry-quality`), per-language release workflows (`*-release` skills), shell inside `run:` blocks (`shell-quality`). Route to them; do not restate |

## The adopting codebases

The fleet under `/home/mherwig/dev` (`ocx-sh/*`, `grimoire-rs/*`): GitHub
Actions only, as far as a first look shows (no `.gitlab-ci.yml` found at
depth 4), with a shared `conventions` repository of composite actions and
generated workflow files. GitLab grounding therefore rests on public
exemplars (`gitlab.com/components/*`, catalog projects, the step-runner
repository), which a grounding worker clones and measures.

Published artifacts serve any team, so the fleet is one adopter among
many and nothing fleet-specific ships.

## The artifact set (hypothesis; the map revises it)

| Artifact | Kind | Loads on |
|---|---|---|
| `github-actions-quality` + `github-actions-quality-reference` | index rule + support skill | `.github/workflows/*.yml`, `**/action.yml` |
| `gitlab-ci-quality` + `gitlab-ci-quality-reference` | index rule + support skill | `.gitlab-ci.yml`, component `templates/**`, `step.yml` |
| `ci-review` | skill | reviewing a pipeline diff on either platform |
| `ci-diagnose` | skill | a red or slow pipeline |
| authoring skills (action, component, function) | skills | creating and releasing a reuse unit |
| `ci-essentials` | bundle | the set |

## Corrections

(none yet)
