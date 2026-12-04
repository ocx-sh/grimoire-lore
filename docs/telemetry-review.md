# telemetry-review

On-demand review of telemetry and observability changes: a diff, a branch, a
Collector config, a payload or a set of dashboards and alerts.

```sh
grim add ghcr.io/ocx-sh/lore/telemetry-review
```

Reach for it when you ask to review or audit telemetry, OpenTelemetry
instrumentation, usage analytics or `DO_NOT_TRACK` handling, the privacy of a
telemetry payload, a Collector config, or a pull request that touches tracing,
metrics, exporters, CI trace context or dashboards.

## The rules load on an edit, so a review needs a trigger

`telemetry-quality` and `telemetry-dashboards` load when an agent edits a file
under their paths. Grading a pull request nobody is editing, or a payload, needs
a trigger someone can name. This skill is that trigger. It repeats the rules'
non-negotiables so the review does not depend on the rule having loaded.

## Eight steps

It scopes the target, loads the rules, runs the static scans, runs the runtime
checks, reads the code by dimension, works through the consent and privacy
checklist, tries to refute each finding, and reports. A finding that survives
carries a rule ID, a file and line, a concrete failure scenario and an evidence
class.

## It reports, and it never writes a verdict

The report has three parts: Findings, Needs owner decision, and `did not run:`.
It writes what ran, on what, with which result and what was not covered. It
never writes "private", "compliant" or "no personal data". It writes that a check
found nothing in its scope. It does not fix findings unless asked and never
silences a check.

## What it does not cover

Logging and stream discipline belong to the language sets. Login forms, pages
and CLIs are `ux-review`, and marketing claims are `marketing-review`.

## Siblings

`telemetry-quality-reference` and `telemetry-dashboards-reference` install with
it. Bundled as `telemetry-essentials`.
