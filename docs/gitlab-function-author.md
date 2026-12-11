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
one `script:` job instead. In a headless run with no one to answer and no mention of
Functions in the task, it writes nothing and reports `consent: missing`. It will not
make Functions a production default without that consent.

## The steps after consent

It writes `func.yml` as a typed spec plus one `exec` or `run` definition, passes
inputs through `env` instead of textual expansion, tests with `step-runner run`,
publishes through the OCI build and publish builtins with exact pins, and consumes
the function with an explicit registry host and a digest or exact version. It
refuses the retired `step:` names, the `action:` step, a `${{ }}` inside a script
body, a function pushed by hand with `docker push` or `crane`, and an overwritten
`X.Y.Z`. Its publish template runs an `ancestry` job before the publish and expects the
registry password masked and protected, so a pushed tag alone cannot publish. A secret
input reaches a function through `env:`, not as an argument, and a `script:` step logs in with
`--password-stdin`, never `-p`. gitlab-ci-local fails on a `run:` job, so the Gate scripts print
a `SKIP` line for it; a green gate says nothing about runner behaviour. Its `test.sh`
template follows every setting you edit, one run per input shape comes from overriding them,
and a failed run prints step-runner's stderr, which names a compiled binary that is not built yet.

## What it does not cover

Script jobs are `gitlab-ci-quality`. Components are `gitlab-component-author`.
Reviewing a finished function is `ci-review`.

## Siblings

`gitlab-ci-quality-reference` installs with it. Bundled as `ci-essentials`.
