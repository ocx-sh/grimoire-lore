---
title: "GitLab job token and ID tokens: least privilege and trust conditions (GitLab 19.x, 2026-12)"
topic: "CI_JOB_TOKEN allowlist/push rules, id_tokens declaration, per-cloud OIDC trust templates, fork MR caveat"
agent: gl-tokens-oidc (group ci-gitlab-security, wave 1)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 16
scope: |
  Covers: CI_JOB_TOKEN allowlist, groups, limits, Git push settings, JWT-vs-legacy format status (conflict 27),
  the `id_tokens` keyword, claim set 18.4 to 19.7, token exchange, sub-claim components, AWS/GCP/Azure trust
  templates, the fork-MR `sub` report (issue 548165), removed `CI_JOB_JWT*`, the 18.11 registry regression.
  Not covered: Vault/OpenBao role bindings in depth, GitLab Secrets Manager, runner token types, deploy-token
  lifecycle beyond the "when to use which" rule, CI/CD variable precedence (see gl-variables-secrets-forks).
  Docs were read from docs.gitlab.com and from the `master` Markdown sources of the same pages (GitLab API raw files, 2026-12-11).
---

# GitLab job token and ID tokens (as of 2026-12, GitLab 19.x)

## Contents
- [Summary](#summary)
- [Findings](#findings)
  - [1. Job token: what it is and the allowlist](#1-job-token-what-it-is-and-the-allowlist)
  - [2. Job token push rules](#2-job-token-push-rules)
  - [3. Job token format (conflict 27 settled)](#3-job-token-format-conflict-27-settled)
  - [4. Facts rows: limits, GraphQL, regression](#4-facts-rows-limits-graphql-regression)
  - [5. ID tokens: declaration rule](#5-id-tokens-declaration-rule)
  - [6. Claims, versions, lifetime, exchange](#6-claims-versions-lifetime-exchange)
  - [7. Sub claim and trust conditions](#7-sub-claim-and-trust-conditions)
  - [8. Fork MR caveat (issue 548165)](#8-fork-mr-caveat-issue-548165)
  - [9. Trust-condition templates per cloud](#9-trust-condition-templates-per-cloud)
  - [10. Job token vs ID token vs deploy token](#10-job-token-vs-id-token-vs-deploy-token)
  - [11. Local experiment](#11-local-experiment)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

- `CI_JOB_TOKEN` access to your project is limited to your own project by default; add other groups or projects to the allowlist only when a pipeline needs them ([job token docs](https://docs.gitlab.com/ci/jobs/ci_job_token/)).
- Allowlist limits are 200 groups plus 200 projects, counted separately; prefer one group entry over many projects, but a group entry grants every current and future project in it, subgroups included.
- Git push with the job token is off by default (GA 18.4); cross-project push needs three project settings plus an allowlist entry with repository write (GA 19.1). Pushes with the token start NO pipeline.
- A job token cannot call GraphQL. Use a project/group access token, a service account or an ID token exchange for that.
- Conflict 27 settled: as of 2026-12 the JWT job token is the default ONLY for projects in top-level groups created in 17.10 or later (plus service-account composite-identity jobs); older groups and personal namespaces get the legacy `glcbt-` string unless the group opts in. The "19.0 default" was pulled: the deprecation entry now says "removed from its original milestone and is being reassessed", and the job-token page says "No milestone is set for either change".
- Never depend on the token's shape. Treat `CI_JOB_TOKEN` as an opaque string up to about 800 characters containing `.`; use `base64 -w0`, never put it in file names or length-limited columns.
- Declare every ID token with `id_tokens:` and an explicit `aud` naming the relying service (`sts.amazonaws.com`, the vault URL). `aud` is required by the schema; the default audience is the GitLab URL, which is the wrong value for a cloud.
- Job-level `id_tokens` REPLACES `default:id_tokens`; the two never merge. List every token the job needs in the job.
- `CI_JOB_JWT`, `CI_JOB_JWT_V1`, `CI_JOB_JWT_V2` are gone since 17.0; any use is dead code that yields an empty variable.
- ID token lifetime equals the job timeout, or 5 minutes without one; do not cache tokens across jobs.
- Trust conditions must pin immutable IDs: `project_id` (and `namespace_id`) plus `ref_protected`, `ref_type`, `pipeline_source`, never only path-based `sub`.
- Issue 548165 (a fork MR got the target's protected-branch `sub`) is CLOSED, fixed in 18.3 via the `use_forked_project_claims_in_ci_id_tokens` plan: in MR pipelines `project_id`/`project_path`/`ref*` now describe the SOURCE project. `job_project_id` still names the project that runs the job, so it is the claim that does NOT discriminate a fork MR.
- On AWS only `gitlab.com` exposes `project_id`, `namespace_id`, `ref_protected`, `pipeline_source` as condition keys; self-managed AWS can only test `sub` and `aud`, so move `project_id` and `ref_protected` into `sub` via `ci_id_token_sub_claim_components`.
- Use the job token for GitLab-to-GitLab calls inside the allowlist; use an ID token for anything outside GitLab (cloud, Vault, sigstore); use a deploy token only for read-only registry/clone consumers outside CI.
- 18.11.0 and 18.11.1 broke container-image pulls with the job token across projects; fixed in 18.11.2.

## Findings

### 1. Job token: what it is and the allowlist

Facts, quoted from [the job token page](https://docs.gitlab.com/ci/jobs/ci_job_token/) (read 2026-12-11, and its Markdown source on `master`):

- "By default, job token access is restricted to only CI/CD jobs that run in pipelines in your project."
- "By default, the allowlist of any project only includes itself. Add groups or projects to the allowlist only when cross-project access is needed."
- Groups on the allowlist: introduced 17.0. A group entry covers every project in the group and subgroups at any depth, evaluated at use time, so projects created later are included.
- To use another project's job token against yours, three things must hold: the source is on your allowlist, the user who triggered the job is a member of your project, and that user has the permission for the action. The allowlist adds no permission by itself.
- Public/internal projects: a project not on the allowlist can still fetch artifacts, registry, packages, releases/deployments/environments and the repository of a PUBLIC or INTERNAL project. To close that, set the feature to "Only project members" in the target project's visibility settings.
- Self-managed only: "Allow any project to access your project" (allowlist disabled) is "a security risk". Instance admins can enforce the allowlist for all projects (`Enable and enforce job token allowlist for all projects`).
- The token is masked in logs and valid only while the job runs; the page also tells you to avoid Docker `privileged` and a shared `shell` executor, because an insecure runner lets someone steal tokens of other jobs.

Wrong vs right allowlist:

```text
WRONG  Settings > CI/CD > Job token permissions > "All groups and projects"      (self-managed only)
WRONG  allowlist entry = top-level group "acme" because one project of it needs access
RIGHT  allowlist entry = the one project "acme/release/tools", or its narrowest subgroup
RIGHT  target visibility for artifacts/registry/repository = "Only project members"
```

### 2. Job token push rules

From the same page ([source](https://docs.gitlab.com/ci/jobs/ci_job_token/)):

| Setting | Introduced | State 2026-12 |
|---|---|---|
| Allow Git push requests to the repository (same project) | 17.2, flag `allow_push_repository_for_job_token` | Enabled on GitLab.com 18.3, GA 18.4, flag removed; off by default per project |
| Allow cross-project Git push from allowlisted projects | 19.0, flag `allow_push_to_allowlisted_projects` | GA 19.1, flag removed |

- Same-project push: "only job tokens generated by CI/CD jobs that run in the project pipelines can push"; the token has the access of the user who started the job.
- Cross-project push needs ALL of: target has "Allow Git push requests to the repository", target has "Allow cross-project Git push requests from allowlisted projects", target allowlist enabled, source on the allowlist with Repositories `Read and write` (or default permissions), triggering user at least Developer on the target.
- "When you use a job token to push to the project, no CI/CD pipelines are triggered." and for cross-project: "no CI/CD pipelines are triggered in the target project." Known fallout: `semantic-release` release pipelines might not run.
- Warning on the page: do not enable either push setting on a pull-mirror project (an upstream owner could push with `CI_JOB_TOKEN`).
- Cross-project push replaces long-lived access tokens for GitOps and submodule tagging ("avoids long-lived access tokens").

Wrong vs right (planted fixtures, scratch `fixtures/`):

```yaml
# wrong-push-expects-pipeline.gitlab-ci.yml
tag-release:
  script:
    - git tag "v$VERSION"
    - git push "https://gitlab-ci-token:${CI_JOB_TOKEN}@${CI_SERVER_HOST}/${CI_PROJECT_PATH}.git" "v$VERSION"   # no pipeline starts
```

```yaml
# right-push-then-trigger.gitlab-ci.yml
tag-release:
  script:
    - git tag "v$VERSION"
    - git push "https://gitlab-ci-token:${CI_JOB_TOKEN}@${CI_SERVER_HOST}/${CI_PROJECT_PATH}.git" "v$VERSION"
publish:
  needs: [tag-release]          # follow-up work runs in THIS pipeline
  script:
    - ./publish.sh "v$VERSION"
```

A tag-triggered release pipeline must be started by a project access token or a trigger token, not by the job-token push. The push setting must still be on, so the right form also needs the one-time project setting.

### 3. Job token format (conflict 27 settled)

Two pages, both read 2026-12-11:

1. [Job token page, "JWT format for CI/CD job tokens"](https://docs.gitlab.com/ci/jobs/ci_job_token/): introduced 17.7 behind `ci_job_token_jwt`, "Enabled by default for new top-level groups in GitLab 17.10". Rules: top-level groups created in 17.10 or later use JWT; earlier groups use legacy "unless the group turns on Enable JWT format for CI/CD job tokens"; personal namespaces use legacy. Exceptions: service accounts with composite identity (GitLab Duo Agent Platform flows) always get JWT; an admin enabling `ci_job_token_jwt` switches every project (groups that turned the setting off stay legacy). Quote: "The JWT format is planned to become the default for all projects, and the legacy format is planned to be removed in a later release. No milestone is set for either change."
2. [Breaking-changes feed](https://docs.gitlab.com/releases/breaking-changes.xml) entry "Updating CI/CD job tokens to JWT standard" (dated 2025-02-20, announced 17.9): "In GitLab 19.0, CI/CD job tokens will switch from a string token format to the JWT token format ... you can still use the legacy format ... until the GitLab 20.0 release." The same entry in the [deprecations page source](https://docs.gitlab.com/update/deprecations/) carries the banner "This change has been removed from its original milestone and is being reassessed." The tracking issue [gitlab-org/gitlab#509578](https://gitlab.com/gitlab-org/gitlab/-/issues/509578) is still OPEN (updated 2026-12-07), no milestone, `workflow::verification`.

Verdict: the XML feed is stale text; the page and the banner agree. As of 2026-12 JWT is the default for new top-level groups (17.10+) only; there is NO removal milestone for the legacy format (the old "legacy until 20.0" sentence is void with the 19.0 milestone). Write code that works with both formats.

Differences (page table): legacy about 30 characters, JWT about 800; both prefixed `glcbt-` (JWT preceded by the instance token prefix if set); JWT adds two `.` and carries expiry of job timeout plus 5 minutes. Breakages the docs list: file names/paths/DB columns with length limits, `base64` line wrapping (`echo $CI_JOB_TOKEN | base64` gives `invalid character '\n'`; use `base64 -w0`), very old Git on SSH executor hosts, regexes without `.`, EC2 Fargate custom executor driver 0.5.0 and earlier (`file name too long`, `Error when persisting the task ARN`; upgrade to 0.5.1). Fixed bugs by version: 403 in long-running JWT jobs fixed 18.9; running JWT jobs rejected after an instance token prefix change fixed in 19.7 (except a previous prefix containing a hyphen).

Check which format you have (page's own test): print the token length, about 30 vs about 800: `echo -n "$CI_JOB_TOKEN" | wc -c`.

### 4. Facts rows: limits, GraphQL, regression

| Fact | Value | Source |
|---|---|---|
| Allowlist limits | not more than 200 groups and not more than 200 projects | [job token page](https://docs.gitlab.com/ci/jobs/ci_job_token/) |
| GraphQL | "You cannot use job tokens to authenticate GraphQL requests." (allowlist settings are still editable via GraphQL mutations with a user/PAT) | same |
| Job token API access added | single tag 18.8, badges 19.1, list commit refs 19.4 | same |
| Auth log | job token authentication log, 17.6 | same |
| Registry regression | GitLab 18.11.0 to 18.11.1: CI jobs could not pull container images from internal or public projects with `CI_JOB_TOKEN`, error `denied: requested access to the resource is denied`; workarounds: add the consumer to the source project allowlist, use an access token, or backport commit `e3c0f308`; fixed in 18.11.2 (fix landed after the 18.11.1 tag) | [GitLab 18 upgrade notes](https://docs.gitlab.com/update/versions/gitlab_18_changes) |
| Removed | `CI_JOB_JWT`, `CI_JOB_JWT_V1`, `CI_JOB_JWT_V2`: "removed in GitLab 17.0" | [AWS guide](https://docs.gitlab.com/ci/cloud_services/aws/), [Azure guide](https://docs.gitlab.com/ci/cloud_services/azure/) |
| `/-/jwks` alias | deprecated; use `/oauth/discovery/keys` | [breaking-changes feed](https://docs.gitlab.com/releases/breaking-changes.xml) |

The regression is a version-gated fact: a pinned fleet below 18.11.2 on 18.11 should add allowlist entries or upgrade. UNVERIFIED: the production incident write-up ([gl-infra#21778](https://gitlab.com/gitlab-com/gl-infra/production/-/issues/21778)) appeared only as a search snippet and was not fetched.

### 5. ID tokens: declaration rule

From [the `id_tokens` keyword](https://docs.gitlab.com/ci/yaml/#id_tokens) (Markdown source read 2026-12-11):

- "The required `aud` sub-keyword is used to configure the `aud` claim." `aud` accepts a string, an array of strings, or CI/CD variables.
- "Job configuration and default configuration does not merge together. If the pipeline has `default:id_tokens` defined, and the job also has `id_tokens`, the job configuration takes precedence and the default configuration is not used."
- `target_audience` (19.7): optional string 1 to 255 characters, no variables; when set, `aud` MUST be exactly `$CI_SERVER_URL/api/v4/token_exchange`, otherwise the job fails.
- ID token exchange API: introduced 19.6 behind `token_exchange_ci_id_token`, GA 19.7.
- Tokens are usable in `script`, `before_script`, `after_script` ([ID token page](https://docs.gitlab.com/ci/secrets/id_token_authentication/)); `secrets:token` takes the NAME of an ID token.
- Default `aud` if you could omit it: "the domain of the GitLab instance". The schema forbids omitting it.

Correct and incorrect:

```yaml
# WRONG: removed in 17.0, variable is empty
deploy:
  script:
    - aws sts assume-role-with-web-identity ... --web-identity-token "$CI_JOB_JWT_V2"

# WRONG: no aud (schema error)
deploy:
  id_tokens:
    AWS_ID_TOKEN: {}

# WRONG: job id_tokens replaces default; CLOUD_TOKEN is empty in the job
default:
  id_tokens: { CLOUD_TOKEN: { aud: sts.amazonaws.com } }
deploy:
  id_tokens: { VAULT_TOKEN: { aud: https://vault.example.com } }

# RIGHT: every token in the job that uses it
deploy:
  id_tokens:
    CLOUD_TOKEN: { aud: sts.amazonaws.com }
    VAULT_TOKEN: { aud: https://vault.example.com }
  rules:
    - if: $CI_COMMIT_REF_PROTECTED == "true" && $CI_PIPELINE_SOURCE == "push"
```

Exemplar note: the one catalog component that exposes `id_tokens`, `gl-c-opentofu`, works around the non-merge rule by shipping an `.gitlab-tofu:id_tokens` base job the consumer fills in (`gl-c-opentofu/.gitlab/README.md.template:248-300`, local clone under `~/.cache/research-lang/exemplars/ci/`). The other exemplars have zero `id_tokens`/`CI_JOB_JWT` hits.

### 6. Claims, versions, lifetime, exchange

From the [ID token page](https://docs.gitlab.com/ci/secrets/id_token_authentication/), all read 2026-12-11:

- Signing: "encoded by using RS256 and signed with a dedicated private key"; keys at `/oauth/discovery/keys`. Lifetime: "the job's timeout if specified, or 5 minutes if no timeout is specified."
- Standard: `iss` (GitLab URL), `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`.
- Claims by introduction: 18.4 `job_project_id|path`, `job_namespace_id|path`; 18.7 extended `sub` (`ref_protected` and environment fields `environment_protected`, `deployment_tier`); 18.9 `job_source`, `job_config`; 19.5 `source_project_id|path`, `source_namespace_id|path`; 19.7 `target_audience`. `groups_direct` exists since 17.3 behind `ci_jwt_groups_direct` (disabled by default; omitted above 200 groups).
- MR pipeline semantics (table notes): `project_id`, `project_path`, `namespace_id`, `namespace_path`, `ref`, `ref_path` are those of the SOURCE project/branch in an MR pipeline. `job_project_id` and `job_namespace_id` always name the project running the job.
- Other claims useful in conditions: `ref_protected` ("true"/"false" strings), `ref_type`, `pipeline_source`, `runner_environment` (`gitlab-hosted`/`self-hosted`), `ci_config_ref_uri` and `ci_config_sha` (null unless the pipeline definition is in the same project), `environment`, `environment_protected`, `user_access_level`. `user_login` and `user_email` must never be the only condition (a user can change them).

The token exchange (19.6 flag, GA 19.7): an ID token with `aud: $CI_SERVER_URL/api/v4/token_exchange` and a `target_audience` is exchanged for a credential for that service (example name in the docs: `gitlab-artifact-registry`). UNVERIFIED: the exchange request/response contract (the endpoint was not fetched beyond the keyword text).

### 7. Sub claim and trust conditions

- Default `sub`: `project_path:{group}/{project}:ref_type:{type}:ref:{branch_name}`. Configurable per project through `ci_id_token_sub_claim_components` in the [projects API](https://docs.gitlab.com/api/projects/#update-a-project) (the API example shows `["project_path","ref_type","ref"]`).
- Immutable form: `["project_id","ref_type","ref"]` gives `project_id:{id}:ref_type:{type}:ref:{branch_name}` ([cloud services page](https://docs.gitlab.com/ci/cloud_services/)). Paths change on rename or transfer; IDs do not.
- Path-reuse guard: GitLab blocks ID token issuance (`ID token issuance is disabled in CI because a project path in the sub claim was previously used by a different project`) when the configured `sub` has a path another project used before. Fix: put an ID component first (`project_id` for `project_path`, `job_project_id` for `job_project_path`, `source_project_id` for `source_project_path`) and update every external trust policy ([troubleshooting](https://docs.gitlab.com/ci/secrets/id_token_authentication/)).
- Cloud-page guidance: "include stable, unique identifiers such as `namespace_id` and `project_id` alongside path-based claims like `sub`".
- The documented exact text for the `ref_protected` sub component is "require `ref_protected:true` in the policy" ([cloud services page](https://docs.gitlab.com/ci/cloud_services/)); the exact segment order of a `sub` that contains `ref_protected` was not shown in any page. UNVERIFIED: write the policy against a decoded real token, not an assumed order.
- 401 checklist from the docs: deprecated `CI_JOB_JWT_V2`, mismatched `provider_name`, missing or mismatched `aud`, no `id_tokens:` block. Decode in the job with `echo $OIDC_TOKEN | cut -d '.' -f2 | base64 -d | jq .` (decode only in a throwaway job; tokens are credentials until they expire).

### 8. Fork MR caveat (issue 548165)

[gitlab-org/gitlab#548165](https://gitlab.com/gitlab-org/gitlab/-/issues/548165) "CI ID Token Manipulated claims vulnerability for forked projects MR pipelines" (read through the public API, 2026-12-11):

- Status: CLOSED 2025-08-13, milestone 18.3, labels `bug::vulnerability`, `severity::3`, `AppSecWorkflow::complete`; last metadata update 2026-09-18. HackerOne report 3137660 (2025-05-09).
- Report: an MR pipeline from a fork, running in the TARGET project, produced a token whose `sub` was identical to the target's `main` push token (`project_path:<target>:ref_type:branch:ref:main`) although `ref_protected` was `"false"` and `pipeline_source` was `merge_request_event`. An AWS trust policy checking only `sub` would let a Developer-level forker assume a role meant for the protected branch.
- Plan recorded in the issue: a derisk flag `use_forked_project_claims_in_ci_id_tokens`; "For cross project MR pipelines use source project of MR as the project".
- Current docs reflect the fix: `project_id`, `project_path`, `namespace_*`, `ref`, `ref_path` carry the SOURCE project in MR pipelines; `job_project_*`, `job_namespace_*` carry the project that runs the job; `source_*` added in 19.5. The cloud page adds a warning that with `job_project_id`/`job_project_path` in `sub` "the `sub` claim does not show that the source branch is in a different project", and "When the source project and the target project are different, merge request pipelines have `ref_protected:false`. So, to exclude these pipelines from a trust policy, add `ref_protected` to the `sub` claim components and require `ref_protected:true`" ([cloud services page](https://docs.gitlab.com/ci/cloud_services/)).

Trust-condition template that is safe regardless of the fix level, which is what a rule can state:

1. Pin `project_id` (immutable ID, source-aware in MR pipelines) and `namespace_id`.
2. Require `ref_protected == "true"`.
3. Require `ref_type == "branch"` (or `"tag"` for release roles) and an exact `ref`, not a wildcard, for production roles.
4. Require `pipeline_source` to be in the allowed set (`push` for deploys; never `merge_request_event`, `web` or `pipeline` for production roles).
5. Do NOT use `job_project_id` as the only project pin: it is the same for a fork MR running in your project.
6. Never grant `sub` wildcards like `project_path:mygroup/*` to a production role.

Residual UNVERIFIED: whether a self-managed instance older than the 18.3 fix is patched is a version question; this template does not depend on it because items 2 and 4 discriminate fork MR tokens without relying on the `project_*` claims.

### 9. Trust-condition templates per cloud

The three clouds offer different condition surfaces ([AWS](https://docs.gitlab.com/ci/cloud_services/aws/), [GCP](https://docs.gitlab.com/ci/cloud_services/google_cloud/), [Azure](https://docs.gitlab.com/ci/cloud_services/azure/)):

| Cloud | Conditions you can test | Audience |
|---|---|---|
| AWS, GitLab.com | `sub`, `aud`, `namespace_id`, `project_id`, `user_id`, `user_login`, `user_email`, `user_access_level`, `ref_protected`, `pipeline_source`, `runner_environment`; all other claims: no | `sts.amazonaws.com` recommended (docs: GitLab URL "might work, but this is semantically misleading") |
| AWS, self-managed/Dedicated | `sub` and `aud` only (key is `<host>:sub`) | same |
| GCP | any claim you map: `attribute.X = assertion.X`; "You must map every attribute that you want to use" | allowed audience set manually to the GitLab address without a trailing slash (page text) |
| Azure Entra | exact `subject` match, or flexible federated credential `claimsMatchingExpression` on `claims['sub']` | `audiences` array equal to `aud` |

AWS template for GitLab.com (generated and evaluated in the experiment; ARNs and IDs are placeholders):

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": { "Federated": "arn:aws:iam::111122223333:oidc-provider/gitlab.com" },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": {
        "gitlab.com:aud": "sts.amazonaws.com",
        "gitlab.com:sub": "project_path:mygroup/myproject:ref_type:branch:ref:main",
        "gitlab.com:project_id": "67890",
        "gitlab.com:namespace_id": "12345",
        "gitlab.com:ref_protected": "true",
        "gitlab.com:pipeline_source": "push"
      }
    }
  }]
}
```

Notes: the GitLab page's own example omits `aud`, `ref_protected` and `pipeline_source`; add them. For wildcards use `StringLike`, otherwise AWS answers "Not authorized to perform sts:AssumeRoleWithWebIdentity". Self-managed AWS: set `ci_id_token_sub_claim_components` so `sub` carries `project_id` and `ref_protected`, then match `<host>:sub` exactly (segment order UNVERIFIED, see section 7).

GCP template (principalSet by attribute, project pinned by ID):

```text
provider attribute mapping:   google.subject=assertion.sub  attribute.project_id=assertion.project_id
                              attribute.ref_protected=assertion.ref_protected  attribute.pipeline_source=assertion.pipeline_source
provider attribute condition: assertion.project_id == "67890" && assertion.ref_protected == "true" && assertion.pipeline_source == "push"
binding: roles/iam.workloadIdentityUser to principalSet://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/POOL_ID/attribute.project_id/67890
```

The GCP page documents the mapping rule and the principal format but "has no dedicated attribute condition section" and no `gcloud` commands (it uses `curl` to `sts.googleapis.com`); the attribute-condition line above uses Google's CEL attribute-condition feature from Google's WIF docs and is UNVERIFIED against GitLab text. The GCP page's own warning: for projects on GitLab.com, GCP requires you to limit access to tokens issued by your GitLab group.

Azure template: federated credential `issuer: https://gitlab.com` (or your URL), `audiences: ["<same as aud>"]`, and either `subject: project_path:<g>/<p>:ref_type:branch:ref:main` (exact) or `claimsMatchingExpression` `claims['sub'] matches 'project_path:<g>/<p>:ref_type:branch:ref:*'` only for non-production apps. Entra evaluates `sub` only, so for Azure use the `project_id`-first `sub` components plus exact subject per protected branch. If the issuer URL does not support flexible credentials, create one credential per branch or tag (Azure page).

### 10. Job token vs ID token vs deploy token

| Need | Use | Why |
|---|---|---|
| Call GitLab API/registry/Git of an allowlisted project in the same GitLab | `CI_JOB_TOKEN` | scoped to the running job and the allowlist, expires with the job |
| Push to a repo without a stored secret | `CI_JOB_TOKEN` with the push setting | no pipeline starts; chain work in the same pipeline |
| GitLab GraphQL | project/group access token or service account | job tokens cannot do GraphQL |
| Trigger a downstream pipeline after a push | trigger token or project access token | job-token pushes start no pipeline |
| AWS, GCP, Azure, Vault, sigstore, any external service | ID token (`id_tokens:`) | short-lived, no stored secret, claims checkable |
| Read-only package/registry/clone from OUTSIDE GitLab CI | deploy token (`read_*` scopes) | long-lived, scoped, revocable; never in a pipeline that has OIDC available |

The docs state the cross-project push goal as avoiding "long-lived access tokens"; keep deploy tokens for consumers that cannot run an OIDC flow.

### 11. Local experiment

Tools: check-jsonschema 0.40.0 (`python -m check_jsonschema --builtin-schema vendor.gitlab-ci`, run with `PYTHONPATH=~/.cache/research-lang/ci-tools/cjs`), gitlab-ci-local 4.78.0 (`~/.cache/research-lang/ci-tools/gcl/node_modules/.bin/gitlab-ci-local`), Python 3.14. Scratch: `.agents/research/ci-gitlab-security/scratch/gl-tokens-oidc/` (fixtures in `fixtures/`).

Schema run (`schema-run.txt`):

```text
== wrong-jwt-v2.gitlab-ci.yml                 ok -- validation done      (NOT caught)
== wrong-no-aud.gitlab-ci.yml                 Schema validation errors: $.deploy.id_tokens.AWS_ID_TOKEN: 'aud' is a required property
== wrong-default-merge.gitlab-ci.yml          ok -- validation done      (NOT caught)
== wrong-push-expects-pipeline.gitlab-ci.yml  ok -- validation done      (NOT caught)
== right-*.gitlab-ci.yml                      ok
```

So the schema catches only the missing `aud`; a removed variable, a lost default token and a push-expects-pipeline are semantic and need a grep or review.

gitlab-ci-local (`gcl-run.txt`, `gcl-preview-default-merge.txt`): the `wrong-no-aud` fixture fails with `deploy.id_tokens.AWS_ID_TOKEN must have required property 'aud'`; `--preview` of `wrong-default-merge` prints the job with ONLY `VAULT_TOKEN` (default `CLOUD_TOKEN` dropped), confirming the non-merge rule; but a job with `id_tokens` echoes `len=0`: gitlab-ci-local does NOT mint ID tokens, so it cannot test token-dependent behaviour (`test -n "$CLOUD_TOKEN"` fails in both the wrong and the right fixture, which is not evidence of the bug). `CI_JOB_JWT_V2` in `wrong-jwt-v2` runs with an empty variable and no warning.

Token decode and trust evaluation (`docs-sample-claims.json`, `sample.jwt`, `aws-trust-policy.json`, `trust-eval.txt`): the docs sample claim set was packed into an unsigned JWT (1959 characters) and the claims decoded with `cut -d. -f2 | base64 -d`. A StringEquals evaluator ran the AWS template against five simulated claim sets (simulated, not real tokens):

```text
protected-main-push                      full-policy=True   sub-only=True
unprotected-feature-push                 full-policy=False  sub-only=False
same-project-MR                          full-policy=False  sub-only=True
fork-MR-source-claims(post-18.3)         full-policy=False  sub-only=False
fork-MR-as-in-548165(pre-fix)            full-policy=False  sub-only=True
```

A `sub`-only policy admits both MR tokens that carry the target's `sub`; the template with `project_id`, `ref_protected` and `pipeline_source` admits only the protected push.

## Normative guidance candidates

1. **Rule:** Keep each project's job token allowlist at "itself only" plus the narrowest entries needed; prefer a project entry to a group entry. Rationale: group entries cover all current and future projects at any depth. Verify: Settings > CI/CD > Job token permissions lists no group that is not named in a PR; API `GET /projects/:id/job_token_scope/allowlist` and `.../groups_allowlist` diffed against a reviewed list.
2. **Rule:** Never use "All groups and projects" (allowlist disabled) outside a time-boxed test. Rationale: docs call it a security risk. Verify: API `GET /projects/:id/job_token_scope` returns `inbound_enabled: true`; reviewers reject changes that set `inboundJobTokenScopeEnabled` to false.
3. **Rule:** Keep the allowlist below 200 groups and 200 projects; replace long project lists by one reviewed subgroup. Rationale: hard limits, counted separately. Verify: count entries from the allowlist API.
4. **Rule:** Enable "Allow Git push requests to the repository" only on projects whose pipelines push, and "cross-project push" only with an allowlist entry that has Repositories `Read and write`; never on pull-mirror projects. Rationale: push is off by default; pull-mirror upstream could push. Verify: `GET /projects/:id` field `ci_push_repository_for_job_token_allowed` is `false` unless a `git push` with `CI_JOB_TOKEN` exists: `git ls-files -z | xargs -0 -r grep -n -E 'gitlab-ci-token:[$]\{?CI_JOB_TOKEN'`.
5. **Rule:** Never expect a pipeline from a push made with `CI_JOB_TOKEN`; chain follow-up work with `needs`/`trigger` in the same pipeline or use a trigger token. Rationale: "no CI/CD pipelines are triggered". Verify: reviewer reading heuristic: a job that pushes a tag or commit with the job token must not be the only trigger of a `rules: if: $CI_COMMIT_TAG` job; grep the push lines (rule 4) and read the rest of the file.
6. **Rule:** Do not call GraphQL with `CI_JOB_TOKEN`. Rationale: unsupported. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'api/graphql' ` then read the Authorization header; it must not be `JOB-TOKEN`/`CI_JOB_TOKEN`.
7. **Rule:** Treat `CI_JOB_TOKEN` as an opaque string up to 1000 characters with `.` allowed; use `base64 -w0`, never a file name or short column. Rationale: JWT format is about 800 characters. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'CI_JOB_TOKEN[^|]*[|] *base64( |$)'` must show only `base64 -w0`.
8. **Rule:** Do not write an approved-version or removal-date claim for the JWT job token format; state the 17.10 default for new top-level groups and "no milestone". Rationale: conflict 27: milestone was pulled. Verify: reading heuristic: any text promising "JWT by default in 19.0" or "legacy removed in 20.0" is wrong; grep `git ls-files -z | xargs -0 -r grep -n -E 'job token.*(19[.]0|20[.]0)'`.
9. **Rule:** Never use `CI_JOB_JWT`, `CI_JOB_JWT_V1`, `CI_JOB_JWT_V2`. Rationale: removed in 17.0. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'CI_JOB_JWT'` returns nothing.
10. **Rule:** Every OIDC consumer declares `id_tokens:` in the job with an explicit `aud` equal to the relying service's configured audience (cloud audience, vault URL), never the default GitLab URL for a cloud role. Rationale: `aud` is required and a mismatch yields 401. Verify: `python -m check_jsonschema --builtin-schema vendor.gitlab-ci .gitlab-ci.yml` (catches missing `aud`) plus review that `aud` equals the provider's audience.
11. **Rule:** Put ALL tokens a job needs in the job's own `id_tokens`; do not rely on `default:id_tokens` when a job also declares tokens. Rationale: job replaces default, no merge. Verify: `git ls-files -z | xargs -0 -r grep -n -E '^ *id_tokens:'` then check no job and `default:` both declare it without the job listing every needed token; `gitlab-ci-local --preview` shows the effective job.
12. **Rule:** Trust policies must pin `project_id` (and `namespace_id` where the cloud exposes it), not only paths. Rationale: IDs survive rename/transfer and block path reuse. Verify: grep the IaC for the role: `git ls-files -z | xargs -0 -r grep -n -E 'gitlab[^"]*:sub'` and require a `project_id` condition in the same statement.
13. **Rule:** Every production role also requires `ref_protected == "true"`, `ref_type`, an exact `ref` (no `*`), and `pipeline_source` in the allowed set. Rationale: excludes fork MR and unprotected-branch tokens. Verify: the statement contains `ref_protected` and `pipeline_source`; `git ls-files -z | xargs -0 -r grep -n -E ':ref:[*]|project_path:[^"]*[*]'` returns nothing for roles with write access.
14. **Rule:** Never accept `job_project_id`/`job_project_path` as the sole project pin. Rationale: equal for a fork MR running in your project. Verify: grep `job_project_(id|path)` in policies and require `ref_protected` next to it.
15. **Rule:** Do not use `user_login`/`user_email` as the sole condition. Rationale: user can change them (docs). Verify: reading heuristic on the statement.
16. **Rule:** On AWS self-managed set `ci_id_token_sub_claim_components` to `project_id` first and include `ref_protected`, then match `sub` exactly with decoded-token proof. Rationale: only `sub`/`aud` are condition keys there. Verify: `GET /projects/:id` shows the components list; the trust policy's `sub` string equals a decoded real token's `sub`.
17. **Rule:** On issuance error "ID token issuance is disabled", switch the first `sub` component to the matching `*_id` and update every trust policy in the same change. Rationale: path-reuse guard. Verify: reading heuristic: the new `sub` matches the format `project_id:<id>:ref_type:...`.
18. **Rule:** Wildcards in AWS `sub` use `StringLike`, never `StringEquals`. Rationale: `StringEquals` with `*` never matches. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'StringEquals' ` and check wildcard-bearing statements.
19. **Rule:** Use `target_audience` only with `aud: $CI_SERVER_URL/api/v4/token_exchange`; no variables in `target_audience`; require GitLab 19.7 or later. Rationale: the job fails otherwise. Verify: `git ls-files -z | xargs -0 -r grep -n -B3 'target_audience'` and read the `aud` line.
20. **Rule:** Do not log, echo or upload ID tokens or job tokens; decode only in a throwaway job. Rationale: tokens are credentials until job end/expiry (5 minutes or job timeout). Verify: `git ls-files -z | xargs -0 -r grep -n -E 'echo +"?[$][{]?[A-Z_]*(TOKEN|JWT)'` returns nothing outside a documented debug job.
21. **Rule:** Choose the token by need: job token inside GitLab and the allowlist; ID token for any external service; deploy token only for non-CI read-only consumers; access token/service account for GraphQL and pipeline-starting pushes. Rationale: least privilege and lifetime. Verify: reading heuristic against the table in section 10.
22. **Rule:** Pin instance upgrades off 18.11.0 and 18.11.1 when pipelines pull images across projects with `CI_JOB_TOKEN`; otherwise add allowlist entries. Rationale: regression fixed in 18.11.2. Verify: `GET /version` is not `18.11.0` or `18.11.1`.
23. **Rule:** Self-hosted custom executors must handle ~800-character tokens (EC2 Fargate driver 0.5.1 or later). Rationale: 0.5.0 breaks with `file name too long`. Verify: runner driver version listing.
24. **Rule:** A role that is not meant to run in MR pipelines must not use `pipeline_source: merge_request_event` in conditions and the deploy job must carry `rules:` restricting it to protected-ref push pipelines. Rationale: defence in depth for the fork caveat. Verify: the deploy job has a `rules:` line with `$CI_COMMIT_REF_PROTECTED == "true"`: `git ls-files -z | xargs -0 -r grep -n 'CI_COMMIT_REF_PROTECTED'`.

## AI-agent angle

| LLM mistake | Why it appears | Smallest mechanical check |
|---|---|---|
| Emits `$CI_JOB_JWT_V2` or `CI_JOB_JWT` for OIDC | pre-17.0 tutorials dominate training data | `grep -n 'CI_JOB_JWT'` must be empty |
| `id_tokens:` entry without `aud`, or `aud: https://gitlab.com` for AWS | copied from old Vault samples | `check-jsonschema --builtin-schema vendor.gitlab-ci` for missing `aud`; review audience against the provider |
| Assumes `default:id_tokens` plus job `id_tokens` merge | other defaults feel mergeable; YAML anchors merge maps | `gitlab-ci-local --preview` to see the effective job |
| Trust policy on `sub` alone with a path and `StringEquals` wildcard | AWS GitHub OIDC habit | grep for `project_id`/`ref_protected` in the statement |
| Copies the GitHub claim names (`repository`, `job_workflow_ref`, `token.actions.githubusercontent.com`) | cross-platform confusion | `grep -n 'githubusercontent'` in a GitLab trust policy |
| Believes a job-token `git push` fires a tag pipeline | works with a PAT | reading heuristic: tag-triggered job plus job-token push |
| Calls GraphQL or `Authorization: Bearer $CI_JOB_TOKEN` | confuses token types; the header is `JOB-TOKEN` or basic `gitlab-ci-token` | grep `api/graphql` plus the header |
| Claims "JWT job token default in 19.0, legacy removed in 20.0" | stale deprecation text, still in the XML feed | grep `19[.]0` near "job token" |
| Writes `echo $CI_JOB_TOKEN | base64` | worked for legacy 30-char tokens | grep for `base64` without `-w0` |
| Uses `job_project_id` to "pin the project" | sounds more exact | grep `job_project_id` in trust policies |

## Contested / evolving

- Job token JWT default: announced for 19.0, pulled and "being reassessed" (page text, 2026-12); issue 509578 still open. Trend: JWT everywhere eventually, milestone unknown; the legacy opt-out toggle is "planned for removal with the legacy format". Re-check before authoring any dated statement.
- ID token claim surface grows each release (18.4, 18.7, 18.9, 19.5, 19.7); AWS exposes only a fixed list, so more GitLab claims do not mean more AWS conditions. Trend: `sub` components with IDs become the portable guard.
- Token exchange (19.7 GA) is new; the flows and trust model beyond the keyword text are UNVERIFIED and likely to move.
- Whether wildcard `sub` for non-production roles is acceptable: the docs show wildcard filters (any branch, group-wide) as normal examples; this report rules them out for roles with write or production access only.
- Public/internal project reads via job token from non-allowlisted projects (documented) versus the 18.11 regression that blocked them: behaviour around registry pulls is still moving.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.gitlab.com/ci/jobs/ci_job_token/ (and its `master` Markdown source) | Job token page: allowlist, push, JWT format, limits | 19.x, read 2026-12-11 | primary; conflict 27, 200+200, GraphQL, push GA versions |
| https://docs.gitlab.com/ci/secrets/id_token_authentication/ (and source) | ID token page: claims, versions, lifetime, troubleshooting | 19.7 era | primary; claim table, sub-claim components, path-reuse error |
| https://docs.gitlab.com/ci/yaml/#id_tokens | `id_tokens` keyword reference (source read) | 19.7 era | primary; `aud` required, no merge, `target_audience` rule |
| https://docs.gitlab.com/releases/breaking-changes.xml | Breaking changes feed (385 KB, parsed locally) | feed, entry dated 2025-02-20 | primary; stale "19.0" JWT entry |
| https://docs.gitlab.com/update/deprecations/ (source read) | Deprecations page with "reassessed" banner | 19.x | primary; settles conflict 27 against the feed |
| https://gitlab.com/gitlab-org/gitlab/-/issues/509578 | Deprecation issue "Switch CI_JOB_TOKEN to be JWT", open | updated 2026-12-07 | primary; status and removal-milestone field |
| https://gitlab.com/gitlab-org/gitlab/-/issues/548165 | HackerOne-derived issue: fork MR ID token claims | closed 2025-08-13, milestone 18.3 | primary; the fork `sub` report and the fix plan |
| https://docs.gitlab.com/ci/cloud_services/ (source read) | Cloud services overview: sub components, job_project_id warning | 19.x | primary; `ref_protected:false` for cross-project MRs |
| https://docs.gitlab.com/ci/cloud_services/aws/ | AWS OIDC guide, trust policy, condition-key table | 19.3.6+ era | primary; per-offering condition keys |
| https://docs.gitlab.com/ci/cloud_services/google_cloud/ | GCP workload identity guide | 19.x | primary; attribute mapping rule |
| https://docs.gitlab.com/ci/cloud_services/azure/ | Azure federated credentials guide | 19.x | primary; flexible federated credential expression |
| https://docs.gitlab.com/update/versions/gitlab_18_changes | GitLab 18 upgrade notes | 2026 | primary; 18.11.0 to 18.11.1 regression, fixed 18.11.2 |
| https://docs.gitlab.com/api/projects/ (source read) | Projects API: `ci_id_token_sub_claim_components`, `ci_push_repository_for_job_token_allowed` | 19.x | primary; the API fields to set and audit |
| ~/.cache/research-lang/exemplars/ci/gl-c-opentofu (`.gitlab/README.md.template:248-300`) | catalog component exposing `id_tokens` through a base job | clone, 2026 | exemplar; only exemplar with ID tokens |
| https://gitlab.com/gitlab-com/gl-infra/production/-/issues/21778 | GitLab.com incident for job-token image pulls | 2026-04-14 | search snippet only, UNVERIFIED |
| check-jsonschema 0.40.0, gitlab-ci-local 4.78.0 | tools run locally (outputs in scratch) | 2026-12-11 | reproducibility |
