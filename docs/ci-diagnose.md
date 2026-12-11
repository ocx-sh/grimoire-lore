# ci-diagnose

Read-only diagnosis of a failed, cancelled, skipped, stuck, slow, flaky or
never-started CI run on GitHub Actions or GitLab CI/CD.

```sh
grim add ghcr.io/ocx-sh/lore/ci-diagnose
```

Reach for it when CI is red, a check never reports, a pipeline was not created, a
job waits or hangs, a run got slower, a failure looks flaky, or someone asks why a
workflow or pipeline did not run.

## Classify before reading a log

It records the status pair and the job count first, because several classes have
no log at all: a workflow that never started, a pipeline that was never created, a
job nobody picked up. It reads the cheapest evidence next, quotes the first real
failing line and not its echo, and separates a timeout from a cancel and
infrastructure from a deterministic failure. It reads every attempt of a rerun.

## Quote the cause, not the echo

`Process completed with exit code 1.` ends every failed shell step: the cause is the line
above it. On GitLab the cause is the end of the `step_script` section, not the last lines
of the file, because an artifact upload follows the script. Lists are paginated, a missing
`glab` or token has an anonymous `curl` route for a public project, and the GitLab version
call that needs a token is written as `did not run` instead of guessed. An infrastructure
signal wins over "red step" as the class, and "flaky" stays a qualifier that needs both
attempts.
Two greens hide a cause: a job that is green while its package is missing (a `curl` upload
without `--fail` exits 0 on an HTTP error), and a pull request that merged over a red job
because a required job skipped behind it reads as success.

## One retry, proposed

A retry is one more observation of the same commit, never a fix. The skill matches
the class to a table. Most classes get no retry: a created-dead pipeline, a red step,
a test assertion, a timeout and a fork hold. An infrastructure class gets one retry per
job per SHA, proposed in `Next:` and run only under a grant from the user or the
project. The same infrastructure reason on the retry is a persistent fault: the skill
proposes escalation to the runner or registry owner, not a third try. A second red is a real failure, and the diagnosis starts over with the new
attempt.

## It reports five fields

The report is an evidence block plus `Class:`, `Cause:`, `Owner rule:` and `Next:`.
A step that needs a token or a tool the session lacks is written as `did not run:`
with the reason. It never writes "flaky", "infrastructure" or "fixed" without the
evidence that proves it. It never fixes the code under test: a rule violation goes
to `ci-review` and a failing test to its code owner.

## What it does not cover

Reviewing a CI diff before merge is `ci-review`. Fixing the code a failing test
reports is the language's own set.

## Siblings

`github-actions-quality-reference` and `gitlab-ci-quality-reference` install with
it. Bundled as `ci-essentials`.
