# ci-essentials

The CI set in one install: the `github-actions-quality` and `gitlab-ci-quality`
rules, and the `ci-review`, `ci-diagnose`, `github-action-author`,
`gitlab-component-author` and `gitlab-function-author` skills.

```sh
grim add ghcr.io/ocx-sh/lore/ci-essentials
```

| Member | Kind | Covers |
|---|---|---|
| `github-actions-quality` | rule | A gate and 21 non-negotiables across twelve depth files: untrusted input, triggers, tokens and OIDC, pins, cache and artifacts, run control, expressions, reusable workflows, actions, releases, agents in workflows and the lint stack. Loads on workflow files, `action.yml`, Dependabot config and gate config |
| `gitlab-ci-quality` | rule | A gate and 22 non-negotiables across eleven depth files: rules and workflow, includes, run control and deploy safety, inputs, components, catalog release and consumption, tokens and secrets, images and caches, Functions and the lint stack. Loads on pipeline files, component templates and `func.yml` |
| `ci-review` | skill | The explicit trigger: grades a CI diff or setup on either platform and reports findings with rule ID, failure scenario and evidence class |
| `ci-diagnose` | skill | Classifies a red, stuck, skipped or never-started run from its status pair, quotes the cause and proposes at most one justified retry |
| `github-action-author` | skill | Authors, tests and releases a composite, JavaScript or Docker action or a reusable workflow |
| `gitlab-component-author` | skill | Authors, self-tests and releases a Catalog component |
| `gitlab-function-author` | skill | Authors, tests and publishes a GitLab Function behind the Experiment gate |

`github-actions-quality-reference` and `gitlab-ci-quality-reference` are not
members. They carry the depth files, checks scripts, templates and dated facts, and
the rules and skills require them, so grim installs them with them.

## Why two rules and five skills

The two rules bind on different files. GitHub workflow globs and GitLab pipeline
globs share no path, so one rule would load both halves on every match and pay
twice. `ci-review` and `ci-diagnose` cover both platforms with one procedure each,
because a rule only loads on an edit and a red run has no edit. The three authoring
skills are per reuse unit (a GitHub action, a GitLab component, a GitLab Function)
because their procedures share nothing.

The skills define no rows. They cite the rule IDs and never restate them.

## Relation to the language sets

The `rust-cargo`, `gradle-build`, `go-modules`, `swift-package`, `nix-quality`,
`python-quality`, `csharp-quality` and `shell-quality` sets each carry CI rows. Fifteen of
those rows now end with one sentence that names the owning row here, for example
`GHA-PIN-01` or `GHA-TOK-01`, and nothing else in them changed. Where the two differ,
the row here governs.

Two conflicts are settled this way:

- Pins. Some language rows exempt first-party `actions/*` and `github/*` from SHA
  pinning, and one is SHOULD. `GHA-PIN-01` is MUST for every owner with no exemption.
- Root permissions. Some rows write `permissions: {}` at the root and others start
  from `contents: read`. `GHA-TOK-01` settles it: root `{}` plus a block on every job.

## What is not in it

Shell inside `run:` and `script:` is `shell-quality`. Trace context and run identity
in CI is `telemetry-quality`. GitHub Enterprise Server, gitlab.com 19.7 and runners
other than docker on Linux were not measured, and other CI systems are out of scope.
GitLab Functions are an Experiment as of 2026-12.

The bundle names its members without a tag. It says these seven belong together.
Your `grimoire.lock` is what freezes them.

## Siblings

- **`shell-quality`**: the shell inside the steps and scripts these rules govern.
- **`telemetry-essentials`**: trace context across CI jobs and reruns.
