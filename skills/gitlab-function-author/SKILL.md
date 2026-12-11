---
name: gitlab-function-author
description: Step-by-step authoring of a GitLab Function (formerly a CI/CD Step) behind an Experiment gate, from confirming the user wants an Experiment feature before any run or func keyword, writing func.yml as a typed spec plus one exec or run definition, passing inputs through env instead of textual expansion, testing with step-runner run, and publishing through the OCI build and publish builtins with exact pins. Use when someone asks to write, test, publish or call a GitLab Function, a func.yml or step.yml, or a run job, or to migrate CI/CD Steps names. Refuses to make Functions a production default without the user's consent. Not for script jobs or components, which gitlab-ci-quality and gitlab-component-author cover.
license: Apache-2.0
metadata:
  summary: Authors, tests and publishes a GitLab Function behind the Experiment gate against the GL-FUNC rows
  keywords: gitlab-functions,func.yml,step-runner,run,ci-cd-steps,oci,experiment,gitlab-ci,gitlab-function-author
  grim.requires.skills.gitlab-ci-quality-reference: "./gitlab-ci-quality-reference:0"
---

# gitlab-function-author

Contents: [Stop condition](#stop-condition) · [Before you start](#before-you-start) ·
[0 Experiment gate](#0-experiment-gate) · [1 Names](#1-names) · [2 func.yml](#2-funcyml) ·
[3 Inputs and cleanup](#3-inputs-variables-outputs-and-cleanup) · [4 Test](#4-test) ·
[5 Publish](#5-publish) · [6 Consume](#6-consume) · [7 Secrets](#7-secrets) ·
[8 Components](#8-components) · [Decision points](#decision-points) · [Refuse](#refuse) ·
[What agents get wrong](#what-agents-get-wrong-here) · [Dates and versions](#dates-and-versions) ·
[Siblings](#siblings)

The `gitlab-ci-quality` rule loads when an agent edits a `.gitlab-ci.yml` or a `func.yml`. This
skill is the explicit trigger: write, test, publish or call a GitLab Function. It cites rule IDs
and never restates a row. The rows, their rationale and their verification live in the
`gitlab-ci-quality-reference` skill.

## Stop condition

Stop when the owner has consented to an Experiment feature (step 0), the function passes its test
(step 4), and every Gate step of the `gitlab-ci-quality` rule has a pass, a finding or a named
`did not run:` with its reason. Stop at step 0 when consent is missing, and at step 5 until the
owner asks for a publish. Findings in files the change does not touch go under
`pre-existing findings:` and do not block. Re-run the Gate at most 3 times after the first run,
then report what remains and stop. gitlab-ci-local cannot run a `run:` job: it prints `SKIP`
(GL-GATE-06), and a green Gate says nothing about runner behaviour. Say so.

## Before you start

- `GL_REF` is the `gitlab-ci-quality-reference` skill. Resolve it in this order and take the first
  directory that exists: `.claude/skills/gitlab-ci-quality-reference`,
  `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/gitlab-ci-quality-reference`, then
  `skills/gitlab-ci-quality-reference` in a catalog checkout. Then run:

  ```sh
  export GL_REF=.claude/skills/gitlab-ci-quality-reference   # the first directory that exists
  export GL_CHECKS="$GL_REF/checks"
  ```

  If none exists, print `did not run: gitlab-ci-quality-reference not installed` and stop. Every
  later `$GL_REF` and `$GL_CHECKS` means this resolution.
- Tools: `step-runner` and `jq` for the test, `check-jsonschema` for `func_yml.sh`, `git`, and a
  POSIX shell. Name each missing one under `did not run:`. A missing tool is not a pass.
- Work from the repository root. The templates for this skill sit in `templates/` beside this file.
  Copy one and edit the copy.
- Read only the depth file a step names. Do not read the set.

## 0. Experiment gate

This step is a refusal, not a warning. Before any `run:` or `func:` keyword, state this to the
owner, with the date:

> GitLab Functions is an Experiment, subject to breaking changes. OCI loading needs Runner 18.9
> or newer. Runner 19.6.2 is the version this skill was measured on. (as of 2026-12, [GL-F37])

Then ask: "Do you want GitLab Functions in this project, knowing that?" (GL-FUNC-01).

| Answer | Do |
|---|---|
| Yes, in so many words, or the task text already asks for Functions | go to step 1 |
| No, or no answer | write a `script:` job instead, say why, and stop |
| The runner is older than 18.9, or its version is unknown | ask for the version. Below 18.9, write a `script:` job and stop |

Record the consent and the runner version in the hand-off. A task that only says "reuse this
logic across jobs" does not ask for Functions: a component, a hidden job or `extends` can serve it,
so offer those first.

Done: consent and the runner version are recorded, or a `script:` job replaced the function.

## 1. Names

Read `$GL_REF/functions.md`. Use the 2026 names only (GL-FUNC-02):

| Write | Never write |
|---|---|
| `func:` | `step:` |
| `func.yml` | `step.yml` |
| `${{ func_dir }}` | `${{ step_dir }}` |
| `${{ vars.X }}` | `${{ job.X }}` |
| `builtin://function/oci/build` and `/publish` | `builtin://step/...` |

The old names still parse, and no schema flags them, so an agent that copies an older example
ships them. Migrating a CI/CD Steps project means renaming each one and re-running the test.

Never write the `action:` step form (GL-FUNC-03). It always fetches at `main` and cannot be pinned.
Replace it with a function or a `script` step.

Never name a feature flag or a `gitlab-runner exec` subcommand, and never print step-runner 0.47.0
as available (GL-FUNC-16). Take Functions facts from the Functions pages, the runner pages and the
step-runner Releases API, never from a changelog head.

Done: no old name remains in the files you touched.

## 2. func.yml

Copy `templates/func.yml`. A function is a directory with a `func.yml` of exactly two YAML
documents (GL-FUNC-07):

- Document 1 is `spec:` with `inputs:` and `outputs:`. Give every input and output a `type`:
  `string`, `number`, `boolean`, `struct` or `array`. Use only the keys `type`, `default` and
  `sensitive`. A `description`, `options`, `regex` or hyphenated name is an error, and the runtime
  rejects it. Document the inputs in a README.
- Document 2 is one `exec:` or `run:` definition. Name steps, inputs, outputs and env keys to match
  `^[a-zA-Z_][a-zA-Z0-9_]*$`.

Choose the definition:

| Use | When |
|---|---|
| `exec:` | the function runs one command and returns outputs. A `script` step has no outputs |
| `run:` | the function composes other steps, each with its own `script:` or `func:` |

Validate. It prints nothing when clean:

```sh
sh "$GL_CHECKS"/func_yml.sh
```

Done: `func_yml.sh` is clean.

## 3. Inputs, variables, outputs and cleanup

Read `$GL_REF/functions.md` for the rows. Expansion of `${{ }}` is textual and runs before the
shell starts, so a value becomes shell source.

- Inputs. Never put `${{ }}` that carries an input, a variable or a step output into a `script:`
  body or into an `exec` command that starts with `bash -c` or `sh -c`. Map the value to `env:` and
  read `"$VAR"`, or pass it as an argv element (GL-FUNC-05).
- Job variables. Read them only as `${{ vars.NAME }}`. Never `${{ env.CI_* }}`, and never `$CI_*`
  inside a script without an `env:` mapping (GL-FUNC-06). Job variables are not environment
  variables inside a function.
- Outputs. Declare every output in `spec.outputs`. Write each as one JSON line with `jq`, never
  `echo`, and export only scalars. Return outputs from `exec` functions (GL-FUNC-11).
- Cleanup. A step that creates a temp resource or logs in owns a `trap`. A later step never cleans
  up after a failed one (GL-FUNC-12).
- Jobs. A job with `run:` has no job-level `script`, `before_script` or `after_script`, and a
  top-level or `default:` `before_script` never runs in it (GL-FUNC-04). Put that setup in a
  `run:` step.

Run the checks. Each prints nothing when clean:

```sh
awk -f "$GL_CHECKS"/func_script_inject.awk func.yml .gitlab-ci.yml
awk -f "$GL_CHECKS"/func_exec_inject.awk func.yml
git ls-files -z '*.gitlab-ci.yml' '.gitlab/ci/*' | xargs -0 -r awk -f "$GL_CHECKS"/func_job_scripts.awk
git ls-files -z '*.gitlab-ci.yml' '.gitlab/ci/*' | xargs -0 -r awk -f "$GL_CHECKS"/func_default_scripts.awk
```

Read each hit. A hit on a non-shell `-c` flag with argv input is a false hit.

Done: the four checks print nothing, or each hit is read and explained.

## 4. Test

Read `references/step-runner.md`. Copy `templates/test.sh` beside the function, edit its five
settings, and run its self-test first:

```sh
sh test.sh --self-test
sh test.sh
```

The self-test builds a stub step-runner and requires the good twin to pass and the three bad twins
(wrong output value, failed status, misspelt input accepted) to fail. A test script that never went
red on a bad twin proves nothing (GL-FUNC-13).

The test runs `step-runner run ./<dir> --inputs ... --step-results-file F`, asserts `status` and
`subStepResults[0].outputs`, runs a negative test with a misspelt input, and deletes `F` on every
exit path. Step-runner v0.46.0 rejects an undeclared input and checks no value types (as of 2026-12
[GL-F38]), so a real call per input shape is the only guard. Add one run per input type (a number, a boolean, an array).

Do not pass `--write-steps-results` in a job that handles tokens (GL-FUNC-14).

Done: `test.sh` passes with a real `step-runner`. With no `step-runner` installed, report
`did not run: step-runner not installed` and do not publish.

## 5. Publish

Stop and ask unless the owner asked for a publish. A published `X.Y.Z` is never overwritten or
deleted (GL-FUNC-09).

Copy `templates/publish.gitlab-ci.yml`. It carries the shape of GL-FUNC-09, GL-FUNC-10 and
GL-FUNC-17:

- Two jobs, `build_function` then `publish_function`, with `function-image.tar` as the artifact
  between them, through `builtin://function/oci/build` and `builtin://function/oci/publish`.
  Never `docker push`, `crane`, `skopeo` or `oras` a function.
- Both jobs run only on a tag that is the version in strict semver: `X.Y.Z`, no `v` prefix, no
  `+build`. A release candidate is `X.Y.Z-rc1`. Fix a bad release by publishing the next patch.
- A `builtin://docker/auth` step runs before the publish, with the password from a masked CI/CD
  variable through `${{ vars.X }}`. Never store `DOCKER_AUTH_CONFIG` as a File-type variable, and
  never rely on a bare `DOCKER_AUTH_CONFIG` variable on Runner 19.6.2: a pull and a publish fail with
  401 (GL-FUNC-10, [GL-F39]).
- `platforms`: a function that holds only scripts publishes once as `generic/generic`. A function
  that ships a native binary lists one key per `os/arch` its runners use (GL-FUNC-17).

Before the first real release, push an `X.Y.Z-rc1` tag and read the published tag. Passing
`version: ${{ vars.CI_COMMIT_TAG }}` is not measured in a pipeline, and the rc tag moves only its
own tag. The publish auth path on the runner is not measured either; say so in the hand-off.

Done: the pipeline shape matches, and the hand-off lists the variables the owner must set
(`PUBLISH_USER`, `PUBLISH_PASSWORD`) and the first tag to push.

## 6. Consume

Calling a function is the same rule set. A `func:` reference (GL-FUNC-08):

| Source | Form |
|---|---|
| Third-party OCI function | `registry.example.com/org/fn@sha256:<64 hex>` with the tag in a comment |
| Same-organisation function | `registry.example.com/org/fn:MAJOR.MINOR.PATCH`, exact |
| In this repository | `./path/to/fn`, `../x` or `.` |
| Built in | `builtin://function/oci/build`, `builtin://function/oci/publish`, `builtin://docker/auth` |

Always write the registry host. A reference without one falls through to deprecated Git loading.
Never write `:latest`, `:MAJOR`, `:MAJOR.MINOR` or an untagged reference, because each is
re-resolved on every run. Never write `func: ${{ inputs.* }}` or a step-output reference, because
it swaps code with no diff. Write `func: ${{ vars.X }}` only when this repository's own
`variables:` sets `X` to a compliant reference and the project restricts who may set pipeline
variables.

Before the first private `func:`, add the `builtin://docker/auth` step shown in the publish
template. When a function other than the builtin handles the login, pin it by digest, because it
receives the password.

Done: every `func:` line in the files you touched matches a row of the table.

## 7. Secrets

Read `$GL_REF/tokens-and-secrets.md` when a function handles a token (GL-FUNC-14).

- A steps-results file is a secret. Do not pass `--write-steps-results` in a job that handles
  tokens. If the file is kept, set `artifacts:access: developer` and `expire_in`.
- `sensitive: true` is not redaction. On Runner 19.6.2 a `sensitive: true` input and output printed
  in clear in the job log (as of 2026-12 [GL-F48]).
- Pass a secret to a function only from a masked CI/CD variable. Never print or return a value
  derived from it: reversed, sliced, case-changed or hashed. Only the masked value and its base64
  form were replaced in the log; a reversed copy printed in clear.

Done: every `sensitive: true` hit has a caller that passes a masked variable, and no step prints a
transform of it.

## 8. Components

A component published to other teams defaults to `script:` jobs (GL-FUNC-15). A `run:` job forces
Experiment status and the Runner 18.9 floor on every consumer. When a component carries one:

- Put the `run:` path behind an opt-in input whose default is off.
- State "Experiment" and the Runner 18.9 floor in the README, with the date.
- Read the component rules through `gitlab-component-author`.

Done: the opt-in input and the README sentence exist, or the component has no `run:` path.

## Decision points

| Point | Decide | Default |
|---|---|---|
| Consent | Experiment gate, step 0 (GL-FUNC-01) | none: refuse |
| Definition | `exec:` for one command with outputs, `run:` to compose steps | `exec:` |
| Contents | scripts only, or a native binary (GL-FUNC-17) | scripts only |
| Registry | the project registry, or a private one that needs `docker/auth` (GL-FUNC-10) | project registry |
| Pin | digest for a third party, exact semver for the same organisation (GL-FUNC-08) | digest |
| Version source | the tag is the version, `X.Y.Z` (GL-FUNC-09) | tag |

## Refuse

Decline, say which row forbids it, and offer the compliant form.

- Make Functions a production default without the owner's consent (GL-FUNC-01).
- Write `step:`, `step.yml`, `${{ step_dir }}` or `builtin://step/...` (GL-FUNC-02).
- Write the `action:` step (GL-FUNC-03).
- `docker push`, `crane`, `skopeo` or `oras` a function (GL-FUNC-09).
- Name `FF_USE_NATIVE_STEPS` or `gitlab-runner exec`, or print step-runner 0.47.0 as available
  (GL-FUNC-16).
- Put `${{ }}` into a script body or a `bash -c` command (GL-FUNC-05).
- Overwrite or delete a published `X.Y.Z` (GL-FUNC-09).
- Pass `--write-steps-results` in a job that handles tokens (GL-FUNC-14).
- Add job-level `script:` next to `run:` to satisfy a tool (GL-GATE-06).

## What agents get wrong here

Cite the row; the fix is in the depth file.

- Recall Steps as Beta or GA and ship an Experiment as a production default (GL-FUNC-01).
- Copy an older example with `step:` and `step.yml`, which still parse (GL-FUNC-02).
- Write `echo "hello ${{ inputs.who }}"`, so `$(id)` in an input runs (GL-FUNC-05).
- Read `$CI_COMMIT_SHA` in a script and get an empty string (GL-FUNC-06).
- Add `description:` or `options:` to a function input, carried over from component inputs
  (GL-FUNC-07).
- Reference a function as `registry/group/fn:1`, which floats, or with no registry host, which
  falls through to Git (GL-FUNC-08).
- Publish with `docker push`, and the build's tag lookup fails (GL-FUNC-09).
- Rely on `DOCKER_AUTH_CONFIG` and get a 401 (GL-FUNC-10).
- Build output JSON with `echo`, which breaks on a quote (GL-FUNC-11).
- Expect a later step to clean up after a failed one (GL-FUNC-12).
- Test only the happy path, and miss that a misspelt input is accepted by the caller (GL-FUNC-13).
- Trust `sensitive: true` to hide a secret (GL-FUNC-14).
- Build a per-architecture matrix for a script, or publish one architecture of a binary
  (GL-FUNC-17).
- Add `before_script` under `default:` next to a `run:` job, which is accepted and skipped
  (GL-FUNC-04).

## Dates and versions

Read 2026-12-11. Each fact is a row of `$GL_REF/references/facts.md`; when a row is past its
refresh interval, say so in the hand-off.

| Fact | Row |
|---|---|
| Functions is an Experiment. OCI loading needs Runner 18.9 or newer | [GL-F37] |
| step-runner v0.46.0 is the latest release. v0.47.0 is unreleased | [GL-F38] |
| Runner 19.6.2 bundles step-runner 0.46.0 | [GL-F39] |
| Measured stack: CE 19.6.3, Runner 19.6.2, docker executor, Linux amd64 | [GL-F48] |
| gitlab-ci-local 4.78.0 cannot run `run:` | [GL-F43] |

Not measured: GitLab.com, Runner 18.9 to 19.5, the Kubernetes, Shell and Windows executors, the
results file on the runner path and publish authentication on the runner.

## Siblings

- `gitlab-ci-quality-reference`: the rows, checks and templates this skill cites.
- `gitlab-component-author`: a Catalog component. A component that carries a `run:` path follows
  step 8.
- `ci-diagnose`: a failing `run:` job or publish pipeline.
- `ci-review`: grade an existing function against the rule set.
