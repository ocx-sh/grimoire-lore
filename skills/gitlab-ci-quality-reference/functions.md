---
title: GitLab Functions
summary: The GL-FUNC rows for run and func jobs, the Experiment gate, current names, job-level scripts, injection through expressions, func.yml shape, OCI pins, publishing, registry auth, secrets and platforms
---

# GitLab Functions

> **GitLab Functions is an Experiment as of 2026-12 [GL-F37] ("subject to breaking changes"). Re-fetch the status before reusing a rule.** Every row below applies only where `run:` or `func.yml` already exist, or where the user asked for Functions.

Owns `run:` jobs, `func:` references, `func.yml` and their publication. GitLab Functions was called CI/CD Steps until the 2025-12 rename, so most training data and several official pages still use the old names. The `script:` keyword in classic jobs is a shell concern, and `shell-quality` owns it. Inside a `run:` step, the rows here replace those shell rows for `${{ }}` and job variables. A component that offers a `run:` path is also a GL-COMP concern.

Contents: [Dates and Versions](#dates-and-versions) · [Scope and Canary](#scope-and-canary) ·
[Status and Names](#status-and-names) · [Jobs, Scripts and Injection](#jobs-scripts-and-injection) ·
[func.yml and Tests](#funcyml-and-tests) · [References, Publish and Auth](#references-publish-and-auth) ·
[Secrets and Components](#secrets-and-components) · [Wrong and Right](#wrong-and-right) ·
[What Agents Get Wrong Here](#what-agents-get-wrong-here)

## Dates and Versions

Measured on one stack: GitLab CE 19.6.3, Runner 19.6.2, docker executor, Linux amd64 [GL-F48]. Not measured: gitlab.com (19.7), Runner 18.9 to 19.5, the Kubernetes, Shell and Windows executors, the steps-results file on the runner path, publish auth on the runner, and `cache:`, `artifacts:` or `services:` together with `run:`. No row claims that those paths behave like the measured one. Every block below was run on a planted file and its clean twin on 2026-12-11 under GNU tools, mawk and busybox (grep, xargs, awk, sed and sh), except the GL-FUNC-07 command (it needs `check-jsonschema`) and the helper-image command in block GL-FUNC-10 (it needs Docker and a runner image). Re-check every row when a runner bundles step-runner 0.47.0 or newer, and otherwise after 30 days. Dated facts live in [references/facts.md](references/facts.md).

| Fact | Value (as of 2026-12) | Rows |
|---|---|---|
| Name and status | GitLab Functions, formerly CI/CD Steps. Experiment, "subject to breaking changes". The old docs path `/ci/steps/` answers 301 to `/ci/functions/`. The step-runner README says "should not be used for production workloads yet" [GL-F37] | 01, 02 |
| OCI loading floor | GitLab Runner 18.9 [GL-F37] | 01, 16 |
| Beta target | the FY27 Q3 roadmap row "Support additional executors" (epic 11535). A separate customer-requirement note under FY27 Q2 says the timeline is not final | 01 |
| Latest released step-runner | v0.46.0 (2026-11-27). v0.47.0 is in the CHANGELOG and is not tagged [GL-F38] | 10, 16 |
| Bundled in Runner | Runner 19.6.2: the helper image embeds step-runner 0.46.0. The `exec` subcommand is absent [GL-F39]. A docker executor on Linux needs no step-runner install and no feature flag | 10, 16 |
| `FF_USE_NATIVE_STEPS` | absent from the runner flag table and from `flags.go`. A `run:` job ran on Runner 19.6.2 without it | 16 |
| `DOCKER_AUTH_CONFIG` job-variable fallback | only in v0.47.0, which is unreleased. No runner release bundles it | 10 |
| `builtin://step/oci/*` | a non-canonical alias, still supported. The canonical name is `builtin://function/oci/*` | 02 |
| `step:` key | still passes the GitLab 19.6.3 Lint API and runs on Runner 19.6.2 | 02 |
| `action:` builtin | deprecated, "will be removed". It rewrites to `action-runner@main` | 03 |
| Git loading | "supported but deprecated". Removal is planned, with no date | 08 |
| Undeclared caller input | an error in v0.46.0. The spec page still says "silently dropped" | 13 |
| Expression output cap | 8 MiB (`output too large`), v0.46.0 | 11 |
| `${{ func_dir }}` on the runner | absolute (`/builds/NS/PROJECT/DIR`). At job level it is the project directory | 13 |
| Server check of `run:` with scripts | GitLab 19.6.3 rejects job-level `script`, `before_script` and `after_script`. It accepts a `default:` or top-level script, which Runner 19.6.2 skips with no warning | 04 |
| `vars` under the runner | holds all job variables. Shell `$X` was empty for each, and `${{ env.X }}` failed with `attribute not found`. The `CI_`, `GITLAB_` and `DOCKER_` prefix filter applies only to a manual install and to local `ci` mode | 06, 13 |
| Masking in the job log | `sensitive: true` hid nothing. A masked CI/CD variable and its base64 form were masked. Its reversal printed in clear | 14 |
| Platform fallback | host platform, then `generic/generic` (measured). The Functions page omits the fallback | 17 |
| gitlab-ci-local | 4.78.0 fails every valid `run:` job [GL-F43]. check-jsonschema 0.40.0 accepts `script` with `run` and accepts `step:` [GL-F51] | 02, 04 |
| Function catalog | none. Discovery is by registry path only | 08 |

No ID is retired in this file. GL-FUNC-01 to GL-FUNC-17 are all shipped.

## Scope and Canary

Run every block from the repository root. `CHECKS=.claude/skills/gitlab-ci-quality-reference/checks` (the rule's Gate section pins it). The pathspecs list GitLab files only, so a GitHub workflow (`${{ job.status }}`, `actions/github-script`) is not read. A file list that matches nothing prints nothing, which reads as a pass. Run these canaries first. Any output means the scope is empty.

```sh
git ls-files --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob)**/.gitlab-ci.yaml' ':(glob).gitlab/ci/**/*.yml' ':(glob).gitlab/ci/**/*.yaml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' ':(glob)**/func.yml' | awk 'END { if (NR == 0) print "canary: no GitLab files listed" }'
git ls-files --cached --others --exclude-standard -- ':(glob)**/func.yml' | awk 'END { if (NR == 0) print "canary: no func.yml listed" }'
```

## Status and Names

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GL-FUNC-01 | Write `run:` with `func:` only when the user asked for GitLab Functions, or consented after being told "Experiment, subject to breaking changes, needs Runner 18.9 or newer". Otherwise write `script:`. Every Functions answer states the dated status. | Agents recall Steps as Beta or GA and ship an Experiment as a production default. The banner was re-fetched unchanged on 2026-12-11 [GL-F37]. | Reading: the task or merge-request text holds the consent and the runner version. See block GL-FUNC-01: hits only files tied to a named pilot. | MUST |
| GL-FUNC-02 | Use the 2026 names only: `func:`, `func.yml`, `${{ func_dir }}`, `${{ vars.X }}`, `builtin://function/oci/build` and `builtin://function/oci/publish`. Never emit `step:`, `step.yml`, `${{ step_dir }}`, `${{ job.X }}` or `builtin://step/...`. | The old names still parse, so the schema (check-jsonschema 0.40.0 `vendor.gitlab-ci` [GL-F51]) accepts them. `step:`, `step.yml`, `step_dir` and `job.X` are deprecated, and `builtin://step/oci/*` is a non-canonical alias. A `step:` key also passes the GitLab 19.6.3 Lint API and runs on Runner 19.6.2, so nothing warns the author. | See block GL-FUNC-02: both commands print nothing. | MUST |
| GL-FUNC-03 | Never write the `action:` step form. Replace it with a function or a `script` step. | It is deprecated, it always fetches `components/action-runner` at `main`, and it cannot be pinned, so unpinned third-party code runs. | See block GL-FUNC-03: prints nothing. | MUST |
| GL-FUNC-16 | Take Functions facts only from the Functions pages, the runner install and feature-flag pages, and the step-runner Releases API. Never name `FF_USE_NATIVE_STEPS` or `gitlab-runner exec`, and never treat a CHANGELOG head as a release. Print Runner 18.9 as the floor and Runner 19.6.2 (bundled step-runner 0.46.0) as the measured version. Never print step-runner 0.47.0 as available. | The README flag does not exist in runner `main`, and a `run:` job ran on Runner 19.6.2 without it. `exec` was removed (`Command exec not found`, 19.6.2). The CHANGELOG lists v0.47.0 before it is released, and no runner release bundles it as of 2026-12 [GL-F38, GL-F39]. | See block GL-FUNC-16: prints nothing. Prose is left out on purpose, because a rule or doc may name a term to forbid it. Reading: each `0.47.0` mention says "unreleased". | SHOULD |

```sh
# GL-FUNC-01: every func: line (hits only files tied to a named pilot)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' | xargs -0 -r grep -n -H -E -e '^[[:space:]]+(-[[:space:]]+)?func:' --
# GL-FUNC-02: old names in GitLab files (prints nothing), then a step.yml file (prints nothing)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob)**/.gitlab-ci.yaml' ':(glob).gitlab/ci/**/*.yml' ':(glob).gitlab/ci/**/*.yaml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' ':(glob)**/func.yml' ':(glob)**/step.yml' | xargs -0 -r grep -n -H -E -e '^[[:space:]]*(-[[:space:]]+)?step:[[:space:]]' -e '\$\{\{[[:space:]]*(step_dir|job\.)' -e 'builtin://step/' --
git ls-files --cached --others --exclude-standard -- ':(glob)**/step.yml'
# GL-FUNC-03: the action: form (prints nothing)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' | xargs -0 -r grep -n -H -E -e '^[[:space:]]*(-[[:space:]]+)?action:' -e 'action-runner' --
# GL-FUNC-16: README flag and removed subcommand (prints nothing). Fetch the Releases API to check a cited step-runner tag
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' ':(glob)**/*.sh' ':(glob)**/*.toml' | xargs -0 -r grep -n -H -E -e 'FF_USE_NATIVE_STEPS' -e 'gitlab-runner exec' --
```

## Jobs, Scripts and Injection

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GL-FUNC-04 | Keep job-level `script`, `before_script` and `after_script` out of any job with `run:`. Never expect a top-level or `default:` `before_script` or `after_script` to run in a `run:` job: put that setup or cleanup in a `run:` step. To migrate, move the old lines into `run: [{name, script}]` steps first, then replace one step at a time with `func:`. | GitLab rejects the job-level mix at pipeline creation (measured on 19.6.3: `these keys cannot be used together: script, run`), but the JSON schema does not catch it. The same server accepts a `default:` or top-level `before_script` or `after_script` with a `run:` job, and Runner 19.6.2 skipped both with no warning. | See block GL-FUNC-04: both commands print nothing. The first assumes a 2-space job indent. The second prints each file with a `run:` job and an inherited script: it is a false hit when those scripts serve only classic jobs. | MUST |
| GL-FUNC-05 | Never put a `${{ }}` that carries inputs, vars or step outputs into a `script:` body, or into an `exec` `command` that starts with `bash -c` or `sh -c`. Map the value to `env:` and read `"$VAR"`, or pass it as an `exec: command:` argv element. | Expansion is textual and runs before the shell. Planted `$(id)`, quote-break and `CI_COMMIT_MESSAGE` payloads executed and created proof files. On Runner 19.6.2 a commit message with `$(touch /tmp/pwned)` created the file through `${{ vars.CI_COMMIT_MESSAGE }}`, and the `env:` copy printed it inert. The docs' own example (`script: echo 'Hi ${{ vars.FRIEND }}!'`) is the unsafe form. | See block GL-FUNC-05: both commands print nothing. The second prints each `command:` that holds a `-c`-style flag and `${{`. A non-shell `-c` flag with argv input is a false hit. | MUST |
| GL-FUNC-06 | Read CI/CD job variables, prefixed or not, only as `${{ vars.NAME }}`. Never use `${{ env.CI_* }}`, or `${{ env.NAME }}` for any other job variable. Inside a `run:` script step, never use `$CI_*` or another job variable as `$NAME` without an `env:` mapping. | Job variables are not environment variables in a function. `env.CI_COMMIT_SHA` fails with `attribute not found`, and shell `$CI_COMMIT_SHA` is empty (observed; the docs say "CI/CD job variables are not available as environment variables"). On Runner 19.6.2 the same held for a non-prefixed `variables:` key. | See block GL-FUNC-06: prints nothing. Reading: every other `${{ env.X }}` names an OS variable (`PATH`, `HOME`, proxy, locale), an export or an `env:` key. Every `$CI_` or other job variable inside a `run:` script has an `env:` line that maps it. | MUST |

```sh
# GL-FUNC-04, job level: a job with run: and a script key. Prints each job (read the hits)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' | xargs -0 -r awk -f "$CHECKS"/func_job_scripts.awk
# GL-FUNC-04, top level and default: a file with a run: job and an inherited script
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' | xargs -0 -r awk -f "$CHECKS"/func_default_scripts.awk
# GL-FUNC-05, script bodies: a ${{ }} inside a script: body in a GitLab file
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' ':(glob)**/func.yml' | xargs -0 -r awk -f "$CHECKS"/func_script_inject.awk
# GL-FUNC-05, exec commands: a command: with a -c flag and a ${{ }}
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' ':(glob)**/func.yml' | xargs -0 -r awk -f "$CHECKS"/func_exec_inject.awk
# GL-FUNC-06: env.CI_ and env.GITLAB_ reads (prints nothing)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' | xargs -0 -r grep -n -H -E -e '\$\{\{[[:space:]]*env\.(CI|GITLAB)_' --
```

## func.yml and Tests

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GL-FUNC-07 | Write `func.yml` as exactly two YAML documents: `spec:` then one `exec:` or `run:` definition. Give every input and output an explicit `type` (`string`, `number`, `boolean`, `struct` or `array`). Use only the keys `type`, `default` and `sensitive`. Name steps, inputs, outputs and env keys to match `^[a-zA-Z_][a-zA-Z0-9_]*$`. Document inputs in a README. | `description`, `options`, `regex` and hyphenated names are schema errors, and the runtime rejects them too. This is the habit carried over from component `spec:inputs`. | `sh "$CHECKS"/func_yml.sh` prints nothing and exits 0. It splits each `func.yml` at `---` and validates document 1 against `spec.json` and document 2 against `step.json` with the vendored schemas. Without `check-jsonschema` it prints `did not run: check-jsonschema absent` and exits 2. | MUST |
| GL-FUNC-11 | Declare every output in `spec.outputs`. Write output and export lines as JSON with `jq -n --arg`, not `echo`. Export only scalars. Return outputs from `exec` functions, because a `script` step has no outputs. In Moa, convert with `str()` before concatenating, and compare values of the same type. | An undeclared, missing or null output is an error. JSON built with `echo` breaks on quotes. Moa never coerces: `1 == "1"` is false, and `"n=" + 1` is an error (observed). An expression output over 8 MiB fails (`output too large`). | Locator: see block GL-FUNC-11. Each line uses `jq` or `printf '%s'`. Read each `${{ ... + ... }}` and `==` expression for operand types. The test (GL-FUNC-13) asserts `outputs.NAME`. | SHOULD |
| GL-FUNC-12 | Never rely on a later step to clean up after a failed step. Put a shell `trap` in the step that owns the resource, or move guaranteed cleanup to a classic job with `after_script`. | The first failure stops the list (rc 1, and later steps never ran). No `always`, `setup` or `teardown` form has shipped (the roadmap epic lists it as "Not started"). | Reading: each function that creates a temp resource or logs in has a `trap`. | SHOULD |
| GL-FUNC-13 | Test each function before release. Run `step-runner run "$FUNC_DIR" --inputs name=value --step-results-file "$RESULTS"`, assert `status` and `subStepResults[0].outputs`, add a negative test with a misspelt input, then delete the results file. Local references start with `.` or `/` (`./x`, `../x` or `.`), and inside a function they are relative to that function's directory. Do not build tooling on `step-runner ci`, which is documented as temporary and sees only `CI_`, `GITLAB_` and `DOCKER_` variables. | The docs have no testing section. The recipe ran green, and caller value types are not checked (an undeclared input is an error in v0.46.0), so a real call is the only guard. A `ci`-mode test under-reports `vars`, because the runner also passes non-prefixed variables. On the runner, `${{ func_dir }}` is absolute, and at job level it is the project directory. | A test script or CI job calls `step-runner run` and asserts on the results JSON. See block GL-FUNC-13: read each hit. | SHOULD |

```sh
# GL-FUNC-11: output and export lines in GitLab files. Locator
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' ':(glob)**/func.yml' | xargs -0 -r grep -n -H -E -e 'output_file' -e 'export_file' --
# GL-FUNC-13: local references inside a function. Read each hit
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/func.yml' | xargs -0 -r grep -n -H -E -e 'func:[[:space:]]*\./' --
```

## References, Publish and Auth

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GL-FUNC-08 | Reference a function by OCI with an explicit registry host. Third-party functions pin `@sha256:` plus 64 hex digits, with the tag as a comment. Same-org functions pin `:MAJOR.MINOR.PATCH`. Never write Git short or `git:` references, untagged references, `:latest`, `:MAJOR` or `:MAJOR.MINOR`. Never write `func: ${{ inputs.* }}` or a step-output reference. Write `func: ${{ vars.X }}` only when `X` is set in this repository's own `variables:` to a reference that meets this rule, and the project restricts who may set pipeline variables. Local references start with `.` or `/`. Pin `docker-auth` by digest, because it receives the password. | A missing registry falls through to Git. Partial tags are re-resolved on every run, and only digest and full-semver references are cached. An input-driven reference swaps code with no diff. A pipeline variable overrides a YAML `variables:` value. Git loading is deprecated and fetches on every run. Full semver is immutable only because publish refuses to overwrite. | See block GL-FUNC-08: it prints only lines to read. It flagged 10 of 10 planted wrong references, including `g/p:1.2.3` with no registry host and a short `@sha256:abc`, and passed every right form. For a bare `func:` line (the object form), require `oci:` with a semver `tag`. For a `${{ vars.X }}` hit, read the `variables:` line for `X`. | MUST |
| GL-FUNC-09 | Publish only through `builtin://function/oci/build` and then `builtin://function/oci/publish`, in two jobs with `function-image.tar` as an artifact. Gate both jobs on a tag that is the version in strict semver (no `v`, no `+build`). Never `docker push` or `crane` a function, and never overwrite or delete a published `MAJOR.MINOR.PATCH`. Fix a release by publishing the next patch, and cut release candidates as `X.Y.Z-rcN`. | A hand push breaks the tag-must-exist lookup (measured `MANIFEST_UNKNOWN`). The build rejects `v1.0`. Publish refuses to overwrite (exit 1). A release candidate moves only its own tag. The two-job shape with the `function-image.tar` artifact ran build, publish and consume on Runner 19.6.2. | See block GL-FUNC-09: prints nothing in function release jobs. It flagged all 9 planted push, tag, copy and delete forms. Reading: both builtins are present, and `CI_COMMIT_TAG` is gated by `^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$`. | MUST |
| GL-FUNC-10 | Before the first private `func:` or publish, authenticate with a `builtin://docker/auth` step whose `password` comes from a masked CI/CD variable through `${{ vars.X }}`. Never store `DOCKER_AUTH_CONFIG` as a File-type variable. Rely on a bare `DOCKER_AUTH_CONFIG` CI/CD variable only after the runner's bundled step-runner is 0.47.0 or newer. | Step-runner 0.46.0 ignores the job variable in `ci` mode (measured 401). On Runner 19.6.2, whose helper bundles step-runner 0.46.0, a Variable-type `DOCKER_AUTH_CONFIG` was set and the `func:` pull still failed with `UNAUTHORIZED ... no credentials were found`. The same pull after a `docker/auth` step ran. The Functions page asks for an "environment variable", and a CI/CD variable is not one inside a function. A bad value degrades to anonymous with only a warning. Gap: publish auth on the runner is not measured, and the v0.47.0 CHANGELOG text says it behaves the same. | Reading: each private `func:` or publish job has a preceding `docker/auth` step. See block GL-FUNC-10 for the auth surface and the bundled version. | MUST |
| GL-FUNC-17 | Publish a function that holds only scripts once, under `platforms: generic/generic`. Publish a function that ships a native binary with one `platforms` entry per `os/arch` its runners use. | The consumer takes the host platform, then `generic/generic`. A `generic/generic`-only image ran on a linux/amd64 runner. A `linux/arm64`-only image failed with `no image matching platform linux/amd64 or generic/generic`. An agent that reads only the Functions page sentence builds a per-arch matrix for a script, or ships one arch of a binary. | See block GL-FUNC-17: it lists the `platforms` keys. Read each block against the function's files: scripts only means `generic/generic` alone, and a binary means one key per runner `os/arch`. | SHOULD |

```sh
# GL-FUNC-08: func: lines that are not a local path, a builtin, or an OCI reference with a registry host (a dot, a port, or localhost) and a full semver tag or a 64-hex digest. Prints only lines to read
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob)**/.gitlab-ci.yaml' ':(glob).gitlab/ci/**/*.yml' ':(glob).gitlab/ci/**/*.yaml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' ':(glob)**/func.yml' ':(glob)**/step.yml' | xargs -0 -r grep -n -H -E -e 'func:' -- | grep -v -E -e "func:[[:space:]]*['\"]?(\.{1,2}(/|['\"]?([[:space:]]|\$))|/|builtin://|(localhost|[A-Za-z0-9-]+\.[A-Za-z0-9.-]+|[A-Za-z0-9-]+:[0-9]+)(:[0-9]+)?/[A-Za-z0-9._/-]+(:[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?|@sha256:[0-9a-f]{64})['\"]?([[:space:]]|\$))"
# GL-FUNC-09: hand pushes of a function (prints nothing in function release jobs)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob)**/.gitlab-ci.yaml' ':(glob).gitlab/ci/**/*.yml' ':(glob).gitlab/ci/**/*.yaml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' ':(glob)**/func.yml' ':(glob)**/step.yml' | xargs -0 -r grep -n -H -E -e '(docker|podman)[[:space:]]+(push|tag)' -e 'crane[[:space:]]+(push|copy|tag|delete)' -e 'skopeo[[:space:]]+(copy|delete)' -e 'oras[[:space:]]+(push|copy|tag)' -e 'regctl[[:space:]]+image[[:space:]]+copy' --
# GL-FUNC-10: the auth surface (read each private func: and publish job against it)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob)**/.gitlab-ci.yaml' ':(glob).gitlab/ci/**/*.yml' ':(glob).gitlab/ci/**/*.yaml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' ':(glob)**/func.yml' ':(glob)**/step.yml' | xargs -0 -r grep -n -H -E -e 'DOCKER_AUTH_CONFIG' -e 'docker/auth' -e 'docker-auth' --
# GL-FUNC-10: the step-runner version a runner bundles. HELPER_IMAGE is the image on the "Using helper image" line of the job log
docker run --rm --entrypoint '' "$HELPER_IMAGE" sh -c 'strings "$(which gitlab-runner-helper)" | grep step-runner'
# GL-FUNC-17: platforms keys
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob)**/.gitlab-ci.yaml' ':(glob).gitlab/ci/**/*.yml' ':(glob).gitlab/ci/**/*.yaml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' ':(glob)**/func.yml' ':(glob)**/step.yml' | xargs -0 -r grep -n -H -E -e '^[[:space:]]+(linux|darwin|windows|freebsd|generic)/[A-Za-z0-9_]+:' --
```

## Secrets and Components

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GL-FUNC-14 | Treat a steps-results file as a secret. Do not pass `--write-steps-results` on jobs that handle tokens. If the file is kept, set `artifacts:access: developer` and `expire_in`. Do not count `sensitive: true` as redaction. Pass a secret to a function only from a masked CI/CD variable, and never print or return a value derived from it (reversed, sliced, case-changed, hashed). | The file held the job token in inputs, outputs and env. `sensitive: true` did not mask it in the local CLI, and the spec says the file "may contain secrets". On Runner 19.6.2, a `sensitive: true` input and output printed in clear in the job log. Only a masked CI/CD variable became `[MASKED]`, inside function stdout and step outputs too, and so did its base64 form. Its reversal printed in clear. Gap: the results file on the runner path is not measured. | See block GL-FUNC-14. For each results-file hit, read the job for `access:` and `expire_in:`. For each `sensitive: true` hit, read every caller: the value comes from `${{ vars.X }}` with `X` masked, and no step prints or outputs a transform of it. | MUST |
| GL-FUNC-15 | A component published to other teams defaults to `script:` jobs. Any `run:` path sits behind an opt-in input, and the README states "Experiment" and the Runner 18.9 floor. | A `run:` job forces Experiment status and the runner floor on every consumer. GL-COMP owns the component side. | See block GL-FUNC-15: each hit needs a README match for `Experiment` and `18.9`, plus an input that turns it off. | SHOULD |

```sh
# GL-FUNC-14: results-file flags (read each job), then sensitive: true in a function (read every caller)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' | xargs -0 -r grep -n -H -E -e 'write-steps-results' -e 'step-results-file' --
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob)**/.gitlab-ci.yaml' ':(glob).gitlab/ci/**/*.yml' ':(glob).gitlab/ci/**/*.yaml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' ':(glob)**/func.yml' ':(glob)**/step.yml' | xargs -0 -r grep -n -H -E -e 'sensitive:[[:space:]]*true' --
# GL-FUNC-15: run: jobs in component templates
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/templates/*' | xargs -0 -r grep -n -H -E -e '^  run:' --
```

## Wrong and Right

```yaml
# GL-FUNC-02 and GL-FUNC-08: the 2026 name, an OCI reference with a registry host, a full semver tag (same org). Experiment, as of 2026-12
job:
  run:
    - name: greet
      step: gitlab.com/x/steps/greet@v1                     # wrong: old name, Git reference, moving tag
    - name: greet
      func: registry.example.com/x/greet:1.2.3              # right for a same-org function; a third party pins @sha256:DIGEST
```

```yaml
# GL-FUNC-05: map the value to env: and read the variable. Expansion happens before the shell
run:
  - name: greet
    script: echo "Hello ${{ inputs.name }}"                 # wrong: input text becomes shell source
  - name: greet
    env:
      NAME: ${{ inputs.name }}
    script: echo "Hello $NAME"                              # right: the shell reads data
```

```yaml
# GL-FUNC-06: a job variable is read through vars
run:
  - name: show
    env:
      SHA: ${{ env.CI_COMMIT_SHA }}                         # wrong: attribute not found
  - name: show
    env:
      SHA: ${{ vars.CI_COMMIT_SHA }}                        # right
```

```yaml
# GL-FUNC-07, wrong: func.yml document 1 with a component-style key
spec:
  inputs:
    name:
      type: string
      default: world
      description: who to greet                             # schema error
```

```yaml
# GL-FUNC-07, right: type, default and sensitive only. Explain the input in the README
spec:
  inputs:
    name:
      type: string
      default: world
```

```yaml
# GL-FUNC-09: publish through the builtins, in two jobs. Experiment, as of 2026-12
release-function:
  script:
    - docker push registry.example.com/acme/hello:latest    # wrong: breaks the tag lookup, moves latest
build_function:
  rules:
    - if: $CI_COMMIT_TAG =~ /^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$/
  artifacts:
    paths: [function-image.tar]
  run:
    - name: build
      func: builtin://function/oci/build
      inputs:
        version: ${{ vars.CI_COMMIT_TAG }}                  # UNVERIFIED inside a pipeline as of 2026-12
        platforms:
          generic/generic: { files: { func.yml: func.yml } }
publish_function:
  needs: [build_function]
  rules:
    - if: $CI_COMMIT_TAG =~ /^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$/
  run:
    # a private registry needs a builtin://docker/auth step here (GL-FUNC-10)
    - name: publish
      func: builtin://function/oci/publish
      inputs:
        archive: function-image.tar
        to_repository: ${{ vars.CI_REGISTRY_IMAGE }}
```

## What Agents Get Wrong Here

1. **Stale-era vocabulary.** The agent writes `step:`, `step.yml`, `step_dir`, `job.X`, `builtin://step/`, "CI/CD Steps", "Beta", `gitlab-runner exec` or `FF_USE_NATIVE_STEPS`. The rename (2025-12) postdates the training corpus, the docs and upstream repositories still carry the old names, and schema and local tools accept them. Measured: 1 of 1 cold drafts used the old name and a Git reference. The agent also installs step-runner or sets the README flag on a docker executor that needs neither, and rewrites working `step:` pipelines in a hurry, though `step:` still runs on Runner 19.6.2. No linter catches this. Checks: the GL-FUNC-02 and GL-FUNC-16 blocks.
2. **GitHub Actions habits applied to GitLab.** The agent reads `${{ }}` as data and puts it into `script:`. It treats `:1` as a pin. It writes `action:` or `uses:`. It reaches for `$CI_*` as environment, and for a non-prefixed `$MY_VAR`, which is empty in a `run:` step on the runner. It adds component `spec:inputs` keys (`description`, `options`, `regex`) and hyphenated names to `func.yml`. Checks: the GL-FUNC-05, 06, 03, 08 and 07 commands.
3. **Trusting a tool that passes, or docs that show it.** check-jsonschema accepts `script` with `run` and accepts `step:`, and gitlab-ci-local reports "must have script". `sensitive: true` looks like redaction and is inert in the runner's job log. The official docs put `${{ vars.FRIEND }}` in a `script:` body. The Lint API passes a `default: before_script` next to a `run:` job, and the agent expects it to run. Checks: both GL-FUNC-04 awk scripts, the GL-FUNC-05 scripts, the planted-payload test in GL-FUNC-13, and GL-FUNC-14.
4. **Docker and OCI habits.** `docker push` as `latest`, a republished version, a `v`-prefixed version, `DOCKER_AUTH_CONFIG` as a File variable, credentials as publish inputs, and a `DOCKER_AUTH_CONFIG` CI/CD variable trusted for a private `func:` pull (Runner 19.6.2 answers 401). Also one image per arch for a script-only function, or one arch only for a binary function. Checks: the GL-FUNC-09 block and tag regex, reading for GL-FUNC-10, and the GL-FUNC-17 platform listing. The runtime tells are `MANIFEST_UNKNOWN` at consume time and `no credentials were found` for auth.
5. **Wrong control-flow and contract assumptions.** Later steps run after a failure. Undeclared inputs are dropped. Caller types are checked. Moa coerces `1 == "1"`. `./` resolves from the project root. Checks: the GL-FUNC-13 recipe (a positive test, a typo-negative test and a failure fixture), and reading for GL-FUNC-11 and GL-FUNC-12.
