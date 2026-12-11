---
title: GitLab CI/CD recent shifts (17.6 to 19.7) and the old advice they invalidate
corpus: gitlab-recent-shifts
agent: gitlab-recent-shifts scout
model: sonnet
date_researched: 2026-12-11
sources_count: 24
---

Newest release seen in the docs: 19.7 (docs carry 19.7 notes; Runner changelog top entry v19.6.2, 2026-12-02). All "as of 2026-12". Page fetches went through a summarizer; claims below are what the pages said, verify exact wording before quoting in a rule.

## What was surveyed

See Sources table. The about.gitlab.com release posts redirect to docs.gitlab.com/releases/ (301), so version history notes on the feature docs pages and the breaking-changes feed were used instead. The deprecations index page has no entries inline; the RSS feed was used.

## Candidate topics

Coverage column: "no" unless noted. Priority is for the project shape (reusable components + Functions + authoring, agent-loaded rules).

| slug | topic (question) | why it matters | source | covered? | priority |
|---|---|---|---|---|---|
| functions-name-maturity | What is "CI/CD Steps" called now, and is it safe to recommend? | Renamed GitLab Functions; still **Experiment**, "subject to breaking changes". `step:`->`func:`, `step.yml`->`func.yml`, `${{ step_dir }}`->`${{ func_dir }}`, `${{ job.X }}`->`${{ vars.X }}`. Rename version/date not stated on the page. Old blog advice is wrong on every keyword | [functions](https://docs.gitlab.com/ci/functions/), [steps notice](https://docs.gitlab.com/ci/steps/) | no | high |
| functions-run-keyword | How does `run:` replace `script:`, and what can't be combined? | `run` is introduced 17.3 (flag removed 17.5, needs Runner 17.1+). A job with `run` cannot use `script`, `before_script`, `after_script`. Step names alnum/underscore, no leading digit | [functions](https://docs.gitlab.com/ci/functions/), [yaml](https://docs.gitlab.com/ci/yaml/) | no | high |
| functions-reference-sources | Where may a function be loaded from (OCI, filesystem, Git)? | OCI registry refs recommended, introduced Runner 18.9; Git-repo refs deprecated, removal "future release". Pinning story changes | [functions](https://docs.gitlab.com/ci/functions/) | no | high |
| functions-expression-contexts | `$[[ ]]` vs `${{ }}`: when is each evaluated? | `$[[ ]]` at pipeline creation, `${{ }}` at step execution; mixing them up is the top authoring bug. Contexts: env, vars, inputs, steps.X.outputs, func_dir, work_dir | [functions](https://docs.gitlab.com/ci/functions/) | no | high |
| functions-env-precedence-outputs | How do step env/outputs/exports flow and which env wins? | Precedence: func.yml env > step env > exported by earlier step > runner > OS. Outputs only available after producing step finishes | [functions](https://docs.gitlab.com/ci/functions/) | no | medium |
| inputs-evolution | Which input features exist now and from which version? | GA 17.0; pipeline-level inputs 17.11; `posix_escape` 18.6; `rules` 18.7; external input files GA 18.9; array index 18.11; array+options 19.0; `split` 19.2; `default()` GA 19.7. Pre-2025 advice says "no types beyond string/number/boolean/array, no rules" | [inputs](https://docs.gitlab.com/ci/inputs/) | no | high |
| inputs-vs-variables | When use inputs, when variables? | Inputs validated at creation, fixed for run, file-scoped; variables mutable. GitLab recommends inputs over pipeline variables since 17.7. Auto-triggered pipelines cannot prompt, so defaults are mandatory | [inputs](https://docs.gitlab.com/ci/inputs/), [variables](https://docs.gitlab.com/ci/variables/) | no | high |
| inputs-injection-escaping | Is `posix_escape` a security control? | Docs say best effort, not a control; use `type`/`regex`/`options` for untrusted input. `expand_vars` must run before `posix_escape`; max 3 chained functions | [inputs](https://docs.gitlab.com/ci/inputs/) | partial (shell-quality covers shell side) | high |
| inputs-limits-gotchas | What limits and quoting traps bite input users? | 20 inputs per pipeline, 1 MB string, 1 KB interpolation block; unquoted input in `rules:if` is a syntax error; `!reference` as input value breaks | [inputs](https://docs.gitlab.com/ci/inputs/) | no | medium |
| component-context | Does `spec:component` replace hardcoded versions/SHAs? | `$[[ component.name/sha/version/reference ]]`; beta 18.6, GA 18.7. Lets a component pin its own image to its release | [components](https://docs.gitlab.com/ci/components/) | no | high |
| component-version-pinning | Which version reference should consumers use: SHA, tag, `~latest`, `1.2`? | Priority SHA > tag > branch > `~latest`/partial (catalog only). Pre-releases excluded from partial; docs warn against `~latest` in production | [components](https://docs.gitlab.com/ci/components/) | no | high |
| component-publish-rules | What must be true for a component release to publish? | Catalog toggle (Owner), description, root README, >=1 component in `templates/` at the tag, semver tag, `release:` keyword in a job (not Releases API). Limit 100 components (30 before 18.5), spec <=256 KiB (19.7). Empty `spec:inputs` breaks release | [components](https://docs.gitlab.com/ci/components/) | no | high |
| component-test-before-release | How is a component tested before the tag publishes it? | Include it at `$CI_COMMIT_SHA` in the project's own pipeline, assert via API; run tests in the tag pipeline before the release job | [components](https://docs.gitlab.com/ci/components/) | no | high |
| component-merge-collisions | Why do component jobs collide with consumer jobs? | Components merge into pipeline config; job names and `extends` collide. `spec:include` not allowed in components | [components](https://docs.gitlab.com/ci/components/) | no | medium |
| catalog-trust-analytics | What do verified badges, analytics and usage details tell a consumer? | Verified creators (16.11 .com, 18.1 self-managed); analytics 18.9; usage details 19.0 (Premium+). Counts = unique projects/30 days | [components](https://docs.gitlab.com/ci/components/) | no | low |
| include-merge-order | What wins when includes and main file set the same key? | Later include wins, main file last; maps deep-merge, arrays (`script`, `rules`) replace wholesale; max 150 nested includes; same file included twice = last wins | [includes](https://docs.gitlab.com/ci/yaml/includes/) | no | high |
| include-integrity-cache | How to pin and speed up remote includes? | `include:integrity` introduced 17.9 (hash check of remote file); `include:cache` experiment 18.9, GA 19.0 | [yaml](https://docs.gitlab.com/ci/yaml/) | no | medium |
| job-token-allowlist-push | What may `CI_JOB_TOKEN` reach and push? | Allowlist defaults to project itself; groups cover subgroups; limits 200+200. Push off by default (GA 18.4); cross-project push GA 19.1 needs 5 conditions. Pushes do not trigger pipelines (semantic-release trap). Job tokens cannot auth GraphQL | [job token](https://docs.gitlab.com/ci/jobs/ci_job_token/) | no | high |
| job-token-jwt-format | Does the JWT job token break scripts? | ~800 chars vs ~30; new top-level groups since 17.10 get JWT; legacy planned for removal, no milestone (the 19.0 deprecation entry is "JWT standard"). Breaks length-limited fields, regexes without `.`, `base64` without `-w0`, old Git over SSH hosts | [job token](https://docs.gitlab.com/ci/jobs/ci_job_token/), [breaking changes](https://docs.gitlab.com/releases/breaking-changes.xml) | no | high |
| job-token-registry-regression | Can `CI_JOB_TOKEN` still pull images from other projects? | 18.11.0-18.11.1 regression: "denied: requested access" for internal/public projects; fixed 18.11.2. Pin allowlist, do not assume public = open | [gitlab 18 changes](https://docs.gitlab.com/update/versions/gitlab_18_changes/) | no | medium |
| id-token-claims-exchange | What does an ID token carry and how are audiences set? | New claims: `job_project_*` 18.4, `ref_protected`/`environment_protected` in `sub` 18.7, `job_source`/`job_config` 18.9, `source_project_*` 19.5, `target_audience` 19.7; ID token exchange GA 19.7. Default `aud` is instance domain; lifetime = job timeout or 5 min; `$CI_JOB_JWT*` removed in 17.0 | [id tokens](https://docs.gitlab.com/ci/secrets/id_token_authentication/), [yaml](https://docs.gitlab.com/ci/yaml/) | no | high |
| native-secrets-manager | Is there a first-party secrets store, and what are its limits? | GA 19.5 (OpenBao-backed, Premium/Ultimate, GitLab Credits); `secrets:gitlab_secrets_manager` needs Runner 19.0+; 10 KB value, 100/project, 500/group; secrets deleted on project transfer | [secrets manager](https://docs.gitlab.com/ci/secrets/secrets_manager/) | no | medium |
| pipeline-variable-restriction | Who may set pipeline variables, and what is the default? | `ci_pipeline_variables_minimum_override_role`: `no_one_allowed` default for new namespaces on .com (17.7), `maintainer` on self-managed. Applies to trigger jobs; downstream project governs. Bulk disable 18.4 | [variables](https://docs.gitlab.com/ci/variables/) | no | high |
| variable-precedence-masking | What is the true precedence order and what does masking guarantee? | Policy vars > manual job > pipeline > project > group > instance > dotenv > yml > predefined. Masking not a guarantee (min 8 chars, single line, modified output unmasked). Default visibility Masked since 18.3; expand-reference off by default 18.6 | [variables](https://docs.gitlab.com/ci/variables/) | partial (shell rules only) | high |
| variable-size-limits | What new size and count limits break big pipelines? | 19.6: 10 MiB total for API/trigger/UI variables, oversized now FAILS (was silently dropped); expansion 10 MiB per job; project/group variable limits 19.7 behind flags; 18.11: 1 MiB compiled per-job config; 19.6: 900 s rule-evaluation timeout | [gitlab 19 changes](https://docs.gitlab.com/update/versions/gitlab_19_changes/), [gitlab 18 changes](https://docs.gitlab.com/update/versions/gitlab_18_changes/) | no | medium |
| pipeline-execution-policies | How do PEPs inject/override jobs, and what breaks consumers? | `inject_ci` replaced by `inject_policy` (17.9); `variables_override` 18.1; dotenv no longer overrides policy vars when `allowed:false` (18.10); failed `.pipeline-policy-pre` skips all later jobs (default 18.10, GA 19.0); `enforce_on_child_pipelines` 19.5 | [PEP](https://docs.gitlab.com/user/application_security/policies/pipeline_execution_policies/) | no | medium |
| cache-keys-protected | Do protected and unprotected branches share cache? | No by default: `-protected`/`-non_protected` suffix (tags follow tag protection); suffix for Maintainer+ added in 18.4.5. Up to 5 `fallback_keys`; `key:files` content-keyed. Disabling separation = poisoning risk | [caching](https://docs.gitlab.com/ci/caching/) | no | high |
| cache-artifact-symlinks | Do cache/artifact paths follow symlinks? | Runner 18.1: symlinks no longer followed in cache/artifacts; breaks builds that cache via symlink | [yaml](https://docs.gitlab.com/ci/yaml/) | no | medium |
| rules-vs-only-except | Is `only/except` still usable? | Deprecated, still works, no removal date; also deprecated: global `image/services/cache/before_script/after_script` (use `default:`), job `pages` name + `publish` keyword. `rules:exists:regexp`/`changes:regexp` 19.2; `rules:exists` limit 50,000 (17.7) | [deprecated keywords](https://docs.gitlab.com/ci/yaml/deprecated_keywords/), [yaml](https://docs.gitlab.com/ci/yaml/) | no | medium |
| retry-when-deprecations | Which `retry:when` reasons are going away? | `stuck_or_timeout_failure`, `job_execution_timeout` deprecated 19.1, removal 20.0 | [breaking changes](https://docs.gitlab.com/releases/breaking-changes.xml), [yaml](https://docs.gitlab.com/ci/yaml/) | no | medium |
| default-timeout-manual-confirm | Which small keywords changed recently? | `default:timeout` 19.6 (flag, off); `manual_confirmation` 17.1 (+ env stop jobs 18.3); `trigger:strategy:mirror` 18.2; `trigger:inputs` 17.11; `needs:pipeline:job:optional` 19.5; `parallel:matrix` aliases 19.7 (flag) | [yaml](https://docs.gitlab.com/ci/yaml/) | no | low |
| pages-keyword | How is Pages deployed now? | Job named `pages` + job-level `publish` deprecated; use `pages:` keyword with `pages.publish` (17.9), auto-appended to artifacts:paths (17.10); `path_prefix` GA 17.9; `expire_in` 17.4 | [deprecated keywords](https://docs.gitlab.com/ci/yaml/deprecated_keywords/), [yaml](https://docs.gitlab.com/ci/yaml/) | partial (github-presence is GitHub only) | low |
| runner-security-changes | Which Runner upgrades change job behavior? | 19.4: job-supplied Docker credential helpers must be allowlisted; 19.5: platform mismatch fails container create; 19.6.1: `allowed_users` applied to services; 19.6.2: cache archive path confinement, 8 MiB input-expression cap; 19.3: step `when` defaults `on_success`; FastZip default 19.4 | [runner changelog](https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/CHANGELOG.md) | no | medium |
| docker-machine-removal | Is `docker+machine` still viable? | Docker Machine executor deprecated, removal as supported feature in 20.0 (announced 2024-10-17). Hosted Linux runners still described as `docker+machine`. Self-hosted autoscaling should move to fleeting/autoscaler | [breaking changes](https://docs.gitlab.com/releases/breaking-changes.xml), [hosted linux](https://docs.gitlab.com/ci/runners/hosted_runners/linux/) | no | medium |
| hosted-runner-defaults | What does an untagged job run on? | `small` amd64 (2 vCPU/8 GB); default image `ruby:3.1` if none set; sizes via `saas-linux-<size>-<arch>`; large+ Premium; arm64 DinD MTU issue. Always set `image` and tags | [hosted linux](https://docs.gitlab.com/ci/runners/hosted_runners/linux/) | no | medium |
| dependency-proxy-auth | How to avoid Docker Hub rate limits and auth failures? | `CI_DEPENDENCY_PROXY_*` auto-auth; 15 min token; Docker Hub creds 17.10; RW scopes GA 18.0. Include port in explicit paths | [dependency proxy](https://docs.gitlab.com/user/packages/dependency_proxy/) | no | low |
| removed-templates | Which bundled templates/jobs are gone? | Terraform templates (18.0), License Scanning templates (17.0), CodeClimate Code Quality delayed, SAST end-of-support jobs removed 18.0, `heroku/builder:22` | [breaking changes](https://docs.gitlab.com/releases/breaking-changes.xml) | no | low |
| removed-api-fields | Which API/GraphQL fields do scripts lose? | `previousStageJobs` (20.0), `ciJobTokenScopeAddProject` mutation, `direction` arg of `ciJobTokenScopeRemoveProject` (18.0), `dependencyProxyTotalSizeInBytes` | [breaking changes](https://docs.gitlab.com/releases/breaking-changes.xml) | no | low |
| pipeline-zero-downtime-limits | What upgrade-time pipeline failures exist on self-managed? | 18.0 `ci_only_one_persistent_ref_creation` flag; 18.7 CI jobs metadata migration (old jobs may not be retryable) | [gitlab 18 changes](https://docs.gitlab.com/update/versions/gitlab_18_changes/) | no | low |
| shell-executor-removals | Which executors/shells vanished? | Windows CMD removal 17.0; FF removals (19.3: `FF_USE_NEW_BASH_EVAL_STRATEGY` etc); FF_USE_FASTZIP removal moved to 19.9 | [breaking changes](https://docs.gitlab.com/releases/breaking-changes.xml), [runner changelog](https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/CHANGELOG.md) | no | low |

## Surprises

- Functions is STILL Experiment in 2026-12 despite the rename and OCI registry refs (Runner 18.9). Rule text must tell agents not to recommend it for production without that caveat. The rename has no stated version/date on the docs pages.
- `run:` keyword dates to 17.3 (flag removed 17.5), earlier than "Steps" blog advice suggests, and the Git-repo function reference is already deprecated.
- Job token JWT is NOT mandatory in 19.0; the docs say "planned to become default", no milestone. The 19.0 breaking-change feed entry exists but the docs state no hard date.
- Oversized pipeline variables used to be silently dropped; since 19.6 the pipeline fails.
- Native secrets manager is GA (19.5), contradicting "use Vault/external only".
- `only/except` still has no removal date.
- Release posts at about.gitlab.com redirect to the docs; the breaking-changes feed lists items with dates up to 2026-07 and removals targeting 20.0.
- `include:integrity` exists since 17.9; ID token exchange and `target_audience` are 19.6/19.7.

## Sources

| URL | what | date/era |
|---|---|---|
| https://docs.gitlab.com/update/deprecations/ | deprecations index (no inline entries) | 2026-12 |
| https://docs.gitlab.com/releases/breaking-changes.xml | breaking-change feed, read 0-300000 chars | 2026-12 |
| https://docs.gitlab.com/update/versions/gitlab_19_changes/ | 19.x upgrade notes | 19.0-19.7 |
| https://docs.gitlab.com/update/versions/gitlab_18_changes/ | 18.x upgrade notes | 18.0-18.11 |
| https://docs.gitlab.com/releases/ | release posts redirect target | 2026-12 |
| https://docs.gitlab.com/ci/functions/ | GitLab Functions | 2026-12 |
| https://docs.gitlab.com/ci/steps/ | rename notice | 2026-12 |
| https://docs.gitlab.com/ci/inputs/ | inputs + version history | 17.0-19.7 |
| https://docs.gitlab.com/ci/components/ | components + catalog | 16.11-19.7 |
| https://docs.gitlab.com/ci/yaml/ | keyword reference (0-~300000 chars) | 2026-12 |
| https://docs.gitlab.com/ci/yaml/includes/ | include behavior | 2026-12 |
| https://docs.gitlab.com/ci/yaml/deprecated_keywords/ | deprecated keywords | 2026-12 |
| https://docs.gitlab.com/ci/jobs/ci_job_token/ | job token | 17.0-19.4 |
| https://docs.gitlab.com/ci/secrets/id_token_authentication/ | ID tokens | 17.3-19.7 |
| https://docs.gitlab.com/ci/secrets/secrets_manager/ | secrets manager | 18.3-19.7 |
| https://docs.gitlab.com/user/application_security/policies/pipeline_execution_policies/ | PEP | 17.2-19.7 |
| https://docs.gitlab.com/ci/variables/ | variables | 17.1-19.7 |
| https://docs.gitlab.com/ci/caching/ | cache | 18.4 |
| https://docs.gitlab.com/ci/runners/hosted_runners/linux/ | hosted runners | 2026-12 |
| https://docs.gitlab.com/user/packages/dependency_proxy/ | dependency proxy | 17.0-18.0 |
| https://docs.gitlab.com/runner/ | runner overview (no change list) | 2026-12 |
| https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/CHANGELOG.md | runner changelog, first 100000 chars only (19.2-19.6) | to 2026-12-02 |
| https://docs.gitlab.com/ci/components/#test-a-component | component testing/release | 2026-12 |
| https://docs.gitlab.com/update/removals/ | 404 (not usable) | n/a |

Gaps: Runner 17.6-19.1 changelog not read; Docker Machine/autoscaler specifics and Duo CI features not verified; runner 18.0 breaking items only via feed.
