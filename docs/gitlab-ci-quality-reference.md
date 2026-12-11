# gitlab-ci-quality-reference

The support skill of the `gitlab-ci-quality` rule. It carries the eleven depth files, the dated facts file, the checks scripts with their fixtures and the pipeline templates the rule's index routes to, so the rule itself stays a short index.

It installs automatically with the rule, and with the `ci-review`, `ci-diagnose`, `gitlab-component-author` and `gitlab-function-author` skills. Add the rule, not the skill.

```sh
grim add ghcr.io/ocx-sh/lore/gitlab-ci-quality
```

The skill is not user-invocable. The agent loads it when the rule points at one of its files.
