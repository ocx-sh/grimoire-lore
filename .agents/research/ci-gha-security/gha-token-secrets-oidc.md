---
title: "Least token, scoped secrets and OIDC trust for GitHub Actions"
topic: "GitHub Actions permissions, secrets, OIDC, environments (as of 2026-12)"
agent: gha-token-secrets-oidc
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 21
scope: |
  Covers the `permissions:` model, `GITHUB_TOKEN`, secrets handling, OIDC subject and trust conditions, and environment protection minimums; settles scout conflict 7.
  Does not cover per-registry publish steps (language release skills own them), pinning (gha-pin-or-lock), privileged triggers (gha-privileged-triggers) or cache poisoning (gha-cache-artifact-trust).
---

# Least token, scoped secrets and OIDC trust

## Contents
Summary · Findings (1 permissions model, 2 root block verdict, 3 per-job grant table, 4 reusable workflows, 5 secrets, 6 OIDC, 7 trust templates, 8 environments, 9 provenance, 10 roadmap status, 11 experiment, 12 catalog overlap) · Normative guidance candidates · AI-agent angle · Contested / evolving · Sources

## Summary
- Root block form: `permissions: {}` at workflow top, then every job states its own grants (even `contents: read`). This supersedes `contents: read` at root (GRADLE-CI-10) and "top or every job" (CS-CI-08 R6).
- Scorecard treats `{}` as `none` and an absent block as undeclared; `{}` loses no Token-Permissions score.
- Naming one scope sets every unnamed scope to `none`; a job block replaces the root block, it does not merge.
- `id-token: write` goes only on the job that federates; never on a job that runs build, test or install steps.
- A called workflow's token can only be kept or reduced, never raised; so the caller job must grant what the callee needs.
- Never `secrets: inherit`; list each secret by name. Never `toJSON(secrets)`; never JSON blobs as one secret.
- Secrets only in `env:` of the single step that uses them; never workflow-level `env:`.
- Publish and deploy secrets live in an environment with required reviewers, prevent-self-review and a branch or tag policy; an environment with no rule protects nothing.
- OIDC trust must pin repository id, owner id, workflow ref (`job_workflow_ref`) and environment or protected ref; a repo-wide `repo:org/repo:*` is the TanStack failure.
- Valid provenance proves which workflow and ref built, not that the build was clean.
- Repositories created after 2026-07-15 emit the immutable `sub` `repo:OWNER@ID/REPO@ID:...`; names-only trust policies fail on them.
- Scoped secrets and the secrets-permission split are roadmap items; no shipping changelog found as of 2026-12-11. Write rules that do not depend on them.
- zizmor catches `a-noblock`, `write-all`, `secrets: inherit`, `toJSON(secrets)`, and PyPI token publish; it misses `id-token: write` on a build job and `contents: write` on an unsafe job.
- Environments with free plans on private repos are silently ignored.

## Findings

### 1. The permissions model, quoted (workflow-syntax, as of 2026-12)
- Scopes taking `read|write|none`: `actions`, `artifact-metadata`, `attestations`, `checks`, `code-quality`, `contents`, `deployments`, `discussions`, `issues`, `packages`, `pages`, `pull-requests`, `security-events`, `statuses`. `copilot-requests` and `id-token` accept only `write` or `none`; `vulnerability-alerts` only `read` or `none` ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)).
- "If you specify the access for any of these permissions, all of those that are not specified are set to `none`." `write` includes `read`. `read-all`, `write-all` and `{}` are the shorthands; `{}` disables all scopes (same page).
- Order: enterprise/org/repo default, then workflow-level, then job-level (same page). A job block replaces the root block.
- Fork PRs: write becomes read-only unless an admin selects "Send write tokens to workflows from pull requests"; `pull_request_target` gets read/write even from a fork; Dependabot-triggered runs get a read-only token and only Dependabot secrets (same page).
- `models`: UNVERIFIED. The fetched excerpts did not contain a `models` row. The rows for `actions`, `artifact-metadata`, `attestations` appeared only in the YAML list; their descriptions were not read.
- `artifact_metadata` (GA 2026-01-13): replaces `contents: read/write` for the artifact-metadata APIs; `contents` support for those endpoints deprecated 2026-02-03 ([changelog](https://blog.github.com/changelog/2026-01-13-new-fine-grained-permission-for-artifact-metadata-is-now-generally-available/)). Search summary noted REST docs still list `contents` as accepted: treat as in-transition.
- `GITHUB_TOKEN` is per job, limited to the workflow's repository, expires at job end; events it triggers do not start new runs except `workflow_dispatch` and `repository_dispatch` ([github_token](https://docs.github.com/en/actions/concepts/security/github_token)).

### 2. Settling conflict 7: the root block
Evidence on the three forms:
- Scorecard: top-level read-only with write at job level scores highest; "One point is reduced ... if all jobs have their permissions defined but the top level permissions are not defined"; remediation text says set top-level `read-all` or `contents: read` ([checks.md](https://github.com/ossf/scorecard/blob/main/docs/checks.md)).
- Scorecard code: empty `{}` is recorded as `PermissionLevelNone`; `read-all` as read; absent as `Undeclared` ([permissions.go](https://raw.githubusercontent.com/ossf/scorecard/main/checks/raw/permissions.go), read through a summariser, so the exact branch logic is reported, not line-quoted).
- zizmor `excessive-permissions` fix text: "Set `permissions: {}` at workflow level, then grant specific scopes per job" ([audits](https://docs.zizmor.sh/audits/)).
- Fleet: 125 of 201 core workflows use root `{}`, 27 use `contents: read`, 38 have none ([ci-audit/fleet-github-posture.md §4](../../ci-audit/fleet-github-posture.md)).

Verdict: root `permissions: {}`, every job with its own block. Why: `{}` equals `none` in Scorecard so no score is lost; `contents: read` at root hands read to any job that forgets its block, hiding the omission; a job without its own block under `{}` fails at checkout instead of silently inheriting. Supersedes rust CI-01's wording only in adding "every job states a block"; replaces GRADLE-CI-10 (root `contents: read`) and CS-CI-08 R6 ("once at the top, or every job"). Cost: one extra `contents: read` line per job.

Scorecard remediation text still names `contents: read` as acceptable; it is a valid Scorecard form, just not the chosen one (a reviewer must not flag `contents: read` at root as a Scorecard failure).

### 3. Per-job grant table (chosen; each row is the job's whole `permissions:` block)
| Job | Grant | Notes |
|---|---|---|
| test, lint, build | `contents: read` | checkout with `persist-credentials: false`; add `packages: read` only to pull private packages |
| build with cache restore, then later privileged job | `contents: read` only | never co-locate a cache restore with write/id-token (see gha-cache-artifact-trust) |
| release (create GitHub Release) | `contents: write` | separate job from build; `needs:` build |
| pages deploy | `pages: write`, `id-token: write` | `id-token` is required by `actions/deploy-pages`; env `github-pages` |
| PR comment / label | `pull-requests: write` (+`contents: read` if checkout) | issues comments use `issues: write` |
| attest provenance | `id-token: write`, `attestations: write`, `contents: read` | add `artifact-metadata: write` when using the artifact metadata APIs (2026-01-13); `packages: write` if attesting an image |
| publish with OIDC | `id-token: write`, `contents: read` | separate job; env with reviewers; no build or install step in it beyond fetch of the built artifact |
| container push | `packages: write`, `contents: read` | add `id-token`, `attestations` only on the signing step's job |
| code scanning upload | `security-events: write`, `contents: read` | |
The per-scope descriptions come from workflow-syntax (pages, pull-requests, security-events, packages rows read). The attest/artifact-metadata pairing is from the changelog and fleet usage; the exact attest action requirement text was not fetched: UNVERIFIED beyond the changelog.

### 4. Reusable workflows and token interaction
- Docs: "permissions can only be maintained or reduced—not elevated—throughout the chain" ([reuse-workflows](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)).
- Consequence under root `{}`: the caller job that `uses:` a workflow must carry `permissions:` with the callee's maximum need; the callee also declares `{}` at root and per-job grants within that ceiling. A caller job without a block gives the callee nothing. Not run live (no runner); doc-derived.
- OIDC: for a reusable workflow in the same user/org/enterprise the token is available from the caller's context; for one outside, "set `id-token: write` explicitly at the caller's workflow or job level" ([oidc reference](https://docs.github.com/en/actions/reference/security/oidc)).
- "Secrets are only passed to directly called workflow." Environment secret in a reusable workflow: set `environment` on the job inside the callee; the caller job cannot use `environment`; the caller still passes the secret by name ([reuse-workflows](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)).
- npm gap: via `workflow_call`, validation checks the calling workflow's name, so "both parent and child workflows need `id-token: write`" ([npm](https://docs.npmjs.com/trusted-publishers)). So a publish job should live in the repo's top-level workflow file, not a shared callee, for npm.

### 5. Secrets
- "Any user with write access to your repository has read access to all secrets configured in your repository"; "automatic redaction is not guaranteed"; no JSON/XML/YAML blob as one secret; derived values must be registered as secrets ([secure-use](https://docs.github.com/en/actions/reference/security/secure-use)).
- zizmor: `secrets-inherit` (fix: explicit `secrets:` block), `overprovisioned-secrets` (flags `toJSON(secrets)`), `secrets-outside-env` (auditor persona only since 1.24.0; `GITHUB_TOKEN` exempt; allowlist via `rules.secrets-outside-env.config.allow`), `unredacted-secrets` (`fromJSON(secrets.X).field` unredacted per field) ([audits](https://docs.zizmor.sh/audits/)).
- Environment secrets: "a job cannot access environment secrets until one of the required reviewers approves it" ([deployments-and-environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)).
- Fleet: 7 core workflows use `secrets: inherit` (all same-repo callees), 4 non-`GITHUB_TOKEN` secrets at workflow/job `env:` scope, 1 secret to `GITHUB_ENV` ([fleet-github-posture §4](../../ci-audit/fleet-github-posture.md)). `OCX_ANNOUNCE_TOKEN` is a repo/org secret used in 644 step refs, not an environment secret.
- Rule of shape: secret → step-level `env:` of the one step; job has an `environment:`; masked ≠ safe (a base64 or sliced copy is not masked).

### 6. OIDC: subject, claims, permission
- Needs `id-token: write`; "doesn't grant write access to other resources" ([oidc reference](https://docs.github.com/en/actions/reference/security/oidc)).
- Default subjects: `repo:O/R:environment:Production`, `repo:O/R:pull_request`, `repo:O/R:ref:refs/heads/B`, `repo:O/R:ref:refs/tags/T`; colons in values become `%3A`.
- Immutable subject: `repo:OWNER@OWNER-ID/REPO@REPO-ID:ref:refs/heads/BRANCH`; default for repositories created after 2026-07-15 and for renames/transfers after that date; older repos opt in; not on GHES (same page; [changelog 2026-04-23](https://blog.github.com/changelog/2026-04-23-immutable-subject-claims-for-github-actions-oidc-tokens/), whose editor's note dated 2026-06-10 says the delimiter changed from `-` to `@`). A search summary quoted an earlier 2026-06-18 date; the page text read says 2026-07-15 and the docs agree: use 2026-07-15.
- Separate claims: `repository_id`, `repository_owner_id`, `job_workflow_ref`, `job_workflow_sha`, `environment` (if included, an environment is required), `runner_environment`, `workflow_ref`, `check_run_id`, `repo_property_*` (org/enterprise custom properties) (same page). `ref_protected`: UNVERIFIED (not in the fetched content).
- Customising `sub`: `PUT /repos/{owner}/{repo}/actions/oidc/customization/sub` with `include_claim_keys`; `use_default: true` resets; create the cloud condition before changing the template (same page).
- Dependabot update jobs have `event_name: dynamic`; allow only the event names you expect ([AWS](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)).

### 7. Trust-condition templates (all conditions are examples to adapt; placeholders in caps)
- AWS (IAM role trust policy): condition `StringEquals` on `token.actions.githubusercontent.com:aud` = `sts.amazonaws.com` and `...:sub` = exact subject, e.g. `repo:ORG/REPO:environment:prod` (or immutable `repo:ORG@OID/REPO@RID:environment:prod`). Avoid `StringLike` with `repo:ORG/REPO:*`: it admits every branch, PR and environment. AWS docs require at least one condition and recommend a `sub` check ([oidc-in-aws](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)). Adding `job_workflow_ref` condition is the repo's best pin for release role; the AWS page did not mention it: pairing is from the OIDC reference claim list, not from an AWS example (UNVERIFIED as a tested policy).
- GCP: workload identity pool provider, issuer `https://token.actions.githubusercontent.com`, "must define at least one condition"; the exact `attribute.*` mapping examples were not on the fetched page: UNVERIFIED. Condition shape to use: `assertion.repository_id == 'RID' && assertion.repository_owner_id == 'OID' && assertion.job_workflow_ref.startsWith('ORG/REPO/.github/workflows/release.yml@refs/heads/main')` (assertion names are the claim names above; not run).
- Azure (Entra federated credential): audience `api://AzureADTokenExchange`; entity subject must match the format the repository uses; migrate credentials when a repository switches to immutable subjects ([oidc-in-azure](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-azure)).
- PyPI trusted publisher binds owner, repository, workflow filename and optional environment; the environment is "optional but strongly recommended" ([PyPI](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)). npm binds org/user, repository, workflow filename, optional environment; npm CLI 11.5.1+, Node 22.14.0+; cloud-hosted runners only; save-time config is not validated; a new configuration must publish within 2 days or expire ([npm](https://docs.npmjs.com/trusted-publishers)). Set the environment on both.

### 8. Environments
- Required reviewers: up to 6 users or teams, one approval suffices; "Prevent self-review"; wait timer (no maximum stated); deployment branches and tags policy ("Selected branches and tags", patterns); "Allow administrators to bypass" is on by default ([manage-environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments), [deployments-and-environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)).
- Plan: Free supports environments only on public repos; if a repo goes private, "protection rules and environment secrets are ignored"; Pro and Team can use them on private repos (manage-environments). Enterprise not stated.
- Minimum for a publish job: environment with (a) a branch or tag policy pinning release refs, (b) required reviewer other than the triggerer + prevent self-review, (c) admin bypass off where the repo owner is not the sole maintainer, (d) the job names `environment:`, (e) the OIDC trust or secret is scoped to that environment.
- Protects nothing: an environment with no reviewers and no policy only adds a name. Fleet: 14 of 41 have no protection, 26 a branch policy only, 1 has reviewers ([fleet-github-posture §4](../../ci-audit/fleet-github-posture.md)). A branch-policy-only environment still gates which refs deploy; it is acceptable for pages. A solo maintainer cannot approve their own run; for registry publish then rely on the ref policy plus the OIDC pin and state the tradeoff in the repo.

### 9. What provenance proves (TanStack, 2026-05-11)
- Chain: `pull_request_target` checked out fork code, poisoned a pnpm cache under the key `release.yml` later used, release restored it, attacker code read the OIDC token from runner memory; 84 malicious versions across 42 `@tanstack/*` packages published in six minutes ([Unit 42](https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/)).
- Root cause stated by Unit 42: the trusted publisher "trusted the entire repository, not a specific workflow on a protected branch". Sigstore provenance was valid ("built by `release.yml` from `refs/heads/main`") and still shipped malware.
- Implication: pin workflow plus environment; keep the publish job free of restored caches and build steps; provenance verification is necessary, not sufficient. Note this article's claim that `contents: read` did not block the cache write comes from one vendor write-up; cache rules belong to gha-cache-artifact-trust.

### 10. Roadmap status (2026-03-26 post vs 2026-12-11)
- Scoped secrets and reusable-workflow inheritance: roadmap targets public preview 3-6 months, GA about 6 months. Secrets permission (write access no longer manages secrets; dedicated custom role): GA 3-6 months. Policy-driven execution: preview 3-6 months, GA 6 months ([roadmap](https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/)).
- Shipped: workflow execution protections GA 2026-09-17 (workflow file targeting, insights, REST API; `pull_request_target` default rule enforced 2026-12-02) ([changelog](https://blog.github.com/changelog/2026-09-17-workflow-execution-protections-in-github-actions-generally-available/)). That changelog does not mention scoped secrets or the secrets permission.
- Scoped secrets and secrets permission: no GA or preview changelog found by two searches: UNVERIFIED shipping state. Rules here must not depend on them; re-check at next refresh.

### 11. Local experiment (actionlint 1.7.12, zizmor 1.33.1)
Fixtures and raw output: `scratch/gha-token-secrets-oidc/` (`.github/workflows/*.yml`, `actionlint.out`, `zizmor-*.out`). Commands: `actionlint .github/workflows/*.yml`; `zizmor --offline --no-progress .github/workflows` (also `--persona auditor` and `--pedantic`; the two flags are mutually exclusive).
| Fixture | Plant | actionlint | zizmor default | zizmor auditor/pedantic |
|---|---|---|---|---|
| a-noblock | no permissions at all | silent | `excessive-permissions` (job), `artipacked` | adds workflow-level `excessive-permissions` |
| b-empty-root | `{}` root + job grants incl. `contents: write` release | silent | clean | `undocumented-permissions` (comment-less) |
| c-writeall | `write-all` | silent | absent from default output (inferred: counted in the 23 suppressed; cause not confirmed) | `error[excessive-permissions]` |
| d-idtoken-build | `id-token: write` on job running `npm ci && npm test && npm publish` | silent | MISS | `undocumented-permissions` only; MISS on id-token in a build job; no `use-trusted-publishing` for npm publish |
| e-inherit | `secrets: inherit`, `toJSON(secrets)`, job-level secret | only a missing-callee-path error (fixture path, not a finding) | `secrets-inherit`, `overprovisioned-secrets` | adds `secrets-outside-env` x3 |
| f-pypi-token | `gh-action-pypi-publish` with `password: secrets.PYPI_TOKEN` | silent | `info[use-trusted-publishing]` | adds `secrets-outside-env` |
Observations: actionlint has no permission or secret checks. zizmor default omitted `write-all` in this run (29 findings, 23 suppressed; suppression cause not confirmed); it is visible with the auditor persona or pedantic; check `zizmor --persona auditor` in the gate for permission rules. Misses to cover by a grep: `id-token: write` in a job with build steps; `contents: write` on a job that also runs untrusted build code; npm token publish.

### 12. Catalog overlap rows
- Supersede: rust CI-01, GRADLE-CI-10, CS-CI-08 R6 (root block form; this finding 2).
- Move the token-model statements to the new rule, keeping per-registry steps in place: rust REL-06, PY-PKG-10, TS-PKG-16, CS-PKG-11, GO-REL-11 (its `permissions: {contents: write, id-token: write, attestations: write}` on one job conflicts with "id-token only on the federating job"), SW-REL-16, DN-REL-12. CS-PKG-11 and `dotnet-release/references/library-steps.md:241` already say "id-token: write only on the publish job"; they become the template.

## Normative guidance candidates
1. MUST put `permissions: {}` at workflow root and a `permissions:` block on every job. Why: absent block inherits the repo default (write in 14 of 23 core fleet repos); `{}` scores as none. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -L -E '^permissions: *\{\}'` is empty; `zizmor --persona auditor` shows no `excessive-permissions`.
2. MUST NOT use `write-all` or `read-all`. Verify: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E 'permissions: *(write-all|read-all)'` empty.
3. MUST grant `id-token: write` only on the job that federates, and that job MUST NOT run build, test or install steps. Verify: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n 'id-token: write'` then read each job for `npm ci|pip install|cargo build|make`; no tool catches it (experiment d).
4. MUST put contents/packages/pages/pull-requests write grants on a job separate from the one that executes repository build code. Verify: reading heuristic over the grep of `: write`.
5. MUST NOT use `secrets: inherit`; list each secret by name. Verify: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n 'secrets: *inherit'` empty (zizmor `secrets-inherit`).
6. MUST NOT reference `toJSON(secrets)` or `fromJSON(secrets.`; one secret per value. Verify: grep `toJSON\(secrets|fromJSON\(secrets`.
7. MUST scope a secret to the `env:` of the single step using it, never workflow-level `env:`. Verify: reading heuristic; grep `^env:` blocks for `secrets\.`.
8. MUST give every job that uses a publish/deploy secret or federates to a registry an `environment:` with required reviewers, prevent-self-review and a branch or tag policy. Verify: `gh api repos/$R/environments/$E` shows `protection_rules` non-empty and `deployment_branch_policy` set; zizmor `secrets-outside-env` (auditor).
9. MUST NOT count a branch-policy-only or empty environment as a publish gate. Verify: same `gh api` call; empty `protection_rules` fails.
10. MUST pin OIDC trust to repository id, owner id, workflow path and ref, and environment; MUST NOT use `repo:ORG/REPO:*`. Verify: read the cloud trust policy; grep it for `:\*` in `sub`.
11. MUST write trust policies in the subject format the repository emits; MUST re-check after any rename, transfer or opt-in. Verify: decode a token from a test run, or call the repo preview endpoint, and diff against the cloud condition.
12. MUST set the environment on PyPI and npm trusted publishers; MUST keep the npm publish in the top-level workflow file. Verify: registry publisher settings; workflow filename equals configured name.
13. MUST NOT treat valid provenance as proof of a clean build. Verify: consumer verifies workflow ref and environment, not mere signature presence.
14. MUST pass `secrets:` to reusable workflows by name and grant the caller job the callee's maximum `permissions:`. Verify: the caller `uses:` job has a `permissions:` block; no `secrets: inherit`.
15. SHOULD include `artifact-metadata: write` in attest jobs that use the artifact metadata APIs; MUST NOT rely on `contents` for them. Verify: grep job blocks calling attest actions.

## AI-agent angle
| Mistake | Cheap check |
|---|---|
| Adds `permissions: contents: read` at root and no job blocks | rule 1 grep for missing `{}` and per-job blocks |
| Puts `id-token: write` at workflow root "to make OIDC work" | `grep -n -B3 'id-token: write'` shows it under `permissions:` at col 0 |
| Gives the whole publish pipeline one job with `id-token: write` and a build (indexer, vscode fleet pattern) | rule 3 reading |
| Writes `secrets: inherit` as the "simple" reusable call | rule 5 grep |
| Writes `repo:ORG/REPO:*` or name-only subjects, copies pre-2026 immutable-less docs | rule 10 grep; subject diff |
| Stores the token in `env:` at workflow top | grep `^env:` then `secrets.` |
| Assumes provenance or a green sigstore signature means safe | rule 13 |
| Uses `actions/deploy-pages` without `id-token: write` or adds `contents: write` | table row pages |
| Thinks an environment name equals protection | rule 9 |
| Misses that `artifact-metadata` exists, keeps `contents: write` for attest | rule 15 |

## Contested / evolving
- Root `contents: read` vs `{}`: Scorecard's own remediation text names both `read-all` and `contents: read`; its code scores `{}` as none. Trend (2026-12): zizmor and exemplars prefer `{}`.
- Scoped secrets and the secrets permission split: announced 2026-03-26, targets passed (3-6 months) with no shipping evidence found; trend: toward secrets bound to workflow identity, away from repo-wide secrets and `inherit`.
- Immutable subject default after 2026-07-15 and the 2026-06-10 delimiter change: trust-policy text from before June 2026 is stale. A search summary showed a 2026-06-18 date; conflicting with the docs' 2026-07-15 (UNVERIFIED which the live changelog states; read page says 07-15).
- `artifact_metadata` vs `contents` for the APIs: deprecated 2026-02-03 per changelog; REST docs reportedly still list both.
- Whether `secrets-outside-env` belongs in a default gate: auditor-persona only since zizmor 1.24.0.

## Sources
| URL | What | Date/era | Why |
|---|---|---|---|
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | permissions syntax and scopes | 2026-12 | scope list, `{}` and none rule |
| https://docs.github.com/en/actions/concepts/security/github_token | GITHUB_TOKEN concept | 2026-12 | lifetime, no recursion |
| https://docs.github.com/en/actions/reference/security/oidc | OIDC reference | 2026-12 | claims, immutable subject, API |
| https://docs.github.com/en/actions/concepts/security/openid-connect | OIDC concept | 2026-12 | custom properties claims |
| https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments | environments reference | 2026-12 | reviewers, bypass, secrets after approval |
| https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments | environments how-to | 2026-12 | plan limits, 6 reviewers |
| https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows | reusable workflows | 2026-12 | permissions maintained or reduced, secrets passing |
| https://docs.github.com/en/actions/reference/security/secure-use | secure use | 2026-12 | masking limits, structured secrets |
| https://blog.github.com/changelog/2026-01-13-new-fine-grained-permission-for-artifact-metadata-is-now-generally-available/ | artifact_metadata GA | 2026-01-13 | new scope, deprecation |
| https://blog.github.com/changelog/2026-04-23-immutable-subject-claims-for-github-actions-oidc-tokens/ | immutable sub | 2026-04-23 (note 06-10) | format, dates |
| https://blog.github.com/changelog/2026-09-17-workflow-execution-protections-in-github-actions-generally-available/ | execution protections GA | 2026-09-17 | shipped vs roadmap |
| https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/ | 2026 roadmap | 2026-03-26 | scoped secrets, secrets permission |
| https://github.com/ossf/scorecard/blob/main/docs/checks.md | Scorecard checks | 2026-12 | Token-Permissions scoring |
| https://raw.githubusercontent.com/ossf/scorecard/main/checks/raw/permissions.go | Scorecard source | 2026-12 | `{}` = none, absent = undeclared |
| https://docs.zizmor.sh/audits/ | zizmor audits | 1.33.1 era | audit semantics |
| https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/ | TanStack incident analysis | 2026-05 | OIDC scope failure, provenance meaning |
| https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws | AWS trust | 2026-12 | sub/aud conditions |
| https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-google-cloud-platform | GCP trust | 2026-12 | must define a condition |
| https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-azure | Azure trust | 2026-12 | audience, immutable note |
| https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/ | PyPI trusted publishers | 2026-12 | bound fields |
| https://docs.npmjs.com/trusted-publishers | npm trusted publishers | 2026-12 | reusable gap, versions |
