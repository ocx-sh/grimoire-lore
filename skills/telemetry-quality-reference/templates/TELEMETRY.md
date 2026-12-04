# Telemetry

> Template for the per-tool telemetry page (TEL-GOV-01). Fill in the brackets, keep each heading, replace `TOOL` and `TOOL_TELEMETRY` with the tool's name and variable, pick one variant of "Where it goes". Never write "anonymous" when the field table has an id (TEL-PRIV-16). Delete this note.

Page version [n] | schema_version [n] | Updated [YYYY-MM-DD] | Contact [address]

Status: OFF by default. Nothing is sent, and no identifier or file is created,
until you turn it on. Crash reports have a separate switch, also off.

## What this is
TOOL can send usage records and, separately, crash reports, to answer:
[the written questions, e.g. "which commands fail most", "which platforms to support"].
They are not used for advertising or profiling, and are not sold or shared.

## Turn it on or off
- On: `TOOL telemetry enable` or `TOOL_TELEMETRY=on`, plus a collector endpoint.
- Off: `TOOL telemetry disable` or `TOOL_TELEMETRY=off`. Status: `TOOL telemetry status`.
- These always win over any "on": `DO_NOT_TRACK=1`, `OTEL_SDK_DISABLED=true`,
  `OTEL_LOGS_EXPORTER=none`, `--offline`. An unrecognised value of
  `TOOL_TELEMETRY` means off.
- Crash reports: `TOOL telemetry crash enable|disable` (default off). Usage
  consent never turns them on.
- Managed machines: key `[telemetry.enabled]` in `[system config path]`. It can
  always turn telemetry off. It can turn it on only toward your own collector,
  and a user's `DO_NOT_TRACK=1` still wins. Org-wide off: `DO_NOT_TRACK=1`.

## See exactly what would be sent
`TOOL_TELEMETRY=log TOOL <command>` prints the payload to stderr and sends nothing.

## Fields (generated from the schema; CI fails on a mismatch)
| Field | Example | Purpose |
|---|---|---|
| `service.version` | `1.4.2` | which versions are in use |
| `os.type`, `host.arch` | `linux`, `amd64` | which platforms to support |
| `com.example.command.name` | `install` | which commands are used |
| `com.example.exit.class` | `ok`, `usage`, `network`, `internal` | failure rates |
| `com.example.duration.bucket` | `1-10s` | performance |
| `com.example.ci` | `true` | CI versus interactive; no id is sent in CI |
| `com.example.schema.version` | `1` | which payload schema a record follows |
| `service.instance.id` | random UUID per invocation | joins one invocation's records; never reused |
| `com.example.installation.id` | random UUID, file `[path]` | distinct installs; only because of [question link]; pseudonymous, not anonymous |

Crash report fields (separate switch): error type, own-code frames as
`module::function` with remapped paths, version, os, arch, invocation id.
Never: message text, arguments, environment, log tail, breadcrumbs, memory.

## Never collected
Arguments and flag values, environment values, paths and the working directory,
user and host names, IP address (see below), git remotes, branches and authors,
credentials and headers, private registry, repository and package names, error
and panic text, file contents.

## Other network calls
- Update check: `[endpoint]`, reveals IP, version and time, [frequency].
  Off: `[switch]`; `--offline` stops it.
- Installer: sends nothing unless `TOOL_TELEMETRY=on` is set when it runs.

## Where it goes and how long it stays
Variant A (no default endpoint): There is no default endpoint and no collector
run by the maintainers. Records go only to the collector you configure. Its
operator decides retention and is responsible for the data. The operator
should drop the client IP address before storage.

Variant B (maintainer collector): Collector run by [operator] in [region].
The client IP is dropped at ingress [and used for country lookup first].
Retention: [N] days, then deleted by a scheduled job. Processor: [name or none]
under a GDPR Art. 28 agreement. Aggregates: [URL].

## Your rights
Reset: `TOOL telemetry disable` deletes the id file `[path]`. Variant B only:
to delete server data, send your id (`TOOL telemetry id`) to [address]; we
delete it within [30] days. Without the id we cannot find your data (GDPR Art. 11).

## Changes
A removed or renamed field, a changed type, unit or meaning, and any new
purpose, recipient or retention raises schema_version and is listed in
[changelog link]. A new field for a listed purpose is added to the table above
and to the changelog. If you enabled telemetry with `TOOL telemetry enable`,
a raised schema_version pauses sending until you confirm again.

## Legal basis
EU and UK: consent (GDPR Art. 6(1)(a); ePrivacy Art. 5(3); UK PECR reg. 6).
Engineering statement, not legal advice. Reviewed [YYYY-MM-DD] by [name].
