---
title: "GitLab protected environments and deployment approvals as the deploy gate: tiers, semantics, OIDC binding and a tier-aware GL-SEC-05"
topic: ci-gitlab-security
agent: gl-protected-envs (wave 2 deep dive)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 25
scope: |
  Covers what a protected ref, a protected environment and a deployment approval each gate on GitLab, which tier
  offers which control, the `environment:` keyword family, and whether OIDC trust can bind to the environment.
  Reads the docs and the GitLab source (CE and EE files on `master`, fetched 2026-12-11). Local experiment: fixtures run
  through gitlab-ci-local 4.78.0 and check-jsonschema 0.40.0.
  Not covered: `resource_group` mechanics (see gl-cancel-timeout-retry), merge trains, pipeline execution policies. Nothing was run on a
  licensed GitLab instance: every runtime claim about protection is marked NOT MEASURED.
---

# GitLab protected environments and deployment approvals

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Tier matrix](#1-tier-matrix-as-of-2026-12)
   2. [A protected ref is not a protected environment](#2-a-protected-ref-is-not-a-protected-environment)
   3. [Protected-environment access adds to branch access](#3-protected-environment-access-adds-to-branch-access-it-does-not-replace-it)
   4. [`environment:action` prepare, verify, access](#4-environmentaction-prepare-verify-access)
   5. [Prevent outdated deployment jobs](#5-prevent-outdated-deployment-jobs)
   6. [Approvals, `when: manual` and `resource_group`](#6-approvals-when-manual-and-resource_group)
   7. [`environment:` keywords and `deployment_tier`](#7-environment-keywords-and-deployment_tier)
   8. [OIDC claims for the environment](#8-oidc-claims-for-the-environment)
   9. [Local experiment](#9-local-experiment)
   10. [Decision for GL-SEC-03, 05, 11](#10-decision-for-gl-sec-03-05-and-11)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Protected environments are Premium and Ultimate only. On Free the `environment:` keyword still works, but nothing protects the environment: the EE code returns "not protected" when the license lacks the feature.
- A protected ref and a protected environment are two independent checks. The ref check lives in rules, variables and the branch settings. The environment check is about the user who runs the job.
- A protected environment alone does not bind the deploy to a ref. The check asks "may this user deploy to this environment", not "does this ref deserve production". Keep the `rules:` ref guard from GL-SEC-05.
- Where the tier has it, a production `environment:` MUST be a protected environment, with "Allowed to deploy" set to Maintainers or a named group, not "Developers + Maintainers".
- Deployment approvals are Premium and Ultimate. They block the deployment until the required count approves. The triggerer cannot approve by default. An approved job still needs a manual run.
- Group-level protected environments match on `deployment_tier`, not on the name. A job with no `deployment_tier` and a free-form name (`customer-portal`) is guessed `other` and escapes the group rule.
- The tier guess is an unanchored regex on the name (`/(pr(o|)d|live)/i` for production). Set `deployment_tier: production` explicitly.
- `environment:action: prepare|verify|access` skips deployment creation. It also skips the outdated-deployment check. The EE policy still evaluates protection for the user, but not measured on a licensed instance.
- "Prevent outdated deployment jobs" is on by default in the Rails model (`attribute :forward_deployment_enabled, default: true`). The docs never state the default.
- `resource_group` is Free and serialises deployments. It is separate from approvals. The approvals page never mentions it.
- OIDC ID tokens carry `environment`, `environment_protected`, `deployment_tier` and `environment_action` only when the job declares an `environment:`. On Free `environment_protected` is always `"false"`.
- `environment_protected` is decided by the environment name, not the ref. A job on an unprotected branch that declares `environment: production` gets `"true"`. A trust policy that tests only that claim admits it.
- AWS on GitLab.com exposes `ref_protected` and `pipeline_source` as condition keys, but no environment key. Binding to the environment needs a `sub` that includes the environment fields (18.7+).
- Decision: GL-SEC-05 gets tier-aware wording (MUST protected ref and `resource_group` on every tier; MUST protected environment where licensed). GL-SEC-03 gets `environment_protected` as a SHOULD addition, never a replacement of `ref_protected`.

## Findings

### 1. Tier matrix (as of 2026-12)

| Control | Free | Premium / Ultimate | Source |
|---|---|---|---|
| `environment:` keyword, environments, deployments, tier guess | yes | yes | [Environments](https://docs.gitlab.com/ci/environments/): "Tier: Free, Premium, Ultimate" (raw doc banner) |
| `resource_group`, "Prevent outdated deployment jobs" | yes | yes | [Deployment safety](https://docs.gitlab.com/ci/environments/deployment_safety/) banner "Free, Premium, Ultimate"; [Resource groups](https://docs.gitlab.com/ci/resource_groups/) banner the same |
| Protected environments (project and group) | no | yes | [Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/): "Tier: Premium, Ultimate" |
| Deployment approvals | no | yes | [Deployment approvals](https://docs.gitlab.com/ci/environments/deployment_approvals/): "Tier: Premium, Ultimate" |
| Project CI/CD variable with an environment scope | yes | yes | [Variables](https://docs.gitlab.com/ci/variables/): the project section has an "Environments" field and no tier note |
| Group CI/CD variable environment scope | no | yes | Same page, "Environment scope" under group variables: "Tier: Premium, Ultimate" |
| Protected branch, protected variable | yes | yes | [Variables](https://docs.gitlab.com/ci/variables/#protect-a-cicd-variable) |
| `environment_protected` OIDC claim = `"true"` | never | yes | EE override, see finding 8 |

The Free column for protected environments is also a code fact. `Environment#protected?` in EE starts with `return false unless project.licensed_feature_available?(:protected_environments)` ([ee/app/models/ee/environment.rb](https://gitlab.com/gitlab-org/gitlab/-/raw/master/ee/app/models/ee/environment.rb)). A Free project that creates a "protected environment" through the API gets no enforcement. Scratch copy: `scratch/gl-protected-envs/ee_environment.rb`.

### 2. A protected ref is not a protected environment

Two unrelated checks exist.

- **Ref check.** The job policy prevents job writes when the ref is protected and the user has no protected-environment access: `rule { ~has_access_to_protected_environment & protected_ref }.policy { prevent(*all_job_write_abilities) }` ([app/policies/ci/build_policy.rb](https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/policies/ci/build_policy.rb), line 124). In CE `user_has_protected_environment_access?` is `false`.
- **Environment check.** The EE policy asks the environment, not the ref: `condition(:protected_environment) { @subject.persisted_environment.try(:protected_from?, @user) }`, and `protected_from?(user)` returns true for a non-user, false when the environment is not protected, and otherwise true if any access rule denies the user ([ee deployable_policy.rb](https://gitlab.com/gitlab-org/gitlab/-/raw/master/ee/app/policies/ee/ci/deployable_policy.rb), [ee environment.rb](https://gitlab.com/gitlab-org/gitlab/-/raw/master/ee/app/models/ee/environment.rb)).

Reading: protection is a property of (user, environment). Nothing in the policy tests the branch the pipeline runs on. The docs agree in shape: access is by role, user or group, and "If the user also has push or merge access to the branch deployed on production" they gain extra privileges ([Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)). This is a source reading; behaviour on a licensed instance is NOT MEASURED. Experiment that would settle it: on a Premium trial project, protect `production` with Allowed-to-deploy = Developers + Maintainers, push a Developer-owned branch whose job has `environment: production` and `when: manual`, and check whether Play is enabled.

Consequence for the rule: a protected environment narrows who may deploy. It does not replace `rules:` that keep the job off MR pipelines and unprotected refs. The two are both required where the tier has the feature. The Free tier has only the ref half.

Correct and incorrect, side by side (fixtures `scratch/gl-protected-envs/fx/`):

```yaml
# WRONG (wrong-unprotected-env.yml): production by name only; nothing in YAML says who may run it
deploy:
  script: ./deploy.sh
  environment: production

# RIGHT (right-protected-env.yml): ref guard in rules, tier explicit, serialised;
# protection itself is a Premium+ setting that YAML cannot express
deploy:
  script: ./deploy.sh
  resource_group: production
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
      when: never
    - if: $CI_COMMIT_REF_PROTECTED == "true"
  environment:
    name: production
    deployment_tier: production
```

Merge request pipelines can reach protected variables and runners only when both branches are protected, the triggerer has push or merge access to the target and both branches are in the same project, since GitLab 18.1 and behind an opt-in checkbox ([MR pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/#control-access-to-protected-variables-and-runners)). That setting is a second reason to keep the `merge_request_event: when: never` line even when everything is protected.

### 3. Protected-environment access adds to branch access, it does not replace it

The settle question was "override or add". Evidence:

- The docs say nothing explicit about override. They describe the environment as a separate list ("Allowed to deploy") and say a user needs a role to be listed: "The users must have the Developer, Maintainer, or Owner role to appear in the Allowed to deploy list" ([Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)). Reporters get access only through an invited group ([deployment-only access](https://docs.gitlab.com/ci/environments/protected_environments/#deployment-only-access-to-protected-environments)).
- The environments page splits the requirement: with push or merge access to the protected branch you need a role of Reporter or higher; without it you must be part of a Reporter-role group ([Environments](https://docs.gitlab.com/ci/environments/#run-deployment-jobs-in-protected-environments)).
- The source has two independent `prevent` rules: the ref rule in `build_policy.rb` (finding 2) and the `protected_environment` rule in the EE policy. Either one denies a job write. Neither grants what the other denies, apart from `has_access_to_protected_environment`, which only lifts the ref rule for authorised users.
- Group and project protected environments combine as an intersection: "If both configurations exist, to run a deployment job, the user must be allowed in both rulesets", and a subgroup cannot override a parent group's protection ([Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)).

Verdict: protected-environment access adds a gate. The one exception is that, in the build policy, a user with environment access is exempt from the ref rule's write ban on a protected ref. That exemption is the documented "deployment-only access" path. Treat this as source-reading, not measured.

### 4. `environment:action` prepare, verify, access

Docs: `prepare`, `verify` and `access` "does not trigger deployments" ([YAML reference](https://docs.gitlab.com/ci/yaml/#environmentaction)); such a job "effectively bypasses deployment creation", "gives you access to environment-scoped variables, and can be used to protect builds from unauthorized access", and "it's effective to avoid the prevent outdated deployment jobs feature" ([Environments](https://docs.gitlab.com/ci/environments/#access-an-environment-for-preparation-or-verification-purposes)). `start` is the default.

Source:

- `deployment_job?` is `has_environment_keyword? && environment_action == 'start'`, and `has_outdated_deployment?` starts with `deployment_job? &&`. So `prepare|verify|access` are never "outdated" ([app/models/concerns/ci/deployable.rb](https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/models/concerns/ci/deployable.rb)).
- The protection condition does not test the action: `@subject.persisted_environment.try(:protected_from?, @user)` ([ee deployable_policy.rb](https://gitlab.com/gitlab-org/gitlab/-/raw/master/ee/app/policies/ee/ci/deployable_policy.rb)). Reading: the job-write ban applies to any job with a persisted environment, whatever its action.
- The 17.7 change made `auto_stop_in` work for these actions ([YAML reference](https://docs.gitlab.com/ci/yaml/#environmentauto_stop_in)), so a `prepare` job also resets the environment's lifetime.

What is NOT established: whether an automatically created `action: prepare` job in a pipeline started by an unauthorised user runs at all, and whether it receives the `production`-scoped variables. The policy governs user actions (play, retry, cancel), and the pipeline-creation path was not read. NOT MEASURED. Experiment: Premium trial, protect `production` for Maintainers only, let a Developer push a branch whose job has `environment: {name: production, action: prepare}` and no `when: manual`; record whether the job starts and whether a production-scoped variable is present.

Rule of thumb that holds regardless: never use an `action: prepare|verify|access` job on `production` as a gate substitute. Scope the secrets to the environment AND protect the variable.

```yaml
# WRONG (wrong-prepare-bypass.yml): treated as "just a build step", yet it names production
build:
  script: ./build.sh
  environment:
    name: production
    action: prepare

# RIGHT: build jobs name no environment; the deploy job names it, with tier
```

### 5. Prevent outdated deployment jobs

- Setting: Settings > CI/CD > General pipelines > "Prevent outdated deployment jobs", with a sub-checkbox "Allow job retries for rollback deployments" ([Pipeline settings](https://docs.gitlab.com/ci/pipelines/settings/#prevent-outdated-deployment-jobs)). Tier Free ([Deployment safety](https://docs.gitlab.com/ci/environments/deployment_safety/)).
- Default: the docs do not say. The Rails model does: `attribute :forward_deployment_enabled, default: true` in [app/models/project_ci_cd_setting.rb](https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/models/project_ci_cd_setting.rb), while the database column is a nullable boolean with no default ([db/structure.sql](https://gitlab.com/gitlab-org/gitlab/-/raw/master/db/structure.sql), table `project_ci_cd_settings`). Verdict: on for a project with no stored value; a stored `false` (for example from an old project) wins. Read it with `GET /projects/:id`, field `ci_forward_deployment_enabled` (visible to Owners and admins only, [Projects API](https://docs.gitlab.com/api/projects/)). Treat the default as UNVERIFIED on a live instance.
- `ci_forward_deployment_rollback_allowed` has a `DEFAULT true` in the table, matching "By default, pipeline job retries for deployment rollback are enabled" ([Deployment safety](https://docs.gitlab.com/ci/environments/deployment_safety/)).
- Behaviour: an older deployment job that starts fails with `failed outdated deployment job`. Age is the job start time, not the commit time, so a manual job in the older pipeline started later can block the newer pipeline's job (same page). Preventing retries of unsuccessful outdated jobs arrived in 19.7 behind `ci_prevent_unsuccessful_outdated_deployment_retries`, "Disabled by default" (same page, history note).
- Scope: only `action: start` jobs (finding 4).

### 6. Approvals, `when: manual` and `resource_group`

- Required: "You can require additional approvals for deployments to protected environments", and "All jobs deploying to the environment are blocked and wait for approvals before running" ([Deployment approvals](https://docs.gitlab.com/ci/environments/deployment_approvals/)). Keep the required count below the number of eligible approvers.
- `when: manual` is not needed: "The job does not need to be manual (`when: manual`)" (same page).
- An approval does not start the job: "Deployment approval doesn't automatically start the corresponding deployment job. You must manually run the job." (same page, raw text lines 73 and 135).
- Self-approval: "By default, the user who triggers a deployment pipeline can't also approve the deployment job"; the opt-in is Settings > CI/CD > Protected environments > Approval options > "Allow pipeline triggerer to approve deployment." (same page). An administrator can approve or reject any deployment.
- One approval per user per deployment, even across several approver groups (same page, issue 457541).
- Removing the sole approver does not change the rule (the approval then stays unreachable unless the person has access through another route); a permanently deleted sole approver is reassigned to Maintainers+ with an audit event (same page).
- `resource_group` interaction: the approvals page never mentions it, and the resource-groups page mentions neither approvals nor "blocked" ([Resource groups](https://docs.gitlab.com/ci/resource_groups/), grep of the raw page, `scratch/gl-protected-envs/rg.md`). Whether a blocked-for-approval job holds the resource before it is approved is NOT MEASURED. Experiment: Premium trial; two pipelines, each with a `resource_group: production` job on a protected environment that needs one approval; leave the first unapproved and watch whether the second job shows "waiting for resource". Until measured, assume nothing: set `resource_group` on every production deploy regardless, and do not treat approval as a lock. Mechanics of `process_mode` stay with gl-cancel-timeout-retry.

### 7. `environment:` keywords and `deployment_tier`

From the [YAML reference](https://docs.gitlab.com/ci/yaml/#environment) (raw `doc/ci/yaml/_index.md`, fetched 2026-12-11):

- `environment` (string) and `environment:name`: letters, digits, spaces and `- _ / $ { }`; variables allowed, but not variables defined in `script`. A missing environment is created on first use.
- `environment:action`: `start` (default), `prepare`, `stop`, `verify`, `access`.
- `environment:deployment_tier`: `production`, `staging`, `testing`, `development`, `other`; variables supported since 18.5.
- `environment:kubernetes`: `agent` (17.6), `dashboard:namespace` and `dashboard:flux_resource_path` (18.4, replacing the deprecated `namespace` and `flux_resource_path`), `managed_resources:enabled`. These configure the dashboard and managed resources. They are not a protection control.
- `environment:auto_stop_in` and `on_stop` manage lifetime, not access.

`deployment_tier` guess when missing ([Environments](https://docs.gitlab.com/ci/environments/#deployment-tier-of-environments)):

| Tier | Ruby regexp on the name |
|---|---|
| development | `/(dev\|review\|trunk)/i` |
| testing | `/(test\|tst\|int\|ac(ce\|)pt\|qa\|qc\|control\|quality)/i` |
| staging | `/(st(a\|)g\|mod(e\|)l\|pre\|demo\|non)/i` |
| production | `/(pr(o\|)d\|live)/i` |
| other | no match |

The patterns are unanchored substrings: `pre-prod` contains `pre` (staging) and `prod` (production), and `integration-live` contains `int` (testing) and `live`. The docs do not state the order of evaluation here, so the result for a name that matches two rows is UNVERIFIED. A name like `customer-portal` is `other`. Group protected environments "use the deployment tier as their name" ([Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)), so a mis-guessed tier silently skips the group rule. That is the one concrete reason for `deployment_tier` in a production job.

check-jsonschema validated `deployment_tier: prod` only as part of a failure about the whole `environment` mapping (finding 9), so the schema is not a reliable lint for it.

### 8. OIDC claims for the environment

[ID token authentication](https://docs.gitlab.com/ci/secrets/id_token_authentication/) (raw `doc/ci/secrets/id_token_authentication.md`):

| Claim | Present | Meaning |
|---|---|---|
| `environment` | "Job specifies an environment" | environment the job deploys to |
| `environment_protected` | same | "`true` if deployed environment is protected, `false` otherwise" |
| `deployment_tier` | same | deployment tier of the environment |
| `environment_action` | same | the job's `environment:action` |
| `ref_protected`, `ref_type`, `pipeline_source`, `project_id`, `namespace_id` | always | as in GL-SEC-03 |

- `sub` can include `ref_protected` and the environment fields "such as `environment_protected` and `deployment_tier` when jobs specify an environment. Introduced in GitLab 18.7." Set it through `ci_id_token_sub_claim_components` (same page).
- On Free, `environment_protected` is always `"false"`: CE `Gitlab::Ci::Jwt#environment_protected?` is `false # Overridden in EE`, and the EE override is `environment.protected?` ([lib/gitlab/ci/jwt.rb](https://gitlab.com/gitlab-org/gitlab/-/raw/master/lib/gitlab/ci/jwt.rb), [ee jwt.rb](https://gitlab.com/gitlab-org/gitlab/-/raw/master/ee/lib/ee/gitlab/ci/jwt.rb)), which needs the license (finding 1).
- `environment.protected?` is `associated_protected_environments.present?`: it depends on the environment name (and tier for group rules), not on the ref or the user. So a job that declares `environment: production` on an unprotected branch gets `environment_protected: "true"`. That claim alone never proves "this came from a protected ref". It must be paired with `ref_protected == "true"`.
- Cloud support: the AWS page lists `ref_protected` and `pipeline_source` among condition keys, but no environment key ([AWS](https://docs.gitlab.com/ci/cloud_services/aws/)), and the ID token page has no environment-bound example (it points to the AWS and Vault pages). So on AWS GitLab.com the environment can only travel inside `sub`. Vault bound claims and GCP CEL can test arbitrary claims, but this dive did not verify a working GitLab policy for either, UNVERIFIED.

Policy examples (not run, no cloud and no live GitLab):

```json
// WRONG: environment claim only; any branch that names the environment passes
{ "StringEquals": { "gitlab.example.com:environment_protected": "true" } }

// RIGHT where the cloud can test custom claims: ID, protected ref and protected environment together
{ "StringEquals": {
    "gitlab.example.com:project_id": "123",
    "gitlab.example.com:ref_protected": "true",
    "gitlab.example.com:sub": "<exact sub decoded from a real token that includes environment_protected>"
} }
```

### 9. Local experiment

Tools: gitlab-ci-local 4.78.0 (`~/.cache/research-lang/ci-tools/gatebin/gitlab-ci-local`), check-jsonschema 0.40.0 with `--builtin-schema vendor.gitlab-ci`. Fixtures: `scratch/gl-protected-envs/fx/*.yml`. Logs: `schema-run.txt`, `gcl-run.txt`, `greps-run.txt` in the same scratch directory. CE cannot hold protected environments, so no server was started.

Observed:

- check-jsonschema: `ok -- validation done` for all of `wrong-unprotected-env`, `wrong-no-resource-group`, `wrong-mr-reachable`, `wrong-no-tier`, `wrong-prepare-bypass` and the right fixture. It failed only `wrong-bad-keyword.yml` (`deployment_tier: prod`, `approvals: 2`), with `$.deploy.environment: {...} is not of type 'string'`, one more error unlisted. The schema accepts any wrong shape that is valid YAML for the keyword.
- gitlab-ci-local `--list` with `--variable CI_PIPELINE_SOURCE=merge_request_event`: the wrong fixture `wrong-mr-reachable.yml` lists the `deploy` job (`environment production`); the right fixture lists no job. So rules reachability is checkable locally. The tool warned "Avoid overriding predefined variables ... CI_PIPELINE_SOURCE" (harmless).
- gitlab-ci-local `--preview` of the right fixture prints `resource_group`, `rules` and `environment` as written.
- Running a `probe.yml` job with `action: prepare` printed `prot=[false] env=[production] tier=[production] action=[prepare] jwt=[]`: `CI_COMMIT_REF_PROTECTED` is hard-coded false, `CI_ENVIRONMENT_NAME`, `CI_ENVIRONMENT_TIER` and `CI_ENVIRONMENT_ACTION` expand, and the removed `CI_JOB_JWT_V2` is empty.

What neither tool can show: whether the environment is protected, who may deploy, approval counts and states, the self-approval setting, "Prevent outdated deployment jobs", `environment_protected` in a token, and whether a blocked job holds a resource group. All need a licensed instance (NOT MEASURED, experiments are in findings 2, 4 and 6).

Greps run on the fixtures (`greps-run.txt`; the right fixture matched none of G2 to G5):

```sh
# G1 production-like environment names (lists jobs to verify against GET /projects/:id/protected_environments)
git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '^[[:space:]]+(environment:[[:space:]]*[^[:space:]]|name:[[:space:]]*.*(prod|live))'
# G2 deploy file without resource_group
git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -l -E '^[[:space:]]+environment:' | xargs -r grep -L -E '^[[:space:]]+resource_group:'
# G3 MR rule not followed by when: never, in files that name an environment (run per file)
grep -n -A1 'merge_request_event' FILE | grep 'when: never'
# G4 environment without deployment_tier
git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -l -E '^[[:space:]]+environment:' | xargs -r grep -L 'deployment_tier:'
# G5 environment file with no ref guard
git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -l -E '^[[:space:]]+environment:' | xargs -r grep -L -E 'CI_COMMIT_REF_PROTECTED|CI_COMMIT_BRANCH|CI_COMMIT_TAG'
```

Limits: all greps work per file, not per job. A file with two jobs, one correct, passes. G3 needs a per-file loop (observed: flags only `wrong-mr-reachable.yml`). G1 misses `name: ${CI_JOB_NAME}`.

### 10. Decision for GL-SEC-03, 05 and 11

Open question from the consolidation: should GL-SEC-05 require a protected `environment:` for production rather than only a protected ref? Answer: neither alone. A protected ref (the rules guard) is the only tier-independent control, and a protected environment is a user gate that does not know the ref (finding 2). So:

1. GL-SEC-05 keeps the ref guard as MUST on every tier, and adds `resource_group` and a stated `deployment_tier` for production deploys.
2. Where the project's tier is Premium or Ultimate, GL-SEC-05 adds MUST: the production environment is a protected environment, with Allowed-to-deploy limited to Maintainers or a named group. Where the tier is Free, the rule is SHOULD for reviewers: record the gap, do not claim protection.
3. Approvals are SHOULD on Premium+ for production, MUST for a project that states a compliance or four-eyes requirement. They are a human gate, not a security boundary against someone who can edit `.gitlab-ci.yml`: the pipeline that deploys still runs the YAML of the branch.
4. GL-SEC-03 gains `environment_protected == "true"` as SHOULD on Premium+, in addition to, never instead of, `project_id` and `ref_protected`. On Free it must not be required: the claim is always `"false"`.
5. GL-SEC-11 gains: a deploy credential scoped to `production` is also Protected; on Free the environment scope is a convention (project variables only), on Premium+ combine it with a protected environment. Group variables scoped to an environment are Premium+.

## Normative guidance candidates

1. **Every job whose `environment:` is production-like MUST be reachable only from a protected ref and never from a MR pipeline.** Rationale: a protected environment checks the user, not the ref (finding 2). Verify: for each G1 hit, read its `rules:` for `merge_request_event` with `when: never` and `$CI_COMMIT_REF_PROTECTED == "true"` (G3, G5); `gitlab-ci-local --file F --list --variable CI_PIPELINE_SOURCE=merge_request_event` lists no such job.
2. **On Premium or Ultimate, a production `environment:` MUST be protected, with "Allowed to deploy" set to Maintainers or a named group and not "Developers + Maintainers".** Rationale: without it any Developer can run the job. Verify: `GET /projects/:id/protected_environments` returns an entry for each G1 name with `deploy_access_levels` that exclude Developer-only access; for group-level rules, `GET /groups/:id/protected_environments`.
3. **On Free, record that no environment protection exists and do not write "protected environment" in docs, READMEs or PR text.** Rationale: the EE code returns unprotected without the license (finding 1). Verify: reading check on the project's tier; `GET /projects/:id/protected_environments` returning rules does not prove enforcement.
4. **Every deploy job to production MUST declare `resource_group`.** Rationale: Free, and the only serialiser; approvals and "Prevent outdated deployment jobs" do not replace it. Verify: G2 returns nothing for files that name a production environment.
5. **Every production `environment:` MUST be the mapping form with `name:` and an explicit `deployment_tier: production`.** Rationale: the guessed tier is an unanchored regex and group protected environments key on the tier (finding 7). Verify: G4 returns nothing; `grep -n -E 'deployment_tier:[[:space:]]*prod[^u]'` returns nothing (valid value is `production`).
6. **Do not put `environment:` with `action: prepare|verify|access` on a production-named environment unless the job is itself reviewed as a production job.** Rationale: it skips deployment creation and the outdated check, and gives environment-scoped variables (finding 4). Verify: G6 hits are read; each names a non-production environment or carries the full production guard.
7. **Production deploys on Premium+ SHOULD require at least one approval and leave "Allow pipeline triggerer to approve deployment" off.** Rationale: a second person gates the run; self-approval removes that. Verify: `GET /projects/:id/protected_environments` shows `approval_rules` with `required_approvals >= 1`; reading check of the Approval options checkbox.
8. **"Prevent outdated deployment jobs" SHOULD be on for any project that deploys from more than one pipeline.** Rationale: the order of deployment jobs can differ from the order of commits. Verify: `GET /projects/:id` returns `ci_forward_deployment_enabled: true` (Owner or admin token).
9. **An OIDC trust policy for production on Premium+ SHOULD also require `environment_protected == "true"` (as a claim key where the cloud has one, otherwise inside an exact `sub` with the 18.7 components), together with `project_id` and `ref_protected`.** Rationale: the claim comes from the environment name, so it adds a gate on who is configured to deploy but cannot replace the ref test. Verify: the policy names `ref_protected` and `project_id`; a decoded real token carries `environment_protected: "true"`.
10. **A trust policy MUST NOT require `environment_protected == "true"` on a Free project.** Rationale: always `"false"` there; the deploy would never authenticate. Verify: reading check against the project tier.
11. **Do not use the environment claim as the only gate.** Rationale: a job on an unprotected branch can declare any environment name (finding 8). Verify: `git ls-files -z '*.json' '*.tf' | xargs -0 -r grep -n -E 'environment(_protected)?'` hits also name `ref_protected`.
12. **A deploy credential scoped to `production` MUST also be a Protected variable.** Rationale: scope selects by environment name and protection selects by ref; both together stop an MR job that names the environment. Verify: `GET /projects/:id/variables` shows `protected: true` and `environment_scope: production` for each deploy secret.

## AI-agent angle

| Mistake an LLM makes | Smallest mechanical check |
|---|---|
| Adds `environment: production` and calls the job "protected" | G1 hit plus `GET /projects/:id/protected_environments`; a YAML-only change cannot protect an environment |
| Writes `environment: production` with no `rules:` guard, trusting the Premium setting | G5 on the file |
| Writes `protected: true` or `approvals: 2` under `environment:` (not keywords) | `check-jsonschema --builtin-schema vendor.gitlab-ci F` fails the whole `environment` mapping (observed on `wrong-bad-keyword.yml`) |
| Uses a free-form name such as `customer-portal` without `deployment_tier` | G4 |
| Treats a `when: manual` job as an approval gate | grep the same job for a Premium+ approval rule; `when: manual` alone lets any allowed user run it |
| Assumes `action: prepare` is harmless on production | G6 |
| Requires `environment_protected` in a Free project's trust policy | tier reading check |
| Copies the GitHub `environment:` idea: a required-reviewers rule inside YAML | GitLab approvals are settings, never YAML keys; grep for `reviewers:` under `environment:` |
| Omits `resource_group` because "approvals serialise" | G2 |
| Cites `CI_JOB_JWT_V2` for `environment` binding | `grep -n CI_JOB_JWT` returns nothing (GL-SEC-01) |

## Contested / evolving

- **Does a protected environment gate the ref?** The docs describe roles and groups, the policy reads the user, and nothing read ties it to the branch. Not measured on a licensed instance (as of 2026-12). The direction is unknown: no issue read proposes a ref condition.
- **Default of "Prevent outdated deployment jobs".** The model default is `true`, the docs are silent, and the API example payloads show `true`. A stored `false` is possible on older projects.
- **Retry prevention for unsuccessful outdated jobs** arrived in 19.7 behind a flag that is off by default; expect it to change.
- **`sub` with environment fields** is 18.7 and recent. Cloud policies that test it are untested here.
- **Free tier changes.** GitLab has moved features between tiers before; the matrix is dated 2026-12-11 and comes from the raw doc banners on `master`, not from a release. Recheck before relying on a banner.
- **Deployment-tier regex order** is not documented (finding 7).

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://docs.gitlab.com/ci/environments/protected_environments/ | Protected environments doc (raw `doc/ci/environments/protected_environments.md`) | read 2026-12-11 | Tier, Allowed to deploy, group-level rules, intersection rule |
| https://docs.gitlab.com/ci/environments/deployment_approvals/ | Deployment approvals doc | read 2026-12-11 | Tier, self-approval, manual-run after approval |
| https://docs.gitlab.com/ci/environments/deployment_safety/ | Deployment safety doc | read 2026-12-11 | Outdated jobs, rollback retries, 19.7 flag, `resource_group` |
| https://docs.gitlab.com/ci/yaml/#environment | YAML reference `environment` keywords | read 2026-12-11 | `action`, `deployment_tier`, `kubernetes` values and history |
| https://docs.gitlab.com/ci/environments/ | Environments doc | read 2026-12-11 | Free scope, tier regexes, prepare/verify/access |
| https://docs.gitlab.com/ci/secrets/id_token_authentication/ | ID token doc | read 2026-12-11 | Environment claims, 18.7 `sub` components |
| https://docs.gitlab.com/ci/cloud_services/aws/ | AWS OIDC guide | read 2026-12-11 | Which claims AWS can test |
| https://docs.gitlab.com/ci/pipelines/settings/#prevent-outdated-deployment-jobs | Pipeline settings doc | read 2026-12-11 | Setting path |
| https://docs.gitlab.com/ci/resource_groups/ | Resource groups doc | read 2026-12-11 | Tier, `process_mode`; no mention of approvals |
| https://docs.gitlab.com/ci/variables/ | CI/CD variables doc | read 2026-12-11 | Environment scope and protected variable tiers |
| https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/#control-access-to-protected-variables-and-runners | MR pipeline doc, 18.1 setting | 18.1+ | When MR pipelines see protected variables |
| https://docs.gitlab.com/api/protected_environments/ | Protected environments API (raw `doc/api/protected_environments.md`) | read 2026-12-11 | Verification calls, `approval_rules` |
| https://docs.gitlab.com/api/projects/ | Projects API (raw `doc/api/projects.md`) | read 2026-12-11 | `ci_forward_deployment_enabled` |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/policies/ci/build_policy.rb | CE job policy | master, 2026-12-11 | Ref rule, protected-environment exemption |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/policies/ci/deployable_policy.rb | CE deployable policy | master, 2026-12-11 | Outdated-deployment write ban |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/ee/app/policies/ee/ci/deployable_policy.rb | EE deployable policy | master, 2026-12-11 | Environment check ignores `action` and ref |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/ee/app/models/ee/environment.rb | EE environment model | master, 2026-12-11 | License gate, `protected_from?`, approvals count |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/ee/app/models/protected_environment.rb | EE protected environment model | master, 2026-12-11 | Project and group level, `accessible_to?` |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/models/concerns/ci/deployable.rb | Deployable concern | master, 2026-12-11 | `deployment_job?`, `has_outdated_deployment?` |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/models/project_ci_cd_setting.rb | Project CI/CD settings model | master, 2026-12-11 | `forward_deployment_enabled` default true |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/db/structure.sql | Database schema | master, 2026-12-11 | Column defaults |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/lib/gitlab/ci/jwt.rb | ID token builder (CE) | master, 2026-12-11 | `environment_protected?` false in CE |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/ee/lib/ee/gitlab/ci/jwt.rb | ID token builder (EE override) | master, 2026-12-11 | `environment.protected?` |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/jobs/job_control.md | Manual jobs doc | master, 2026-12-11 | Protected environments with manual jobs |

Fetched copies and fixtures: `.agents/research/ci-gitlab-security/scratch/gl-protected-envs/`.
