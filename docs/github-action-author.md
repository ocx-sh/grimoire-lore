# github-action-author

Step-by-step authoring of a reusable GitHub Actions unit: a composite, JavaScript
or Docker action, or a reusable workflow.

```sh
grim add ghcr.io/ocx-sh/lore/github-action-author
```

Reach for it when you ask to create, port, test, version or release a GitHub
Action or a reusable workflow, or to turn repeated workflow steps into one. An
ordinary workflow edit is the `github-actions-quality` rule, which loads on its own.

## Seven steps

It picks the kind (composite, JavaScript, Docker or reusable workflow) with a
decision table, writes `action.yml` or the `workflow_call` contract with typed
inputs, outputs and named secrets, pins everything the unit calls, tests it with a
self-test workflow on hosted runners, runs the gate, releases it with immutable
`vX.Y.Z` releases and a moving major tag, and hands off the consumer's pin. It ships one
self-test template for an action and one for a reusable workflow, a JavaScript starter
(`package.json`, `src/index.js` and a `dist/` drift check), and vendors the action
schema and the linter configuration the gate reads before the first run, and it keeps
a zizmor or actionlint policy the repository already has, in either file spelling, instead
of copying a template over it.
Release guidance names the `GITHUB_TOKEN` limit: a tag or a release it creates starts no
other workflow, so a follow-up that hangs on `release: [released]` needs an App token or
runs in the same job.

## It stops and refuses

It stops before any release, tag or publish that was not requested in so many
words, because a tag is public the moment it is pushed. It refuses an invented or
remembered SHA pin, a floating `vMAJOR` below 1.0, `pre:` or `post:` in a composite
action, `runs.using: node20` or older, `secrets: inherit` between caller and callee,
and an `act` run presented as a test of OS coverage or permissions. Each refusal
names the row that forbids it and offers the compliant form.

## What it does not cover

An ordinary workflow edit is the rule. GitLab components and Functions are
`gitlab-component-author` and `gitlab-function-author`. Reviewing a finished unit is
`ci-review`.

## Siblings

`github-actions-quality-reference` installs with it. Bundled as `ci-essentials`.
