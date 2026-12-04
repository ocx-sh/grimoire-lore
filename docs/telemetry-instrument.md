# telemetry-instrument

Procedure for adding or extending telemetry in a command-line tool, CI step,
build wrapper, batch job, service, library, desktop app or AI agent.

```sh
grim add ghcr.io/ocx-sh/lore/telemetry-instrument
```

Reach for it when you ask to add telemetry, tracing, OpenTelemetry or OTLP
export, product usage analytics, crash reporting or metrics to a codebase. Also
use it to add an opt-out or `DO_NOT_TRACK` support, or to stop telemetry export
from slowing down or breaking exit.

## The rule loads on an edit, and most telemetry code has no name

`telemetry-quality` loads when an agent edits a file under a telemetry path or a
CI file. A tool that has no telemetry yet has no such file. This skill is the
trigger that starts the work, and it loads the rule's depth on task.

## Nine steps, with a stop for the owner

It classifies the process, inventories what exists, and then, when the tool
sends usage telemetry or crash reports, stops at step 3 and asks the owner for
the consent, destination and data decisions. Nothing is written before the
owner answers. Operator-configured telemetry (a service, library, CI step,
build tool, batch job, or a CLI with only an operator trace switch) does not
stop: the skill records its arming switch and continues. It then writes the tables before code, picks
the signal shape, implements in a fixed order, adds the tests the gate runs,
writes the `TELEMETRY.md` page and runs the gate of the rule.

## What it refuses

An identifier that no written question needs. An opt-out default without the
owner's recorded decision. A payload that carries an id and is called
"anonymous". Telemetry armed by an `OTEL_*` endpoint, an installer or a
postinstall hook. A simple processor with a network exporter in a short-lived
process.

## What it owns

No rows. It cites the `telemetry-quality` rows and never restates them. A green
gate proves six contracts on the commands run, and the report says so.

## What it does not cover

Linking processes and CI jobs into one trace is `telemetry-correlate`.
Dashboards and queries are `telemetry-analyze`. Web, docs-site and campaign
analytics are `marketing-measurement` and `docs-instrument`.

## Siblings

`telemetry-quality-reference` installs with it. Bundled as
`telemetry-essentials`.
