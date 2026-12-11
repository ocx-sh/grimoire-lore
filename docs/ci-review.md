# ci-review

On-demand review of CI changes on GitHub Actions and GitLab CI/CD: a workflow or
pipeline diff, a whole CI setup, a new action, reusable workflow, component or
function, a release pipeline, or an agent job inside CI.

```sh
grim add ghcr.io/ocx-sh/lore/ci-review
```

Reach for it when you ask to review, audit or harden a workflow, a pipeline, an
action, a component or a CI configuration, or before merging a CI change,
including one that only bumps pins. A red or stuck run is `ci-diagnose`.

## The rules load on an edit, so a review needs a trigger

`github-actions-quality` and `gitlab-ci-quality` load when an agent edits a CI
file. Grading a pull request nobody is editing, or a whole setup, needs a trigger
someone can name. This skill is that trigger. It carries a copy of each rule's
non-negotiables, so the review does not depend on a rule having loaded.

## Seven steps

It scopes the target and the platform, runs the gates, runs the checks scripts,
reads the code by dimension, reads server settings when a token exists, tries to
refute each finding, and reports. The gates and scripts are blind to part of the
rows, so the dimension read is not optional. A finding that survives carries a
rule ID, a file and line, a concrete failure scenario and an evidence class.

## A silent tool is not a pass

A tool that hangs or crashes, a gate step whose input file is missing, an empty
default-branch variable and a selector that finds no agent file all print nothing. The
skill treats each as `did not run:` or reads the files by hand. It follows GitLab includes
that live outside `.gitlab/ci/`, grades a generated pipeline file at its source, reads a
Terraform or README trust policy, and weighs a missing `permissions:` block by the
workflow's root block, so a tree with a root of `{}` does not yield one blocker per job.
It grades only the workflows GitHub runs (the root `.github/workflows/`, not a vendored or
subtree copy), reads a branch's required checks from classic protection as well as rulesets,
and answers a 403 on a settings call with `did not run:`, never with a pass.
A merged GitLab preview that exits non-zero or comes back empty, a tool that rejects a
valid `tags: []` or `after_script: null`, and a clean clone on the trunk (an empty branch
diff, so a whole-setup scope) are each handled by name. Listings of hundreds of lines are
read by per-file count first, never cut to their first 50 lines.

## It reports, and it never writes a verdict

The report has `Findings`, `ran:`, `did not run:`, `green does not cover:` and
`Verdict:`. A step that needs a token, a tool or a network the session lacks goes
under `did not run:` with the reason. The skill never writes "secure", "safe" or
"hardened". It writes what ran, on what files and with which result. It does not fix
findings unless asked, never silences a check, and reads server settings with GET
calls only.

## What it does not cover

A red, stuck or never-started run is `ci-diagnose`. Shell inside `run:` and
`script:` is `shell-quality`. Writing a new action, component or function is an
authoring skill.

## Siblings

`github-actions-quality-reference` and `gitlab-ci-quality-reference` install with
it. Bundled as `ci-essentials`.
