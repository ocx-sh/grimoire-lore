---
title: GitLab CI variables, masking, secrets and fork merge requests (as of 2026-12)
topic: gl-variables-secrets-forks (topic-map slugs gl-variables, gl-secrets-delivery, gl-fork-mr)
agent: gl-variables-secrets-forks
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 12
scope: >
  What a GitLab pipeline may assume about variables, masking, secrets delivery and fork MR
  pipelines on GitLab 19.x (docs fetched 2026-12-11); settles scout conflict 30 (Secrets Manager).
  Not covered: input typing (see gl-inputs-contract), shell quoting inside script (rules/shell-quality.md),
  CI run identity/trace context (rules/telemetry-quality.md), GitHub twin (gha-privileged-triggers).
---

# GitLab CI variables, masking, secrets and fork MRs

## Table of contents
1. Summary
2. Findings (1 precedence, 2 masking, 3 protected/hidden/file, 4 pipeline-variable role, 5 forwarding to downstream, 6 after_script, 7 secret delivery, 8 Secrets Manager (conflict 30), 9 fork MRs, 10 size limits, 11 local experiment)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary
- Masking is a log filter, not a boundary: the runner masks the exact string only; base64, `rev`, split, per-character and hex forms leaked in a real runner 19.6.2 (finding 11).
- Anything a job can read, a malicious MR to `.gitlab-ci.yml` can print, masked or protected; review before run is the control ([variables](https://docs.gitlab.com/ci/variables/)).
- Keep `ci_pipeline_variables_minimum_override_role` at `no_one_allowed`; it is the default only for new projects in new namespaces on GitLab.com, and `maintainer` on Self-Managed/Dedicated, so set it explicitly.
- Pipeline variables share the permission scope of secrets; pass parameters via `spec:inputs`, not variables ([pipeline_security](https://docs.gitlab.com/ci/pipeline_security/), [downstream](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)).
- Mark deploy credentials Protected and scope them to an environment; protected variables are absent on unprotected refs and in fork MR pipelines.
- Never forward masked values by interpolation into trigger jobs: the downstream sees them unmasked (confirmed by simulation, finding 5/11).
- Set `inherit: variables: false` on trigger jobs (or an explicit list) and leave `trigger:forward:pipeline_variables` at its default `false`.
- Secrets are not in variable precedence; they are fetched by the runner at job time and only for jobs that request them.
- Prefer, in order: OIDC `id_tokens` + cloud/Vault federation (no stored secret) > external provider via `secrets:` > GitLab Secrets Manager (Premium/Ultimate, paid credits, runner 19.0+) > Protected+Masked+hidden file-type variable.
- Secrets Manager: GA 19.5 (blog 2026-10-15), Premium/Ultimate, billed in GitLab Credits (1/secret/month, 1 per 2,500 reads), runner >=19.0, 100 secrets/project, 500/group, 10 KB value.
- Fork MR pipelines run in the fork by default with the fork's variables; "Run pipeline" in the parent runs fork-branch CI config with parent variables: read the diff first.
- Disable parent-project fork pipelines with `ci_allow_fork_pipelines_to_run_in_parent_project=false` when the project does not need them.
- File-type vars are the safest shape for multi-line secrets, but cannot be defined in `.gitlab-ci.yml`; on the shell executor the file was world-readable (0644) in this test.
- Variables exported in `before_script` or `script` are empty in `after_script`; UI/project/group variables remain available.
- From 19.6 oversized pipeline variables fail pipeline creation instead of being dropped (10 MiB total).
- UI variables are not expanded by default since 18.6; set `variables:expand` deliberately in YAML.

## Findings

### 1. Precedence (as of 2026-12)
Highest to lowest per [variables](https://docs.gitlab.com/ci/variables/): policy variables; manual job variables; pipeline variables (run form, schedules, API/trigger, push options, upstream pipeline); project; group (closest subgroup wins); instance; dotenv from `dependencies`/`needs`; `.gitlab-ci.yml` (`rules:variables`, job, `workflow:rules:variables`, top-level); deployment; predefined. Secrets and inputs are outside this order: "secrets are fetched by the runner at job time, and inputs are replaced when the pipeline is created". Consequence: anyone allowed to set a pipeline variable overrides project-level and YAML values.

### 2. Masking is best effort
Requirements: single line, no spaces, >=8 chars, not equal to a variable name; with expansion on, only `_ : @ - + . ~ = /` are allowed non-alphanumerics ([variables](https://docs.gitlab.com/ci/variables/)). Docs: "Masking a CI/CD variable is not a guaranteed way to prevent malicious users from accessing variable values"; external secrets page: "Masking is a best-effort safety net, not a security boundary", exact string only, `CI_DEBUG_TRACE`/`CI_DEBUG_SERVICES` can reveal values ([secrets](https://docs.gitlab.com/ci/secrets/)). Measured behaviour: finding 11.

### 3. Protected, hidden, file
- Protected: only pipelines on protected branches/tags; MR and merged-results pipelines may optionally get them; fork MR pipelines cannot ([variables](https://docs.gitlab.com/ci/variables/), [MR pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)).
- Hidden ("Masked and hidden"): settable only at creation, never revealable again; instance level introduced 19.0.
- File type: env var holds a path; cannot be declared in `.gitlab-ci.yml` (write the value to a file in the script instead).
- Expansion: UI variables not expanded by default since 18.6; `variables:expand: false` in YAML (not allowed in `rules:variables`/`workflow:rules:variables`) ([yaml](https://docs.gitlab.com/ci/yaml/)). Docs recommend turning expansion off for masked variables.

### 4. Who may set pipeline variables
`ci_pipeline_variables_minimum_override_role`: `no_one_allowed | owner | maintainer | developer`. `no_one_allowed` is the default "for new projects in new namespaces on GitLab.com"; `maintainer` is the default on Self-Managed/Dedicated; once `owner`/`no_one_allowed`, only Owners can change it; below-minimum users get "Insufficient permissions to set pipeline variables"; project/group variables unaffected ([variables](https://docs.gitlab.com/ci/variables/)). The page says pipeline variables "share the same permission scope as sensitive secrets" ([pipeline_security](https://docs.gitlab.com/ci/pipeline_security/)). Wrong: relying on the Self-Managed default. Right: set via projects API/settings explicitly, then verify.

### 5. Trigger jobs and forwarding
- Default `variables` reach downstream pipelines because "all jobs ... including trigger jobs, inherit" them; stop with `inherit: variables: false` or a list ([downstream](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)).
- `trigger:forward`: `yaml_variables` default `true`, `pipeline_variables` default `false`; forwarded values have trigger-variable (highest) precedence ([yaml](https://docs.gitlab.com/ci/yaml/)).
- "Do not use this method to pass masked variables to a multi-project pipeline": masking configuration is not passed, so the value "could be unmasked in job logs in the downstream project" ([downstream](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)). Simulated in finding 11 (job 2).
```yaml
# wrong: re-assigning a masked secret into the trigger job
deploy-downstream:
  variables:
    TOKEN: $PROD_TOKEN          # downstream log may show it unmasked
  trigger: { project: grp/other }
# right: no variable hand-off; downstream fetches its own secret, parameters via inputs
deploy-downstream:
  inherit: { variables: false }
  trigger:
    project: grp/other
    forward: { pipeline_variables: false }
```

### 6. after_script
`after_script` runs in a separate shell; exports from `before_script`/`script` are lost; YAML/project/group/instance variables stay ([variables](https://docs.gitlab.com/ci/variables/)). Measured: `EXPORTED=[]` in after_script while `MASKED=[[MASKED]]` (job 4). Pass state via files or dotenv artifacts.

### 7. Secret delivery
Secrets "must be explicitly requested by a job" (unlike variables, always present); providers: Vault, GCP Secret Manager, Azure Key Vault, AWS Secrets Manager, all via ID tokens; other OIDC providers by hand ([secrets](https://docs.gitlab.com/ci/secrets/)). `secrets:file` defaults `true` (value in a file, variable holds path) ([yaml](https://docs.gitlab.com/ci/yaml/)). Pipeline-security page: "Sensitive data should be stored in a secrets management solution". Variables remain acceptable for low-value or non-secret configuration; a CI variable is exposed by any job in scope.

### 8. Secrets Manager (conflict 30, settled)
Both scouts partly right. [Docs](https://docs.gitlab.com/ci/secrets/secrets_manager/): Premium and Ultimate; GitLab.com and Self-Managed (Dedicated: OpenBao upgrades in weekly window; [blog](https://about.gitlab.com/blog/secrets-manager-ga/) says Dedicated "coming soon"); GA in 19.5; history 18.3 (flags), 19.0 public beta, 19.3 limited availability on GitLab.com (source of the "Limited availability" snippet, now stale). Billing: "consumes GitLab Credits"; blog (2026-10-15): paid add-on, 1 credit per secret per month, 1 credit per 2,500 reads; 30-day or 500-credit trial. Runner: 19.0+ for project and group secrets. Limits: 100 secrets/project, 500/group (subgroups not counted), name <=255 chars `[A-Za-z0-9_]` immutable, value <=10 KB, description <=200, rotation reminder >=7 days. Syntax: `secrets: KUBE_CA_PEM: gitlab_secrets_manager: { name: kube_cert }`, file by default, `file: false` for env var, group secrets via `source: group/<path>`; forks of projects in other groups cannot read group secrets. Permissions: maintainers read-metadata/create/update (19.4+), developers read-metadata/create (19.5+), create and update separate scopes (19.7), values never viewable. Self-managed 19.6: restricted `secrets_manager` OpenBao policy needs rake task `gitlab:secrets_management:openbao:secrets_manager_policy:update` ([19 changes](https://docs.gitlab.com/update/versions/gitlab_19_changes/)). Gaps (blog): rotation manual, dynamic credentials not yet, CI-variable migration workflow in development. Decision: not a default for open-source or Free-tier consumers; a per-secret cost exists.

### 9. Fork merge requests
- Default: fork MR pipeline runs in the fork, with the fork's CI config and variables; external contributors cannot create pipelines in the parent ([MR pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)).
- A parent member can run it in the parent: uses the fork branch's `.gitlab-ci.yml`, parent settings, resources and variables, with the triggerer's permissions. Docs: "Fork merge requests can contain malicious code that tries to steal secrets in the parent project." UI shows a warning; the API and `/rebase` quick action show none. Protected variables and runners are not available to MR pipelines from forks.
- Disable with project API `ci_allow_fork_pipelines_to_run_in_parent_project`; existing pipelines keep running.
- Useful guards: `CI_MERGE_REQUEST_SOURCE_PROJECT_PATH` (differs from `CI_PROJECT_PATH` for forks), `CI_MERGE_REQUEST_SOURCE_BRANCH_PROTECTED`, `CI_COMMIT_REF_PROTECTED` ([predefined](https://docs.gitlab.com/ci/variables/predefined_variables/)). Runners: restrict to protected refs, and keep fork/parent runner settings consistent ([runners](https://docs.gitlab.com/ci/runners/configure_runners/)).
```yaml
# right: secret-bearing job never runs for MR source from another project
deploy:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: never
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
```

### 10. Size limits
GitLab.com: 8,000 variables/project, 30,000/group, 128 KiB value, 1 MiB file value, 1,200 pipeline variables; 10 MiB total pipeline variables and expansion cap; existing data over a limit works until edited ([variables](https://docs.gitlab.com/ci/variables/)). From 19.6.0 oversize no longer drops silently: "Failed to build pipeline variables: total size exceeds the limit of 10 MiB" and "expanded variables exceed the limit of 10 MiB at variable <name>"; GitLab recommends not disabling the checks ([19 changes](https://docs.gitlab.com/update/versions/gitlab_19_changes/)). Also: rule evaluation timeout 900 s (19.6).

### 11. Local experiment
Environment: `gitlab/gitlab-runner:latest` = runner 19.6.2 (rev ea3e7b9e), shell executor, docker 29.10.0, driven by a fake coordinator (`fake_coordinator.py`, scratch dir `.agents/research/ci-gitlab-security/scratch/gl-variables-secrets-forks/`) serving jobs with `masked: true` variable `s3cr3tValue-ABCD1234`; traces in `trace-1..6.log`. gitlab-ci-local 4.78.0 (installed under `~/.cache/research-lang/ci-tools/glcl-npm`): `grep -i mask dist/index.js` finds no secret masking, so it was not used. Server-side behaviour (masking validity rules, trigger forwarding) is not exercised; job 2 only simulates the downstream view by sending `masked:false`.

| Form | Command | Trace |
|---|---|---|
| plain | `echo "$T"` | `[MASKED]` |
| env dump | `env \| grep MASKED` | `MASKED_TOKEN=[MASKED]` |
| in URL / JSON | `https://u:$T@h/x` | masked |
| `printf %q` | | masked |
| write+cat file | | masked |
| base64 | `echo "$T" \| base64` | `czNjcjN0VmFsdWUtQUJDRDEyMzQK` LEAK |
| rev | | `4321DCBA-eulaVt3rc3s` LEAK |
| split | `${T:0:6} ${T:6}` | `s3cr3t Value-ABCD1234` LEAK |
| per-char | `sed "s/./& /g"` | spaced LEAK |
| hex | `od -tx1` | LEAK |
| upper-case | `tr a-z A-Z` | LEAK |
| 7-char value | | masked (runner masks any length; the 8-char rule is server-side) |
| multi-line masked | | masked by runner |
| `CI_DEBUG_TRACE=true` | `set -x` trace | secret masked on 19.6.2, but docs still warn |
| file var | `cat "$CERT"` | content printed, mode `-rw-r--r--` root, path `.../builds/runnertok/0/x.tmp/CERT` |
| after_script | | `EXPORTED=[]`, `MASKED=[[MASKED]]` |
| unmasked sim | masked:false | `downstream sees: s3cr3tValue-ABCD1234` |

Conclusion: the runner defends against the literal string only; any transform leaks. Masking prevents accidents, not an attacker with job control.

## Normative guidance candidates
1. **Rule:** Set `ci_pipeline_variables_minimum_override_role` to `no_one_allowed` on every project and pass parameters via `spec:inputs`. *Why:* pipeline variables outrank project values and share secret scope; Self-Managed default is `maintainer`. *Verify:* `curl -H "PRIVATE-TOKEN: $T" $API/projects/$ID | grep ci_pipeline_variables_minimum_override_role` equals `no_one_allowed`; no `--form 'variables[...]'`/`trigger` variable passing: `git ls-files -z | xargs -0 -r grep -E 'variables\[|--form .variables'`.
2. **Rule:** Never `echo`, `cat`, `env`, `set -x` or log secrets, and never transform them in script. *Why:* masking leaks base64/rev/split/hex. *Verify:* `git ls-files -z '*.yml' | xargs -0 -r grep -E '(echo|printf|cat|env|printenv)[^#]*\$\{?[A-Z_]*(TOKEN|SECRET|PASSWORD|KEY)'` empty; also `grep -E 'CI_DEBUG_(TRACE|SERVICES)'` empty.
3. **Rule:** Every deploy/publish credential variable is Protected (plus environment-scoped); masked-and-hidden at creation; expansion off. *Why:* unprotected refs and forks must not see it. *Verify:* `GET /projects/:id/variables` shows `protected:true, masked:true, hidden:true, raw:true` for each; reading heuristic: any secret-bearing job has `rules` gated on `$CI_COMMIT_REF_PROTECTED == "true"`.
4. **Rule:** Never pass a masked value to a trigger job by `variables:` interpolation; add `inherit: variables: false` and keep `forward:pipeline_variables` false. *Why:* downstream loses masking and inherits defaults. *Verify:* `git ls-files -z '*.yml' | xargs -0 -r grep -nE -B6 'trigger:'` and check each trigger job has `inherit` and no `$`-secret in `variables`.
5. **Rule:** Secret delivery order: OIDC `id_tokens` federation; external provider `secrets:`; Secrets Manager when Premium/Ultimate and credit billing accepted; else Protected+hidden file variable. *Why:* secrets are requested per job, not ambient. *Verify:* `git ls-files -z '*.yml' | xargs -0 -r grep -nE 'id_tokens:|secrets:'` present in deploy jobs; no long-lived cloud keys in project variables (API listing).
6. **Rule:** Use file-type variables (or `secrets:` default `file: true`) for certificates/keys; never `cat` them into logs; `chmod 600` copies on shared shell runners. *Why:* multi-line values cannot be masked by server rules; shell-executor file was 0644. *Verify:* grep `file: false` justified; grep `cat "\$[A-Z_]+"` on secret files empty.
7. **Rule:** Secrets Manager use must state tier, runner >=19.0 and limits (100/500 secrets, 10 KB); do not assume it on Free or Dedicated. *Why:* GA 19.5 paid add-on; Dedicated pending. *Verify:* reading heuristic against `/ci/secrets/secrets_manager/`; runner `gitlab-runner --version` >=19.0.
8. **Rule:** Disable `ci_allow_fork_pipelines_to_run_in_parent_project` unless needed; when on, maintainers read the full diff, including `.gitlab-ci.yml` and scripts, before "Run pipeline", and never rebase-trigger an unreviewed fork MR. *Why:* parent variables are exposed to fork-authored config. *Verify:* project API shows `false`; review checklist.
9. **Rule:** Secret-bearing jobs exclude MR pipelines or require `$CI_MERGE_REQUEST_SOURCE_PROJECT_PATH == $CI_PROJECT_PATH` and a protected source branch. *Why:* defence in depth beside protected variables. *Verify:* `git ls-files -z '*.yml' | xargs -0 -r grep -nE 'CI_MERGE_REQUEST_SOURCE_PROJECT_PATH|CI_COMMIT_REF_PROTECTED'` in each secret job.
10. **Rule:** Do not rely on exports across `before_script`/`script`/`after_script`; write to a file. *Why:* separate shell contexts. *Verify:* grep `export` in `before_script` blocks consumed by `after_script`.
11. **Rule:** Keep CI-passed variable payloads small (<128 KiB each, 10 MiB total) and expect pipeline failure on 19.6+. *Why:* limits now fail creation. *Verify:* pipeline-creation error text; `GET variables` sizes.
12. **Rule:** Restrict runners that hold secrets to protected refs and avoid shell executor/privileged Docker on shared hosts. *Why:* runner host reads job content and tokens. *Verify:* runner settings `access_level: ref_protected`.

## AI-agent angle
- Writes `echo $SECRET | base64` or `set -x` "for debugging" assuming masking covers it. Check: grep rule 2.
- Adds `variables: TOKEN: $PROD_TOKEN` to a trigger job. Check: rule 4 grep.
- Puts secrets in `.gitlab-ci.yml` `variables:` or declares them "file" there (impossible). Check: grep high-entropy values; `variables:` keys named *_TOKEN.
- Assumes `no_one_allowed` default everywhere. Check: API read.
- Uses `only: [merge_requests]` / `external_pull_request_event` fork logic from GitHub habits; GitLab fork MR runs in fork by default. Check: pipeline `source` and `CI_MERGE_REQUEST_SOURCE_PROJECT_PATH`.
- Uses the retired `CI/CD Steps`/`CI_JOB_JWT` (v1 JWT) instead of `id_tokens:`. Check: grep `CI_JOB_JWT`.
- Treats Secrets Manager as free/Beta. Check: tier line in finding 8.

## Contested / evolving
- Secrets Manager: GA only since 19.5 (2026-10-15); credits pricing, Dedicated support, dynamic credentials and variable migration are still "coming". Trend: native replaces external providers for Premium/Ultimate; external remains right for multi-vendor or Free-tier use.
- Masking: runner masks more shapes over time (19.6.2 masks `printf %q`); docs still call it best effort. Trend: hidden variables push toward never-revealed values.
- Pipeline-variable default: `no_one_allowed` only for new GitLab.com namespaces; Self-Managed stays `maintainer`.
- Fork pipelines in the parent are opt-out, not opt-in.

## Sources
| URL | What | Date/era | Why |
|---|---|---|---|
| https://docs.gitlab.com/ci/variables/ | variables reference (primary) | 2026-12 (19.x) | precedence, masking, role, limits |
| https://docs.gitlab.com/ci/secrets/ | external secrets (primary) | 2026-12 | providers, masking caveats |
| https://docs.gitlab.com/ci/secrets/secrets_manager/ | native Secrets Manager (primary) | 19.5+ | tier, limits, runner |
| https://about.gitlab.com/blog/secrets-manager-ga/ | GA post (primary) | 2026-10-15 | pricing, gaps |
| https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/ | MR pipelines, forks (primary) | 2026-12 | fork behaviour |
| https://docs.gitlab.com/ci/pipeline_security/ | pipeline security (primary) | 2026-12 | secret scope advice |
| https://docs.gitlab.com/update/versions/gitlab_19_changes/ | 19.x upgrade notes (primary) | 19.6 | limits fail pipeline |
| https://docs.gitlab.com/ci/pipelines/downstream_pipelines/ | downstream variables (primary) | 2026-12 | masked forwarding |
| https://docs.gitlab.com/ci/yaml/ | keyword reference (primary) | 2026-12 | forward, expand, secrets:file |
| https://docs.gitlab.com/ci/jobs/ci_job_token/ | job token (primary) | 2026-12 | allowlist default |
| https://docs.gitlab.com/ci/runners/configure_runners/ | runner security (primary) | 2026-12 | protected runners |
| https://docs.gitlab.com/ci/variables/predefined_variables/ | predefined vars (primary) | 2026-12 | MR source guards |

UNVERIFIED: default of `ci_allow_fork_pipelines_to_run_in_parent_project`; exact `trigger:forward` and masked-forward behaviour on a live server (simulation only); GitLab.com enforcement of hidden-variable rules; Dedicated availability date; docs lacked release dates for 19.x entries; the docs URL `/user/project/merge_requests/merge_request_pipelines_fork/` returned 404 (not used).
