---
title: "GitLab Functions (formerly CI/CD Steps): consolidated position and GL-FUNC ruleset"
topic: ci-gitlab-functions
model: claude-opus-5-5
date: 2026-12-11
consolidates:
  - .agents/research/ci-gitlab-functions/gl-functions-status-adoption.md
  - .agents/research/ci-gitlab-functions/gl-functions-run-local.md
  - .agents/research/ci-gitlab-functions/gl-functions-publish-pin.md
  - .agents/research/ci-gitlab-functions/glf-runner.md (wave 2)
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

1. **Experiment, gated.** As of 2026-12, GitLab Functions (formerly CI/CD Steps) is an Experiment. OCI loading arrived in GitLab Runner 18.9. An agent writes `run:`/`func:` only when the user asks for Functions, or consents after hearing "Experiment". Otherwise it writes `script:` ([functions](https://docs.gitlab.com/ci/functions/)). On the docker executor on Linux, a `run:` job needs no step-runner install and no feature flag: the helper image is the step runner (measured on Runner 19.6.2, whose helper embeds step-runner 0.46.0; [glf-runner](ci-gitlab-functions/glf-runner.md) section 3).
2. **The Functions page is the authority.** The `ci/yaml#run` entry is stale (`step:`, "Runner 17.1"). The step-runner README is stale too (`FF_USE_NATIVE_STEPS` appears in neither the runner flag table nor `flags.go`, and a `run:` job ran on Runner 19.6.2 with no flag). Cite the yaml page for history only. Settles scout conflicts 20 and 22. Two Functions page sentences are incomplete, and the measured run decides both. "If no match is found, the step fails" omits the `generic/generic` fallback that [resource-resolution.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/resource-resolution.md) describes, and the fallback ran. "Set the `DOCKER_AUTH_CONFIG` environment variable" holds only for process environment, and a CI/CD variable of that name was ignored (GL-FUNC-10, -17).
3. **`${{ }}` is textual and it injects.** Substitution happens before the shell starts (`bash -c` per [script.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/script.md), `/bin/sh` on an image without bash, measured on alpine). `$(id)` and `"; touch x; "` in an input or in `vars.CI_COMMIT_MESSAGE` were executed in the local run, and `$(touch ...)` in a commit message executed on Runner 19.6.2. `env:` indirection and `exec` argv stayed inert, so they are the only safe channels. This reverses the GitHub habit of reading `${{ }}` as data, and the official docs example (`script: echo 'Hi ${{ vars.FRIEND }}!'`) shows the unsafe form.
4. **Pin by digest or full semver with an explicit registry.** `:1`, `:1.2`, `:latest` and untagged references are re-resolved on every run. A reference without a registry falls through to deprecated Git. Dynamic `func: ${{ inputs.* }}` hides what runs. A `${{ vars.X }}` reference is allowed only when the repository itself pins `X`, as step-runner's own CI does. This overrides the `:1` example in ci-agent-authoring-failures rule 12 and in the GitLab examples page, because only digest and `major.minor.patch` references are cached and stay fixed ([resource-resolution.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/resource-resolution.md); measured).
5. **Code over spec doc.** Undeclared caller inputs are an error in step-runner v0.46.0, not "silently dropped" as the spec page and the exemplar audit say (settles conflict 21). Caller value types are still not checked, so a test must call each function.
6. **`vars` holds all job variables under the runner.** Measured on Runner 19.6.2: `vars` held a `variables:` key, a non-prefixed project variable and `CI_COMMIT_SHA`. Shell `$X` was empty for all of them, and `${{ env.X }}` failed with `attribute not found` (glf-runner section 4). The `CI_`/`GITLAB_`/`DOCKER_` prefix filter applies only to a manually installed step-runner and to local `step-runner ci` mode ([install page](https://docs.gitlab.com/runner/install/step-runner/)). The status dive and the exemplar audit attributed that filter to the Functions page. That page's own example reads `${{ vars.FRIEND }}` from a non-prefixed variable (docs source lines 232-237 and 423).
7. **Functions live inside `gitlab-ci-quality`.** The map keeps them out of a rule of their own until Beta. Put 01, 03, 04, 05 and 08 into the index rule. The rest goes into `gitlab-ci-quality-reference/functions.md`. GL-FUNC-10 and -14 became MUST in wave 2 but stay in the reference file, because they fire only on private registries and on functions that handle secrets.
8. **Registry auth and redaction are MUST now.** On Runner 19.6.2, a `DOCKER_AUTH_CONFIG` CI/CD variable did not authenticate a `func:` pull (401), and a `docker/auth` step did. `sensitive: true` hid nothing in the job log. Only a masked CI/CD variable was replaced, with its base64 form, and a reversed copy printed in clear (glf-runner sections 5 and 6). GL-FUNC-10 and -14 are promoted to MUST.
9. **`default:` scripts are dropped in silence.** The GitLab 19.6.3 Lint API and pipeline creation reject job-level `script`, `before_script` or `after_script` next to `run:`. They accept a top-level or `default:` `before_script`/`after_script`, and the runner then does not run it, with no warning (glf-runner section 8). GL-FUNC-04 now covers both forms. This settles the wave 1 lint-calibration question.
10. **Documented gaps (as of 2026-12-11).** The measured stack is one combination: GitLab CE 19.6.3, Runner 19.6.2, docker executor, Linux amd64. These paths are not measured: gitlab.com (19.7), Runner 18.9 to 19.5, the Kubernetes, Shell and Windows executors, the steps-results file on the runner path, publish auth on the runner, and `cache:`/`artifacts:`/`services:` with `run:`. No rule claims those paths behave like the measured one. GL-FUNC-10 and -14 state their own gap.

## The ruleset

Prefix `GL-FUNC`. Verification greps assume repository root and GNU or BSD
grep/awk; the two awk checks were run on a planted fixture (scratchpad, flagged
exactly the wrong jobs). Table cells write `\|` for a pipe; type `|`.

Checks for GL-FUNC-02, -05, -07, -08, -09, -10, -14 and -17 list only GitLab
files, so a GitHub workflow (`${{ job.status }}`, `actions/github-script`) is
not read.
Define this once per shell:

```sh
glp() { git ls-files -z -- '*.gitlab-ci.yml' '.gitlab/*.yml' '.gitlab/*.yaml' 'templates/*.yml' 'templates/*.yaml' 'func.yml' '*/func.yml' 'step.yml' '*/step.yml'; }
```

In the 2026-12-11 revision, each revised check was run on a planted wrong
repository and a planted right repository. The wrong one went red on every
planted defect. The right one stayed silent, and it held GitHub workflows too.
In wave 2 (2026-12-11), the new checks for GL-FUNC-04, -10, -14 and -17 were
run on the glf-runner fixtures (the twelve `q6/*.yml` files, the generic and
arm64 publish pipelines) plus a planted `func.yml` and a GitHub workflow with a
`linux/amd64` key. The GL-FUNC-04 default-script awk flagged exactly the five
files the server accepts and the runner skips, under gawk and mawk. See the
revision log.

| ID | Rule | Rationale (failure prevented) | Verification | Severity |
|---|---|---|---|---|
| GL-FUNC-01 | Write `run:` with `func:` only when the user asked for GitLab Functions or consented after being told "Experiment, subject to breaking changes, needs Runner 18.9 or newer"; otherwise write `script:`. Every Functions answer states the dated status. | Agents recall Steps as Beta or GA and ship an Experiment as a production default ([functions](https://docs.gitlab.com/ci/functions/), [README](https://gitlab.com/gitlab-org/step-runner/-/raw/main/README.md): "should not be used for production workloads yet"). The banner was re-fetched unchanged on 2026-12-11 (glf-runner section 2). | Reading: task or MR text holds the consent and runner version. `git ls-files -z -- '*.yml' '*.yaml' \| xargs -0 -r grep -n -E '^[[:space:]]+(-[[:space:]]+)?func:'` hits only files tied to a named pilot. | MUST |
| GL-FUNC-02 | Use the 2026 names only: `func:`, `func.yml`, `${{ func_dir }}`, `${{ vars.X }}`, `builtin://function/oci/build` and `builtin://function/oci/publish`. Never emit `step:`, `step.yml`, `${{ step_dir }}`, `${{ job.X }}` or `builtin://step/...`. | The old names still parse, so the schema (check-jsonschema 0.40.0 `vendor.gitlab-ci`) accepts them. `step:`, `step.yml`, `step_dir` and `job.X` are deprecated ([rename table](https://docs.gitlab.com/ci/functions/); step-runner [#334](https://gitlab.com/gitlab-org/step-runner/-/issues/334)). As of 2026-12, `builtin://step/oci/*` is a non-canonical alias that is "still supported", not deprecated ([CHANGELOG](https://gitlab.com/gitlab-org/step-runner/-/blob/main/CHANGELOG.md) !410). A `step:` key also passes the GitLab 19.6.3 Lint API and runs on Runner 19.6.2, so nothing warns the author (glf-runner section 8). | `glp \| xargs -0 -r grep -n -E '^[[:space:]]*(-[[:space:]]+)?step:[[:space:]]\|\$\{\{[[:space:]]*(step_dir\|job\.)\|builtin://step/'` is empty, and `git ls-files -- 'step.yml' '*/step.yml'` is empty. | MUST |
| GL-FUNC-03 | Never write the `action:` step form. Replace it with a function or a `script` step. | It is deprecated, it always fetches `components/action-runner` at `main`, and it cannot be pinned, so unpinned third-party code runs ([action.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/action.md)). | `git ls-files -z -- '*.yml' '*.yaml' \| xargs -0 -r grep -n -E '^[[:space:]]*(-[[:space:]]+)?action:\|action-runner'` is empty. | MUST |
| GL-FUNC-04 | Keep job-level `script`, `before_script` and `after_script` out of any job with `run:`. Never expect a top-level or `default:` `before_script` or `after_script` to run in a `run:` job; put that setup or cleanup in a `run:` step. To migrate, move the old lines into `run: [{name, script}]` steps first, then replace one step at a time with `func:`. | GitLab rejects the job-level mix at pipeline creation, but the JSON schema does not catch it (measured `gitlab-ci.both.yml` -> ok) ([functions](https://docs.gitlab.com/ci/functions/)). The rejection is measured on GitLab 19.6.3 (Lint API and pipeline creation: `these keys cannot be used together: script, run`). The same server accepts a `default:` or top-level `before_script`/`after_script` with a `run:` job, and Runner 19.6.2 skipped both with no warning (glf-runner section 8). | Job level: `git ls-files -z -- '*.gitlab-ci.yml' '.gitlab/ci/*' 'templates/*' \| xargs -0 -r awk '/^[^ #-][^:]*:/{job=$0;r=0;s=0;p=0} /^  run:/{r=1} /^  (before_\|after_)?script:/{s=1} r&&s&&!p{print FILENAME": "job;p=1}'` prints nothing. It assumes 2-space job indent, so read the hits. Top level and `default:`: `git ls-files -z -- '*.gitlab-ci.yml' '.gitlab/ci/*' 'templates/*' \| xargs -0 -r awk 'FNR==1{if(r&&b)print p; r=0;b=0;d=0;p=FILENAME} /^default:/{d=1;next} /^[^ #]/{d=0} /^[[:space:]]+run:/{r=1} d&&/^[[:space:]]+(before\|after)_script:/{b=1} /^(before\|after)_script:/{b=1} END{if(r&&b)print p}'` prints each file that holds a `run:` job and an inherited script. Read each hit: it is a false hit when those scripts serve only classic jobs. | MUST |
| GL-FUNC-05 | Never put a `${{ }}` that carries inputs, vars or step outputs into a `script:` body, or into an `exec` `command` that starts with `bash -c` or `sh -c`. Map the value to `env:` and read `"$VAR"`, or pass it as an `exec: command:` argv element. | Expansion is textual and runs before the shell. Planted `$(id)`, quote-break and `CI_COMMIT_MESSAGE` payloads executed and created proof files (run-local section 6, [script builtin](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/script.md)). Reproduced on Runner 19.6.2: a commit message with `$(touch /tmp/pwned-q7b)` created the file through `${{ vars.CI_COMMIT_MESSAGE }}`, and the `env:` copy printed it inert (glf-runner section 9). | Script bodies: `glp \| xargs -0 -r awk '{i=match($0,/[^ ]/)} b&&$0~/[^ ]/&&i<=si{b=0} /^[[:space:]]*(-[[:space:]]+)?script:/{b=1;si=match($0,/[^ -]/)} b&&/\$\{\{/{print FILENAME":"FNR": "$0}'` prints nothing. `exec` commands, flow and block-list forms: `glp \| xargs -0 -r awk 'FNR==1{if(c&&s&&e)print f":"l; c=0} {i=match($0,/[^ ]/)} c&&/[^ ]/&&i<=ci{if(s&&e)print f":"l; c=0} /^[[:space:]]*(-[[:space:]]+)?command:/{c=1;ci=match($0,/[^ -]/);l=FNR;f=FILENAME;s=0;e=0} c&&/(^\|[^A-Za-z0-9_-])-[a-z]*c([^A-Za-z0-9_]\|$)/{s=1} c&&/\$\{\{/{e=1} END{if(c&&s&&e)print f":"l}'` prints each `command:` that holds both a `-c`-style flag (`-c`, `-ec`, `-lc`) and `${{`. Read each hit. A non-shell `-c` flag with argv input is a false hit. | MUST |
| GL-FUNC-06 | Read CI/CD job variables, prefixed or not, only as `${{ vars.NAME }}`. Never use `${{ env.CI_* }}`, or `${{ env.NAME }}` for any other job variable. Inside a `run:` script step, never use `$CI_*` or another job variable as `$NAME` without an `env:` mapping. | Job variables are not environment variables in a function. `env.CI_COMMIT_SHA` fails with `attribute not found`, and shell `$CI_COMMIT_SHA` is empty (observed; [functions](https://docs.gitlab.com/ci/functions/): "CI/CD job variables are not available as environment variables"). On Runner 19.6.2 the same held for a non-prefixed `variables:` key: `${{ env.PLAINVAR }}` failed, and shell `$PLAINVAR` was empty (glf-runner section 4). | `git ls-files -z -- '*.yml' '*.yaml' \| xargs -0 -r grep -n -E '\$\{\{[[:space:]]*env\.(CI\|GITLAB)_'` is empty. Reading: every other `${{ env.X }}` names an OS variable (`PATH`, `HOME`, proxy, locale), an export or an `env:` key. Every `$CI_` or other job variable inside a `run:` step's script has an `env:` line that maps it. | MUST |
| GL-FUNC-07 | Write `func.yml` as exactly two YAML documents: `spec:` then one `exec:` or `run:` definition. Give every input and output an explicit `type` (`string`, `number`, `boolean`, `struct` or `array`). Use only the keys `type`, `default` and `sensitive`. Name steps, inputs, outputs and env keys to match `^[a-zA-Z_][a-zA-Z0-9_]*$`. Document inputs in a README. | `description`, `options`, `regex` and hyphenated names are schema errors, and the runtime rejects them too (planted `bad/*.json`; [spec.json](https://gitlab.com/gitlab-org/step-runner/-/blob/main/schema/v1/spec.json)). This is the habit carried over from component `spec:inputs`. | This loop prints nothing. It splits each `func.yml` at `---`, then validates document 1 against `spec.json` and document 2 against `step.json`: `U=https://gitlab.com/gitlab-org/step-runner/-/raw/main/schema/v1; git ls-files -z -- 'func.yml' '*/func.yml' \| while IFS= read -r -d '' f; do t=$(mktemp -d); awk -v t="$t" '/^---[[:space:]]*$/{n++;next} {print > (t "/d" n+0 ".yaml")}' "$f"; [ "$(ls "$t" \| wc -l)" -eq 2 ] \|\| echo "$f: not two documents"; uvx -q check-jsonschema --schemafile "$U/spec.json" "$t/d0.yaml" >/dev/null 2>&1 \|\| echo "$f: spec FAIL"; uvx -q check-jsonschema --schemafile "$U/step.json" "$t/d1.yaml" >/dev/null 2>&1 \|\| echo "$f: definition FAIL"; rm -r "$t"; done`. It needs `bash` and `uvx`. | MUST |
| GL-FUNC-08 | Reference a function by OCI with an explicit registry host. Third-party functions pin `@sha256:<64 hex>` with the tag as a comment. Same-org functions pin `:MAJOR.MINOR.PATCH`. Never write Git short or `git:` references, untagged references, `:latest`, `:MAJOR` or `:MAJOR.MINOR`. Never write `func: ${{ inputs.* }}` or a step-output reference. Write `func: ${{ vars.X }}` only when `X` is set in this repository's own `variables:` to a reference that meets this rule, and the project restricts who may set pipeline variables. Local references start with `.` or `/`. Pin `docker-auth` by digest, because it receives the password. | A missing registry falls through to Git. Partial tags are re-resolved on every run. An input-driven reference swaps code with no diff. A pipeline variable overrides a YAML `variables:` value. Git loading is deprecated and fetches on every run ([oci.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/oci.md), [dynamic.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/dynamic.md), [file.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/file.md)). Upstream step-runner CI single-sources `${{ vars.CHANGELOG_FUNC_IMG }}` as `...changelog:0.0.16`. | `glp \| xargs -0 -r grep -n -E 'func:' \| grep -v -E 'func:[[:space:]]*["'"'"']?(\.{1,2}(/\|["'"'"']?([[:space:]]\|$))\|/\|builtin://\|(localhost\|[A-Za-z0-9-]+\.[A-Za-z0-9.-]+\|[A-Za-z0-9-]+:[0-9]+)(:[0-9]+)?/[A-Za-z0-9._/-]+(:[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?\|@sha256:[0-9a-f]{64})["'"'"']?([[:space:]]\|$))'` prints only lines you then read. It flagged 10 of 10 planted wrong references, including `g/p:1.2.3` with no registry host and a short `@sha256:abc`. It passed every right form: quoted, `../x`, `.`, `localhost:5000/...`, and a trailing comment. For a bare `func:` line (the object form), require `oci:` with a semver `tag`. For a `${{ vars.X }}` hit, read the `variables:` line for `X`. | MUST |
| GL-FUNC-09 | Publish only through `builtin://function/oci/build` and then `builtin://function/oci/publish`, in two jobs with `function-image.tar` as an artifact. Gate both jobs on a tag that is the version in strict semver (no `v`, no `+build`). Never `docker push` or `crane` a function, and never overwrite or delete a published `major.minor.patch`. Fix a release by publishing the next patch, and cut release candidates as `X.Y.Z-rcN`. | A hand push breaks the tag-must-exist lookup (measured `MANIFEST_UNKNOWN`). The build rejects `v1.0`. Publish refuses to overwrite (exit 1). A release candidate moves only its own tag ([oci-publish.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/oci-publish.md)). The two-job shape with the `function-image.tar` artifact ran build, publish and consume on Runner 19.6.2 (glf-runner section 10). | `glp \| xargs -0 -r grep -n -E '(docker\|podman)[[:space:]]+(push\|tag)\|crane[[:space:]]+(push\|copy\|tag\|delete)\|skopeo[[:space:]]+(copy\|delete)\|oras[[:space:]]+(push\|copy\|tag)\|regctl[[:space:]]+image[[:space:]]+copy'` is empty in function release jobs. It flagged all 9 planted push, tag, copy and delete forms, including `docker  push` with two spaces, `podman push`, `skopeo copy` and `oras push`. Reading: both builtins are present, and `CI_COMMIT_TAG` is gated by `^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$`. | MUST |
| GL-FUNC-10 | Before the first private `func:` or publish, authenticate with a `builtin://docker/auth` step whose `password` comes from a masked CI/CD variable through `${{ vars.X }}`. Never store `DOCKER_AUTH_CONFIG` as a File-type variable. Rely on a bare `DOCKER_AUTH_CONFIG` CI/CD variable only after the runner's bundled step-runner is 0.47.0 or newer. | Step-runner 0.46.0 ignores the job variable in `ci` mode (measured 401). On Runner 19.6.2, whose helper bundles step-runner 0.46.0, a Variable-type `DOCKER_AUTH_CONFIG` was set and the `func:` pull still failed with `UNAUTHORIZED ... no credentials were found`. The same pull after a `docker/auth` step ran (glf-runner section 5). The Functions page asks for an "environment variable", and a CI/CD variable is not one inside a function. A bad value degrades to anonymous with only a warning ([docker-auth.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/docker-auth.md), [CHANGELOG](https://gitlab.com/gitlab-org/step-runner/-/blob/main/CHANGELOG.md)). Gap: publish auth on the runner is not measured; the local publish 401 (publish-pin section 7) and the v0.47.0 CHANGELOG text say it behaves the same. | Reading: each private `func:` or publish job has a preceding `docker/auth` step. `glp \| xargs -0 -r grep -n -E 'DOCKER_AUTH_CONFIG\|docker/auth\|docker-auth'` lists the auth surface to read. Bundled version: `docker run --rm --entrypoint '' <helper image from the job log's "Using helper image" line> sh -c 'strings $(which gitlab-runner-helper) \| grep step-runner'`. | MUST |
| GL-FUNC-11 | Declare every output in `spec.outputs`. Write output and export lines as JSON with `jq -n --arg`, not `echo`. Export only scalars. Return outputs from `exec` functions, because a `script` step has no outputs. In Moa, convert with `str()` before concatenating, and compare values of the same type. | An undeclared, missing or null output is an error. JSON built with `echo` breaks on quotes. Moa never coerces: `1 == "1"` is false, and `"n=" + 1` is an error (observed; [create](https://docs.gitlab.com/ci/functions/create/), [moa](https://docs.gitlab.com/ci/functions/moa/)). | `grep -n -E 'output_file\|export_file'` lines use `jq` or `printf '%s'`. Read each `${{ ... + ... }}` and `==` expression for operand types. The test (GL-FUNC-13) asserts `outputs.<name>`. | SHOULD |
| GL-FUNC-12 | Never rely on a later step to clean up after a failed step. Put a shell `trap` in the step that owns the resource, or move guaranteed cleanup to a classic job with `after_script`. | The first failure stops the list (rc 1, later steps never ran). No `always`, `setup` or `teardown` form has shipped (epic phase 3 "Not started"). | Reading: each function that creates a temp resource or logs in has a `trap`. The failure fixture is run-local `exp/e6.yml`. | SHOULD |
| GL-FUNC-13 | Test each function before release. Run `step-runner run ./<dir> --inputs k=v --step-results-file F`, assert `status` and `subStepResults[0].outputs`, add a negative test with a misspelt input, then delete F. Local references start with `.` or `/` (`./x`, `../x` or `.`), and inside a function they are relative to that function's directory. Do not build tooling on `step-runner ci`, which is documented as temporary and sees only `CI_`, `GITLAB_` and `DOCKER_` variables. | The docs have no testing section. The recipe ran green, and the missing type check on caller values makes a real call the only guard ([ci-integration.md](https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/ci-integration.md); [functions](https://docs.gitlab.com/ci/functions/): "Paths are relative to the calling function's directory"). A `ci`-mode test under-reports `vars`, because the runner also passes non-prefixed variables. On the runner, `${{ func_dir }}` is absolute, and at job level it is the project directory (glf-runner sections 4 and 7). | A test script or CI job calls `step-runner run` and asserts on the results JSON. `git ls-files -z -- '*func.yml' \| xargs -0 -r grep -n -E 'func:[[:space:]]*\./'`: read each hit. | SHOULD |
| GL-FUNC-14 | Treat a steps-results file as a secret. Do not pass `--write-steps-results` on jobs that handle tokens. If the file is kept, set `artifacts:access: developer` and `expire_in`. Do not count `sensitive: true` as redaction. Pass a secret to a function only from a masked CI/CD variable, and never print or return a value derived from it (reversed, sliced, case-changed, hashed). | The file held the job token in inputs, outputs and env. `sensitive: true` did not mask it in the local CLI ([ci-integration.md](https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/ci-integration.md): "may contain secrets"). On Runner 19.6.2, a `sensitive: true` input and output printed in clear in the job log. Only a masked CI/CD variable became `[MASKED]`, inside function stdout and step outputs too, and so did its base64 form. Its reversal printed in clear (glf-runner section 6). Gap: the results file on the runner path is not measured. | `git ls-files -z -- '*.yml' '*.yaml' \| xargs -0 -r grep -n -E 'write-steps-results\|step-results-file'`. For each hit, read the job for `access:` and `expire_in:`. `glp \| xargs -0 -r grep -n -E 'sensitive:[[:space:]]*true'`: for each hit, read every caller. The value comes from `${{ vars.X }}` with `X` masked, and no step prints or outputs a transform of it. | MUST |
| GL-FUNC-15 | A component published to other teams defaults to `script:` jobs. Any `run:` path sits behind an opt-in input, and the README states "Experiment" and the Runner 18.9 floor. | A `run:` job forces Experiment status and the runner floor on every consumer. Merged with gl-component-design rule 20; `GL-COMP` owns the component side. | `git ls-files -z -- 'templates/*' \| xargs -0 -r grep -n -E '^  run:'`: each hit needs a README match for `Experiment` and `18.9`, plus an input that turns it off. | SHOULD |
| GL-FUNC-16 | Take Functions facts only from the Functions pages, the runner install and feature-flag pages, and the step-runner Releases API. Never name `FF_USE_NATIVE_STEPS` or `gitlab-runner exec`, and never treat a CHANGELOG head as a release. Print Runner 18.9 as the floor and Runner 19.6.2 (bundled step-runner 0.46.0) as the measured version; never print step-runner 0.47.0 as available. | The README flag does not exist in runner `main`, and a `run:` job ran on Runner 19.6.2 without it. `exec` was removed ("Command exec not found", 19.6.2). The CHANGELOG lists v0.47.0 before it is released (conflict 19), and no runner release bundles it as of 2026-12-11 (glf-runner sections 1 and 3). | `git ls-files -z -- '*.yml' '*.yaml' '*.sh' '*.toml' \| xargs -0 -r grep -I -n -E 'FF_USE_NATIVE_STEPS\|gitlab-runner exec'` is empty. Prose is left out on purpose, because a rule or doc may name a term to forbid it. A cited step-runner tag appears in `https://gitlab.com/api/v4/projects/52469398/releases`. Reading: each `0.47.0` mention in a rule or doc says "unreleased". | SHOULD |
| GL-FUNC-17 | Publish a function that holds only scripts once, under `platforms: generic/generic`. Publish a function that ships a native binary with one `platforms` entry per `os/arch` its runners use. | The consumer takes the host platform, then `generic/generic`. A `generic/generic`-only image ran on a linux/amd64 runner. A `linux/arm64`-only image failed with `no image matching platform linux/amd64 or generic/generic` (glf-runner section 10, [resource-resolution.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/resource-resolution.md)). An agent that reads only the Functions page sentence builds a per-arch matrix for a script, or ships one arch of a binary. | `glp \| xargs -0 -r grep -n -E '^[[:space:]]+(linux\|darwin\|windows\|freebsd\|generic)/[A-Za-z0-9_]+:'` lists the `platforms` keys. Read each block against the function's files: scripts only means `generic/generic` alone, and a binary means one key per runner `os/arch`. It listed both planted publish pipelines and stayed silent on a GitHub workflow with a `linux/amd64` key. | SHOULD |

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
| `DOCKER_AUTH_CONFIG` job-variable fallback | only in v0.47.0 (unreleased); no runner release bundles it | https://gitlab.com/gitlab-org/step-runner/-/blob/main/CHANGELOG.md | 2026-12-10 |
| Expression output cap | 8 MiB (`output too large`), v0.46.0 | same CHANGELOG | 2026-11-27 |
| Latest gitlab-runner image | 19.6.2 (built 2026-12-02); `exec` subcommand absent | `docker run gitlab/gitlab-runner:latest --version` (status dive 2.8) | 2026-12-11 |
| step-runner bundled in Runner 19.6.2 | v0.46.0, embedded in `gitlab-runner-helper:x86_64-v19.6.2` | `strings` of the helper binary (glf-runner section 1) | 2026-12-11 |
| Measured stack (wave 2) | GitLab CE 19.6.3, Runner 19.6.2, docker executor, Linux amd64; gitlab.com (19.7) and Runner 18.9 to 19.5 not measured | [glf-runner.md](ci-gitlab-functions/glf-runner.md) section 1 | 2026-12-11 |
| `FF_USE_NATIVE_STEPS` | absent from the flag table and from `flags.go` on `main`; a `run:` job ran without it on Runner 19.6.2 | https://docs.gitlab.com/runner/configuration/feature-flags/ | 2026-12-11 |
| Manual step-runner install | needed on Shell, SSH, Kubernetes, VirtualBox, Parallels, Custom and Instance executors, and on Windows for the Docker family; docker executor on Linux measured with none | https://docs.gitlab.com/runner/install/step-runner/ (raw source re-fetched in wave 2) | 2026-12-11 |
| `DOCKER_AUTH_CONFIG` CI/CD variable for a `func:` pull | ignored on Runner 19.6.2 (401 `no credentials were found`); a `docker/auth` step works | glf-runner section 5 | 2026-12-11 |
| `sensitive: true` in the job log | no effect on Runner 19.6.2; a masked CI/CD variable and its base64 form are masked, a derived value is not | glf-runner section 6 | 2026-12-11 |
| `${{ func_dir }}` on the runner | absolute (`/builds/<ns>/<proj>/<dir>`); the project directory at job level | glf-runner section 7 | 2026-12-11 |
| Server check of `run:` with scripts | GitLab 19.6.3 rejects job-level `script`/`before_script`/`after_script`; accepts `default:` and top-level scripts, which Runner 19.6.2 skips in silence | glf-runner section 8 | 2026-12-11 |
| `step:` key | still passes lint and runs on GitLab 19.6.3 and Runner 19.6.2 | glf-runner section 8 | 2026-12-11 |
| Platform fallback | host platform, then `generic/generic` (measured); the Functions page omits the fallback | https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/resource-resolution.md | 2026-12-11 |
| Git loading | "supported but deprecated"; removal planned, no date | https://docs.gitlab.com/ci/functions/ | 2026-12-11 |
| `action:` builtin | deprecated, "will be removed"; rewritten to `action-runner@main` | https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/action.md | clone 5404b74, 2026-12-10 |
| Undeclared caller input | error in v0.46.0 (spec page still says "silently dropped") | https://gitlab.com/gitlab-org/step-runner/-/blob/main/pkg/runner/function/step.go | 2026-12-10 |
| Function catalog | none; discovery is by registry path only | https://docs.gitlab.com/ci/functions/examples/ | 2026-12-11 |
| Schema lint gap | check-jsonschema 0.40.0 `vendor.gitlab-ci` accepts `script`+`run` together and `step:` | https://github.com/python-jsonschema/check-jsonschema | 2026-12-11 |

## Applied to the fleet

Measured surface: 0 `func.yml`, 0 `step.yml`, 0 `.gitlab-ci.yml` across the 21 `ocx-sh/*` and `grimoire-rs/*` repositories (`find ocx-sh grimoire-rs -name func.yml -o -name step.yml -o -name .gitlab-ci.yml`, pruning `node_modules`, `target`, `worktrees`, `.git`; 2026-12-11). This matches [catalog-inventory.md:19](ci-audit/catalog-inventory.md) (0 files on step-runner or Functions).

| Rule | Status | Evidence |
|---|---|---|
| GL-FUNC-01..17 on fleet pipelines | not applicable; no GitLab surface | measurement above |
| GL-FUNC-05, -06 | **violated by the catalog (grimoire-lore, a fleet repository)** | `skills/shell-quality-reference/ci.md:257` (SH-CI-29) says "The runner exports variables as environment, so only the shell can inject". Inside a `run:` step this is false twice: `${{ vars.CI_COMMIT_MESSAGE }}` injects before the shell, and `$CI_*` is empty. An agent following SH-CI-29 in a Functions job writes `"$CI_COMMIT_TITLE"` (empty) or moves the value into `${{ }}` (injectable). Wave 2 measured both on a real Runner 19.6.2 (glf-runner sections 4 and 9), so the finding no longer rests on the local CLI alone. |
| GL-FUNC-05 gate coverage | **violated by the catalog** | `skills/shell-quality-reference/checks/ci-gl-extract.py:112` extracts only `before_script`, `script` and `after_script`. `run:` step `script:` bodies never reach the SH-CI-28 ShellCheck gate. `rules/shell-quality.md:19-20` loads on `.gitlab-ci.yml` but not on `func.yml`. |
| GL-FUNC-02, -08 | **violated by an agent draft** | [ci-agent-authoring-failures.md:102](ci-cross-platform/ci-agent-authoring-failures.md): a cold draft wrote `step: gitlab.com/my-group/steps/greet@v1` (old name, Git reference). 1 of 1 Functions drafts was wrong, and no tool flagged it (`:157`). |
| GL-FUNC-08 | **conflicts with a sibling recommendation** | [ci-agent-authoring-failures.md:202](ci-cross-platform/ci-agent-authoring-failures.md) rule 12 prescribes `registry.gitlab.com/...:1`. GL-FUNC-08 supersedes it, because `:1` floats. |
| GL-FUNC-02 (exemplars, not fleet) | violated upstream | step-runner repo: `dist/steps/script/func.yml` uses `${{step_dir}}`, and two `step.yml` remain. `gl-c-script` is a Git-loaded `step.yml` from 2025-01-30 ([gitlab-exemplars.md](ci-audit/gitlab-exemplars.md) section 7). Agents copying them learn the old names. |
| All GL-FUNC | **new commitments** | catalog has 0 Functions rows ([catalog-inventory.md:159](ci-audit/catalog-inventory.md)); they land in `gitlab-ci-quality` (01, 03, 04, 05, 08) and `gitlab-ci-quality-reference/functions.md` (all 17), plus the `gitlab-function-author` skill |

## AI-agent failure modes

Ranked by how often each class bites, with the check that catches each.
Wave 2 added no new failure class. Of its eight agent-angle findings
(glf-runner "AI-agent angle"), seven are new instances of classes 1 to 4,
marked *(wave 2)* below. The eighth (`${{ vars.* }}` read as data) repeats a
class 2 instance. The ranking is unchanged.

1. **Stale-era vocabulary.** The agent writes `step:`, `step.yml`, `step_dir`, `job.X`, `builtin://step/`, "CI/CD Steps", "Beta", `gitlab-runner exec` or `FF_USE_NATIVE_STEPS`. Mechanism: the rename (2025-12) postdates the training corpus. Docs (`ci/yaml#run`, README) and upstream repositories still carry the old names, and schema and local tools accept them. Measured: 1 of 1 cold drafts. *(wave 2)* The agent installs step-runner or sets the README flag on a docker executor that needs neither. It also assumes `step:` is removed and rewrites working pipelines in a hurry, though `step:` still runs on Runner 19.6.2. *Check:* the GL-FUNC-02 and GL-FUNC-16 greps. No linter catches this.
2. **GitHub Actions habits applied to GitLab.**
   - The agent reads `${{ }}` as GitHub-like and puts it into `script:` (GL-FUNC-05 awk).
   - It treats `:1` as a pin, the major-tag habit (GL-FUNC-08 grep).
   - It writes `action:` or `uses:` (GL-FUNC-03 grep).
   - It reaches for `$CI_*` as environment (GL-FUNC-06 grep plus reading). *(wave 2)* The same holds for a non-prefixed `$MY_VAR`, empty in a `run:` step on the runner.
   - It adds component `spec:inputs` keys (`description`, `options`, `regex`) to `func.yml` (GL-FUNC-07 schema).
   - It writes hyphenated names (GL-FUNC-07 schema).
3. **Trusting a tool that passes, or docs that show it.**
   - check-jsonschema accepts `script`+`run` and `step:`, and `gitlab-ci-local` reports "must have script".
   - `sensitive: true` looks like redaction. *(wave 2)* It is inert in the runner's job log too.
   - The official docs put `${{ vars.FRIEND }}` in a `script:` body.
   - *(wave 2)* The Lint API passes a `default: before_script` next to a `run:` job, and the agent expects it to run. The runner skips it with no warning.

   *Check:* the explicit awk and grep checks (GL-FUNC-04, both awks, and -05), the planted-payload test in GL-FUNC-13, and GL-FUNC-14.
4. **Docker and OCI habits.**
   - `docker push` as `latest`.
   - Republishing the same version.
   - A `v`-prefixed version.
   - `DOCKER_AUTH_CONFIG` as a File variable.
   - Credentials as publish inputs.
   - *(wave 2)* A `DOCKER_AUTH_CONFIG` CI/CD variable trusted for a private `func:` pull, because the Functions page and the CHANGELOG head suggest it. Runner 19.6.2 answers 401.
   - *(wave 2)* One image per arch for a script-only function, or one arch only for a binary function.

   *Check:* the GL-FUNC-09 grep and tag regex, reading for GL-FUNC-10, and the GL-FUNC-17 platform listing. The `MANIFEST_UNKNOWN` error at consume time is the runtime tell. For auth it is `no credentials were found`.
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
- **Hosted measurement.** Closing the gitlab.com (19.7) gap needs a gitlab.com test project and tokens, which this program may not use. Grant them, or accept the gap that Verdict 10 records.

### Deserves another research round

- **Re-check when a runner bundles step-runner v0.47.0 or newer (triggered, not scheduled):** re-run glf-runner section 5 for a `func:` pull and a publish with a bare `DOCKER_AUTH_CONFIG` CI/CD variable. If it authenticates, relax the CI/CD-variable clause of GL-FUNC-10. Also re-run the undeclared-input behaviour and the Moa type-trap fixtures.
- **glf-cache-artifacts (deferred):** how `cache:`, `artifacts:` and `services:` interact with `run:` jobs, and whether a runner-path steps-results file holds secrets (GL-FUNC-14 gap). Wait for Beta.
- **glf-runner-matrix (low, before Beta):** repeat the glf-runner jobs on Runner 18.9.x and 19.5.x and on the Kubernetes executor. Does the helper still act as the step runner, and do GL-FUNC-04, -06, -10 and -14 hold? Today the rules print only the measured 19.6.2.

## Sub-artifacts

- [gl-functions-status-adoption.md](ci-gitlab-functions/gl-functions-status-adoption.md): name and rename map, Experiment maturity, runner and executor support, `run:` rules, the `action:` trap, Functions versus Components, and conflicts 19, 20 and 22.
- [gl-functions-run-local.md](ci-gitlab-functions/gl-functions-run-local.md): a real step-runner 0.46.0 run covering `func.yml` shape, schema fields, undeclared inputs, contexts, injection, outputs, failure behaviour, Moa traps, results-file leakage, lint and the test recipe.
- [gl-functions-publish-pin.md](ci-gitlab-functions/gl-functions-publish-pin.md): OCI build and publish against `registry:2`, no-overwrite and release-candidate tags, the Git fall-through, digest versus semver pinning, dynamic references, private-registry auth and the absence of a catalog.
- [glf-runner.md](ci-gitlab-functions/glf-runner.md) (wave 2): a real `run:` job on GitLab CE 19.6.3 and Runner 19.6.2 (docker executor), covering no-install, `vars` scope, `DOCKER_AUTH_CONFIG`, masking, `func_dir`, server lint of `run:` with scripts, injection on the runner and the `generic/generic` fallback.
- [refute-facts.md](ci-gitlab-functions/refute-facts.md) and [refute-checks.md](ci-gitlab-functions/refute-checks.md): the wave 1 fact and verification refutations folded in by the first revision.
- [scratch/](ci-gitlab-functions/scratch/): fixtures, planted wrong and right files, captured outputs and job logs for all four dives and both refutations.

## Key sources

- https://docs.gitlab.com/ci/functions/ (status, rename, `run:` rules, contexts)
- https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/functions/_index.md (verbatim docs source)
- https://docs.gitlab.com/ci/functions/create/ (`func.yml`, outputs, build and publish)
- https://docs.gitlab.com/ci/functions/moa/ (expression types)
- https://docs.gitlab.com/runner/install/step-runner/ (executors needing a manual install; the helper acts as the step runner elsewhere)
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

### Wave 2, 2026-12-11

Input: [glf-runner.md](ci-gitlab-functions/glf-runner.md). No rule was deleted
and no ID was renumbered. One rule was added (GL-FUNC-17). Two severities rose
(GL-FUNC-10 and -14, SHOULD to MUST). Wave 2 added no new failure class, only
seven instances.

| Change | Decision | Basis |
|---|---|---|
| GL-FUNC-10 SHOULD to MUST; `builtin://docker/auth` with a masked-variable password; version check moved from "job log shows step-runner version" to `strings` of the helper image; gap noted for publish | changed in place | Runner 19.6.2 returned 401 with a Variable-type `DOCKER_AUTH_CONFIG`; the auth step worked (section 5). The job log names the helper image, not the step-runner version. |
| GL-FUNC-14 SHOULD to MUST; adds "secret only from a masked variable, never print a derived value"; adds a `sensitive: true` grep | changed in place | `sensitive: true` printed in clear on the runner; masked value and base64 masked; reversal leaked (section 6). |
| GL-FUNC-04 extended to top-level and `default:` scripts; second awk added | changed in place | GitLab 19.6.3 accepts them and Runner 19.6.2 skips them in silence (section 8). The awk matched `q6-check.sh` on all twelve fixtures, under gawk and mawk. Corrects the wave 1 wording that an inherited `default: before_script` is "rejected". |
| GL-FUNC-06 widened from `CI_*` to every job variable; reading extended | changed in place | `${{ env.PLAINVAR }}` failed and `$PLAINVAR` was empty on the runner (section 4). The grep stays on `CI_`/`GITLAB_`, because `env.X` is valid for OS variables and exports. |
| GL-FUNC-16 adds the version-print clause (18.9 floor, 19.6.2 measured, never 0.47.0 as available) | changed in place | Helper 19.6.2 embeds step-runner 0.46.0; no runner bundles 0.47.0 (sections 1 and 11). glf-runner candidate 8 merged here instead of a new rule. |
| GL-FUNC-17 added (SHOULD): `generic/generic` for script-only functions, one key per `os/arch` for binaries | new rule | `generic/generic` ran on amd64; arm64-only failed on amd64 (section 10). |
| GL-FUNC-01, -02, -05, -09, -13 rationale cite the runner measurement | rationale only | Sections 2, 3, 4, 7, 8, 9, 10. |
| Verdict 1, 2, 3, 6, 7 updated; Verdict 8, 9, 10 added | verdict | Docker executor needs no install; two Functions page sentences resolved against the measurement; the script-step shell is `/bin/sh` on alpine, so "before `bash -c`" became "before the shell"; documented gaps moved into Verdict 10. |
| Conflict: Functions page "If no match is found, the step fails" against `resource-resolution.md` fallback | resolved for the spec | Measured fallback (section 10). |
| Conflict: Functions page "set the `DOCKER_AUTH_CONFIG` environment variable" against the measured 401 | resolved: the page means process environment | A CI/CD variable is not environment inside a function (section 5). |
| Dated facts: 10 rows added or extended | dated facts | Bundled step-runner, measured stack, flag, install, auth, `sensitive`, `func_dir`, server check, `step:`, platform fallback. |
| Applied to the fleet: SH-CI-29 row now cites the runner measurement; counts 01..17 | fleet | Sections 4 and 9. |
| Failure modes: seven *(wave 2)* instances in classes 1 to 4; explicit "no new class" line | failure modes | glf-runner "AI-agent angle". |
| Open questions: glf-runner, gl-lint-calibration and multi-arch removed (answered); v0.47.0 re-check re-scoped; glf-cache-artifacts takes the results-file gap; glf-runner-matrix added; owner decision on hosted measurement added | open questions | Sections 3 to 10 and 12. |
| glf-runner candidate 7 (bashisms on alpine `script` steps) | rejected as a rule | A classic `script:` on alpine has the same `/bin/sh`; `rules/shell-quality.md` owns it. Recorded in Verdict 3 only. |
| glf-runner candidate 9 (local test registry host is `localhost` or an IP, not `name.local`) | rejected as a rule | A test-fixture detail of go-containerregistry, not an authoring rule an agent loads. |
| glf-runner candidate 5 grep (`env\.[A-Z_]+` against an allowlist) | rejected as a mechanical check, kept as reading | It hits valid exports and OS variables; the reading clause in GL-FUNC-06 covers it. |
