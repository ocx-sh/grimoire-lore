# gitlab-component-author

Step-by-step authoring of a GitLab CI/CD Catalog component.

```sh
grim add ghcr.io/ocx-sh/lore/gitlab-component-author
```

Reach for it when you ask to create, split, test, version, release or publish a
CI/CD component or a Catalog project, or to turn an included template into a
component. Consuming a component in an application pipeline is the
`gitlab-ci-quality` rule, which loads on its own.

## Eight steps

It sets the scope, lays out the project under `templates/`, writes a typed
`spec:inputs` header, writes a collision-safe job body, builds a self-test pipeline
that includes the component at the commit under test, adds a release job gated on an
anchored SemVer tag, writes the README contract consumers pin against, and cuts the
tag.

## It stops and refuses

It stops before the tag and asks. It never pushes a tag, creates a release or
changes a project setting without the owner's approval of the exact SHA, because a
tag publishes the version to the Catalog. It refuses `@~latest` or a partial version
in an example or README, a literal instance host in a template, a top-level `default`,
`stages`, `workflow`, `variables` or `image` in a body, `release-cli` as the publisher,
a self-test that includes the component at a tag or branch, and a hand-written README
input table. Each refusal names the row that forbids it and offers the compliant form.

## What it does not cover

Consuming components is the rule. GitLab Functions are `gitlab-function-author`.
GitHub actions are `github-action-author`. Reviewing a finished component is
`ci-review`.

## Siblings

`gitlab-ci-quality-reference` installs with it. Bundled as `ci-essentials`.
