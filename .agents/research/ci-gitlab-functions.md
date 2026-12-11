---
title: "GitLab Functions (formerly CI/CD Steps): consolidated position and GL-FUNC ruleset"
topic: ci-gitlab-functions
model: claude-opus-5-5
date: 2026-12-11
consolidates:
  - .agents/research/ci-gitlab-functions/gl-functions-status-adoption.md
  - .agents/research/ci-gitlab-functions/gl-functions-run-local.md
  - .agents/research/ci-gitlab-functions/gl-functions-publish-pin.md
  - .agents/research/ci-audit/gitlab-exemplars.md (section 7)
  - .agents/research/ci-audit/catalog-inventory.md (contradiction 4, gaps)
  - .agents/research/ci-cross-platform/ci-agent-authoring-failures.md (GitLab `step:` draft, rule 12)
  - .agents/research/ci-gitlab-components/gl-component-design.md (rule 20, Functions boundary)
---

# GitLab Functions: the consolidated position

All maturity, version and syntax facts are as of 2026-12. Every rule below sits
under one banner: **GitLab Functions is an Experiment ("subject to breaking
changes"); re-fetch the status before reusing a rule.**

## Verdict

1. **Experiment, gated.** As of 2026-12, GitLab Functions (formerly CI/CD Steps) is an Experiment. OCI loading arrived in GitLab Runner 18.9. An agent writes `run:`/`func:` only when the user asks for Functions, or consents after hearing "Experiment". Otherwise it writes `script:` ([functions](https://docs.gitlab.com/ci/functions/)).
2. **The Functions page is the authority.** The `ci/yaml#run` entry is stale (`step:`, "Runner 17.1"). The step-runner README is stale too (`FF_USE_NATIVE_STEPS` appears in neither the runner flag table nor `flags.go`). Cite the yaml page for history only. Settles scout conflicts 20 and 22.
3. **`${{ }}` is textual and it injects.** Substitution happens before `bash -c` starts. `$(id)` and `"; touch x; "` in an input or in `vars.CI_COMMIT_MESSAGE` were executed in the local run. `env:` indirection and `exec` argv stayed inert, so they are the only safe channels. This reverses the GitHub habit of reading `${{ }}` as data, and the official docs example (`script: echo 'Hi ${{ vars.FRIEND }}!'`) shows the unsafe form.
4. **Pin by digest or full semver with an explicit registry.** `:1`, `:1.2`, `:latest` and untagged references are re-resolved on every run. A reference without a registry falls through to deprecated Git. Dynamic `func: ${{ inputs.* }}` hides what runs. A `${{ vars.X }}` reference is allowed only when the repository itself pins `X`, as step-runner's own CI does. This overrides the `:1` example in ci-agent-authoring-failures rule 12 and in the GitLab examples page, because only digest and `major.minor.patch` references are cached and stay fixed ([resource-resolution.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/resource-resolution.md); measured).
5. **Code over spec doc.** Undeclared caller inputs are an error in step-runner v0.46.0, not "silently dropped" as the spec page and the exemplar audit say (settles conflict 21). Caller value types are still not checked, so a test must call each function.
6. **`vars` holds all job variables under the runner.** The `CI_`/`GITLAB_`/`DOCKER_` prefix filter exists only in local `step-runner ci` mode. The status dive and the exemplar audit attributed that filter to the Functions page. That page's own example reads `${{ vars.FRIEND }}` from a non-prefixed variable (docs source lines 232-237 and 423).
7. **Functions live inside `gitlab-ci-quality`.** The map keeps them out of a rule of their own until Beta. Put 01, 03, 04, 05 and 08 into the index rule. The rest goes into `gitlab-ci-quality-reference/functions.md`.

## The ruleset

Prefix `GL-FUNC`. Verification greps assume repository root and GNU or BSD
grep/awk; the two awk checks were run on a planted fixture (scratchpad, flagged
exactly the wrong jobs). Table cells write `\|` for a pipe; type `|`.

Checks for GL-FUNC-02, -05, -07, -08 and -09 list only GitLab files, so a
GitHub workflow (`${{ job.status }}`, `actions/github-script`) is not read.
Define this once per shell:

```sh
glp() { git ls-files -z -- '*.gitlab-ci.yml' '.gitlab/*.yml' '.gitlab/*.yaml' 'templates/*.yml' 'templates/*.yaml' 'func.yml' '*/func.yml' 'step.yml' '*/step.yml'; }
```

In the 2026-12-11 revision, each revised check was run on a planted wrong
repository and a planted right repository. The wrong one went red on every
planted defect. The right one stayed silent, and it held GitHub workflows too.
See the revision log.

| ID | Rule | Rationale (failure prevented) | Verification | Severity |
|---|---|---|---|---|
| GL-FUNC-01 | Write `run:` with `func:` only when the user asked for GitLab Functions or consented after being told "Experiment, subject to breaking changes, needs Runner 18.9 or newer"; otherwise write `script:`. Every Functions answer states the dated status. | Agents recall Steps as Beta or GA and ship an Experiment as a production default ([functions](https://docs.gitlab.com/ci/functions/), [README](https://gitlab.com/gitlab-org/step-runner/-/raw/main/README.md): "should not be used for production workloads yet"). | Reading: task or MR text holds the consent and runner version. `git ls-files -z -- '*.yml' '*.yaml' \| xargs -0 -r grep -n -E '^[[:space:]]+(-[[:space:]]+)?func:'` hits only files tied to a named pilot. | MUST |
| GL-FUNC-02 | Use the 2026 names only: `func:`, `func.yml`, `${{ func_dir }}`, `${{ vars.X }}`, `builtin://function/oci/build` and `builtin://function/oci/publish`. Never emit `step:`, `step.yml`, `${{ step_dir }}`, `${{ job.X }}` or `builtin://step/...`. | The old names still parse, so the schema (check-jsonschema 0.40.0 `vendor.gitlab-ci`) accepts them. `step:`, `step.yml`, `step_dir` and `job.X` are deprecated ([rename table](https://docs.gitlab.com/ci/functions/); step-runner [#334](https://gitlab.com/gitlab-org/step-runner/-/issues/334)). As of 2026-12, `builtin://step/oci/*` is a non-canonical alias that is "still supported", not deprecated ([CHANGELOG](https://gitlab.com/gitlab-org/step-runner/-/blob/main/CHANGELOG.md) !410). | `glp \| xargs -0 -r grep -n -E '^[[:space:]]*(-[[:space:]]+)?step:[[:space:]]\|\$\{\{[[:space:]]*(step_dir\|job\.)\|builtin://step/'` is empty, and `git ls-files -- 'step.yml' '*/step.yml'` is empty. | MUST |
| GL-FUNC-03 | Never write the `action:` step form. Replace it with a function or a `script` step. | It is deprecated, it always fetches `components/action-runner` at `main`, and it cannot be pinned, so unpinned third-party code runs ([action.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/action.md)). | `git ls-files -z -- '*.yml' '*.yaml' \| xargs -0 -r grep -n -E '^[[:space:]]*(-[[:space:]]+)?action:\|action-runner'` is empty. | MUST |
| GL-FUNC-04 | Keep job-level `script`, `before_script` and `after_script` out of any job with `run:`. To migrate, move the old lines into `run: [{name, script}]` steps first, then replace one step at a time with `func:`. | GitLab rejects the mix at pipeline creation, but the JSON schema does not catch it (measured `gitlab-ci.both.yml` -> ok) ([functions](https://docs.gitlab.com/ci/functions/)). | `git ls-files -z -- '*.gitlab-ci.yml' '.gitlab/ci/*' 'templates/*' \| xargs -0 -r awk '/^[^ #-][^:]*:/{job=$0;r=0;s=0;p=0} /^  run:/{r=1} /^  (before_\|after_)?script:/{s=1} r&&s&&!p{print FILENAME": "job;p=1}'` prints nothing. It assumes 2-space job indent, so read the hits. | MUST |
| GL-FUNC-05 | Never put a `${{ }}` that carries inputs, vars or step outputs into a `script:` body, or into an `exec` `command` that starts with `bash -c` or `sh -c`. Map the value to `env:` and read `"$VAR"`, or pass it as an `exec: command:` argv element. | Expansion is textual and runs before the shell. Planted `$(id)`, quote-break and `CI_COMMIT_MESSAGE` payloads executed and created proof files (run-local section 6, [script builtin](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/script.md)). | Script bodies: `glp \| xargs -0 -r awk '{i=match($0,/[^ ]/)} b&&$0~/[^ ]/&&i<=si{b=0} /^[[:space:]]*(-[[:space:]]+)?script:/{b=1;si=match($0,/[^ -]/)} b&&/\$\{\{/{print FILENAME":"FNR": "$0}'` prints nothing. `exec` commands, flow and block-list forms: `glp \| xargs -0 -r awk 'FNR==1{if(c&&s&&e)print f":"l; c=0} {i=match($0,/[^ ]/)} c&&/[^ ]/&&i<=ci{if(s&&e)print f":"l; c=0} /^[[:space:]]*(-[[:space:]]+)?command:/{c=1;ci=match($0,/[^ -]/);l=FNR;f=FILENAME;s=0;e=0} c&&/(^\|[^A-Za-z0-9_-])-[a-z]*c([^A-Za-z0-9_]\|$)/{s=1} c&&/\$\{\{/{e=1} END{if(c&&s&&e)print f":"l}'` prints each `command:` that holds both a `-c`-style flag (`-c`, `-ec`, `-lc`) and `${{`. Read each hit. A non-shell `-c` flag with argv input is a false hit. | MUST |
| GL-FUNC-06 | Read CI/CD job variables only as `${{ vars.NAME }}`. Never use `${{ env.CI_* }}`. Inside a `run:` script step, never use `$CI_*` without an `env:` mapping. | Job variables are not environment variables in a function. `env.CI_COMMIT_SHA` fails with `attribute not found`, and shell `$CI_COMMIT_SHA` is empty (observed; [functions](https://docs.gitlab.com/ci/functions/): "CI/CD job variables are not available as environment variables"). | `git ls-files -z -- '*.yml' '*.yaml' \| xargs -0 -r grep -n -E '\$\{\{[[:space:]]*env\.(CI\|GITLAB)_'` is empty. Reading: every `$CI_` inside a `run:` step's script has an `env:` line that maps it. | MUST |
| GL-FUNC-07 | Write `func.yml` as exactly two YAML documents: `spec:` then one `exec:` or `run:` definition. Give every input and output an explicit `type` (`string`, `number`, `boolean`, `struct` or `array`). Use only the keys `type`, `default` and `sensitive`. Name steps, inputs, outputs and env keys to match `^[a-zA-Z_][a-zA-Z0-9_]*$`. Document inputs in a README. | `description`, `options`, `regex` and hyphenated names are schema errors, and the runtime rejects them too (planted `bad/*.json`; [spec.json](https://gitlab.com/gitlab-org/step-runner/-/blob/main/schema/v1/spec.json)). This is the habit carried over from component `spec:inputs`. | This loop prints nothing. It splits each `func.yml` at `---`, then validates document 1 against `spec.json` and document 2 against `step.json`: `U=https://gitlab.com/gitlab-org/step-runner/-/raw/main/schema/v1; git ls-files -z -- 'func.yml' '*/func.yml' \| while IFS= read -r -d '' f; do t=$(mktemp -d); awk -v t="$t" '/^---[[:space:]]*$/{n++;next} {print > (t "/d" n+0 ".yaml")}' "$f"; [ "$(ls "$t" \| wc -l)" -eq 2 ] \|\| echo "$f: not two documents"; uvx -q check-jsonschema --schemafile "$U/spec.json" "$t/d0.yaml" >/dev/null 2>&1 \|\| echo "$f: spec FAIL"; uvx -q check-jsonschema --schemafile "$U/step.json" "$t/d1.yaml" >/dev/null 2>&1 \|\| echo "$f: definition FAIL"; rm -r "$t"; done`. It needs `bash` and `uvx`. | MUST |
| GL-FUNC-08 | Reference a function by OCI with an explicit registry host. Third-party functions pin `@sha256:<64 hex>` with the tag as a comment. Same-org functions pin `:MAJOR.MINOR.PATCH`. Never write Git short or `git:` references, untagged references, `:latest`, `:MAJOR` or `:MAJOR.MINOR`. Never write `func: ${{ inputs.* }}` or a step-output reference. Write `func: ${{ vars.X }}` only when `X` is set in this repository's own `variables:` to a reference that meets this rule, and the project restricts who may set pipeline variables. Local references start with `.` or `/`. Pin `docker-auth` by digest, because it receives the password. | A missing registry falls through to Git. Partial tags are re-resolved on every run. An input-driven reference swaps code with no diff. A pipeline variable overrides a YAML `variables:` value. Git loading is deprecated and fetches on every run ([oci.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/oci.md), [dynamic.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/dynamic.md), [file.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/file.md)). Upstream step-runner CI single-sources `${{ vars.CHANGELOG_FUNC_IMG }}` as `...changelog:0.0.16`. | `glp \| xargs -0 -r grep -n -E 'func:' \| grep -v -E 'func:[[:space:]]*["'"'"']?(\.{1,2}(/\|["'"'"']?([[:space:]]\|$))\|/\|builtin://\|(localhost\|[A-Za-z0-9-]+\.[A-Za-z0-9.-]+\|[A-Za-z0-9-]+:[0-9]+)(:[0-9]+)?/[A-Za-z0-9._/-]+(:[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?\|@sha256:[0-9a-f]{64})["'"'"']?([[:space:]]\|$))'` prints only lines you then read. It flagged 10 of 10 planted wrong references, including `g/p:1.2.3` with no registry host and a short `@sha256:abc`. It passed every right form: quoted, `../x`, `.`, `localhost:5000/...`, and a trailing comment. For a bare `func:` line (the object form), require `oci:` with a semver `tag`. For a `${{ vars.X }}` hit, read the `variables:` line for `X`. | MUST |
| GL-FUNC-09 | Publish only through `builtin://function/oci/build` and then `builtin://function/oci/publish`, in two jobs with `function-image.tar` as an artifact. Gate both jobs on a tag that is the version in strict semver (no `v`, no `+build`). Never `docker push` or `crane` a function, and never overwrite or delete a published `major.minor.patch`. Fix a release by publishing the next patch, and cut release candidates as `X.Y.Z-rcN`. | A hand push breaks the tag-must-exist lookup (measured `MANIFEST_UNKNOWN`). The build rejects `v1.0`. Publish refuses to overwrite (exit 1). A release candidate moves only its own tag ([oci-publish.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/oci-publish.md)). | `glp \| xargs -0 -r grep -n -E '(docker\|podman)[[:space:]]+(push\|tag)\|crane[[:space:]]+(push\|copy\|tag\|delete)\|skopeo[[:space:]]+(copy\|delete)\|oras[[:space:]]+(push\|copy\|tag)\|regctl[[:space:]]+image[[:space:]]+copy'` is empty in function release jobs. It flagged all 9 planted push, tag, copy and delete forms, including `docker  push` with two spaces, `podman push`, `skopeo copy` and `oras push`. Reading: both builtins are present, and `CI_COMMIT_TAG` is gated by `^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$`. | MUST |
| GL-FUNC-10 | Before the first private `func:` or publish, authenticate with a `docker/auth` step. Never store `DOCKER_AUTH_CONFIG` as a File-type variable. Rely on a bare `DOCKER_AUTH_CONFIG` CI/CD variable only after the job log shows step-runner 0.47.0 or newer. | Step-runner 0.46.0 ignores the job variable in `ci` mode (measured 401). A bad value degrades to anonymous with only a warning ([docker-auth.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/docker-auth.md), [CHANGELOG](https://gitlab.com/gitlab-org/step-runner/-/blob/main/CHANGELOG.md)). The runner path is UNVERIFIED, so this rule is SHOULD. | Reading: each private `func:` or publish job has a preceding `docker/auth` step. The job log shows `step-runner version`. | SHOULD |
| GL-FUNC-11 | Declare every output in `spec.outputs`. Write output and export lines as JSON with `jq -n --arg`, not `echo`. Export only scalars. Return outputs from `exec` functions, because a `script` step has no outputs. In Moa, convert with `str()` before concatenating, and compare values of the same type. | An undeclared, missing or null output is an error. JSON built with `echo` breaks on quotes. Moa never coerces: `1 == "1"` is false, and `"n=" + 1` is an error (observed; [create](https://docs.gitlab.com/ci/functions/create/), [moa](https://docs.gitlab.com/ci/functions/moa/)). | `grep -n -E 'output_file\|export_file'` lines use `jq` or `printf '%s'`. Read each `${{ ... + ... }}` and `==` expression for operand types. The test (GL-FUNC-13) asserts `outputs.<name>`. | SHOULD |
| GL-FUNC-12 | Never rely on a later step to clean up after a failed step. Put a shell `trap` in the step that owns the resource, or move guaranteed cleanup to a classic job with `after_script`. | The first failure stops the list (rc 1, later steps never ran). No `always`, `setup` or `teardown` form has shipped (epic phase 3 "Not started"). | Reading: each function that creates a temp resource or logs in has a `trap`. The failure fixture is run-local `exp/e6.yml`. | SHOULD |
| GL-FUNC-13 | Test each function before release. Run `step-runner run ./<dir> --inputs k=v --step-results-file F`, assert `status` and `subStepResults[0].outputs`, add a negative test with a misspelt input, then delete F. Local references start with `.` or `/` (`./x`, `../x` or `.`), and inside a function they are relative to that function's directory. Do not build tooling on `step-runner ci`, which is documented as temporary and sees only `CI_`, `GITLAB_` and `DOCKER_` variables. | The docs have no testing section. The recipe ran green, and the missing type check on caller values makes a real call the only guard ([ci-integration.md](https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/ci-integration.md); [functions](https://docs.gitlab.com/ci/functions/): "Paths are relative to the calling function's directory"). | A test script or CI job calls `step-runner run` and asserts on the results JSON. `git ls-files -z -- '*func.yml' \| xargs -0 -r grep -n -E 'func:[[:space:]]*\./'`: read each hit. | SHOULD |
| GL-FUNC-14 | Treat a steps-results file as a secret. Do not pass `--write-steps-results` on jobs that handle tokens. If the file is kept, set `artifacts:access: developer` and `expire_in`. Do not count `sensitive: true` as redaction. | The file held the job token in inputs, outputs and env. `sensitive: true` did not mask it in the local CLI. Runner-path masking is UNVERIFIED ([ci-integration.md](https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/ci-integration.md): "may contain secrets"). | `git ls-files -z -- '*.yml' '*.yaml' \| xargs -0 -r grep -n -E 'write-steps-results\|step-results-file'`. For each hit, read the job for `access:` and `expire_in:`. | SHOULD |
| GL-FUNC-15 | A component published to other teams defaults to `script:` jobs. Any `run:` path sits behind an opt-in input, and the README states "Experiment" and the Runner 18.9 floor. | A `run:` job forces Experiment status and the runner floor on every consumer. Merged with gl-component-design rule 20; `GL-COMP` owns the component side. | `git ls-files -z -- 'templates/*' \| xargs -0 -r grep -n -E '^  run:'`: each hit needs a README match for `Experiment` and `18.9`, plus an input that turns it off. | SHOULD |
| GL-FUNC-16 | Take Functions facts only from the Functions pages, the runner install and feature-flag pages, and the step-runner Releases API. Never name `FF_USE_NATIVE_STEPS` or `gitlab-runner exec`, and never treat a CHANGELOG head as a release. | The README flag does not exist in runner `main`. `exec` was removed ("Command exec not found", 19.6.2). The CHANGELOG lists v0.47.0 before it is released (conflict 19). | `git ls-files -z -- '*.yml' '*.yaml' '*.sh' '*.toml' \| xargs -0 -r grep -I -n -E 'FF_USE_NATIVE_STEPS\|gitlab-runner exec'` is empty. Prose is left out on purpose, because a rule or doc may name a term to forbid it. A cited step-runner tag appears in `https://gitlab.com/api/v4/projects/52469398/releases`. | SHOULD |

### Dated facts

| Fact | Value (as of 2026-12) | URL | Source date |
|---|---|---|---|
| Feature name | GitLab Functions, formerly CI/CD Steps | https://docs.gitlab.com/ci/functions/ | fetched 2026-12-11 |
| Old docs path | `/ci/steps/` returns 301 to `/ci/functions/` (`curl -sI https://docs.gitlab.com/ci/steps/`) | https://docs.gitlab.com/ci/steps/ | 2026-12-11 |
| Maturity | Experiment, "subject to breaking changes"; README says not for production | https://docs.gitlab.com/ci/functions/ | 2026-12-11 |
| Beta target | Beta sits on the FY27 Q3 row "Support additional executors". A separate customer-requirement note under FY27 Q2 says the timeline is not final (page fetched via summary). | https://gitlab.com/groups/gitlab-org/-/epics/11535 | 2026-12-11 |
| `builtin://step/oci/*` | non-canonical alias, "still supported"; canonical is `builtin://function/oci/*` (!410) | https://gitlab.com/gitlab-org/step-runner/-/blob/main/CHANGELOG.md | clone 5404b74, 2026-12-10 |
| OCI loading floor | GitLab Runner 18.9 | https://docs.gitlab.com/ci/functions/ | 2026-12-11 |
| `run:` keyword history | introduced in GitLab 17.3 behind `pipeline_run_keyword`; flag removed in 17.5 | https://docs.gitlab.com/ci/yaml/#run | 2026-12-11 (entry itself stale) |
| Latest released step-runner | v0.46.0 (2026-11-27); v0.47.0 is in the CHANGELOG but not tagged | https://gitlab.com/api/v4/projects/52469398/releases | 2026-12-11 |
| `DOCKER_AUTH_CONFIG` job-variable fallback | only in v0.47.0 (unreleased) | https://gitlab.com/gitlab-org/step-runner/-/blob/main/CHANGELOG.md | 2026-12-10 |
| Expression output cap | 8 MiB (`output too large`), v0.46.0 | same CHANGELOG | 2026-11-27 |
| Latest gitlab-runner image | 19.6.2 (built 2026-12-02); `exec` subcommand absent | `docker run gitlab/gitlab-runner:latest --version` (status dive 2.8) | 2026-12-11 |
| `FF_USE_NATIVE_STEPS` | absent from the flag table and from `flags.go` on `main` | https://docs.gitlab.com/runner/configuration/feature-flags/ | 2026-12-11 |
| Manual step-runner install | needed on Shell, SSH, Kubernetes, VirtualBox, Parallels, Custom and Instance executors, and on Windows for the Docker family | https://docs.gitlab.com/runner/install/step-runner/ (summarised fetch) | 2026-12-11 |
| Git loading | "supported but deprecated"; removal planned, no date | https://docs.gitlab.com/ci/functions/ | 2026-12-11 |
| `action:` builtin | deprecated, "will be removed"; rewritten to `action-runner@main` | https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/action.md | clone 5404b74, 2026-12-10 |
| Undeclared caller input | error in v0.46.0 (spec page still says "silently dropped") | https://gitlab.com/gitlab-org/step-runner/-/blob/main/pkg/runner/function/step.go | 2026-12-10 |
| Function catalog | none; discovery is by registry path only | https://docs.gitlab.com/ci/functions/examples/ | 2026-12-11 |
| Schema lint gap | check-jsonschema 0.40.0 `vendor.gitlab-ci` accepts `script`+`run` together and `step:` | https://github.com/python-jsonschema/check-jsonschema | 2026-12-11 |

## Applied to the fleet

Measured surface: 0 `func.yml`, 0 `step.yml`, 0 `.gitlab-ci.yml` across the 21 `ocx-sh/*` and `grimoire-rs/*` repositories (`find ocx-sh grimoire-rs -name func.yml -o -name step.yml -o -name .gitlab-ci.yml`, pruning `node_modules`, `target`, `worktrees`, `.git`; 2026-12-11). This matches [catalog-inventory.md:19](ci-audit/catalog-inventory.md) (0 files on step-runner or Functions).

| Rule | Status | Evidence |
|---|---|---|
| GL-FUNC-01..16 on fleet pipelines | not applicable; no GitLab surface | measurement above |
| GL-FUNC-05, -06 | **violated by the catalog (grimoire-lore, a fleet repository)** | `skills/shell-quality-reference/ci.md:257` (SH-CI-29) says "The runner exports variables as environment, so only the shell can inject". Inside a `run:` step this is false twice: `${{ vars.CI_COMMIT_MESSAGE }}` injects before the shell, and `$CI_*` is empty. An agent following SH-CI-29 in a Functions job writes `"$CI_COMMIT_TITLE"` (empty) or moves the value into `${{ }}` (injectable). |
| GL-FUNC-05 gate coverage | **violated by the catalog** | `skills/shell-quality-reference/checks/ci-gl-extract.py:112` extracts only `before_script`, `script` and `after_script`. `run:` step `script:` bodies never reach the SH-CI-28 ShellCheck gate. `rules/shell-quality.md:19-20` loads on `.gitlab-ci.yml` but not on `func.yml`. |
| GL-FUNC-02, -08 | **violated by an agent draft** | [ci-agent-authoring-failures.md:102](ci-cross-platform/ci-agent-authoring-failures.md): a cold draft wrote `step: gitlab.com/my-group/steps/greet@v1` (old name, Git reference). 1 of 1 Functions drafts was wrong, and no tool flagged it (`:157`). |
| GL-FUNC-08 | **conflicts with a sibling recommendation** | [ci-agent-authoring-failures.md:202](ci-cross-platform/ci-agent-authoring-failures.md) rule 12 prescribes `registry.gitlab.com/...:1`. GL-FUNC-08 supersedes it, because `:1` floats. |
| GL-FUNC-02 (exemplars, not fleet) | violated upstream | step-runner repo: `dist/steps/script/func.yml` uses `${{step_dir}}`, and two `step.yml` remain. `gl-c-script` is a Git-loaded `step.yml` from 2025-01-30 ([gitlab-exemplars.md](ci-audit/gitlab-exemplars.md) section 7). Agents copying them learn the old names. |
| All GL-FUNC | **new commitments** | catalog has 0 Functions rows ([catalog-inventory.md:159](ci-audit/catalog-inventory.md)); they land in `gitlab-ci-quality` (01, 03, 04, 05, 08) and `gitlab-ci-quality-reference/functions.md` (all 16), plus the `gitlab-function-author` skill |

## AI-agent failure modes

Ranked by how often each class bites, with the check that catches each.

1. **Stale-era vocabulary.** The agent writes `step:`, `step.yml`, `step_dir`, `job.X`, `builtin://step/`, "CI/CD Steps", "Beta", `gitlab-runner exec` or `FF_USE_NATIVE_STEPS`. Mechanism: the rename (2025-12) postdates the training corpus. Docs (`ci/yaml#run`, README) and upstream repositories still carry the old names, and schema and local tools accept them. Measured: 1 of 1 cold drafts. *Check:* the GL-FUNC-02 and GL-FUNC-16 greps. No linter catches this.
2. **GitHub Actions habits applied to GitLab.**
   - The agent reads `${{ }}` as GitHub-like and puts it into `script:` (GL-FUNC-05 awk).
   - It treats `:1` as a pin, the major-tag habit (GL-FUNC-08 grep).
   - It writes `action:` or `uses:` (GL-FUNC-03 grep).
   - It reaches for `$CI_*` as environment (GL-FUNC-06 grep plus reading).
   - It adds component `spec:inputs` keys (`description`, `options`, `regex`) to `func.yml` (GL-FUNC-07 schema).
   - It writes hyphenated names (GL-FUNC-07 schema).
3. **Trusting a tool that passes, or docs that show it.**
   - check-jsonschema accepts `script`+`run` and `step:`, and `gitlab-ci-local` reports "must have script".
   - `sensitive: true` looks like redaction.
   - The official docs put `${{ vars.FRIEND }}` in a `script:` body.

   *Check:* the explicit awk and grep checks (GL-FUNC-04, -05), the planted-payload test in GL-FUNC-13, and GL-FUNC-14.
4. **Docker and OCI habits.**
   - `docker push` as `latest`.
   - Republishing the same version.
   - A `v`-prefixed version.
   - `DOCKER_AUTH_CONFIG` as a File variable.
   - Credentials as publish inputs.

   *Check:* the GL-FUNC-09 grep and tag regex, and reading for GL-FUNC-10. The `MANIFEST_UNKNOWN` error at consume time is the runtime tell.
5. **Wrong control-flow and contract assumptions.**
   - Later steps run after a failure.
   - Undeclared inputs are dropped.
   - Caller types are checked.
   - Moa coerces `1 == "1"`.
   - `./` resolves from the project root.

   *Check:* the GL-FUNC-13 recipe (positive, typo-negative and failure fixtures) and reading for GL-FUNC-11 and -12.

## Open questions

### Needs an owner decision

- **Edit the shell-quality set.** Should SH-CI-29 (`skills/shell-quality-reference/ci.md:257`) get a scope line ("not inside `run:` steps; see GL-FUNC-05/06")? Should `ci-gl-extract.py` also extract `run:` step `script:` bodies? Either change edits another set, so the owner's consent is required.
- **Same-org pin form.** GL-FUNC-08 lets same-org functions use full semver, which is immutable only because the publish step refuses overwrites. The stricter option is digest-only everywhere. Decide one policy.
- **Agent refusal in `gitlab-function-author`.** The map has the skill refuse to make Functions a production default without consent (GL-FUNC-01). Confirm that a refusal, not a warning, is the wanted behaviour.

### Deserves another research round

- **Real runner integration (glf-runner):** run a `run:` job on gitlab-runner 19.x with the docker executor and a GitLab instance. Settle these points:
  - Does the helper run `run:` with no manual install?
  - Does `vars` hold non-prefixed variables?
  - Is a `DOCKER_AUTH_CONFIG` CI/CD variable read?
  - Does the gRPC path mask `sensitive` and computed outputs?
  - Is `func_dir` absolute?

  The answers would promote GL-FUNC-10 and -14 to MUST.
- **Pipeline-creation lint (gl-lint-calibration):** does the CI Lint API reject `script`+`run` in one job, and an inherited `default: before_script`? Today the rejection is from the docs, not from an execution.
- **Multi-arch fallback (glf-publish):** spec `resource-resolution.md` says the step falls back to `generic/generic`. The Functions page says "If no match is found, the step fails". Publish and consume a `generic/generic` image to settle it.
- **Re-check after step-runner v0.47.0 ships:** the auth fallback, the undeclared-input behaviour, and the Moa type-trap fixtures.
- **glf-cache-artifacts (deferred):** how `cache:`, `artifacts:` and `services:` interact with `run:` jobs. Wait for Beta.

## Sub-artifacts

- [gl-functions-status-adoption.md](ci-gitlab-functions/gl-functions-status-adoption.md): name and rename map, Experiment maturity, runner and executor support, `run:` rules, the `action:` trap, Functions versus Components, and conflicts 19, 20 and 22.
- [gl-functions-run-local.md](ci-gitlab-functions/gl-functions-run-local.md): a real step-runner 0.46.0 run covering `func.yml` shape, schema fields, undeclared inputs, contexts, injection, outputs, failure behaviour, Moa traps, results-file leakage, lint and the test recipe.
- [gl-functions-publish-pin.md](ci-gitlab-functions/gl-functions-publish-pin.md): OCI build and publish against `registry:2`, no-overwrite and release-candidate tags, the Git fall-through, digest versus semver pinning, dynamic references, private-registry auth and the absence of a catalog.
- [scratch/](ci-gitlab-functions/scratch/): fixtures, planted wrong and right files, and captured outputs for all three dives.

## Key sources

- https://docs.gitlab.com/ci/functions/ (status, rename, `run:` rules, contexts)
- https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/functions/_index.md (verbatim docs source)
- https://docs.gitlab.com/ci/functions/create/ (`func.yml`, outputs, build and publish)
- https://docs.gitlab.com/ci/functions/moa/ (expression types)
- https://docs.gitlab.com/runner/install/step-runner/ (executors needing a manual install)
- https://docs.gitlab.com/runner/configuration/feature-flags/ (no `FF_USE_NATIVE_STEPS`)
- https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/oci.md (Git fall-through, tag-must-exist)
- https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/resource-resolution.md (only digest and full semver cached)
- https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/oci-publish.md (no overwrite, release-candidate tags)
- https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/script.md (`${{ }}` then `bash -c`)
- https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/ci-integration.md (`ci` mode, allowlist, results file holds secrets)
- https://gitlab.com/gitlab-org/step-runner/-/blob/main/schema/v1/spec.json (allowed input fields)
- https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/action.md (deprecated `action:`)
- https://gitlab.com/api/v4/projects/52469398/releases (released versions)
- https://gitlab.com/groups/gitlab-org/-/epics/11535 (roadmap: conditionals, setup and teardown, Beta)

## Revision log

2026-12-11. Inputs: [refute-facts.md](ci-gitlab-functions/refute-facts.md) and [refute-checks.md](ci-gitlab-functions/refute-checks.md). No rule was deleted, no ID was renumbered, and no severity changed. Every revised check was extracted verbatim from this file and re-run on two planted git repositories. The wrong one held the refuters' `w5`, `w5b`, `w8`, `w9` and `w16` files plus `step:`, `step_dir`, `job.id`, `builtin://step/` and a `step.yml`. The right one held `r5`, `r8`, `r9`, two GitHub workflows (`${{ job.status }}`, `actions/github-script`), quoted and `../` references, and a prose file that names `FF_USE_NATIVE_STEPS`. Each check flagged every planted wrong line and stayed silent on the right repository.

| Refutation | Decision | Change |
|---|---|---|
| Facts, GL-FUNC-02: `builtin://step/` is not deprecated, and the rename table has no builtin row | accepted | Re-checked the CHANGELOG (lines 165-166: "still supported", !410) and the docs source (rename table lines 128-131, no builtin row). Rationale now calls `builtin://step/oci/*` a non-canonical alias and cites !410. A dated-fact row was added. MUST stands, because the rule bans non-canonical names. |
| Facts, Dated facts "Beta target": caveat misattributed | accepted | Row reworded. Beta sits on the FY27 Q3 "Support additional executors" row, and the "not final" note belongs to a separate FY27 Q2 customer-requirement note. |
| Facts, minor: `/ci/steps` 301 not stated on the cited page | accepted | Re-ran `curl -sI` (301, `location: /ci/functions/`). The fact moved to its own row that cites the curl. |
| Facts, minor: "supported but deprecated" not seen verbatim | rejected | The raw docs source line 264 reads "supported but deprecated", and line 345 states removal is planned. The quote stands. |
| Checks, GL-FUNC-08 A: registry-less `g/p:1.2.3` passes | accepted | The host must now hold a dot or a port, or be `localhost`. Observed red. |
| Checks, GL-FUNC-08 B: quoted right reference goes red | accepted | Optional `"` or `'` allowed. Observed silent on both quote forms. |
| Checks, GL-FUNC-08 C: `../x` and `.` go red | accepted | Re-checked `func_ref/file.md:11` ("starts with `.`, `/`") and upstream `func: ../greeting`. Allow-list extended. GL-FUNC-13 text now says "start with `.` or `/`". |
| Checks, GL-FUNC-08 D: upstream uses a pinned `${{ vars.X }}` | accepted in part | `func: ${{ vars.X }}` is allowed when the repository's own `variables:` pins `X` and pipeline-variable overrides are restricted. A pipeline variable outranks a YAML value, so an unrestricted override still swaps code with no diff. `${{ inputs.* }}` and step-output references stay banned. The grep still prints `vars` hits for reading. Also added: a short `@sha256:abc` is red. |
| Checks, GL-FUNC-02: `${{ job.status }}` in GitHub workflows goes red | accepted | The check now runs on `glp` (GitLab files only). The `step.yml` listing is narrowed to `'step.yml' '*/step.yml'`, so `build-step.yml` no longer matches. |
| Checks, GL-FUNC-05 A: `actions/github-script` `script:` goes red | accepted | The check now runs on `glp`. |
| Checks, GL-FUNC-05 B: the `exec` grep misses block-list `- bash`/`- -c` and `-ec` | accepted | The one-line grep was replaced with an awk over each `command:` block that flags a `-c`-style flag together with `${{`. It was red on flow `-c`, block-list `-c`, `-ec` and `/bin/sh -c`, and silent on argv `[echo, "${{ inputs.y }}"]`. |
| Checks, GL-FUNC-07: the verification points at a scratch `lint.py` | accepted | Replaced with a self-contained `bash` loop: an awk split, then `uvx check-jsonschema` against the upstream raw schema URLs. It was red on a hyphen-only input name (no `description`) and on a one-document file, and silent on the right file. The `description\|options\|regex` grep was dropped, because the schema run covers it. |
| Checks, GL-FUNC-16: an unscoped grep hits the ruleset's own prose and binaries | accepted | Pathspec `'*.yml' '*.yaml' '*.sh' '*.toml'` plus `grep -I`. A prose file naming the term is silent. |
| Checks, GL-FUNC-09: `docker  push`, `podman push`, `skopeo copy`, `oras push` and `regctl` are missed | accepted | Regex broadened with `[[:space:]]+` and the extra tools. All 9 planted forms were red, and `r9` was silent. The scope moved to `glp`, which adds `templates/`. |
| Checks, note: upstream's own CI breaks GL-FUNC-02 and -05 | no change | The refuter did not refute on it. Those are pre-rename files with measured injection. |
| Checks, unverified: `xargs -r` on BSD | no change | Not tested. macOS `xargs` accepts `-r`. |
