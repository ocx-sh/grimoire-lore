---
title: "GitLab CI security: job token, ID tokens, variables and secrets, fork MRs, caches, images and runners (consolidated)"
topic: ci-gitlab-security
model: claude-opus-5-5
consolidates:
  - .agents/research/ci-gitlab-security/gl-tokens-oidc.md
  - .agents/research/ci-gitlab-security/gl-variables-secrets-forks.md
  - .agents/research/ci-gitlab-security/gl-cache-image-supply-chain.md
  - .agents/research/ci-gitlab-security/scratch/ (fixtures, schema and runner logs, trust-policy simulation, masking traces; read where a finding depends on them)
  - .agents/research/ci-audit/gitlab-exemplars.md
  - .agents/research/ci-audit/catalog-inventory.md
  - .agents/research/ci-cross-platform/ci-agent-authoring-failures.md (GitLab cold drafts 07-12, measured agent behaviour)
date: 2026-12-11
prefixes: [GL-SEC]
---

# GitLab CI security (consolidated)

## Verdict

1. **Masking is a log filter, not a boundary.** On runner 19.6.2 the literal secret was masked, but base64, `rev`, split, per-character, hex and upper-case forms all printed in clear ([variables dive §11](ci-gitlab-security/gl-variables-secrets-forks.md)). Anything a job can read, the person who controls that job's YAML can read. The controls that hold are: who may run a job with a credential (protected refs, no MR source), and who may change what runs (pipeline-variable role, fork-in-parent setting).
2. **A job that holds a credential runs only on a protected ref, never in an MR pipeline, and restores no cache.** "Credential" means a protected variable, `secrets:`, `id_tokens:`, a `release:` job or a deploy `environment:`. This is the GitLab twin of the GitHub decision (`ci-gha-security.md` verdict 4). It is stricter than the cache dive's "protected refs **or** no cache" (decided below): a pipeline that a Maintainer starts on an unprotected branch also gets the `-protected` cache suffix ([caching docs](https://docs.gitlab.com/ci/caching/)). So "protected suffix" does not mean "protected code".
3. **OIDC is the default credential. Trust policies pin IDs, not paths.** Every policy pins `project_id` (and `namespace_id` where the cloud can test it). Every write or production role also requires `ref_protected == "true"`, an exact `ref` and an allowed `pipeline_source`, each as a condition key where the cloud exposes one and otherwise inside an exact `sub` (on AWS GitLab.com, `ref` and `ref_type` are not condition keys). This template is safe whatever the fix level of [issue 548165](https://gitlab.com/gitlab-org/gitlab/-/issues/548165), and a `sub`-only policy is not. In the dive's simulation, a `sub`-only policy admitted both MR tokens that carried the target's `sub` ([tokens dive §11](ci-gitlab-security/gl-tokens-oidc.md)).
4. **`aud` equals what the relying party is configured to accept.** This resolves a conflict inside the tokens dive (see "Conflicts resolved"). For AWS the value is `sts.amazonaws.com`. The GitLab URL is right only where the relying party was set up for it.
5. **Images: `:latest`, untagged images and bare-name images are MUST-NOT. Digest pins are SHOULD, paired with an updater.** GitLab's own wording is "whenever possible" ([pipeline security](https://docs.gitlab.com/ci/pipeline_security/)), and a digest with no updater rots. This severity follows the GitHub pin policy the owner picks (see "Open questions").
6. **Settings rules ship in the reference skill, not in the index.** That covers the allowlist, the pipeline-variable role, fork-in-parent and runner `config.toml`. A file-loaded rule cannot see settings, but an agent configuring a project or reviewing a setup must apply them. The index carries the file-checkable MUSTs: 01, 02, 03, 05, 06, 09, 13, 15, 16, 18 and 22.
7. **Two scout conflicts are settled with quotes.** Conflict 27: the JWT job-token default has **no milestone** as of 2026-12. Conflict 30: Secrets Manager is GA in 19.5 on Premium and Ultimate, billed in GitLab Credits.
8. **No local tool proves any of this.** `check-jsonschema --builtin-schema vendor.gitlab-ci` caught only a missing `aud`. It passed every other wrong fixture: `CI_JOB_JWT_V2`, the lost default token, the push that expects a pipeline, `unprotect: true`, `$CI_COMMIT_REF_NAME` keys, `:latest`, variable images and `curl | sh`. gitlab-ci-local mints no ID tokens, masks nothing and hard-codes `CI_COMMIT_REF_PROTECTED=false`. Each rule therefore carries a grep or a named reading check. The gate itself belongs to `GL-GATE` (ci-testing).

## The ruleset

Shell quoting of `$CI_*` inside `script:` stays with SH-CI-28/29 (`skills/shell-quality-reference/ci.md:257`). Passing parameters as `spec:inputs` instead of variables belongs to `GL-INPUT`. Component image inputs as a contract belong to `GL-COMP`. GL-SEC cites these rows and does not restate them. Every grep below runs from the repository root. A hit is a finding to read, not an automatic failure, unless the rule says "returns nothing".

### Tokens and OIDC

**GL-SEC-01 (MUST).** Get cloud, Vault and sigstore credentials from an `id_tokens:` entry with an explicit `aud`, set to the audience the relying party is configured to accept (`sts.amazonaws.com` for AWS). Never use `CI_JOB_JWT`, `CI_JOB_JWT_V1` or `CI_JOB_JWT_V2`.
- Rationale: `CI_JOB_JWT`, `CI_JOB_JWT_V1` and `CI_JOB_JWT_V2` were removed in 17.0 ([deprecations](https://docs.gitlab.com/update/deprecations/), entry "Old versions of JSON web tokens are deprecated", removal milestone 17.0) and now expand to an empty string with no warning (gitlab-ci-local run, [tokens dive §11](ci-gitlab-security/gl-tokens-oidc.md)). A wrong `aud` gives a 401. For AWS, GitLab calls its own URL "semantically misleading" ([AWS guide](https://docs.gitlab.com/ci/cloud_services/aws/)).
- Verification:
  - `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E 'CI_JOB_JWT'` returns nothing.
  - `check-jsonschema --builtin-schema vendor.gitlab-ci <file>` reports a missing `aud`.
  - Reading check: compare each `aud:` value with the relying party's configured audience.

**GL-SEC-02 (MUST).** In a job that sets `id_tokens:` or `cache:`, list every token and every cache the job needs. A job key replaces `default:id_tokens` and `default:cache` completely; the two never merge.
- Rationale: the docs say "Job configuration and default configuration does not merge together" for both keywords ([YAML reference](https://docs.gitlab.com/ci/yaml/#id_tokens)). `gitlab-ci-local --preview` showed the default `CLOUD_TOKEN` dropped from the job ([tokens dive §11](ci-gitlab-security/gl-tokens-oidc.md)).
- Verification:
  - `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '^[[:space:]]*(id_tokens|cache):'`. For each file where `default:` and a job both declare the key, confirm the job restates everything.
  - `gitlab-ci-local --preview` prints the effective job.

**GL-SEC-03 (MUST).** Write every OIDC trust policy that grants write or production access on immutable IDs. Include each item below as a condition key where the cloud exposes the claim as one; otherwise match it inside an exact `sub` (see GL-SEC-04):
  - `project_id`;
  - `namespace_id`, where the cloud exposes it;
  - `ref_protected == "true"`;
  - `ref_type`;
  - an exact `ref`, with no `*`;
  - `pipeline_source` limited to an allowed set (`push` for deploys; never `merge_request_event`).

  On AWS for GitLab.com, `project_id`, `namespace_id`, `ref_protected` and `pipeline_source` are condition keys; `ref_type` and `ref` are not, so they travel only inside `sub` ([AWS guide](https://docs.gitlab.com/ci/cloud_services/aws/), as of 2026-12).

  Never accept these as the only condition: a path-only `sub`, `job_project_id` or `job_project_path`, or `user_login` or `user_email`.
- Rationale:
  - Paths change on rename or transfer.
  - `job_project_id` names the project that runs the job, so it is the same for a fork MR running in the target project.
  - Users can change `user_*`.
  - The dive simulated five claim sets against the policy: the full template admitted only the protected push, while `sub`-only admitted two MR tokens ([trust-eval](ci-gitlab-security/scratch/gl-tokens-oidc/trust-eval.txt)).
  - Wildcards in AWS need `StringLike`, because a `*` under `StringEquals` never matches.
- Verification:
  - `git ls-files -z '*.json' '*.tf' '*.yml' '*.yaml' '*.bicep' | xargs -0 -r grep -n -E 'gitlab[^"]*:sub|[}]:sub|assertion\.sub|claims\[.sub.\]'`. Each statement found must also name `project_id` and `ref_protected`. The `[}]:sub` branch catches a templated host such as `"${var.host}:sub"` (observed 2026-12-11 on the refuter's `w3/p.tf`).
  - `git ls-files -z '*.json' '*.tf' | xargs -0 -r grep -n -E ':ref:[*]|project_path:[^"]*[*]|job_project_(id|path)'` returns nothing for write roles.

**GL-SEC-04 (SHOULD).** Where the relying party can test only `sub`, set the project's `ci_id_token_sub_claim_components` to start with `project_id` and to include `ref_protected`. Then match `sub` exactly against a decoded real token. This applies to AWS on self-managed and Dedicated (`<host>:sub` and `aud` only) and to Azure Entra.
- Rationale: there the IDs and the protection bit can only travel inside `sub`. The path-reuse guard ("ID token issuance is disabled ... previously used by a different project") is fixed the same way: put an `*_id` component first ([ID token page](https://docs.gitlab.com/ci/secrets/id_token_authentication/)).
- SHOULD, not MUST: no page shows the segment order of a `sub` that contains `ref_protected` (UNVERIFIED in the dive).
- Verification:
  - `GET /projects/:id` shows the components list.
  - Reading check: the policy string equals the `sub` of a token decoded with `cut -d. -f2 | base64 -d` in a throwaway job.

**GL-SEC-05 (MUST in a project pipeline; SHOULD in a component).** In a project pipeline, give a job that holds a credential `rules:` that exclude MR pipelines and require a protected ref. A credential here means a protected variable, `secrets:`, `id_tokens:`, `release:` or a deploy `environment:`. Also give that job `cache: []`, or no inherited cache. A CI/CD component cannot choose its consumer's refs: its credential jobs take `rules` as an input, and the component SHOULD default that input to the two lines below and document the default in its README.

  ```yaml
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
      when: never
    - if: $CI_COMMIT_REF_PROTECTED == "true"
  cache: []
  ```
- Rationale:
  - Fork and unprotected-branch code must never run beside a credential.
  - A cache key gets the `-protected` suffix whenever a Maintainer or Owner starts the pipeline, even on an unprotected branch ([caching docs](https://docs.gitlab.com/ci/caching/)). A protected cache can therefore hold content from unprotected code.
  - [Issue 494478](https://gitlab.com/gitlab-org/gitlab/-/issues/494478) showed a Developer poisoning a cache to steal the Owner's `CI_JOB_TOKEN`. Its shipped fix is UNVERIFIED.
- Verification:
  - `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '^[[:space:]]*(id_tokens|secrets|release|environment):'` lists the credential jobs.
  - Reading check: each of those jobs carries both rule lines and `cache: []`. `gitlab-ci-local --preview` confirms no default cache is inherited.
  - Component reading check: in `templates/*.yml`, each credential job whose `rules:` is `$[[ inputs.rules ]]` has a `spec:inputs:rules` default that excludes MR pipelines and requires a protected ref (the official OpenTofu component defaults it to `[{when: on_success}]`, see "Applied").
- SHOULD for components, not MUST: no GitLab page prescribes a component's default `rules`; the split is this document's reasoning.

**GL-SEC-06 (MUST).** Never expect a pipeline from a `git push` made with `CI_JOB_TOKEN`. Chain follow-up work in the same pipeline with `needs:`, or start the tag pipeline with a trigger token or a project access token.
- Rationale: "When you use a job token to push to the project, no CI/CD pipelines are triggered" ([job token page](https://docs.gitlab.com/ci/jobs/ci_job_token/)). A tag-gated release job fed only by such a push never runs.
- Verification:
  - `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E 'gitlab-ci-token:[$][{]?CI_JOB_TOKEN'`.
  - Reading check: for each hit, no `rules: - if: $CI_COMMIT_TAG` job depends on that push alone.

**GL-SEC-07 (MUST, settings).** Keep the job-token inbound allowlist enabled. Limit it to the project itself plus the narrowest entries that are needed, and prefer a project entry to a group entry. Turn on "Allow Git push requests" only on projects whose pipelines push. Turn on cross-project push only with an allowlist entry that grants Repositories `Read and write`. Never turn on either push setting on a pull-mirror project.
- Rationale:
  - GitLab calls disabling the allowlist "a security risk".
  - A group entry covers every current and future project at any depth.
  - A pull-mirror upstream could push with `CI_JOB_TOKEN`.
  - Source: [job token page](https://docs.gitlab.com/ci/jobs/ci_job_token/).
- Verification:
  - `GET /projects/:id/job_token_scope` shows `inbound_enabled: true`.
  - Diff `GET .../job_token_scope/allowlist` and `.../groups_allowlist` against a reviewed list.
  - `GET /projects/:id` shows `ci_push_repository_for_job_token_allowed: false` unless a GL-SEC-06 grep hit exists.

**GL-SEC-08 (SHOULD).** Treat `CI_JOB_TOKEN` as an opaque string that may contain `.`. The JWT format is about 800 characters as of 2026-12; size length-limited storage with headroom (for example 1,000 characters, a margin this document chose, not a GitLab figure):
  - encode it with `base64 -w0`;
  - never put it in a file name or a length-limited column;
  - send it as the `JOB-TOKEN` header or as `gitlab-ci-token` basic auth;
  - never send it to GraphQL.
- Rationale:
  - The JWT format is "About 800 characters" and the legacy format "About 30 characters" ([job token page](https://docs.gitlab.com/ci/jobs/ci_job_token/)); `base64` wrapping breaks the JWT with `invalid character '\n'`.
  - "You cannot use job tokens to authenticate GraphQL requests."
  - JWT is already the default for top-level groups created in 17.10 or later, so code must work with both formats (conflict 27).
- Verification:
  - `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E 'TOKEN[^#]*base64|base64[^#]*TOKEN' | grep -v -E 'base64[[:space:]]+(-w[[:space:]]*0|--wrap=0)|[|][[:space:]]*tr[[:space:]]+-d'` returns nothing. Observed on planted fixtures 2026-12-11: red on `echo $T | base64`, `... | tr a b | base64` and `base64 <<<"$CI_JOB_TOKEN"`; green on `base64 -w0`, `base64 --wrap=0` and `base64 | tr -d '\n'`.
  - `git ls-files -z '*.yml' '*.yaml' '*.sh' | xargs -0 -r grep -n -E 'api/graphql'`. Read the auth header on each hit.

### Variables, secrets and fork MRs

**GL-SEC-09 (MUST).** Never send a secret or a token, raw or transformed, to stdout or the job log. That rules out `echo`, `cat`, `env` dumps, `base64`, `rev` and `od` whose output reaches the log, `set -x` around it, and `CI_DEBUG_TRACE` and `CI_DEBUG_SERVICES`. A transform piped straight into a request or written to a file is allowed (GL-SEC-08's `base64 -w0 | curl` form). Decode an ID token only in a throwaway debug job.
- Rationale: the runner masks the exact string only. Six transforms leaked on runner 19.6.2 ([masking traces](ci-gitlab-security/scratch/gl-variables-secrets-forks/)). The docs say "Masking is a best-effort safety net, not a security boundary" ([secrets](https://docs.gitlab.com/ci/secrets/)).
- Verification: `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '(^|[[:space:];|&(`-])(echo|printf|cat|printenv|base64|od|xxd|rev)[[:space:]][^#]*[$][{]?[A-Z_]*(TOKEN|SECRET|PASSWORD|PASSWD|KEY|JWT)([^A-Z_]|$)|CI_DEBUG_(TRACE|SERVICES)|set[[:space:]]+-[a-z]*x' | grep -v -E '[|][[:space:]]*(curl|wget)[[:space:]][^|#]*$'`. The command words are anchored, so `--location`, `--fail-with-body` and `node` no longer match; a pipeline that ends in `curl` or `wget` is dropped. Every remaining hit must pipe into a command or a file, never to stdout. Observed 2026-12-11: red on `echo $DEPLOY_TOKEN | base64`, `base64 <<<"$CI_JOB_TOKEN"` and `echo $MY_SECRET`; green on the refuter's RIGHT file (`curl --location ... JOB-TOKEN`, `node ./deploy.js --token`, `base64 --wrap=0 | curl`). On 5 exemplar clones it lists 6 lines, all redirects to a file, pipes into `ssh-add`, or single-quoted literals.

**GL-SEC-10 (MUST, settings).** Set `ci_pipeline_variables_minimum_override_role` to `no_one_allowed` explicitly on every project, and pass run parameters as `spec:inputs` (see `GL-INPUT`).
- Rationale:
  - Pipeline variables outrank project, group and YAML values ([precedence](https://docs.gitlab.com/ci/variables/)).
  - They "share the same permission scope as sensitive secrets" ([pipeline security](https://docs.gitlab.com/ci/pipeline_security/)).
  - `no_one_allowed` is the default only for new projects in new GitLab.com namespaces. Self-managed and Dedicated default to `maintainer`, as of 2026-12.
- Verification: `GET /projects/:id` returns `ci_pipeline_variables_minimum_override_role: no_one_allowed`.

**GL-SEC-11 (MUST, settings).** Store every deploy or publish credential that is still a CI/CD variable as follows:
  - Protected;
  - Masked and hidden, set at creation;
  - scoped to its environment;
  - raw, with expansion off.

  Never put a secret value in `.gitlab-ci.yml` `variables:`.
- Rationale:
  - Protected variables are absent on unprotected refs and in fork MR pipelines.
  - A hidden value can never be revealed again.
  - UI variables are no longer expanded by default since 18.6.
  - File-type variables cannot be declared in YAML.
  - Source: [variables](https://docs.gitlab.com/ci/variables/).
- Verification:
  - `GET /projects/:id/variables` shows `protected:true, masked:true, hidden:true, raw:true` for each credential.
  - `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '^[[:space:]]+[A-Z_]*(TOKEN|SECRET|PASSWORD|API_KEY|PRIVATE_KEY|SECRET_KEY|ACCESS_KEY):[[:space:]]*["'"'"']?[A-Za-z0-9+/=_-]{16,}'` returns nothing; read each hit. Bare `KEY` is excluded so `CACHE_KEY: "node-modules-cache-version-1"` does not match. Observed 2026-12-11: red on `API_KEY: "abcdefghijklmnopqrstuvwx"` and `DEPLOY_TOKEN: glpat-...`; green on `CACHE_KEY` and `DEPLOY_TOKEN: $PROD_TOKEN`.

**GL-SEC-12 (SHOULD).** Deliver secrets in this order of preference:
  1. OIDC federation through `id_tokens:`, with no stored secret;
  2. an external provider through `secrets:`;
  3. GitLab Secrets Manager, only on Premium or Ultimate with credit billing accepted and runner 19.0 or later;
  4. a Protected, hidden, file-type variable.

  Keep certificates and keys as files (`secrets:` defaults to `file: true`), never `cat` them, and `chmod 600` copies on shared shell executors.
- Rationale:
  - Secrets reach only the jobs that request them; variables reach every job in scope ([secrets](https://docs.gitlab.com/ci/secrets/)).
  - Secrets Manager is a paid add-on: 1 credit per secret per month and 1 per 2,500 reads, as of 2026-12 ([GA post](https://about.gitlab.com/blog/secrets-manager-ga/)).
  - A file variable was mode `0644` on the shell executor in the dive's run.
- Verification:
  - `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '^[[:space:]]*(id_tokens|secrets):|file:[[:space:]]*false'`.
  - Reading check: deploy jobs use the first form available, and each `file: false` is justified.

**GL-SEC-13 (MUST).** Never pass a masked or secret value to a trigger job through `variables:`. A multi-project trigger job sets `inherit: variables: false` (or an explicit list) and keeps `trigger:forward:pipeline_variables` at its default `false`.
- Rationale:
  - "Do not use this method to pass masked variables to a multi-project pipeline": masking settings do not travel, so the downstream log may show the value ([downstream](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)).
  - Default `variables` reach trigger jobs.
  - The UNVERIFIED part is live-server behaviour only (the dive simulated it); the docs warning is explicit.
- Verification:
  - `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E 'pipeline_variables:[[:space:]]*true|^[[:space:]]+trigger:'`.
  - Reading check: each `trigger: project:` job has `inherit` and no `$`-secret in its `variables`.
  - A same-project child pipeline (`trigger: include:`) is out of scope for the `inherit` half.

**GL-SEC-14 (MUST, settings and review).** Set `ci_allow_fork_pipelines_to_run_in_parent_project=false` unless the project needs it. When it is on, a maintainer reads the whole fork diff before "Run pipeline", including `.gitlab-ci.yml` and every script, and never starts an unreviewed fork MR through the API or `/rebase`.
- Rationale:
  - A parent run executes the fork's CI config with the parent's variables and runners.
  - The docs warn "Fork merge requests can contain malicious code that tries to steal secrets in the parent project". The UI shows that warning, but the API and `/rebase` show none ([MR pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)).
  - The setting's default is UNVERIFIED, so set it explicitly.
- Verification: `GET /projects/:id` returns `ci_allow_fork_pipelines_to_run_in_parent_project: false`, or the review record names the diff that was read.

### Caches

**GL-SEC-15 (MUST).** Never set `cache:unprotect: true`.
- Rationale: it lets "users without access to protected branches ... read and write to cache keys used by protected branches" ([YAML reference](https://docs.gitlab.com/ci/yaml/#cacheunprotect)). The YAML section carries no warning of its own. An agent reaches for it to "fix" a cache miss.
- Verification: `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E 'unprotect:[[:space:]]*true'` returns nothing.

**GL-SEC-16 (MUST).** Build cache keys from `$CI_COMMIT_REF_SLUG`, never from `$CI_COMMIT_REF_NAME` or `$CI_COMMIT_BRANCH`.
- Rationale: a key cannot contain `/` or `%2F`, so `feat/x` breaks the key. The schema accepts the wrong form ([cache dive §3](ci-gitlab-security/gl-cache-image-supply-chain.md)).
- Verification: `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '(key|prefix):.*CI_COMMIT_(REF_NAME|BRANCH)([^A-Z_]|$)'` returns nothing.

**GL-SEC-17 (SHOULD).** Key caches by content:
  - use `cache:key:files` (up to 10 entries) with `prefix: $CI_JOB_NAME` (or another per-job prefix);
  - give consuming jobs `policy: pull`, and give each key one `pull-push` producer;
  - use `fallback_keys` only for keys of the same trust;
  - keep to at most 4 caches per job.
- Rationale:
  - A lockfile change invalidates the cache.
  - Jobs with different `paths` that share a key overwrite each other.
  - Fewer writers means less poisoning surface ([caching docs](https://docs.gitlab.com/ci/caching/)).
  - The run-scoped versus build-cache split agreed for GitHub (TEL-CI-10 against TEL-BUILD-01, conflict 17) applies unchanged: this rule is about build caches.
- Verification:
  - `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '^[[:space:]]+key:[[:space:]]+[A-Za-z0-9_-]+[[:space:]]*$'` flags constant keys.
  - Reading check: each `cache:` has `files` and `policy`.

### Images, tools and runners

**GL-SEC-18 (MUST).** Never reference an image as `:latest`, untagged, or by bare name. This applies to job images, `default:` images, `services:` and component input defaults. Test fixtures under `tests/` that hold no credential are exempt; release helpers and component templates are not.
- Rationale:
  - Tags are mutable: on 2026-03-19 attackers force-pushed 76 of 77 Trivy GitHub Action version tags and published a trojanized Trivy `0.69.4`; GitLab's shipped block list covers `aquasec/trivy:0.69.4`-`0.69.6` ([GitLab incidents post](https://about.gitlab.com/blog/pipeline-security-lessons-from-march-supply-chain-incidents/)).
  - In the dive's registry experiment, `:latest` returned new content while the old digest returned the old content.
  - Measured: 4 of 5 image refs in the agent's GitLab cold drafts floated, and official components carry 19 `:latest` (see "Applied").
- Verification:
  - `git ls-files -z '*.yml' '*.yaml' ':(exclude)tests/**' | xargs -0 -r grep -n -E '^[[:space:]]*-?[[:space:]]*(image|name):[[:space:]]' | grep -v -E '@sha256:|[$][[]|:[0-9][A-Za-z0-9._-]*["'"'"']?[[:space:]]*(#.*)?$'` lists bare, `:latest` and variable references (also non-image `name:` keys, which are read and skipped). The tag test needs a numeric tag at the end of the value with no `/` after it, so a registry port (`registry.example.com:5000/app`) no longer counts as a tag. Observed 2026-12-11: red on `registry.example.com:5000/app`, `alpine`, `name: redis` and `node:latest`; green on `alpine:3.20@sha256:...`, `registry.example.com:5000/app:1.2.3 # pinned` and `$[[ inputs.image ]]`.
  - `git ls-files -z '*.yml' '*.yaml' ':(exclude)tests/**' | xargs -0 -r grep -n -E '(image|name|default):[^#]*:latest'` returns nothing. On gl-c-opentofu@62da55c the exclusion drops all 9 files with `:latest` (all under `tests/`).
  - Reading check: list `services:` blocks with `grep -n -A8 -E '^[[:space:]]*services:'` and read each bare list item (`- postgres`); the line greps cannot tell a service name from other one-word list items.

**GL-SEC-19 (SHOULD).** Pin images as `name:tag@sha256:<64 hex>` and run an updater that bumps the digests. Build image references from `$[[ inputs.* ]]` directly, or from the GitLab-set prefixes:
  - `$CI_REGISTRY_IMAGE`;
  - `$CI_DEPENDENCY_PROXY_GROUP_IMAGE_PREFIX`;
  - `$CI_DEPENDENCY_PROXY_DIRECT_GROUP_IMAGE_PREFIX`;
  - `$CI_TEMPLATE_REGISTRY_HOST`.

  Never build them from a variable that a project, group or pipeline variable can override. A component exposes registry, name, tag and digest inputs.
- Rationale:
  - "Use SHA digests for Docker images whenever possible" and "avoid using variables in container references" ([pipeline security](https://docs.gitlab.com/ci/pipeline_security/)).
  - A YAML `variables:` value is outranked by pipeline variables, so `image: $RUBY_IMAGE` is overridable even when the YAML sets it from an input.
  - A tag pulled through the dependency proxy is still mutable; only the digest freezes the content.
  - SHOULD, not MUST: the docs say "whenever possible", and GL-SEC-10 closes the override path.
- Verification: `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '(image|name):[^#]*[$][{]?[A-Za-z_]' | grep -v -E 'CI_REGISTRY_IMAGE|CI_DEPENDENCY_PROXY_(DIRECT_)?GROUP_IMAGE_PREFIX|CI_TEMPLATE_REGISTRY_HOST|CI_COMMIT_SHA'` returns nothing. Also confirm a `renovate.json` or similar updater covers `.gitlab-ci.yml`.

**GL-SEC-20 (SHOULD).** In a project pipeline, set `tags:` and `image:` on every job, or once in `default:`. Never rely on the untagged runner or on the default image. A component template leaves `tags:` to its consumer and is out of scope.
- Rationale: as of 2026-12, untagged jobs on GitLab.com run on `saas-linux-small-amd64` with `ruby:3.1`, and the docs say "The machine type and underlying processor type might change" ([hosted Linux runners](https://docs.gitlab.com/ci/runners/hosted_runners/linux/)). On self-managed, the untagged target is whichever runner ticks "Run untagged jobs", so the trust level of that job cannot be read from the YAML.
- Verification: a per-job check, because a per-file grep lets one tagged job hide untagged ones. Save as `tags.py` and run `git ls-files -z '.gitlab-ci.yml' '.gitlab/ci/*.yml' '*.gitlab-ci.yml' | xargs -0 -r uv run -q --no-project --with pyyaml python -I tags.py`; it prints each job with no `tags:` in a file whose `default:` has none.

  ```python
  import sys, yaml
  class L(yaml.SafeLoader): pass
  L.add_multi_constructor("!", lambda l, s, n: None)  # tolerate !reference
  K = {"default", "include", "stages", "variables", "workflow", "spec", "image",
       "services", "cache", "before_script", "after_script"}
  for f in sys.argv[1:]:
      for d in yaml.load_all(open(f), Loader=L):
          if not isinstance(d, dict) or (d.get("default") or {}).get("tags"):
              continue
          for j, v in d.items():
              if j not in K and not str(j).startswith(".") and isinstance(v, dict) and not v.get("tags"):
                  print(f"{f}: {j}")
  ```

  Observed 2026-12-11: red on a file with untagged `job1` and `job3` beside tagged `job2` (prints both); green on a file with `default: tags:` and a `!reference` job. A job that gets `tags` through `extends` is printed; read it and skip. Reading check: `default:` or each job carries `image:` too.

**GL-SEC-21 (SHOULD, runner config).** On self-managed runners:
  - make runners that serve untrusted projects ephemeral, or turn "Run untagged jobs" off;
  - limit privileged runners to protected refs;
  - leave `if-not-present` out of `allowed_pull_policies` on mixed-trust runners;
  - restrict `allowed_images` to the approved registry;
  - treat `allowed_docker_credential_helpers` as an allowlist;
  - run Runner 19.4.6, 19.5.5 or 19.6.2 or later.

  In YAML, use `pull_policy: always` for private images on shared runners.
- Rationale:
  - A non-ephemeral runner lets one repository's job compromise another's.
  - `if-not-present` lets a user without registry rights run a cached private image ([runner security](https://docs.gitlab.com/runner/security/)).
  - The 2026-12-02 patches confine cache archive paths ([Runner CHANGELOG](https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/CHANGELOG.md)).
- Verification:
  - `gitlab-runner lint` (19.6.2 rejected a typo key in the dive).
  - `gitlab-runner --version` across the runner inventory.
  - Reading check of `config.toml`.

**GL-SEC-22 (MUST: no pipe-to-shell anywhere, and checksums in credential jobs; SHOULD: checksums elsewhere).** Never pipe or substitute a download into a shell (`curl | sh`, `sh -c "$(curl ...)"`, `bash <(curl ...)`, `eval "$(wget ...)"`). Download a tool in `script:` only as follows, which is MUST in a job that holds a credential (GL-SEC-05 sense) and SHOULD in other jobs:
  - put an exact version in the URL;
  - commit the checksum in the repository, never fetch it from the same host;
  - check it with a failing verify: `curl -fsSLo f URL && echo "<sha256>  f" | sha256sum -c -`.

  Prefer a digest-pinned image that already contains the tool, and use lockfiles for language packages.
- Rationale:
  - "IMPORTANT: Always verify checksums" ([pipeline security](https://docs.gitlab.com/ci/pipeline_security/)).
  - The March 2026 incidents replaced the artifact behind a stable name.
  - This is the GitLab twin of the GHA-PIN installer row. SH-CI-28/29 own the quoting of these lines.
- Verification:
  - `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '(curl|wget)[^|#]*[|][[:space:]]*(sudo([[:space:]]+-[A-Za-z]+)*[[:space:]]+)?(ba|z|da)?sh([^A-Za-z]|$)|((ba|z|da)?sh|source|[.]|eval)[[:space:]]+(-c[[:space:]]+)?["'"'"']?([$][(]|<[(])[[:space:]]*(curl|wget)'` returns nothing. Observed 2026-12-11: red on `curl ... | sudo -E bash`, `wget -qO- ... | sh`, `sh -c "$(curl ...)"`, `bash <(curl ...)`, `eval "$(wget ...)"` and `source <(curl ...)`; green on a checksum-verified download and on `result=$(curl -s -w "%{http_code}" ...)` (API calls that capture output). 0 hits on 7 GitLab exemplar clones.
  - Reading check: list downloads with `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E 'wget[^#]*-O|curl[^#]*-[A-Za-z]*o[[:space:]]'`; each hit is followed by `sha256sum -c`, `gpg --verify` or `cosign verify-blob`, and a miss inside a credential job is a MUST violation.
- Severity split: the official OpenTofu component downloads `oras` and `opa` with no checksum (see "Applied"), so a blanket MUST on checksums would contradict GitLab's own exemplar; the MUST stays where a tampered binary meets a credential.

### Dropped or routed candidates

- Moved to the facts table, not rules, because they are admin facts with no authoring decision:
  - the 200 + 200 allowlist limits;
  - the 18.11.0-18.11.1 registry regression;
  - the EC2 Fargate driver 0.5.1 requirement;
  - variable size limits failing pipeline creation from 19.6;
  - symlinks not followed in archives since Runner 18.1;
  - `image:docker:platform` failing on mismatch from Runner 19.5.
- `target_audience` and the token exchange (GA 19.7) became an open question: the exchange contract is UNVERIFIED and the feature is new.
- `after_script` losing `script` exports is a correctness fact, not a security fact; route it to `GL-FLOW`.

### Dated facts

| Fact | Value (as of 2026-12) | URL | Source date |
|---|---|---|---|
| Job token JWT format default | default only for top-level groups created in 17.10+ (and composite-identity service accounts); "No milestone is set" for all-project default or legacy removal; the 19.0 date was pulled ("being reassessed") | https://docs.gitlab.com/ci/jobs/ci_job_token/ ; https://gitlab.com/gitlab-org/gitlab/-/issues/509578 | read 2026-12-11; issue updated 2026-12-07 |
| Job token Git push | same-project GA 18.4 (off per project); cross-project GA 19.1 | https://docs.gitlab.com/ci/jobs/ci_job_token/ | read 2026-12-11 |
| Job token allowlist limits | 200 groups and 200 projects, counted separately | https://docs.gitlab.com/ci/jobs/ci_job_token/ | read 2026-12-11 |
| Job token cross-project registry pulls broken | 18.11.0-18.11.1; fixed 18.11.2 | https://docs.gitlab.com/update/versions/gitlab_18_changes | read 2026-12-11 |
| `CI_JOB_JWT`, `CI_JOB_JWT_V1`, `CI_JOB_JWT_V2` | removed in 17.0 (entry "Old versions of JSON web tokens are deprecated", removal milestone 17.0; the AWS page names only `_V2`) | https://docs.gitlab.com/update/deprecations/ ; https://docs.gitlab.com/ci/cloud_services/aws/ | read 2026-12-11 |
| ID token claims added | 18.4 `job_project_*`/`job_namespace_*`; 18.7 `sub` can include `ref_protected` and environment fields (`environment_protected`, `deployment_tier`), while the `ref_protected` claim itself is always present with no version note; 18.9 `job_source`, `job_config`; 19.5 `source_project_*`; 19.7 `target_audience` | https://docs.gitlab.com/ci/secrets/id_token_authentication/ | read 2026-12-11 |
| ID token exchange | flag 19.6, GA 19.7 | https://docs.gitlab.com/ci/yaml/#id_tokens | read 2026-12-11 |
| ID token lifetime | job timeout, or 5 minutes without one | https://docs.gitlab.com/ci/secrets/id_token_authentication/ | read 2026-12-11 |
| Fork MR ID token `sub` issue 548165 | closed 2025-08-13, fixed 18.3; MR claims now describe the source project | https://gitlab.com/gitlab-org/gitlab/-/issues/548165 | closed 2025-08-13 |
| AWS condition keys | GitLab.com: `sub`, `aud`, `project_id`, `namespace_id`, `ref_protected`, `pipeline_source` only ("All other claims: No"; `ref` and `ref_type` only inside `sub`); self-managed/Dedicated: `sub` and `aud` only | https://docs.gitlab.com/ci/cloud_services/aws/ | read 2026-12-11 |
| Pipeline-variable role default | `no_one_allowed` for new projects in new GitLab.com namespaces; `maintainer` on self-managed/Dedicated | https://docs.gitlab.com/ci/variables/ | read 2026-12-11 |
| UI variable expansion | off by default since 18.6 | https://docs.gitlab.com/ci/variables/ | read 2026-12-11 |
| Pipeline variable size | from 19.6.0 over-limit fails pipeline creation (10 MiB total) | https://docs.gitlab.com/update/versions/gitlab_19_changes/ | read 2026-12-11 |
| Secrets Manager | GA 19.5; Premium/Ultimate; GitLab Credits (1/secret/month, 1 per 2,500 reads); Runner 19.0+; 100 secrets/project, 500/group, 10 KB value; Dedicated "coming soon" | https://docs.gitlab.com/ci/secrets/secrets_manager/ ; https://about.gitlab.com/blog/secrets-manager-ga/ | blog 2026-10-15 |
| Runner masking | exact string only; base64, rev, split, per-char, hex, upper-case leak (runner 19.6.2) | scratch `gl-variables-secrets-forks/trace-*.log` | measured 2026-12-11 |
| Cache poisoning issue 494478 | closed 2026-01-05, milestone 18.7, `workflow::awaiting security release`; last updated 2026-04-30; fix detail unread | https://gitlab.com/gitlab-org/gitlab/-/issues/494478 | closed 2026-01-05 (API re-read 2026-12-11) |
| Cache limits | 4 caches/job; `key:files` up to 10 (YAML reference); `fallback_keys` up to 5; hosted cache contents removed when not updated for 14 days | https://docs.gitlab.com/ci/caching/ ; https://docs.gitlab.com/ci/yaml/#cachekeyfiles ; https://docs.gitlab.com/ci/runners/hosted_runners/ | read 2026-12-11 |
| Hosted untagged default | `saas-linux-small-amd64`, image `ruby:3.1` | https://docs.gitlab.com/ci/runners/hosted_runners/linux/ | read 2026-12-11 |
| Runner platform mismatch | job fails from 19.5.0 (2026-10-14); bare platform strings fixed 19.3.0 | https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/CHANGELOG.md | 2026-10-14 |
| Runner credential-helper allowlist | 19.4.0 (2026-09-11), backported to 19.1-19.3 | same CHANGELOG | 2026-09-11 |
| Runner cache path confinement | 19.4.6, 19.5.5, 19.6.2 (2026-12-02) | same CHANGELOG | 2026-12-02 |
| Runner symlinks in archives | not followed since 18.1.0 (2025-06-19) | same CHANGELOG | 2025-06-19 |
| Official components image pins | 19 `:latest`, 0 digest defaults | `ci-audit/gitlab-exemplars.md:53-54` | measured 2026-12-11 |
| Trivy incident | 2026-03-19: 76 of 77 Trivy GitHub Action version tags force-pushed; trojanized Trivy binary `0.69.4` published; GitLab block list covers image tags `aquasec/trivy:0.69.4`-`0.69.6` (separate from the Action tags) | https://about.gitlab.com/blog/pipeline-security-lessons-from-march-supply-chain-incidents/ | 2026-04-07 |

### Conflicts resolved

1. **Scout conflict 27 (JWT job-token default).**
   - The breaking-changes XML feed still says "In GitLab 19.0 ... switch".
   - The deprecations page banner says the change was "removed from its original milestone and is being reassessed", and the job-token page says "No milestone is set for either change".
   - Decided: as of 2026-12 there is no date. Code must work with both formats (GL-SEC-08). The feed is stale.
2. **Scout conflict 30 (Secrets Manager tier).**
   - "Limited availability" was the 19.3 GitLab.com state.
   - Decided: GA 19.5, on Premium and Ultimate, paid in credits. It ranks third in GL-SEC-12, behind OIDC and external providers, because of the cost and tier.
3. **The value of `aud`.**
   - The tokens dive's candidate rule 10 said never to use the GitLab URL for a cloud.
   - Its own GCP row says the allowed audience is set to the GitLab address. The opentofu tests use `aud: https://gitlab.com` against GitLab itself.
   - Decided: `aud` equals the relying party's configured audience. Only the AWS case is a fixed value (`sts.amazonaws.com`). Cold draft 11 used `https://gitlab.com` for AWS, which counts as a violation.
4. **Credential jobs and caches.**
   - Cache dive rule 2 said "protected refs only **or** no cache".
   - The caching docs say a pipeline that a Maintainer starts on any branch writes `-protected` keys.
   - Decided: both conditions apply (GL-SEC-05). This matches the GitHub "no cache in a credential job" decision.
5. **Gating fork MRs.**
   - Tokens rule 24 required `$CI_COMMIT_REF_PROTECTED == "true"`.
   - Variables rule 9 required excluding MR pipelines or matching the source project path.
   - Decided: use both lines in GL-SEC-05. Exclude `merge_request_event` and require a protected ref. Each closes a case the other leaves open.
6. **`pull_policy: if-not-present`.**
   - The cache dive's summary says use `always` on shared runners, but its RIGHT fixture uses `if-not-present`.
   - Decided: `if-not-present` is fine for a public, digest-pinned image. For private images on mixed-trust runners use `always` (GL-SEC-21). A digest protects content, not authorization.
7. **Images built from variables.**
   - The cache dive allows inputs, but three exemplars route an input through a YAML variable: gl-c-ruby `templates/base.yml:7,21`, gl-c-secret-detection `.gitlab-ci.yml:13,71` and gl-tbc-python `templates/gitlab-ci-python.yml:1552`.
   - The variables dive's precedence finding shows pipeline variables outrank YAML variables.
   - Decided: a YAML variable counts as overridable. The rule is SHOULD (GL-SEC-19), not MUST, because GitLab's wording is "when possible" and GL-SEC-10 closes the override path.
8. **Agent behaviour on `CI_JOB_JWT`.**
   - Two dives' AI tables assert that agents emit `CI_JOB_JWT_V2`.
   - The measured cold drafts show 0 of 1 OIDC drafts did, and that draft was contaminated by a wave entry that named the class.
   - Decided: the rule stays MUST, because the docs confirm the removal. It ranks low in the failure modes below; measurement beats assertion.

## Applied to the fleet

The fleet (`ocx-sh/*`, `grimoire-rs/*` under `/home/mherwig/dev`) has **0 GitLab CI files**. `find /home/mherwig/dev \( -name node_modules -o -name target -o -name worktrees -o -name .git \) -prune -o \( -name '.gitlab-ci.yml' -o -name '.gitlab-ci.yaml' -o -path '*/.gitlab/ci/*' \) -print` printed nothing on 2026-12-11, which matches the frame (`ci-frame.md:55-58`). As a result:

| Rule | Fleet status | Evidence |
|---|---|---|
| GL-SEC-01..22 | **new commitment, none satisfied or violated in the fleet** | 0 files; the catalog has 0 rows on `CI_JOB_TOKEN`, `CI_JOB_JWT` or `id_tokens` (`ci-audit/catalog-inventory.md:19`, `:160`) |
| GL-SEC-14 vs the catalog's own SH-CI-29 | **satisfied (consistent)** | `skills/shell-quality-reference/ci.md:257` states "a fork MR's pipeline runs in the source project", which matches the default in GL-SEC-14 |
| GL-SEC-16 vs SH-CI-29 | **satisfied (complementary)** | SH-CI-29 treats `CI_COMMIT_REF_NAME` as author text in shell; GL-SEC-16 adds the cache-key angle with no overlap |

The fleet is one adopter, and for GitLab it has nothing to measure. The rules are grounded in the public exemplar corpus and in measured agent drafts. Violations found there are listed below; they are evidence for the rules, not owner findings against the fleet. Clones are at `~/.cache/research-lang/exemplars/ci/`, with the commit given.

| Rule | Status | file:line |
|---|---|---|
| GL-SEC-18 | **violated** | `gl-c-secret-detection@9a58299/.gitlab-ci.yml:13` (`RELEASE_IMAGE: registry.gitlab.com/gitlab-org/cli:latest`); `gl-c-opentofu@62da55c/tests/integration-tests/DestroyWithAutoDeleteState.gitlab-ci.yml:36` (`alpine:latest`) and 8 more; corpus total 19 `:latest` (`ci-audit/gitlab-exemplars.md:53`); agent drafts: `11-gl-oidc-aws.yml:4` `amazon/aws-cli:latest`, `09`:5 `release-cli:latest`, `10`:2 `alpine:latest` (`ci-cross-platform/scratch/ci-agent-authoring-failures/drafts/`) |
| GL-SEC-19 | **violated** | 0 digest pins in 5 measured clones; opentofu's `@sha256:` hits are commented-out `regex:` lines (`templates/apply.yml:59`); variable images at `gl-c-ruby@4f6db2f/templates/base.yml:7`, `gl-c-secret-detection/.gitlab-ci.yml:71`, `gl-tbc-python@575e729/templates/gitlab-ci-python.yml:1552,2158`, `gl-c-opentofu/tests/unit.gitlab-ci.yml:31` |
| GL-SEC-01 (`aud`) | **violated** (agent) | `drafts/11-gl-oidc-aws.yml:10` `aud: https://gitlab.com` for an AWS role |
| GL-SEC-05 | **violated** (agent) | `drafts/11-gl-oidc-aws.yml:22-23` gates on `$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH`, not on a protected ref, and sets no `cache: []`; 1 `CI_COMMIT_REF_PROTECTED` hit across 5 clones |
| GL-SEC-05 (component SHOULD) | **violated** | `gl-c-opentofu@62da55c/templates/module-release.yml:88-94,194`: the `rules` input defaults to `[{when: on_success}]` on a job that runs `oras login -p "$GITLAB_TOFU_OCI_REGISTRY_PASSWORD"` (`:185`) |
| GL-SEC-16 | **satisfied** | `gl-tbc-python/templates/gitlab-ci-python.yml:1571,1617` and agent draft `07`:31 use `$CI_COMMIT_REF_SLUG`; 0 `REF_NAME`/`BRANCH` keys in 5 clones |
| GL-SEC-15 | **satisfied** | 0 `unprotect: true` in 5 clones |
| GL-SEC-22 (pipe-to-shell MUST) | **satisfied** | 0 hits for the revised grep on 7 GitLab clones (2026-12-11) |
| GL-SEC-22 (checksum) | **violated** | `gl-c-opentofu@62da55c` downloads `oras` and `opa` with `wget ... -O` and no checksum: `templates/module-release.yml:176`, `provider-release.yml:182`, `publish-policy-bundle.yml:165,178`, `policy-enforcement.yml:247`; `module-release` (`:185`), `provider-release` (`:189`) and `publish-policy-bundle` (`:185`) then run `oras login -p "$GITLAB_TOFU_OCI_REGISTRY_PASSWORD"`, so those sites break the credential-job MUST |
| GL-SEC-02 | **satisfied (by design)** | `gl-c-opentofu/.gitlab/README.md.template:248-300` ships an `id_tokens` base job that the consumer fills in, working around the no-merge rule |
| GL-SEC-13 | **not applicable** | `gl-c-opentofu/templates/full-pipeline.yml:674-676` forwards `pipeline_variables: true` to a same-project child pipeline; the masked-forwarding hazard is multi-project |

## AI-agent failure modes

Ranked by measured frequency where a measurement exists (12 cold drafts in `ci-cross-platform/ci-agent-authoring-failures.md`, 6 of them GitLab), then by the dives' assertions.

| Rank | Class (mechanism) | Instances | Check that catches it |
|---|---|---|---|
| 1 | **Convenience default**: the agent writes the shortest thing that runs | `:latest` or a bare tag on 4 of 5 GitLab image refs (measured); untagged jobs; `curl \| sh`; `unprotect: true` to "fix" a miss | GL-SEC-18, 20, 22, 15 greps; the schema passes all of them |
| 2 | **Under-constrained trust**: the agent proves identity but not provenance | `aud: https://gitlab.com` for AWS (1 of 1 OIDC drafts, measured); a default-branch gate instead of a protected-ref, non-MR gate (same draft); `sub`-only policy; `StringEquals` with `*`; `job_project_id` as the pin; GitHub claim names (`job_workflow_ref`, `token.actions.githubusercontent.com`) | GL-SEC-01 reading check; GL-SEC-05 reading check; GL-SEC-03 IaC grep; `git ls-files -z '*.json' '*.tf' \| xargs -0 -r grep -n -E 'githubusercontent'` in a GitLab trust policy |
| 3 | **Masking taken as a boundary**: the agent assumes `[MASKED]` protects every form | `echo $SECRET \| base64` or `set -x` "for debugging"; `TOKEN: $PROD_TOKEN` on a trigger job | GL-SEC-09 grep; GL-SEC-13 grep and reading check |
| 4 | **Merge assumed**: map-merge habits from YAML anchors and `extends` | job `id_tokens` or `cache` expected to add to `default:` | `gitlab-ci-local --preview` (GL-SEC-02) |
| 5 | **GitHub transfer**: GitHub semantics carried over | `key: $CI_COMMIT_REF_NAME` (from `github.ref_name`); `restore-keys`/`hashFiles` in `.gitlab-ci.yml`; expecting a job-token push to start a pipeline (PAT habit) | GL-SEC-16 grep; `git ls-files -z '*.yml' '*.yaml' \| xargs -0 -r grep -n -E 'restore-keys\|hashFiles'`; GL-SEC-06 reading check |
| 6 | **Stale era**: removed or renamed facts recalled | `CI_JOB_JWT_V2` (asserted; 0 of 1 measured); "JWT job token default in 19.0"; Secrets Manager as free or Beta; `echo $CI_JOB_TOKEN \| base64` (safe for 30-character tokens only) | GL-SEC-01 grep; GL-SEC-08 grep; facts table |
| 7 | **Schema "ok" taken as proof** | treats `check-jsonschema` success as safety | it passed every wrong fixture except the missing `aud`; run the greps (owned by `GL-GATE`) |

## Open questions

### Needs an owner decision

1. **Image pin severity across platforms.** This document ships digest pins as SHOULD (GL-SEC-19) and `:latest` as MUST-NOT (GL-SEC-18). If the owner makes SHA pinning MUST for GitHub (`GHA-PIN`, gha-pin-or-lock), should GitLab digests be raised to MUST to match? The cost is that an updater becomes mandatory for any team that adopts the rule.
2. **A live GitLab test bed.** Five server-side claims cannot be settled locally:
   - the protected cache suffix;
   - masked forwarding to a downstream pipeline;
   - the default of `ci_allow_fork_pipelines_to_run_in_parent_project`;
   - the `sub` segment order with `ref_protected`;
   - the token exchange contract.

   Settling them needs either a gitlab.com test project (an account and a token) or a self-managed GitLab container with a registered runner. Approve one before wave 2 commissions them.
3. **Settings rules in the published rule.** GL-SEC-07, 10, 11, 14 and 21 apply to project, group or runner settings. They can be checked through the API but not from files. The proposal is to put them in `gitlab-ci-quality-reference/tokens-and-secrets.md` only, with a one-line pointer from the index. Confirm, or ask for them in the index.

### Deserves another research round

- **gl-tokens-oidc:** decode a real gitlab.com ID token with `ci_id_token_sub_claim_components` set to `["project_id","ref_type","ref","ref_protected"]` and record the exact `sub` string; then promote GL-SEC-04 to MUST. Also fetch the 19.7 token-exchange endpoint contract.
- **gl-cache-image-supply-chain:** what did the [494478](https://gitlab.com/gitlab-org/gitlab/-/issues/494478) fix ship? Read the security release notes for 18.7. Do self-managed S3 or GCS caches add per-project isolation beyond the key suffix?
- **gl-variables-secrets-forks:** on a live server, does `trigger:forward` or a `variables:` hand-off unmask a value downstream, and what is the fork-in-parent default per tier?
- **gl-protected-envs (deferred in the map):** protected environments and deployment approvals are GitLab's stronger deploy gate. Should GL-SEC-05 require a protected `environment:` for production rather than only a protected ref?
- **gl-pipeline-policies (deferred):** pipeline execution policies can force digests and block tool versions, such as the Tool Integrity block list for `aquasec/trivy:0.69.4`-`0.69.6`. Is there a rule for consumers whose jobs a policy overrides?
- **GCP attribute condition:** the CEL `attribute_condition` in the tokens dive's GCP template comes from Google's docs and was not verified against GitLab text. Confirm it with a real pool.

## Sub-artifacts

- [ci-gitlab-security/gl-tokens-oidc.md](ci-gitlab-security/gl-tokens-oidc.md): the job-token allowlist and push rules, JWT format (conflict 27), `id_tokens` declaration, claims 18.4-19.7, `sub` components, per-cloud trust templates, issue 548165 and a trust-policy simulation.
- [ci-gitlab-security/gl-variables-secrets-forks.md](ci-gitlab-security/gl-variables-secrets-forks.md): variable precedence, masking measured on a real runner 19.6.2, the pipeline-variable role, trigger forwarding, Secrets Manager (conflict 30) and fork MR pipelines.
- [ci-gitlab-security/gl-cache-image-supply-chain.md](ci-gitlab-security/gl-cache-image-supply-chain.md): protected cache separation, issue 494478, key design, digest pins (registry experiment), mirrors, runner selection, Runner 19.x changes and tool downloads.
- [ci-gitlab-security/scratch/](ci-gitlab-security/scratch/): planted wrong and right fixtures, schema and gitlab-ci-local runs, masking traces, `gitlab-runner lint` logs and the trust-policy evaluator output.

## Key sources

| URL | Why |
|---|---|
| https://docs.gitlab.com/ci/jobs/ci_job_token/ | allowlist, push rules, JWT format, "no milestone" |
| https://docs.gitlab.com/ci/secrets/id_token_authentication/ | claims, lifetime, `sub` components, path-reuse guard |
| https://docs.gitlab.com/ci/cloud_services/ | ID-based `sub`, `ref_protected:false` for cross-project MRs, `job_project_id` warning |
| https://docs.gitlab.com/ci/cloud_services/aws/ | per-offering AWS condition keys; `aud` guidance |
| https://docs.gitlab.com/ci/yaml/ | `id_tokens` (no merge), `cache:unprotect`, `cache:key`, `trigger:forward`, `pull_policy` |
| https://gitlab.com/gitlab-org/gitlab/-/issues/548165 | fork MR `sub` vulnerability and fix |
| https://docs.gitlab.com/ci/variables/ | precedence, masking limits, pipeline-variable role |
| https://docs.gitlab.com/ci/secrets/ | "Masking is a best-effort safety net, not a security boundary" |
| https://docs.gitlab.com/ci/pipelines/downstream_pipelines/ | masked values lose masking downstream |
| https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/ | fork pipelines in the parent project |
| https://docs.gitlab.com/ci/secrets/secrets_manager/ | Secrets Manager tier, limits, runner |
| https://docs.gitlab.com/ci/caching/ | protected suffix rules, cache limits |
| https://gitlab.com/gitlab-org/gitlab/-/issues/494478 | cache poisoning to the Owner's `CI_JOB_TOKEN` |
| https://docs.gitlab.com/ci/pipeline_security/ | digests, no variables in image refs, checksums |
| https://docs.gitlab.com/runner/security/ | `if-not-present` risk, credential-helper allowlist, protected runners |

## Revision log

2026-12-11. Inputs: [refute-facts.md](ci-gitlab-security/refute-facts.md) and [refute-checks.md](ci-gitlab-security/refute-checks.md). Every changed grep was re-run on planted WRONG and RIGHT fixtures (the refuter's `scratch/refute-checks/` files plus extended twins in a session scratchpad) and on the 7 GitLab exemplar clones. No rule ID was renumbered or retired.

### FACT refutations

1. **Issue 494478 dates: accepted.** The GitLab API re-read gives `closed_at 2026-01-05`, `updated_at 2026-04-30`, milestone 18.7. Changed: the Dated facts row now says closed 2026-01-05, last updated 2026-04-30.
2. **GL-SEC-08 "about 1,000 characters": accepted.** The job token page gives about 800 (JWT) and about 30 (legacy). Changed: the rule says about 800 as of 2026-12 and marks 1,000 as this document's headroom; the rationale quotes both page figures.
3. **`CI_JOB_JWT*` removal citation: accepted.** Fetched the deprecations page: the entry "Old versions of JSON web tokens are deprecated" names `CI_JOB_JWT`, `CI_JOB_JWT_V1` and `CI_JOB_JWT_V2`, removal milestone 17.0. Changed: the GL-SEC-01 rationale and the Dated facts row cite that page; the AWS page stays as the `_V2` source.
4. **Trivy "repointed" wording: accepted.** Changed: the GL-SEC-18 rationale and the Dated facts row (renamed "Trivy incident") now say the Action tags were force-pushed, a trojanized `0.69.4` binary was published, and the block list covers image tags `0.69.4`-`0.69.6`. "Tags are mutable" now rests on the force-push.
5. **Cache limits row: accepted.** Changed: "removed when not updated for 14 days" replaces "expire after 14 days unused"; the YAML reference URL is added for `key:files` up to 10.
6. **GL-SEC-03 `ref_type`/`ref` as AWS condition keys: accepted.** Changed: GL-SEC-03 requires each item as a condition key where the cloud exposes one, otherwise inside an exact `sub` (GL-SEC-04), and names the four AWS GitLab.com keys. Verdict 3 and the AWS Dated facts row say the same; "and others" is removed from that row.
7. **"18.7 `ref_protected`" in the claims row: accepted.** Changed: the row says 18.7 lets `sub` include `ref_protected` and environment fields, and the claim itself has no version note.

### Verification refutations

8. **GL-SEC-22 grep misses `$(curl`, `<(curl` and `sudo -E bash`: accepted.** The refuter's suggested bare `[$][(]curl` branch was tried first: it went red on 5 opentofu test lines that only capture API output (`result=$(curl ...)`). Changed: the grep matches substitution only after `sh`, `bash`, `zsh`, `dash`, `source`, `.` or `eval`, and allows `sudo` flags. Observed red on 6 wrong forms and green on the RIGHT file and on all 7 clones.
9. **GL-SEC-22 MUST broken by the OpenTofu component; Applied row wrong: accepted.** Confirmed 5 unchecked `wget -O` sites; 3 of those jobs then run `oras login` with a password. Changed: the pipe-to-shell ban stays MUST everywhere; the checksum requirement is MUST in credential-holding jobs and SHOULD elsewhere. The Applied row is split into "pipe-to-shell satisfied" and "checksum violated" with file:line.
10. **GL-SEC-09 false positives (`--location`, `node`, `--fail-with-body`): accepted.** Changed: the command words are anchored, and a pipeline that ends in `curl` or `wget` is dropped. Observed green on the refuter's RIGHT file; the exemplar hits fell from 11 to 6, all reading-check passes.
11. **GL-SEC-09 against GL-SEC-08 (`base64` on a token): accepted.** Changed: GL-SEC-09 now bans secrets reaching stdout or the log, and states that a transform piped into a request or a file is allowed.
12. **GL-SEC-08 grep (`--wrap=0` flagged; multi-pipe and here-string missed): accepted.** Changed: the grep lists `base64` lines that mention `TOKEN`, then drops `-w0`, `-w 0`, `--wrap=0` and `| tr -d`. Observed red on 3 wrong forms and green on 3 right forms.
13. **GL-SEC-18 grep (registry port counted as a tag; bare `services:` items missed) and MUST broken by test fixtures: accepted.** Changed: the tag test needs a numeric tag at the end of the value with no `/` after it. Both greps exclude `tests/**`, and the rule exempts credential-free test fixtures; release helpers stay in scope. A `services:` reading check is added. Observed red on the port, bare, `name: redis` and `:latest` lines, and green on the digest, port-plus-tag and input forms.
14. **GL-SEC-20 per-file check hides untagged jobs: accepted.** Changed: the verification is now a per-job PyYAML script run through `uv`. It tolerates `!reference` and reads `.gitlab/ci/*.yml`. Observed red on `job1` and `job3` beside a tagged `job2`, and green on a `default: tags:` file. The rule is scoped to project pipelines; component templates are out of scope.
15. **GL-SEC-11 bare `KEY` false positive: accepted.** Changed: the name set is `TOKEN|SECRET|PASSWORD|API_KEY|PRIVATE_KEY|SECRET_KEY|ACCESS_KEY`, and the rule says to read each hit. Observed: `CACHE_KEY` no longer matches, and the WRONG lines still do.
16. **GL-SEC-05 has no component carve-out: accepted.** Confirmed `module-release.yml:88-94,194` and `oras login` at `:185`. Changed: the rule is MUST for project pipelines. For components it is a SHOULD: default the `rules` input to the protected, non-MR gate and document that default. It ships as SHOULD because no GitLab page prescribes it. A component reading check and an Applied "violated" row are added.
17. **Side note, not a refutation: the GL-SEC-03 first grep misses `"${var.host}:sub"`.** Changed: a `[}]:sub` branch was added. Observed red on `w3/p.tf`.

### Left unverified (from both refuters, no rule change)

The deprecations banner text, "composite-identity service accounts", the cross-project push permission, EC2 Fargate 0.5.1, and the measured claims could not be re-checked without a live server. GL-SEC-02, 04, 07, 10, 12, 13, 14, 17 and 21 rely on listing greps, API calls or reading checks with no local red/green. The open question on a live GitLab test bed stays as it is.
