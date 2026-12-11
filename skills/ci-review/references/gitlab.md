# ci-review on GitLab CI/CD

The dimension table, the reading prompts, the context matrix, the checks, the settings reads and
the residual list for a GitLab review. `$GL_REF` and `$GL_CHECKS` are the variables of `SKILL.md`.
Read only the depth files of the dimensions that have files in scope. The row IDs resolve in the
depth file named in the table. This file defines no rule.

Contents: [Dimensions](#dimensions-l1-to-l9) · [Reading prompts](#reading-prompts) ·
[Context matrix](#the-gl-flow-19-context-matrix) · [Checks](#checks) ·
[Settings](#settings-reads-get-only) · [Green gate](#what-a-green-gate-does-not-prove)

## Dimensions L1 to L9

"Rows" is the Non-Negotiables row number of the GitLab table in `SKILL.md`. GitLab Functions is an
Experiment as of 2026-12 [GL-F37]: L8 applies only where `run:` or `func.yml` already exist, or
where the user asked for Functions.

| Dim | Reads | Rows | Depth rows | Check |
|---|---|---|---|---|
| L1 selection | `$GL_REF/rules-and-workflow.md` | 1, 2 | GL-FLOW-01 to 11, 19, 20 | `workflow_rules.awk`, `changes_paths.awk` |
| L2 includes and YAML merge | `$GL_REF/includes-and-reuse.md` | 3, 5 | GL-FLOW-12, 13, 14, 17, 18, 51 to 54 | `include_vars.awk`, `gl_lint.py vars` |
| L3 downstream and deploy safety | `$GL_REF/run-control.md` | 4, 6, 7, 8, 9 | GL-FLOW-15, 16, 21 to 33, 50, 60 | `gljobs.awk` |
| L4 inputs and component bodies | `$GL_REF/inputs.md`, `$GL_REF/components.md`, and `$GL_REF/catalog-release.md` in a component project | 10, 11 | GL-INPUT-01 to 10, GL-COMP-01 to 10, GL-CAT-01, 02, 04 to 09, 17 | `gl_lint.py spec`, `gl_lint.py semver` |
| L5 includes trust and pins | `$GL_REF/consuming-components.md` | 12, 13 | GL-CAT-10 to 16 | none |
| L6 tokens, secrets and OIDC | `$GL_REF/tokens-and-secrets.md` | 14, 15, 16 | GL-SEC-01 to 14, 23 to 26, 50 to 53 | `gl_lint.py trig` |
| L7 images, runners and caches | `$GL_REF/supply-chain.md` | 17 | GL-SEC-15 to 22 | `gl_lint.py tags` |
| L8 Functions | `$GL_REF/functions.md` | 18 to 22 | GL-FUNC-01 to 17 | `func_job_scripts.awk`, `func_default_scripts.awk`, `func_script_inject.awk`, `func_exec_inject.awk`, `func_yml.sh` |
| L9 gate config | `$GL_REF/lint-and-local.md` | none | GL-GATE-01 to 17, GL-FLOW-61 | `server_lint.sh`, run by the gate |

Read `$GL_REF/references/facts.md` when a finding rests on a version, a date, a limit or a tier, and
cite the fact as `[GL-Fnn]`.

## Reading prompts

Ask each question of every file in the dimension. A yes is a candidate. Step 6 of `SKILL.md`
decides whether it becomes a finding.

**L1 selection**
- `only:` or `except:` anywhere (GL-FLOW-01).
- When any rule can match `merge_request_event`: does every job have `rules:`, set directly or
  through `extends` or `!reference`? Does the root `workflow:rules` yield exactly one pipeline per
  push, in the order MR-event accept, open-MR guard, branch, then tag when tag jobs exist?
  (GL-FLOW-02, GL-FLOW-03)
- Are MR pipelines enabled in the root file itself, never expected from an `include:`? Does a
  reusable template job that can run in MR pipelines start with the open-MR guard? (GL-FLOW-04,
  GL-FLOW-05)
- Order: `when: never` exclusions before broad accepts; every `rules:changes` guarded; paths written
  without a leading `./` (GL-FLOW-06 to 08).
- Does every `when: manual` rule or job state `allow_failure:`? A blocking manual gate that a later
  release or deploy job depends on is MUST. Any other manual job is SHOULD (GL-FLOW-09).
- `$CI_PIPELINE_SOURCE` compared only with documented values (`merge_request_event`, never
  `merge_request`); tags detected with `$CI_COMMIT_TAG`; `=~` has a regular expression on the right
  (GL-FLOW-10).
- A merge-gating job that `changes` alone can filter out of the pipeline (GL-FLOW-11, GL-FLOW-20).
- Fill the context matrix below for a whole-setup review and for any change to `rules:` or
  `workflow:`.

**L2 includes and YAML merge**
- An override of an included or extended job's `script`, `before_script`, `after_script`, `rules`,
  `tags` or `needs`, expecting an append: GitLab replaces the key (GL-FLOW-12). A job's `id_tokens:`
  or `cache:` replaces the `default:` entry completely (GL-SEC-02).
- A YAML anchor aliased across files; `variables: {}` used to drop inherited keys (GL-FLOW-13,
  GL-FLOW-14).
- A variable in an `include:` value that is not an include-time variable (`project: $MYVAR`)
  (GL-FLOW-17).
- A `variables:` value YAML 1.1 rewrites (`0755`, `1.10`, `yes`, `1:30`, `1_000`, `~`, a date), and a
  `script` item that contains a colon and a space and is not quoted (GL-FLOW-18).
- A dynamic child pipeline that `rules`, `parallel:matrix` or `spec:inputs` could express; a task
  runner seam with CI variables or credentials (GL-FLOW-51 to 54).
- Read the merged result of each job defined across more than one file: `gitlab-ci-local
  --preview`, or `merged_yaml` from the server (GL-GATE-10).

**L3 downstream and deploy safety**
- A `needs:` entry whose target `rules` can remove the job, with no `optional: true`; `needs` and
  `dependencies` in one job (GL-FLOW-15, GL-FLOW-16).
- A `trigger:` job without `strategy: mirror`; a child file with `merge_request_event` rules instead
  of `parent_pipeline`; values passed to the child through inherited variables (GL-FLOW-21 to 24).
- A deploy-class job (it holds `resource_group:` or `environment:`, or changes something outside the
  pipeline): `interruptible: false` explicit; `workflow:auto_cancel:on_new_commit: conservative`
  at the root; one `resource_group:` key per shared target, never per ref; rules that name the
  default branch or tags; an explicit `timeout:` (GL-FLOW-25 to 31).
- `retry` written as a bare number, with `always` or a timeout reason, or on a deploy-class job
  (GL-FLOW-32, GL-FLOW-33). A `retry:when` list that names `runner_system_failure` also names
  `runner_external_dependency_failure` and `runner_interrupted` (GL-FLOW-60).
- A tag release pipeline: an `ancestry` job before `release:` with `GIT_DEPTH: "0"` and an explicit
  fetch of the default branch; no read of `$CI_COMMIT_BRANCH` in a tag job (GL-FLOW-50).

**L4 inputs and component bodies**
- A non-string input with no `type:`; a pipeline-level input with no `default`; no `description`
  (GL-INPUT-01 to 03).
- An input that reaches a script with no `options` or anchored `regex`; `posix_escape` treated as
  protection (GL-INPUT-04). A `regex:` with `/` delimiters, on a non-string, or unanchored
  (GL-INPUT-05).
- `$[[ component.* ]]` or `!reference` inside the `spec` header (GL-INPUT-06).
- A component body with top-level `default`, `stages`, `workflow`, `variables`, `image` or
  `services`; job names that collide; a literal instance host; an `image:` with `latest`; a tag keyed
  on `$[[ component.version ]]` alone (GL-COMP-02, 03, 05, 06, 08).
- A change that renames or removes an input, a job or an output without a MAJOR bump (GL-COMP-09).
- A component project only: the self-test includes the component at `@$CI_COMMIT_SHA`; one release
  job with `release:`, `tag_name: $CI_COMMIT_TAG` and an anchored `SEMVER_TAG` gate in the last
  stage; a pinned release image; no tag created or pushed without the user's approval; a README
  input table that is generated (GL-CAT-01, 04 to 09).

**L5 includes trust and pins**
- A component you do not maintain pinned to anything but a 40-hex SHA with a `# x.y.z` comment: a
  tag, `@~latest`, a partial version, a branch, no `@` (GL-CAT-10, GL-CAT-11). Does the SHA resolve
  to the version in the comment? A bump is read from `git diff OLD..NEW`, never from the pin alone
  (GL-CAT-14).
- `include:remote`; an `include:project` with no `ref:`, a branch name or a short ref (GL-CAT-12,
  GL-CAT-13).
- A self-managed instance that consumes a gitlab.com component without a pull mirror (GL-CAT-15).

**L6 tokens, secrets and OIDC**
- `CI_JOB_JWT*` anywhere; an `id_tokens:` entry without an explicit `aud` that the relying party
  accepts (GL-SEC-01). A trust policy that pins a path-only `sub`, not `project_id` and
  `ref_protected` (GL-SEC-03, GL-SEC-04).
- A credential job (`id_tokens:`, `secrets:`, `release:`, a protected variable or a production
  `environment:`) whose rules admit MR pipelines or an unprotected ref, or that restores a cache
  (GL-SEC-05). A pipeline expected after a `git push` made with `CI_JOB_TOKEN` (GL-SEC-06).
- A secret echoed, base64-encoded, reversed or traced with `set -x`; `CI_DEBUG_TRACE` set; a masked
  value passed to a multi-project pipeline, or a trigger job whose `inherit:variables` is not
  `false` (GL-SEC-09, GL-SEC-13).
- A secret value in `variables:` of a CI file (GL-SEC-11).
- A production deploy whose `environment:` is a bare string with no `deployment_tier: production`
  (GL-SEC-24). A trust policy that requires `environment_protected` on Free (GL-SEC-26).
- `.gitlab/duo/agent-config.yml` with a `setup_script` that reads a merge-request, issue or branch
  value; a job that starts a flow with `retry:` (GL-SEC-50, GL-SEC-53).

**L7 images, runners and caches**
- `cache:unprotect: true`; a cache key built from `$CI_COMMIT_REF_NAME` or `$CI_COMMIT_BRANCH`
  instead of `$CI_COMMIT_REF_SLUG` (GL-SEC-15, GL-SEC-16). A `-protected` cache suffix is not
  trusted code: a Maintainer or Owner pipeline on an unprotected branch writes it [GL-F35].
- An image that is `:latest`, untagged or a bare name, in a job, `default:`, `services:` or a
  component input default; a tag with no digest (GL-SEC-18, GL-SEC-19).
- A project-pipeline job with no `tags:` or `image:` (GL-SEC-20).
- A download piped or substituted into a shell; a download with no version in the URL or no checksum
  in a credential job (GL-SEC-22).

**L8 Functions** (Experiment; see the dimension table)
- `run:` or `func:` written with no user request or consent that followed the word "Experiment"
  (GL-FUNC-01). Old names: `step:`, `step.yml`, `${{ step_dir }}`, `builtin://step/...`; the
  `action:` step (GL-FUNC-02, GL-FUNC-03).
- Job-level `script`, `before_script` or `after_script` beside `run:`; a `default:` or top-level
  script expected to run in a `run:` job (GL-FUNC-04).
- A `${{ }}` that carries inputs, vars or step outputs inside a `script:` body or an `exec`
  command that starts with `sh -c` (GL-FUNC-05). `${{ env.CI_* }}` instead of `${{ vars.X }}`
  (GL-FUNC-06).
- `func.yml` not exactly two documents; an input or output with no `type`; keys other than `type`,
  `default`, `sensitive` (GL-FUNC-07).
- A reference without a registry host, with `:latest`, a partial tag, or Git; a third-party function
  with no digest (GL-FUNC-08). Publishing outside the `oci/build` and `oci/publish` builtins
  (GL-FUNC-09).
- A component for other teams that defaults to `run:` (GL-FUNC-15).

**L9 gate config**
- The offline layer has all three tools, pinned; `check-jsonschema` never reads a component template;
  `--validate-dependency-chain` runs alone with a timeout; `allow_failure` on the lint job is
  `exit_codes: 3`, never `true` (GL-GATE-01 to 05).
- A pipeline with a `run:` job skips `gitlab-ci-local` and prints `SKIP` (GL-GATE-06).
- The lint token is a Developer `read_api` project access token sent as `PRIVATE-TOKEN`, never
  `CI_JOB_TOKEN`, never `api`; `glab ci lint` appears only at a desk with `--dry-run --ref`
  (GL-GATE-13, GL-GATE-14).
- A script that waits on a pipeline and acts on the result calls `glab ci status --fail-on-manual
  blocking` (GL-FLOW-61).
- Any claim that `gitlab-ci-local` or CI Lint verified selection, `resource_group`, `timeout`,
  `id_tokens` or `CI_JOB_TOKEN` scope needs a hosted pipeline id (GL-GATE-11).

## The GL-FLOW-19 context matrix

Prove job selection for each context: by reading the rules, or by a CI Lint dry run for the ref.
A dry run proves one push or tag ref. It cannot simulate a merge request: the MR rows are filled by
reading (GL-GATE-11). Fill one row per context and keep the table in the report.

| Context | Starts | Pipelines (want 1) | Jobs selected | Deploy-class job selected (want none in an MR row) | How known |
|---|---|---|---|---|---|
| push to a branch with no open MR | `push` | | | | rules read, or dry run for the ref |
| push to a branch with an open MR | `push` and `merge_request_event` | | | | rules read |
| MR event | `merge_request_event` | | | | rules read |
| tag | `push` with `$CI_COMMIT_TAG` | | | | dry run with a tag as `dry_run_ref` |
| schedule | `schedule` | | | | rules read |
| MR event, change outside every `changes` list (merge-gated project) | `merge_request_event` | | at least one job | | rules read |

A row that shows two pipelines or a deploy-class job in an MR row is a finding on GL-FLOW-03 or
GL-FLOW-29. A merge-gated project whose last row shows no job is a finding on GL-FLOW-20.

## Checks

Each runs from the repository root. Files are the git-fed list of the dimension, which includes the
included files from step 1 of `SKILL.md`. `selftest.sh` runs all of them on their fixtures.

| Script | Row | Notes |
|---|---|---|
| `gljobs.awk` | GL-FLOW-21, 23, 26, 27, 29, 31, 32, 33 | trigger, deploy and retry blocks |
| `workflow_rules.awk` | GL-FLOW-03 aid | counts MR accept, guard and branch rules |
| `changes_paths.awk` | GL-FLOW-08 | `changes` path form |
| `include_vars.awk` | GL-FLOW-17 | variables inside `include:` values |
| `gl_lint.py spec` | GL-INPUT-01, 02, 03, 05, 06; GL-COMP-07 | the `spec:inputs` header |
| `gl_lint.py vars` | GL-FLOW-18 | values YAML 1.1 rewrites; mapping-shaped script items |
| `gl_lint.py trig` | GL-SEC-13 | a trigger job whose `inherit:variables` is not `false` |
| `gl_lint.py tags` | GL-SEC-20 | a job with no `tags:` in a file whose `default:` has none |
| `gl_lint.py semver` | GL-CAT-06 | the `SEMVER_TAG` pattern |
| `func_job_scripts.awk` | GL-FUNC-04 | job-level scripts beside `run:` |
| `func_default_scripts.awk` | GL-FUNC-04 | top-level and `default:` scripts |
| `func_script_inject.awk` | GL-FUNC-05 | `${{ }}` in a script body |
| `func_exec_inject.awk` | GL-FUNC-05 | `${{ }}` in an `exec` command with `-c` |
| `func_yml.sh` | GL-FUNC-07 | two documents; schema when `check-jsonschema` is present |
| `server_lint.sh` | GL-GATE-05, 09, 13, 15, 16, 17 | needs `GL_LINT_TOKEN`; the gate runs it |

`gl_lint.py` reads a YAML subset. It reports a file with an anchor, an alias or a merge key as
`did not run: FILE: anchor or alias` and exits 2: read that file by hand.

## Settings reads (GET only)

Run with `GL_TOKEN` set, a project access token with `read_api` (a Maintainer or Owner token for the
rows marked below). `ID` is the project id. Never use `CI_JOB_TOKEN`: the server treats it as
anonymous (GL-GATE-13).

```sh
GL_API=https://gitlab.example.com/api/v4   # the instance API root
ID=1234                                    # the project id
# GL-FLOW-20, GL-SEC-04, GL-SEC-07, GL-SEC-10, GL-SEC-14, GL-SEC-15
curl -s --fail-with-body -H "PRIVATE-TOKEN: $GL_TOKEN" "$GL_API/projects/$ID" | jq '{only_allow_merge_if_pipeline_succeeds, allow_merge_on_skipped_pipeline, ci_pipeline_variables_minimum_override_role, ci_allow_fork_pipelines_to_run_in_parent_project, ci_separated_caches, ci_push_repository_for_job_token_allowed, ci_id_token_sub_claim_components}'
# GL-SEC-07: the job token inbound allowlist
curl -s --fail-with-body -H "PRIVATE-TOKEN: $GL_TOKEN" "$GL_API/projects/$ID/job_token_scope" | jq .
curl -s --fail-with-body -H "PRIVATE-TOKEN: $GL_TOKEN" "$GL_API/projects/$ID/job_token_scope/allowlist" | jq .
curl -s --fail-with-body -H "PRIVATE-TOKEN: $GL_TOKEN" "$GL_API/projects/$ID/job_token_scope/groups_allowlist" | jq .
# GL-SEC-11: key names and flags only. The filter drops every value. Needs Maintainer.
curl -s --fail-with-body -H "PRIVATE-TOKEN: $GL_TOKEN" "$GL_API/projects/$ID/variables" | jq '.[] | {key, protected, masked, hidden, raw, environment_scope}'
# GL-SEC-23, GL-SEC-25: protected environments and approval rules
curl -s --fail-with-body -H "PRIVATE-TOKEN: $GL_TOKEN" "$GL_API/projects/$ID/protected_environments" | jq '.[] | {name, deploy_access_levels, approval_rules}'
# GL-FLOW-30: resource groups and their process mode
curl -s --fail-with-body -H "PRIVATE-TOKEN: $GL_TOKEN" "$GL_API/projects/$ID/resource_groups" | jq '.[] | {key, process_mode}'
```

| Pass condition | Row |
|---|---|
| `only_allow_merge_if_pipeline_succeeds` is `true` and `allow_merge_on_skipped_pipeline` is `false`. Both default to `false` on a new project (CE 19.6.3, [GL-F27]) | GL-FLOW-20 |
| `inbound_enabled` is `true`; the allowlists match a reviewed list; `ci_push_repository_for_job_token_allowed` is `false` unless a GL-SEC-06 use exists | GL-SEC-07 |
| `ci_pipeline_variables_minimum_override_role` is `no_one_allowed`. A fresh CE 19.6.3 project measured `developer`, so the self-managed default is weaker than the docs say [GL-F33] | GL-SEC-10 |
| each credential shows `protected`, `masked`, `hidden` and `raw` all `true`, and `protected` wherever `environment_scope` is not `*` | GL-SEC-11 |
| `ci_allow_fork_pipelines_to_run_in_parent_project` is `false`. It measured `true` on a fresh CE 19.6.3 project, so set it explicitly | GL-SEC-14 |
| `ci_separated_caches` is `true`. Only Owners and administrators see the field: a missing field is `did not run`, never a pass | GL-SEC-15 |
| where the relying party tests only `sub`, `ci_id_token_sub_claim_components` is `["project_id","ref_type","ref","ref_protected"]`. The array order is the segment order [GL-F31] | GL-SEC-04 |
| an entry for each production environment, with no Developer-level deploy access, and an approval rule with at least one required approval. Premium and Ultimate only: on Free an API entry proves nothing | GL-SEC-23, GL-SEC-25 |
| a shared target has a recorded `process_mode`; `oldest_first` for tag or release deploys | GL-FLOW-30 |

- A 403 or 404, or a field the token cannot see, goes under `did not run: <row>, <status>`.
- No GET call covers runner configuration (GL-SEC-21), Duo group settings (GL-SEC-51, GL-SEC-52)
  or the tier of the instance. List them under `did not run:`.
- The settings in this table were measured on CE 19.6.3. gitlab.com 19.7 and the per-tier defaults on
  gitlab.com were not measured (as of 2026-12, [GL-F48]).

## What a green gate does not prove

The gate exits 3 and prints `SKIP <tool>: <reason>` for a skipped layer, and prints `NOT RUN (needs
a GitLab token):` followed by the server-only classes when no token is set. Neither is a pass. The
`green does not cover:` line of a GitLab review names these classes by ID. Each is read, never run.

| Class | Row |
|---|---|
| classes with no offline detector: `only` beside `rules`, a `trigger` with `script`, an undeclared consumer input, a non-duration `expire_in`, `needs` on a rule-removed job | GL-GATE-05 |
| merge-request pipeline selection, `workflow:rules` on a merge-request event | GL-FLOW-19, GL-GATE-11 |
| `resource_group`, `timeout` enforcement, `id_tokens` content, `CI_JOB_TOKEN` scope, protected-ref behaviour, masking | GL-GATE-11 |
| a `default:` keyword (`before_script`) inherited into a `run:` job | GL-FUNC-04 |
| the merged result of an override, a global `default:` image leaking into a component job, an array input rendered as a string | GL-GATE-10 |
| a `run:` job under `gitlab-ci-local` | GL-GATE-06 |
| a dry-run verdict for a tag or a schedule that the run did not simulate | GL-GATE-15 |
| a YAML 1.1 rewrite in job-level `variables:` (the server check reads top-level `variables:` only) | GL-GATE-17 |

A CI Lint result covers the creation chain for the push or tag ref it simulated, and a claim names
that ref. Checkov and KICS findings are advisory and never part of the gate (GL-GATE-08).
