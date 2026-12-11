# gitlab-function-author

Step-by-step authoring of a GitLab Function, formerly a CI/CD Step.

GitLab Functions are an Experiment as of 2026-12. Syntax, names and behaviour have
changed between releases and can change again. The skill starts by saying so.

```sh
grim add ghcr.io/ocx-sh/lore/gitlab-function-author
```

Reach for it when you ask to write, test, publish or call a GitLab Function, a
`func.yml` or `step.yml`, or a `run:` job, or to migrate the older CI/CD Steps
names.

## Step 0 is a refusal

Before any `run:` or `func:` keyword, the skill states that the feature is an
Experiment and asks for the owner's consent. With no consent it stops and writes
`script:` instead. It will not make Functions a production default without that
consent.

## The steps after consent

It writes `func.yml` as a typed spec plus one `exec` or `run` definition, passes
inputs through `env` instead of textual expansion, tests with `step-runner run`,
publishes through the OCI build and publish builtins with exact pins, and consumes
the function with an explicit registry host and a digest or exact version. It
refuses the retired `step:` names, the `action:` step, a `${{ }}` inside a script
body, a function pushed by hand with `docker push` or `crane`, and an overwritten
`X.Y.Z`. A green gate here says nothing about runner behaviour, because gitlab-ci-local cannot run a
`run:` job.

## What it does not cover

Script jobs are `gitlab-ci-quality`. Components are `gitlab-component-author`.
Reviewing a finished function is `ci-review`.

## Siblings

`gitlab-ci-quality-reference` installs with it. Bundled as `ci-essentials`.
