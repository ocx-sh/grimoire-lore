---
title: "GitLab server-side security claims measured on a local GitLab CE 19.6.3"
topic: ci-gitlab-security / gl-security-live (wave 2)
agent: gl-security-live
model: sonnet (claude-sonnet-5-5)
date_researched: 2026-12-11
sources_count: 15
scope: |
  Measured on one throwaway self-managed GitLab CE 19.6.3 instance (Free plan, docker-executor runner 19.6.0): protected cache suffix, ID-token `sub` with `ref_protected`, masked-variable hand-off to downstream pipelines, the fork-in-parent default and job-token push.
  Not covered: gitlab.com behaviour and tier defaults (NOT MEASURED), the 19.7 token-exchange endpoint, distributed (S3/GCS) caches, a real fork MR run, AWS/Azure token validation.
  Extends [ci-gitlab-security](../ci-gitlab-security.md); read that first for GL-SEC numbering.
---

# GitLab server-side security claims, measured live

## Table of contents

- [Summary](#summary)
- [Findings](#findings)
  - [0. Test bed](#0-test-bed)
  - [1. Cache suffix](#1-cache-suffix-verdict-2)
  - [2. ID token sub (GL-SEC-04)](#2-id-token-sub-gl-sec-04)
  - [3. Masked hand-off (GL-SEC-13)](#3-masked-hand-off-gl-sec-13)
  - [4. Fork-in-parent default (GL-SEC-14)](#4-fork-in-parent-default-gl-sec-14)
  - [5. Job-token push (GL-SEC-06)](#5-job-token-push-gl-sec-06)
  - [6. What could differ on gitlab.com](#6-what-could-differ-on-gitlabcom)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

- Verdict 2 is confirmed: a Maintainer or Owner pipeline on an UNPROTECTED branch writes and reads `-protected` cache keys, and a protected `main` job restored content that unprotected `feat-m` wrote. "Protected suffix" is not "protected code".
- The suffix follows the starting user's role and the ref's protection, never the branch name: Developer on unprotected `feat-d` got `-non_protected`; Developer on protected `prot-dev` got `-protected`; Owner on unprotected `feat-m` got `-protected`.
- An MR pipeline gets the suffix of the user who started it: Owner's MR pipeline from unprotected `feat-m` wrote `...-root-protected`.
- GL-SEC-04 can go to MUST (scoped to relying parties that can test only `sub`): `["project_id","ref_type","ref","ref_protected"]` produced `project_id:1:ref_type:branch:ref:main:ref_protected:true`.
- The `sub` segments follow the array order exactly; the server rejects a non-"first element" component list only when the first element is not a project/job/source id or path (a path first is accepted).
- An MR pipeline token has the SAME `sub` as the push token of its source branch (`pipeline_source` differs but is not in `sub`), and a Maintainer-started MR pipeline on an unprotected branch has `ref_protected:false`.
- GL-SEC-13 is backed by an observed leak: a masked project variable handed to a multi-project trigger job through `variables:` printed in CLEAR in the downstream log.
- The leak is wider than the rule says: a top-level `variables: X: $MASKED` is forwarded to the downstream by default (`trigger:forward:yaml_variables` is `true`) with no `variables:` on the trigger job; `inherit: variables: false` stopped both.
- A same-project child pipeline kept the masking (`[MASKED]`); base64 of the value was not masked anywhere, so encoding defeats masking.
- Project (non-pipeline) variables are NOT forwarded downstream unless named in `variables:`; `trigger:forward:pipeline_variables: true` forwards run-time variables only.
- GL-SEC-14: on CE 19.6.3 `ci_allow_fork_pipelines_to_run_in_parent_project` defaults to `true` on a fresh project. Keep MUST: set `false` explicitly. gitlab.com tier defaults stay NOT MEASURED.
- GL-SEC-06 is confirmed and sharpened: with `ci_push_repository_for_job_token_allowed` at its default `false` the job-token push is rejected (HTTP 403); with it `true` the branch and the tag land and NO pipeline is created, while a control push created one each.
- `ci_id_token_sub_claim_components` exists on CE (Free) and the default is `["project_path","ref_type","ref"]`.
- `ci_separated_caches` (the setting behind the suffix) is `true` by default on a fresh project.
- Every number here is from 19.6.3; a gitlab.com 19.7 run could differ (section 6).

## Findings

### 0. Test bed

- `gitlab/gitlab-ce:19.6.3-ce.0`, digest `sha256:e77539eb7fdda954ae9abee29c893656b3e9978e123765bab4c409e742a1bc1e` (newest 19.x CE tag on Docker Hub 2026-12-11; 19.6.3 pushed 2026-12-09 per the [Docker Hub tag API](https://hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?page_size=100&name=19.)). `GET /api/v4/version` returned `{"version":"19.6.3","revision":"63db1938977",...,"enterprise":false,"plan":"free"}`.
- Runner `gitlab/gitlab-runner:v19.6.0`, digest `sha256:fb454a097fd26ea329b0234d6d82b53ae25f672bd625c278eaaee683a00f2507` (image tag `v19.6.0`, the newest 19.6 runner tag available: same minor as the server), docker executor, `/var/run/docker.sock`, network mode `ci-w2-gl-security-live`, local cache volume mounted at `/cache`. Job image `alpine:3.20`, `alpine/git`.
- Instance start to sign-in page 200 took about 3 minutes (budget was 30); `puma['worker_processes']=0`, `sidekiq['concurrency']=5`, `prometheus_monitoring['enable']=false`, `--memory 6g --shm-size 256m`, bound to `127.0.0.1:18080` only. Docker's `healthy` status came earlier than the web app: wait for `/users/sign_in` = 200 instead.
- Users: `root` (Owner) and `dev1` (Developer, `access_level=30`). Project `root/lab` (id 1), `root/down` (id 2). Protected branches: `main` (default), `prot-dev` (push and merge `30`: Developers + Maintainers).
- Everything was removed at the end (containers, the two named volumes, the network). Scratch with every log and fixture: `.agents/research/ci-gitlab-security/scratch/gl-security-live/` (tokens redacted; they died with the instance). Helper `api.sh` there shows the REST calls.
- Quirk: the runner `volumes` list must not repeat `/cache`; I removed an anonymous duplicate (`runner-config.toml`).

### 1. Cache suffix (verdict 2)

Docs, fetched 2026-12-11 ([caching](https://docs.gitlab.com/ci/caching/)): "Cache keys receive the `-protected` suffix if the pipeline: Runs for a protected branch or tag. Was started by a user with the Maintainer or Owner role." "Keys generated in other pipelines receive the `non_protected` suffix." The page does not mention MR or fork pipelines.

Job (`scratch/gl-security-live/gitlab-ci.yml`): `cache: key: "$CI_PIPELINE_SOURCE-$CI_COMMIT_REF_SLUG-$GITLAB_USER_LOGIN"`, `paths: [c.txt]`, rules `push` or `merge_request_event`. Keys found in the runner cache volume (`docker run --rm -v <vol>:/c alpine:3.20 find /c -name cache.zip`, `cache-listing.txt`):

| Pipeline | User (role) | Ref (protected?) | Key directory |
|---|---|---|---|
| push | root (Owner) | `main` (yes) | `push-main-root-protected` |
| push | dev1 (Developer) | `prot-dev` (yes) | `push-prot-dev-dev1-protected` |
| push | root (Owner) | `feat-m` (NO) | `push-feat-m-root-protected` |
| push | dev1 (Developer) | `feat-d` (NO) | `push-feat-d-dev1-non_protected` |
| MR | root (Owner) | `feat-m` (NO) | `merge_request_event-feat-m-root-protected` |
| MR | dev1 (Developer) | `feat-d` (NO) | `merge_request_event-feat-d-dev1-non_protected` |

Path layout was `/c/root/lab/<key>-<suffix>/{cache.zip,metadata.json}`.

Poisoning experiment (`gitlab-ci-poison.yml`, key `shared`, log `poison-logs.txt`):

```text
pipeline 12  feat-m (unprotected, root)  Checking cache for shared-protected... Failed to extract cache
                                         Creating cache shared-protected...     (writes "written-by ref=feat-m user=root")
pipeline 13  main (protected, root)      Checking cache for shared-protected... Successfully extracted cache
                                         RESTORED: written-by ref=feat-m user=root
pipeline 11  feat-d (dev1)               Checking cache for shared-non_protected...  (separate pool)
pipeline 14  feat-d (dev1)               RESTORED: written-by ref=feat-d user=dev1
```

Reading: protected `main` consumed bytes that unprotected-branch code wrote, because the Owner started that pipeline. A Developer cannot reach the protected pool, but any Owner or Maintainer push or MR does the writing. Decision: verdict 2 CONFIRMED on a self-managed docker-executor runner with a local cache. The suffix is added to the key by the runner/server job payload, so a distributed cache is likely the same, but I did not test S3/GCS (UNVERIFIED). The tracker issue [494478](https://gitlab.com/gitlab-org/gitlab/-/issues/494478) shows no fix version in the page I fetched; its status stays UNVERIFIED.

### 2. ID token sub (GL-SEC-04)

Docs ([ID token page](https://docs.gitlab.com/ci/secrets/id_token_authentication/), [projects API](https://docs.gitlab.com/api/projects/)): default `sub` is `project_path:{group}/{project}:ref_type:{type}:ref:{branch_name}`; set `ci_id_token_sub_claim_components` "with an ID component as the first value"; the API page gives type `array of strings`, no default or version. The AWS page says on self-managed and Dedicated "only the `sub` and `aud` claims are supported as AWS condition keys", and `ref_protected` is a GitLab.com-only key ([AWS page](https://docs.gitlab.com/ci/cloud_services/aws/)).

Measured (CE 19.6.3):

```text
$ GET /projects/1   (fresh)         ci_id_token_sub_claim_components = ['project_path', 'ref_type', 'ref']
$ PUT /projects/1 {"ci_id_token_sub_claim_components":["project_id","ref_type","ref","ref_protected"]}   -> accepted
job: id_tokens: {AWS_TOKEN: {aud: sts.amazonaws.com}}; payload = cut -d. -f2 | tr '_-' '/+' | pad | base64 -d
```

Observed `sub` (files `payload-16..21.json`, `oidc-subs.txt`):

| Pipeline | Ref | user / role | `ref_protected` | `sub` |
|---|---|---|---|---|
| push | `main` | root / owner | `"true"` | `project_id:1:ref_type:branch:ref:main:ref_protected:true` |
| push | `prot-dev` | dev1 / developer | `"true"` | `project_id:1:ref_type:branch:ref:prot-dev:ref_protected:true` |
| push | `feat-m` | root / owner | `"false"` | `project_id:1:ref_type:branch:ref:feat-m:ref_protected:false` |
| push | `feat-d` | dev1 / developer | `"false"` | `project_id:1:ref_type:branch:ref:feat-d:ref_protected:false` |
| MR (`merge_request_event`) | `feat-m` | root / owner | `"false"` | `project_id:1:ref_type:branch:ref:feat-m:ref_protected:false` |
| MR | `feat-d` | dev1 / developer | `"false"` | `project_id:1:ref_type:branch:ref:feat-d:ref_protected:false` |

Full claim set of the main token (decoded, order as emitted): `project_id, project_path, namespace_id, namespace_path, user_id, user_login, user_email, user_access_level, job_project_id, job_project_path, job_namespace_id, job_namespace_path, source_project_id, source_project_path, source_namespace_id, source_namespace_path, pipeline_id, pipeline_source, job_id, ref, ref_type, ref_path, ref_protected, job_source, runner_id, runner_environment, sha, project_visibility, ci_config_ref_uri, ci_config_sha, jti, iat, nbf, exp, iss, sub, aud`. `aud` was `sts.amazonaws.com`; `iss` was `http://ci-w2-gl-security-live-gl` (the external URL). Types: `ref_protected`, ids and `pipeline_id` are JSON STRINGS; `runner_id` is a number. `exp - iat` was 3600 s. No `environment*` claims appeared because the job had no `environment:`. The MR token carries exactly the same claim names as the push token.

Segment order experiment: `PUT ... ["project_id","ref_protected","ref_type","ref"]` gave `sub = project_id:1:ref_protected:true:ref_type:branch:ref:main` (`oidc-reordered.txt`): the order is the array order. Server validation (`curl` replies saved in scratch only as console output, repeated here):

```text
["ref_protected","project_id"] -> {"message":{"ci_cd_settings.id_token_sub_claim_components":["the first element of the sub claim must be one of: project_path, project_id, job_project_path, job_project_id, source_project_path, source_project_id"]}}
["project_id","bogus"]        -> "bogus is not an allowed sub claim component"
["project_path","ref_protected"] -> accepted
```

Decisions:

- GL-SEC-04 may be promoted to MUST for a relying party that can test only `sub` (AWS self-managed and Dedicated, Azure Entra). The exact string for the recommended set is `project_id:<id>:ref_type:branch:ref:<name>:ref_protected:<true|false>`. Match it exactly and keep `StringEquals` (no wildcard in the protection segment).
- The docs' "ID component first" is a recommendation: the server also accepts a path first. The reuse guard in the docs is the reason to put an `*_id` first.
- `sub` cannot tell a push token from an MR-pipeline token of the same branch (equal strings above). For a deploy role, an exact `sub` ending `ref_protected:true` on the default branch still admits a MR pipeline whose source is a protected branch in the same project. Pair it with GL-SEC-05 (credential jobs never run in MR pipelines) or, where the cloud exposes it, the `pipeline_source` claim (GitLab.com AWS only).
- Changing the components changes every token: update trust policies in the same change as the API call.

### 3. Masked hand-off (GL-SEC-13)

Docs ([downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)): "Do not use this method to pass masked variables to a multi-project pipeline. The CI/CD masking configuration is not passed to the downstream pipeline, and the variable could be unmasked in job logs in the downstream project." [yaml reference](https://docs.gitlab.com/ci/yaml/): `trigger:forward:yaml_variables` defaults to `true`, `pipeline_variables` to `false`. [Variables page](https://docs.gitlab.com/ci/variables/): masked values need 8+ characters, no spaces; "Masking ... is not a guaranteed way to prevent malicious users from accessing variable values"; output altered (`My\[value\]`) is not masked. The page says nothing on downstream behaviour or base64.

Setup: project variable `MASKED_SECRET=Sup3rS3cretValue123` (`masked=true`, not protected) in `root/lab`; downstream project `root/down`; downstream job prints `$HANDOFF`, `base64($HANDOFF)`, `$GLOBALREF`, `$PIPEVAR`, `$MASKED_SECRET`. Parent had a top-level `variables: GLOBALREF: $MASKED_SECRET`. Pipeline 23/27 created through the API with run-time variable `PIPEVAR` = the same value. Config: `lab-ci.yml`; logs `trace-down-*.log`, `mask-*.txt`.

| Hand-off | Downstream sees (log) | Grep clear / b64 |
|---|---|---|
| multi-project, trigger job `variables: HANDOFF: $MASKED_SECRET` | `HANDOFF_CLEAR=[Sup3rS3cretValue123]`, `GLOBALREF_CLEAR=[Sup3rS3cretValue123]` | clear=2, b64=1 (my own base64 echo) |
| multi-project, `forward: pipeline_variables: true`, no `variables:` | `GLOBALREF_CLEAR=[Sup3rS3cretValue123]` (global variable, default `yaml_variables`) | clear=1 |
| multi-project, `inherit: variables: false` | all four empty | clear=0, b64=0 |
| same-project child (`trigger: include`), `variables: HANDOFF: $MASKED_SECRET` | `HANDOFF_CLEAR=[[MASKED]]`, `GLOBALREF_CLEAR=[[MASKED]]`, but `HANDOFF_B64=[U3VwM3JTM2NyZXRWYWx1ZTEyMw==]` | clear=0, b64=1 |
| the parent job itself | `PARENT_CLEAR=[[MASKED]]` but `PARENT_B64=[U3VwM3JTM2NyZXRWYWx1ZTEyMw==]` | n/a |

Also observed: `$MASKED_SECRET` itself is empty downstream (project variables are not forwarded; only `variables:`/global variables and trigger variables are). `PIPEVAR` (a run-time variable) reached the downstream in clear when `pipeline_variables: true`; run-time variables are never masked, so that is a hand-off hazard of a different kind.

Decision: GL-SEC-13's ban is backed by an observed leak on 19.6.3. Widen it: the leak path is also a top-level `variables:` that references a secret, because `yaml_variables` is `true` by default and no trigger-job `variables:` is needed. The control that worked is `inherit: variables: false` (observed). Same-project children keep masking, so GL-SEC-13's "same-project is out of scope" holds, but base64 defeats masking in every case (this extends GL-SEC-09).

### 4. Fork-in-parent default (GL-SEC-14)

Docs ([MR pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)): the section states the API setting `ci_allow_fork_pipelines_to_run_in_parent_project`, the warning "Fork merge requests can contain malicious code that tries to steal secrets in the parent project", that the UI warning is skipped through the API or `/rebase`, and no default and no version. The projects API page describes the field as "Whether fork pipelines can run in the parent project."

Measured (`defaults-fresh-project.txt`, `defaults-project2.txt`, `rails-defaults.txt`): on both fresh projects `ci_allow_fork_pipelines_to_run_in_parent_project = True`. Rails `ci_cd_settings` agrees: `allow_fork_pipelines_to_run_in_parent_project=>true`. Other defaults in the same fresh project: `ci_push_repository_for_job_token_allowed=False`, `ci_separated_caches=True`, `ci_forward_deployment_enabled=True`, `ci_job_token_scope_enabled=False`, `ci_pipeline_variables_minimum_override_role=developer`, `forking_access_level=enabled`.

Decision: the CE 19.6.3 default is ON. GL-SEC-14 stays MUST and its rationale changes from "default UNVERIFIED" to "default is on for a fresh self-managed project: switch it off". I did not run a real fork MR, so the end-to-end effect is from the docs only. gitlab.com tier defaults: NOT MEASURED. Exact experiment: create a Free, a Premium and an Ultimate throwaway project on gitlab.com with the owner's hosted token, `GET /projects/:id`, read the field; no pipeline needed.

### 5. Job-token push (GL-SEC-06)

Docs ([job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)): "When you use a job token to push to the project, no CI/CD pipelines are triggered." The projects API exposes `ci_push_repository_for_job_token_allowed`; the page says the setting was introduced in 17.2 behind a flag and is "Generally available in GitLab 18.4"; the allowlist "only includes itself" by default.

Measured (`jt-push-default-false.txt`, `jt-push-true.txt`, `jt-vs-control-pipelines.txt`): a job runs `git push` to `http://gitlab-ci-token:${CI_JOB_TOKEN}@<host>/root/lab.git`.

```text
setting false (default): remote: You are not allowed to push code to this project.
                         fatal: unable to access '.../root/lab.git/': The requested URL returned error: 403
setting true:            * [new branch] jt2 -> jt2   and   * [new tag] jt2-tag -> jt2-tag     (exit 0)
pipelines after the push of jt3 / jt3-tag: none (GET /projects/1/pipelines lists no ref jt3)
control (REST branch ctl-branch and tag ctl-tag by the Owner): pipelines 36 ctl-branch push, 37 ctl-tag push created
```

The workflow rules at the time of the first jt2 test hid the answer (a workflow gate on `$EXP`); the `jt3` run and the controls were re-run with a `push` rule that did create pipelines for the controls, so the result rests on jt3, ctl-branch and ctl-tag only.

Decision: GL-SEC-06 CONFIRMED and sharpened: by default the push is refused (403); when allowed, branch and tag pushes succeed and never start a pipeline. A tag-gated release job needs a trigger token or a project access token (a PAT or project token push does create a pipeline, as the REST control shows for the Owner's PAT; I did not test a project access token itself: UNVERIFIED).

### 6. What could differ on gitlab.com

- Version: gitlab.com ran 19.7 as of 2026-12 (brief). I measured 19.6.3. Any 19.7 change to the job-token, ID-token or cache code is not covered.
- Defaults that are admin or tier dependent (fork-in-parent default, `ci_separated_caches`, `ci_push_repository_for_job_token_allowed`, instance-level job token allowlist enforcement `enforce_ci_inbound_job_token_scope_enabled`) can differ per instance and tier. Treat every default above as measured on one self-managed Free instance.
- Hosted shared runners use a distributed cache (S3/GCS): the suffix logic is in the key, but I did not measure a distributed cache.
- `ref_protected` as an AWS condition key and `pipeline_source`/`runner_environment` keys exist only on gitlab.com ([AWS page](https://docs.gitlab.com/ci/cloud_services/aws/)); on self-managed only `sub` and `aud` work, which is why the `sub` string matters there.
- Masking and `trigger` semantics are server code shared by both, so a leak seen here is expected there, but NOT MEASURED.
- The token exchange endpoint (19.7) was not measured.

## Normative guidance candidates

1. **(GL-SEC-04, MUST for sub-only relying parties)** Set `ci_id_token_sub_claim_components` to `["project_id","ref_type","ref","ref_protected"]` and match `sub` exactly as `project_id:<id>:ref_type:branch:ref:<branch>:ref_protected:true`.
   - Rationale: the segments appear in array order and the protection bit exists only inside `sub` on self-managed AWS and Azure (measured 19.6.3).
   - Verify: `GET /api/v4/projects/:id` shows the array; `git ls-files -z '*.json' '*.tf' '*.bicep' | xargs -0 -r grep -n -E 'project_id:[0-9]+:ref_type:'` hits the policy and the line ends `ref_protected:true`; reading check against a decoded token (`cut -d. -f2 | tr '_-' '/+' | base64 -d`).
2. **Never pair a `-protected`-suffixed cache with a credential job.** A credential job sets `cache: []` or uses a key no unprotected pipeline can write.
   - Rationale: Owner/Maintainer pipelines on unprotected branches write `-protected` keys (observed), so the suffix proves who ran, not what ran.
   - Verify: `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '^[[:space:]]*(id_tokens|secrets|release|environment):'` then reading check for `cache: []` on those jobs.
3. **(GL-SEC-13, widened)** A pipeline that contains a multi-project trigger job sets `inherit: variables: false` (or an explicit list) on that job, and no top-level `variables:` entry references a secret or masked value.
   - Rationale: a masked variable reached a downstream log in clear through `variables:` and through a global `variables:` entry via the default `yaml_variables: true` (observed 19.6.3).
   - Verify: `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '^[[:space:]]+(project:|trigger:)|inherit:|forward:'`; each `trigger: project:` job has `inherit`; `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '^[[:space:]]*[A-Z_]+:[[:space:]]*[$][{(]?[A-Z_]*(SECRET|TOKEN|KEY|PASSWORD)'` finds no hit under a top-level `variables:`.
4. **Never rely on masking for an encoded value.** Do not print `base64`, `xxd` or escaped forms of a secret.
   - Rationale: `PARENT_B64` and `HANDOFF_B64` printed the value in clear-equivalent form even in the masked cases.
   - Verify: `git ls-files -z '*.yml' '*.yaml' '*.sh' | xargs -0 -r grep -n -E 'base64|printenv|[[:space:]]env[[:space:]]*(;|[|]|$)'` and a reading check.
5. **(GL-SEC-14)** Set `ci_allow_fork_pipelines_to_run_in_parent_project=false` explicitly on every project that holds credentials; do not rely on a default.
   - Rationale: the self-managed default measured `true` on 19.6.3.
   - Verify: `GET /projects/:id` returns `false`.
6. **(GL-SEC-06)** Do not push with `CI_JOB_TOKEN` expecting a pipeline, and do not enable `ci_push_repository_for_job_token_allowed` unless a job needs the push; start follow-up work with `needs:` or a trigger token.
   - Rationale: default push is refused (403); when allowed, no pipeline starts (observed).
   - Verify: `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E 'gitlab-ci-token:[$][{]?CI_JOB_TOKEN'` and `GET /projects/:id` shows `ci_push_repository_for_job_token_allowed: false` unless a hit exists.
7. **Do not let a deploy trust policy admit MR-pipeline tokens only by `sub`.** The credential job's rules exclude `merge_request_event`.
   - Rationale: push and MR tokens of the same branch carry an identical `sub` (observed).
   - Verify: reading check against GL-SEC-05 (`rules: - if: $CI_PIPELINE_SOURCE == "merge_request_event"` then `when: never`).
8. **When you change `ci_id_token_sub_claim_components`, change the trust policy in the same change** and re-decode a real token.
   - Rationale: the array order is the `sub` order, so a reorder silently breaks or widens the match.
   - Verify: reading check that the policy string equals the new decoded `sub`.

## AI-agent angle

| Typical mistake | Why | Smallest check |
|---|---|---|
| Treats `-protected` cache as proof of trusted code | Docs and GitHub habits suggest "protected" is a code property | grep credential jobs for `cache:` without `cache: []` (candidate 2) |
| Writes `sub` as `project_path:g/p:ref_type:branch:ref:main` | The default string is the best known form | candidate 1 grep for `project_id:` |
| Puts `ref_protected` in an AWS `Condition` key on self-managed | GitLab.com page lists it; self-managed supports `sub`/`aud` only | grep `<host>:ref_protected` in `*.tf`/`*.json` |
| Decodes a JWT with plain `base64 -d` | base64url needs `tr '_-' '/+'` and padding | run the decode in the throwaway job |
| Forwards a masked variable with `variables: X: $SECRET` to `trigger: project:` | Works in the same project, leaks across projects | candidate 3 grep |
| Assumes a job-token push starts the tag pipeline | PAT habit | candidate 6 grep |
| Assumes fork pipelines are off by default | GitHub requires approval; GitLab CE default is on | API read (candidate 5) |
| Thinks `inherit: variables: false` is only about default variables | It also blocks global `variables:` forwarded by `yaml_variables` | observed in pipeline 28 |

## Contested / evolving

- Cache poisoning ([issue 494478](https://gitlab.com/gitlab-org/gitlab/-/issues/494478), reported 2024-09): the page shows no fix and no status; whether a fix shipped for self-managed 19.x is UNVERIFIED. This dive shows the behaviour still exists on 19.6.3 (Owner on an unprotected branch writes `-protected`). Direction: not trending toward a fix on the cache side; use `cache: []`.
- Whether `sub` stays the only usable claim on self-managed AWS: the docs say so as of 2026-12; the 19.7 token exchange may change the picture (not measured).
- Job-token push moved from flag (17.2) to GA (18.4) per the docs; trending toward more token-based writes, with no pipeline trigger by design.

## Sources

| URL | What | Date/era | Why |
|---|---|---|---|
| https://docs.gitlab.com/ci/caching/ | Cache key suffix rules | fetched 2026-12-11 | exact `-protected`/`non_protected` wording |
| https://docs.gitlab.com/ci/secrets/id_token_authentication/ | `sub` components, claim list | 2026-12-11 | primary for GL-SEC-04 |
| https://docs.gitlab.com/api/projects/ | project fields | 2026-12-11 | field names/types |
| https://docs.gitlab.com/ci/jobs/ci_job_token/ | job-token push, allowlist, 17.2 to 18.4 | 2026-12-11 | GL-SEC-06 |
| https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/ | fork pipelines in parent | 2026-12-11 | GL-SEC-14 warning |
| https://docs.gitlab.com/ci/yaml/ | `trigger:forward` defaults | 2026-12-11 | `yaml_variables` default `true` |
| https://docs.gitlab.com/ci/variables/ | masking requirements and limits | 2026-12-11 | encoding not covered |
| https://docs.gitlab.com/ci/pipelines/downstream_pipelines/ | masked-variable warning, `inherit:variables` | 2026-12-11 | GL-SEC-13 |
| https://docs.gitlab.com/ci/cloud_services/aws/ | AWS keys on GitLab.com vs self-managed | 2026-12-11 | why `sub` matters |
| https://docs.gitlab.com/ci/variables/predefined_variables/ | `CI_COMMIT_REF_PROTECTED`, `CI_JOB_TOKEN` | 2026-12-11 | variable definitions |
| https://docs.gitlab.com/runner/configuration/advanced-configuration/ | docker cache volumes | 2026-12-11 | runner cache storage (no suffix text on the part read) |
| https://gitlab.com/gitlab-org/gitlab/-/issues/494478 | cache-poisoning report | 2024-09 | no fix info on the page |
| https://hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?page_size=100&name=19. | CE tag list | 2026-12-11 | version selection |
| local GitLab CE 19.6.3 (`sha256:e77539eb...bc1e`) | live instance, API and job logs | 2026-12-11 | primary measurement, scratch dir |
| local gitlab-runner v19.6.0 (`sha256:fb454a09...2507`) | docker executor | 2026-12-11 | job execution |

Primary: the 13 official pages above plus the live instance. NOT fetched or verified: the [job_rules page](https://docs.gitlab.com/ci/jobs/job_rules/) had no relevant text; the 19.7 token-exchange endpoint; any gitlab.com behaviour.
