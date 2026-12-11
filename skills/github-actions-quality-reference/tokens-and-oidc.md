---
title: Tokens, Secrets, Environments and OIDC in GitHub Actions
summary: The GHA-TOK rows and GHA-SEC-09 for the permissions model, credentialed jobs, secret passing, environment gates, OIDC trust conditions, scope-key spelling and checkout credential persistence
---

# Tokens, Secrets, Environments and OIDC in GitHub Actions

Owns what a job's token may do, which jobs may hold a credential, how secrets reach a step, which environment gates a publish, how cloud and registry trust is written, and whether checkout leaves a credential on disk. Untrusted text is GHA-SEC-01 to GHA-SEC-04, privileged triggers are GHA-SEC-05 to GHA-SEC-08, and caches in credentialed jobs are GHA-CACHE-01. Run every command from the repository root. `CHECKS` is `.claude/skills/github-actions-quality-reference/checks` (`$CLAUDE_CONFIG_DIR/skills/github-actions-quality-reference/checks` when installed globally).

Contents: [Dates and Versions](#dates-and-versions) · [Checkout Credentials](#checkout-credentials) ·
[Permissions and Credentialed Jobs](#permissions-and-credentialed-jobs) · [Secrets](#secrets) ·
[Environments and OIDC Trust](#environments-and-oidc-trust) · [Scope Keys](#scope-keys) ·
[Wrong and Right](#wrong-and-right) · [What Agents Get Wrong Here](#what-agents-get-wrong-here)

## Dates and Versions

Measured 2026-12-11 on planted fixtures. Tool versions and platform facts are in [references/facts.md](references/facts.md): actionlint 1.7.12 [GHA-F01] and its rejected scopes [GHA-F03], zizmor 1.33.1 [GHA-F04] and its `secrets-outside-env` persona [GHA-F08], the immutable OIDC `sub` [GHA-F19], the `artifact-metadata` scope [GHA-F20] and Scorecard 5.7.0 [GHA-F46]. IDs in this file are GHA-SEC-09 and GHA-TOK-01 to GHA-TOK-07 with no gap and no retired ID.

| Fact | Value (as of 2026-12) | Source and source date | Rows |
|---|---|---|---|
| checkout credential storage | since v6.0.0 the token lives in a file under `$RUNNER_TEMP`, readable by every later step; before v6 it sat in `.git/config` and was swept into workspace uploads | [checkout README](https://github.com/actions/checkout#readme); [v6.0.0](https://github.com/actions/checkout/releases/tag/v6.0.0), 2025-11-20 | SEC-09 |
| ArtiPACKED | "The directory contains the hidden .git folder that stores the persisted GITHUB_TOKEN" | [Unit 42](https://unit42.paloaltonetworks.com/github-repo-artifacts-leak-tokens/), 2024-08-13 | SEC-09 |
| zizmor `artipacked` | severity lowered on checkout v6 and later since zizmor 1.17.0 | [audits](https://docs.zizmor.sh/audits/), 2026-12 | SEC-09 |
| empty `permissions` block | Scorecard records `permissions: {}` as `PermissionLevelNone` (`checks/raw/permissions.go`, `validatePermissions`, main 2026-10-05), so root `{}` loses no score | [permissions.go](https://raw.githubusercontent.com/ossf/scorecard/main/checks/raw/permissions.go), 2026-10-05 | TOK-01 |
| job block versus tool silence | neither the root grep nor `zizmor --persona auditor` or `pedantic` flags a job without a block under root `{}`; `write-all` showed only under auditor or pedantic | local run of zizmor 1.33.1, 2026-12-11 | TOK-01 |
| `artifact-metadata` and `contents` | scope GA 2026-01-13 [GHA-F20]; `contents` for the artifact-metadata APIs was deprecated 2026-02-03 and the REST tables list only `artifact-metadata`; whether `contents` still works is not measured. `POST /repos/{owner}/{repo}/attestations` needs `attestations: write` alone | [changelog](https://blog.github.com/changelog/2026-01-13-new-fine-grained-permission-for-artifact-metadata-is-now-generally-available/), 2026-01-13; [REST](https://docs.github.com/en/rest/orgs/artifact-metadata), 2026-12 | TOK-02, TOK-07 |
| `models` scope | `read` or `none` only; gates GitHub Models inference with `GITHUB_TOKEN`; absent from the 17-scope workflow-syntax table; zizmor and actionlint both know it | [changelog](https://blog.github.com/changelog/2025-05-15-modelsread-now-required-for-github-models-access/), 2025-05-15 (table checked 2026-12-11) | TOK-02, TOK-07 |
| scope-key spelling | the changelog prose writes `artifact_metadata`; the parser accepts `artifact-metadata`. actionlint reports `unknown permission scope "artifact_metadata"` and `"write" is invalid as permission of scope "models"`. zizmor 1.33.1 reports no unknown scope | local runs, 2026-12-11 | TOK-07 |
| actionlint scope lag | actionlint 1.7.12 rejects the valid scopes `copilot-requests`, `code-quality` and `vulnerability-alerts` as unknown [GHA-F03]; the ignore belongs to the lint-gate rows | local run, 2026-12-11 | TOK-07 |
| TanStack compromise | 2026-05-11: attacker code in a pipeline read the OIDC token and published 84 versions that carried valid provenance | [Unit 42](https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/), 2026-05 | TOK-02, TOK-06 |
| Cline compromise | 2026-02: publish tokens leaked through a shared cache | [Clinejection](https://adnanthekhan.com/posts/clinejection), 2026-02-09 | TOK-02 |
| environments on the Free plan | configurable on public repositories only; on a repository converted to private, protection rules and environment secrets are ignored | [manage environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments), 2026-12 | TOK-05 |
| immutable OIDC `sub` | `repo:OWNER@OWNER_ID/REPO@REPO_ID:...` is the default for repositories created, renamed or transferred after 2026-07-15 [GHA-F19]; the `@` delimiter since 2026-06-10; not on GHES | [changelog](https://blog.github.com/changelog/2026-04-23-immutable-subject-claims-for-github-actions-oidc-tokens/), 2026-04-23 | TOK-06 |
| `ref_protected` claim | listed in the provider's `claims_supported`; absent from the docs claim table; its value in a real token is not measured | [openid-configuration](https://token.actions.githubusercontent.com/.well-known/openid-configuration), fetched 2026-12-11 | TOK-06 |
| npm trusted publishing | CLI 11.5.1 or later, Node 22.14.0 or later; on `workflow_call` both parent and child need `id-token: write`; a configuration must publish within 2 days | [npm docs](https://docs.npmjs.com/trusted-publishers), 2026-12 | TOK-06 |
| scoped secrets and a secrets-permission split | roadmap only; nothing shipped as of 2026-12-11; no changelog title among 931 slugs from 2026-03 to 2026-12 (titles only, not docs bodies) | [security roadmap](https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/), 2026-03-26 | TOK-04 |

## Checkout Credentials

Commands that contain a pipe sit in the block under the table, labelled by ID. Run the canary first. A line that starts with `canary:` means a list is empty and every empty result below is void.

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-SEC-09 | Every `actions/checkout` sets `persist-credentials: false`. The one exception is a job that runs `git push`: it sets `true` explicitly, with a comment, and uploads or caches nothing. | Since v6.0.0 (2025-11-20, as of 2026-12) the token lives in a file under `$RUNNER_TEMP` that every later step can read, third-party actions included. Before v6 the token sat in `.git/config` and was swept into workspace uploads (Unit 42 ArtiPACKED, 2024-08-13). | zizmor `artipacked`. See block GHA-SEC-09: the first command lists files with a checkout and no `persist-credentials: false` at all, and the two counts compare per file. A file whose second count is lower has a checkout that leaves the token. | MUST |

```sh
# canary: every list must print nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r -n 1 echo | awk 'END { if (NR == 0) print "canary: no workflow files listed" }'
# GHA-SEC-09: files with a checkout and no persist-credentials: false anywhere
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' ':(glob)**/action.yml' ':(glob)**/action.yaml' | HAS='uses:[[:space:]]*actions/checkout@' LACKS='persist-credentials:[[:space:]]*false' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-SEC-09: per-file counts of checkouts, then of persist-credentials: false
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' ':(glob)**/action.yml' ':(glob)**/action.yaml' | xargs -0 -r grep -H -c -E 'uses:[[:space:]]*actions/checkout@' --
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' ':(glob)**/action.yml' ':(glob)**/action.yaml' | xargs -0 -r grep -H -c -E 'persist-credentials:[[:space:]]*false' --
```

## Permissions and Credentialed Jobs

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-TOK-01 | Put `permissions: {}` at the workflow root and a `permissions:` block on every job, even if it only says `contents: read`. Never use `write-all` or `read-all`. A job that calls a reusable workflow grants the callee's maximum need, because permissions are only kept or reduced down a call chain. | Naming one scope sets every unnamed scope to `none`, and a job block replaces the root block. A job with no block inherits the repository default, which is `write` in many repositories. Root `{}` makes an omission fail at checkout, and it loses no Scorecard score (Dates and Versions). A root `contents: read` hides a forgotten job block, so it supersedes GRADLE-CI-10 (root `contents: read`) and CS-CI-08 R6 ("top or every job"). | See block GHA-TOK-01. The first command lists workflow files with no root `{}`. The second, `job_permissions.awk`, prints `FILE: JOB:` for each job under `jobs:` with no `permissions:` key, reusable-call jobs included. It assumes 2-space indentation (job keys at column 3), so read a file indented differently. The third prints nothing when no `write-all` or `read-all` exists. `zizmor --persona auditor` reports no `excessive-permissions`. | MUST |
| GHA-TOK-02 | A job that holds a credential runs no build, test, install or dependency code and restores no cache. Credentials here mean `id-token: write`, a `contents`, `packages`, `pages` or `deployments` write used to release or publish, or a registry or deploy secret. Such a job takes the build output as an artifact from the same run, without `run-id`, and checks its digest. Give `id-token: write` only to the job that federates, and never put it at the workflow root. | In TanStack (2026-05-11) attacker code in a pipeline read the OIDC token and published 84 versions that carried valid provenance. Cline (2026-02) leaked publish tokens through a cache. zizmor misses `id-token` on a build job. | No tool catches this. See block GHA-TOK-02: the first command lists every credential scope, and the second lists build and install commands. Read each listed job: a build command in a credentialed job, or a cache input, is the finding. | MUST |
| GHA-TOK-03 | Pass secrets to reusable workflows by name. Never use `secrets: inherit`, `toJSON(secrets)` or a structured secret read with `fromJSON(secrets.X)`. Store one value per secret. | An overprovisioned secret set reaches every step and action the callee runs. Fields read from a JSON secret are not redacted (GitHub secure-use guide; zizmor `unredacted-secrets`). | zizmor `secrets-inherit`, `overprovisioned-secrets` and `unredacted-secrets`, or block GHA-TOK-03, which prints nothing when compliant. | MUST |

```sh
# GHA-TOK-01: workflow files with no root permissions: {}
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r grep -L -E '^permissions:[[:space:]]*\{\}' --
# GHA-TOK-01: jobs with no permissions block, printed as FILE: JOB:
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r awk -f "$CHECKS"/job_permissions.awk --
# GHA-TOK-01: write-all and read-all
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r grep -H -n -E 'permissions:[[:space:]]*(write-all|read-all)' --
# GHA-TOK-02: every credential scope; read each job
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r grep -H -n -E 'id-token:[[:space:]]*write|(contents|packages|pages|deployments):[[:space:]]*write' --
# GHA-TOK-02: build, install and test commands; one in a credentialed job is the finding
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r grep -H -n -E 'npm (ci|install)|pnpm|yarn|pip install|uv sync|cargo (build|test)|go (build|test)|make|gradle|mvn|dotnet (build|test)|npx' --
# GHA-TOK-03: inherit and whole-secret forms; prints nothing when compliant
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r grep -H -n -E 'secrets:[[:space:]]*inherit|toJSON\(secrets|fromJSON\(secrets\.' --
```

Default grants for one job. Write the whole block and nothing more.

| Job | `permissions:` block |
|---|---|
| test, lint, build | `contents: read` |
| release (create the GitHub Release) | `contents: write` |
| Pages deploy | `pages: write` and `id-token: write` |
| PR comment | `pull-requests: write` |
| attest | `id-token: write`, `attestations: write` and `contents: read`; add `artifact-metadata: write` only when the job calls the storage-record or deployment-record APIs, and never rely on `contents` for them |
| GitHub Models inference | `models: read`, plus `contents: read` if the job checks out; the scope takes `read` or `none` only |
| OIDC publish | `id-token: write` and `contents: read` |
| container push | `packages: write` and `contents: read` |
| code-scanning upload | `security-events: write` and `contents: read` |

## Secrets

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-TOK-04 | Map a secret only in the `env:` of the step that uses it. Never put it in workflow-level or job-level `env:`, and never write it to `$GITHUB_ENV`. | Wider scopes hand the secret to every later step and third-party action, and masking does not cover derived copies. The row is SHOULD, not MUST, because zizmor `secrets-outside-env` runs only in the auditor persona (since 1.24.0, [GHA-F08]). | `zizmor --persona auditor` `secrets-outside-env`. Reading heuristic: see block GHA-TOK-04, then check that each hit sits under a step's `env:` and not at the root or job level. | SHOULD |

```sh
# GHA-TOK-04: every secrets.* expression; read the scope each one sits in
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' ':(glob)**/action.yml' ':(glob)**/action.yaml' | xargs -0 -r grep -H -n -E 'secrets\.' --
```

## Environments and OIDC Trust

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-TOK-05 | Every job that uses a publish or deploy secret, or federates to a registry or cloud, names an `environment:`. That environment has a deployment branch or tag policy that pins the release refs, and the secret or OIDC trust is scoped to it. An environment with no rules counts as no gate. A job triggered by a tag needs a tag-pattern deployment policy, and a branch-only policy blocks it. The policy matches the ref name, not the commit's history, so the ancestry job of GHA-FLOW-50 runs before the environment job. On the Free plan, environments can be configured on public repositories only, and a repository converted to private keeps its environments but ignores their protection rules and secrets (as of 2026-12), so a private Free repository has no environment gate. Required reviewers plus "Prevent self-review" are SHOULD wherever the repository has more than one maintainer. | Environment secrets are released only after the job's rules pass. A name alone protects nothing. Required reviewers are SHOULD because a solo maintainer cannot approve their own run. | See block GHA-TOK-05. The `gh api` call prints each environment with its rule types and branch policy: an environment used by a publish job with empty rules and a null policy fails. The file command lists files that federate with `id-token: write` and name no `environment:`. | MUST |
| GHA-TOK-06 | Write cloud and registry OIDC trust conditions on the exact `aud` and an exact `sub` bound to an environment or a protected ref. Never use `repo:ORG/REPO:*` or a `StringLike` wildcard. Write `sub` in the format the repository emits: repositories created, renamed or transferred after 2026-07-15 emit `repo:OWNER@OWNER_ID/REPO@REPO_ID:...` (as of 2026-12, [GHA-F19]), so re-check the trust after any rename, transfer or opt-in. On PyPI and npm trusted publishers, set the environment. Never write a condition on `ref_protected`: the provider lists it, but the docs claim table omits it and its value in a real token is not measured (as of 2026-12). Also SHOULD: add conditions on `repository_id`, `repository_owner_id` and `job_workflow_ref`. | In TanStack, "The trusted-publisher binding trusted the entire repository rather than a specific workflow on a protected branch" (Unit 42). Valid provenance proves which workflow and ref did the build, not that the build was clean. | See block GHA-TOK-06. The first grep finds an org-wide `repo:ORG/*:...`, an any-branch `...:ref:refs/heads/*`, `repo:ORG/REPO:*` and `StringLike`, and stays quiet on `repo:ORG/REPO:environment:prod`. The second finds `ref_protected` in policies and workflows. Decode a token from a test run and compare its `sub` with the condition. | MUST |

```sh
# GHA-TOK-05: environments, their rule types and branch policy; an environment of a publish job with empty rules and a null policy fails
gh api "repos/{owner}/{repo}/environments" --jq '.environments[] | {name, rules: [.protection_rules[]?.type], policy: .deployment_branch_policy}'
# GHA-TOK-05: files that federate with id-token: write and name no environment
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | HAS='id-token:[[:space:]]*write' LACKS='environment:' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-TOK-06: wildcard subjects in trust policies; prints nothing when compliant
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.json' ':(glob)**/*.tf' ':(glob)**/*.yml' ':(glob)**/*.yaml' ':(exclude,glob)**/node_modules/**' ':(exclude,glob)**/vendor/**' | xargs -0 -r grep -H -n -E 'repo:[^" ]*\*|StringLike' --
# GHA-TOK-06: ref_protected in trust policies and workflows; prints nothing when compliant
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.json' ':(glob)**/*.tf' ':(glob)**/*.yml' ':(glob)**/*.yaml' ':(exclude,glob)**/node_modules/**' ':(exclude,glob)**/vendor/**' | xargs -0 -r grep -H -n -F 'ref_protected' --
# GHA-TOK-06: the customization the repository applies to sub
gh api "repos/{owner}/{repo}/actions/oidc/customization/sub"
```

## Scope Keys

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-TOK-07 | Spell every `permissions:` scope key as the workflow-syntax table does, with hyphens: `artifact-metadata`, `pull-requests`, `security-events`, `id-token`. Never copy `artifact_metadata` from the changelog prose. `models` takes `read` or `none` only, so never write `models: write`. | The 2026-01-13 changelog writes `artifact_metadata`, and the key the parser accepts is `artifact-metadata` [GHA-F20]. zizmor 1.33.1 reports no unknown scope, so a zizmor-only gate passes the typo. | actionlint `[permissions]` reports the underscore key and `models: write`. See block GHA-TOK-07: it prints nothing when compliant, and it was red on `artifact_metadata: write`, `pull_requests: write` and `models: write` and quiet on the hyphenated forms. A hit on a non-permission key is read and passed. actionlint 1.7.12 also rejects `copilot-requests`, `code-quality` and `vulnerability-alerts` [GHA-F03]: that is linter lag, not a reason to drop the scope. | MUST |

```sh
# GHA-TOK-07: underscore scope keys and models: write
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r grep -H -n -E '^[[:space:]]+([a-z]+_[a-z_]+:[[:space:]]*(read|write|none)|models:[[:space:]]*write)' --
```

## Wrong and Right

Root permissions (GHA-TOK-01).

```yaml
# wrong: no root block, no job block
jobs:
  test:
    runs-on: ubuntu-26.04
# right
permissions: {}
jobs:
  test:
    runs-on: ubuntu-26.04
    permissions:
      contents: read
```

Secrets to a reusable workflow (GHA-TOK-03).

```yaml
# wrong
jobs:
  call:
    uses: ./.github/workflows/publish.yml
    secrets: inherit
# right
jobs:
  call:
    uses: ./.github/workflows/publish.yml
    permissions:
      contents: read
    secrets:
      REGISTRY_TOKEN: ${{ secrets.REGISTRY_TOKEN }}
```

Secret scope (GHA-TOK-04).

```yaml
# wrong
env:
  TOKEN: ${{ secrets.REGISTRY_TOKEN }}
# right
steps:
  - env:
      TOKEN: ${{ secrets.REGISTRY_TOKEN }}
    run: ./publish.sh
```

Trust policy (GHA-TOK-06), shown in the AWS IAM condition shape.

```json
{"StringLike": {"token.actions.githubusercontent.com:sub": "repo:ORG/*"}}
{"StringEquals": {"token.actions.githubusercontent.com:aud": "sts.amazonaws.com", "token.actions.githubusercontent.com:sub": "repo:OWNER@OWNER_ID/REPO@REPO_ID:environment:prod"}}
```

The first line is wrong and the second is right. Fill OWNER, OWNER_ID, REPO and REPO_ID from the repository; never invent them.

Scope key (GHA-TOK-07).

```yaml
# wrong
permissions:
  artifact_metadata: write
# right
permissions:
  artifact-metadata: write
```

## What Agents Get Wrong Here

Ranked by how often each bites.

1. **Stale-era idioms.** The agent assumes checkout v6 fixed the credential leak and leaves `persist-credentials` at its default, writes a root `contents: read`, and copies a name-only or wildcard OIDC subject. Check: zizmor `artipacked`, the GHA-TOK-01 and GHA-TOK-06 commands.
2. **Convenience privilege.** The agent writes `secrets: inherit` as "the simple call", `id-token: write` at the root "to make OIDC work", and one publish job that also builds. Check: zizmor auditor `excessive-permissions` and `secrets-inherit`, plus the GHA-TOK-02 reading of every credentialed job.
3. **Identity by label.** The agent takes an environment name as protection, and valid provenance as a clean build. Check: the GHA-TOK-05 `gh api` call, and GHA-TOK-02 for the build.
4. **Silencing the guard.** The agent drops a valid scope (`copilot-requests`, `code-quality`, `vulnerability-alerts`) because actionlint 1.7.12 calls it unknown, or adds a broad ignore to turn the run green. Check: every actionlint ignore matches one exact message, and the scope stays in the file.
5. **Prose over implementation.** The agent copies `artifact_metadata: write` from the changelog, writes `models: write`, or writes a trust condition on `ref_protected` because the provider advertises it. Check: actionlint `[permissions]`, the GHA-TOK-07 command, and the GHA-TOK-06 `ref_protected` command.
6. **Trusting tool silence.** The agent treats a clean zizmor run as proof that every job has a block, though zizmor does not flag a job without a block under root `{}`, and misses `id-token: write` on a build job and an unknown scope key. Check: `job_permissions.awk` and the GHA-TOK-02 reading, whatever zizmor printed.
