---
title: Identifiers, payload contents and the PII defence for usage and crash telemetry
topic: telemetry-usage / identity-and-payload
agent: deep-dive researcher (identity-and-payload)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 33
scope: |
  Covers which identifiers (installation id, invocation id, salted hashes) and which fields a usage or crash payload may carry, how an id is created and persisted, the never-collected list, the attribute defence per channel (allow-list versus redactor), crash-report contents, counters versus events, sampling by invocation id, and CI pollution of usage statistics. Includes a runnable canary harness and two local experiments.
  Not covered: consent and opt-out precedence (consent-and-optout dive), W3C trace context and CI run identity (correlation group), exit-time flush (exit-and-flush), exporter wiring and env-var precedence (env-config-contract), legal advice (GDPR text is cited only to show that online identifiers count as personal data).
---

# Identifiers, payload contents and the PII defence

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Identifier policy: what the exemplars do](#1-identifier-policy-what-the-exemplars-do)
   2. [Creating and persisting an id](#2-creating-and-persisting-an-id)
   3. [Hashing: salt or nothing](#3-hashing-salt-or-nothing)
   4. [Installation identity versus run identity](#4-installation-identity-versus-run-identity)
   5. [Fingerprinting fields and the never-collected list](#5-fingerprinting-fields-and-the-never-collected-list)
   6. [The defence: allow-list versus redactor, per channel](#6-the-defence-allow-list-versus-redactor-per-channel)
   7. [Experiment: canary harness against ocx and grim](#7-experiment-canary-harness-against-ocx-and-grim)
   8. [Experiment: redactor versus allow-list in the Collector](#8-experiment-redactor-versus-allow-list-in-the-collector)
   9. [Crash reports](#9-crash-reports)
   10. [Counters versus events, and sampling](#10-counters-versus-events-and-sampling)
   11. [CI and survivorship pollution](#11-ci-and-survivorship-pollution)
   12. [Owner finding: ocx `host.name` versus grim's promise](#12-owner-finding-ocx-hostname-versus-grims-promise)
   13. [Scout items settled or dropped](#13-scout-items-settled-or-dropped)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Default to no identifier at all: aggregate counters need none (Go's design states "Uploaded reports do not include user IDs, machine IDs, or any other kind of ID" - [swtch](https://research.swtch.com/telemetry-design)). Add an id only when a question (retention, installs) cannot be answered without it.
- The only allowed stable id is a random 128-bit installation id (UUID v4) stored in a state file; never derive it from hardware (MAC, `/etc/machine-id`), user, repo or path.
- Create the id file with no-clobber semantics (temp file plus hard link, or `O_EXCL`), refuse symlinks and oversize files, and omit the attribute entirely when the id cannot be read or created. Never send `""` or `<unknown>`: gh's `<unknown>` fallback ([telemetry.go:223](https://raw.githubusercontent.com/cli/cli/trunk/internal/telemetry/telemetry.go)) pools every failing machine into one fake device.
- Installation id and run (invocation) id are different keys with different jobs; the run id is random per process, never derived from the installation id, and is the key for sampling and per-run joins.
- Never send an unsalted hash of a low-entropy value (MAC, cwd, email, repo URL): OTel's own guidance says hashes "are reversible in practice if the input space is small and predictable" ([OTel](https://opentelemetry.io/docs/security/handling-sensitive-data/)). dotnet hashes MAC and cwd unsalted; dagger hashes the author email unsalted and ships the git remote as hex of base64 (reversible).
- A salted hash needs a never-sent per-installation salt, and a salt that cannot be read must degrade to a throwaway per-call salt or to dropping the field (turborepo's `one_way_hash_with_tmp_salt`), not to a fixed salt.
- Treat the installation id and any salted hash as personal data: GDPR Recital 30 names online identifiers and says they can "create profiles of the natural persons and identify them" ([Recital 30](https://gdpr-info.eu/recitals/no-30/)); pseudonymised data is still personal data ([Art. 4](https://gdpr-info.eu/art-4-gdpr/)). Provide a one-command reset and delete the id on opt-out (brew deletes its legacy uuid on disable).
- Fingerprinting-grade fields (CPU model, exact memory, kernel string, host name, MAC) are never sent; send bucketed or closed-set values (os family, arch, cpu-count bucket).
- Exported telemetry attributes are an allow-list; a redactor is only a second layer for the few values that carry URLs, and the sole defence for free text that is not exported at all. This reconciles CS-OBS-20 with OBS-22, PY-OBS-06 and SW-SEC-14: they govern different channels.
- Free text (log bodies, span names, error messages, panic messages) cannot be allow-listed by key: usage telemetry exports none of it. Experiment 8 shows the Collector's allow-list `redaction` config removing all unlisted attributes but leaving span name and log body untouched.
- A redactor fails open on any secret it has no pattern for: with a realistic blocklist, all 7 planted canaries survived because none matched a pattern (experiment 8, config A).
- Verify the defence by test, not by reading: plant unique canaries in argv, env, cwd and URL userinfo/query, run the CLI armed against a Collector with the `debug` exporter at `detailed` verbosity plus a file exporter, and fail on any canary byte or on an empty capture. The harness in this dive has a positive control (a leaky toy must FAIL).
- Crash reports are a separate consent level from usage (VS Code ladder `all|error|crash|off`), carry only exception type, own-code frames, version, os, arch, and never the message text; strip build-machine paths with `--remap-path-prefix` (experiment 9).
- Sample by a hash of the invocation id so a whole invocation is in or out (gh), and record the sample rate in the payload so counts can be rescaled.
- In CI send no installation id (nx), tag `ci`, and count by pipeline run id: baked machine ids and ephemeral runners otherwise inflate or collapse the installation count.
- Revise OBS-13: keep "zero network calls by default", but replace "explicit runtime consent" with a defined, separate crash-report consent, a fixed payload allow-list, no panic message, and path remapping.
- Owner finding: ocx should drop `host.name` from its default resource (grim never collects it; `host.name` can be the FQDN, and installation id plus parent pid already gives the join key).

## Findings

### 1. Identifier policy: what the exemplars do

Measured by reading source at default-branch HEAD on 2026-12-04 (raw URLs in Sources):

| Tool | Stable id | Run id | Hashing | Verdict |
|---|---|---|---|---|
| Go telemetry | none | none | none | strongest privacy; counters only ([doc](https://go.dev/doc/telemetry), [design](https://research.swtch.com/telemetry-design)) |
| Homebrew | none; legacy uuid deleted ([analytics.sh:8-12](https://raw.githubusercontent.com/Homebrew/brew/HEAD/Library/Homebrew/utils/analytics.sh)) | none | none | no identity by design |
| gh | random UUID in `<state dir>/device-id` ([telemetry.go:25-85](https://raw.githubusercontent.com/cli/cli/trunk/internal/telemetry/telemetry.go)) | `invocation_id = uuid.NewString()` | none | good creation; bad `<unknown>` fallback (L223) |
| Next.js | `randomBytes(32)` hex plus `randomBytes(16)` salt, never sent ([storage.ts:134-153,180-195](https://raw.githubusercontent.com/vercel/next.js/canary/packages/next/src/telemetry/storage.ts)) | per-process `sessionId` (L97) | `sha256(salt + payload)` | good; telemetry is disabled when the conf store is unavailable (`isDisabled`, L156-157) |
| turborepo | `telemetry_id = sha256(salt + uuid4)`, salt uuid4 never leaves ([config.rs:31-52](https://raw.githubusercontent.com/vercel/turborepo/main/crates/turborepo-telemetry/src/config.rs)) | none | salted; throwaway salt if config unreadable (L118-138) | best hashing fallback |
| dotnet | GUID device id; MAC hash `Machine ID` ([DevDeviceIDGetter.cs](https://raw.githubusercontent.com/dotnet/sdk/main/src/Cli/dotnet/Telemetry/DevDeviceIDGetter.cs), [TelemetryCommonProperties.cs:73-77,112-120](https://raw.githubusercontent.com/dotnet/sdk/main/src/Cli/dotnet/Telemetry/TelemetryCommonProperties.cs)) | session GUID | `sha256(MAC)`, `sha256(cwd)` unsalted | do not copy the MAC and cwd hashes |
| dagger | `machineid.ProtectedID("dagger")` (HMAC of machine id; per [exemplar audit](../telemetry-audit/exemplars.md)) | `session_id` | author email unsalted sha256, remote `%x` of base64 ([analytics.go:148-153](https://raw.githubusercontent.com/dagger/dagger/main/analytics/analytics.go)) | reversible and guessable fields |
| nx | `sha256(machineId|workspaceId)`; none in CI ([analytics.ts:89-92](https://raw.githubusercontent.com/nrwl/nx/master/packages/nx/src/analytics/analytics.ts)) | `NX_ANALYTICS_SESSION_ID` env | sha256 for cloud id | right CI rule |
| VS Code | `machineId` (MAC hash), `sqmId`, `devDeviceId` | `sessionID` | hashed on client and again in the pipeline; "not guaranteed to be unique" ([doc](https://code.visualstudio.com/docs/configure/telemetry)) | hardware-derived |
| ocx | random UUID v4 in `$OCX_HOME/state/telemetry/installation-id` ([identity.rs](/home/mherwig/dev/ocx-sh/ocx/crates/ocx_telemetry/src/identity.rs)) | none | none | model implementation; see section 2 |
| grim | random UUID v4 `grim.installation.id` ([telemetry.md:401-407](/home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/telemetry.md)) | none | repository URL redacted, not hashed | acceptable |

Decision: allowed identifiers are (a) none, (b) a random installation id, (c) a random per-process run id, (d) per-installation salted hashes of project-scoped values when a project dimension is truly needed. Everything else is forbidden.

### 2. Creating and persisting an id

- **No-clobber creation.** gh writes a temp file in the state dir, then `os.Link`s it to `device-id`; "exactly one concurrent caller wins. Losers read the winner's ID" ([telemetry.go:51-82](https://raw.githubusercontent.com/cli/cli/trunk/internal/telemetry/telemetry.go)). ocx does the same through `persist_temp_file_noclobber` and additionally refuses a symlink, a non-regular file, a file over 128 bytes and any content that is not a lowercase v4 UUID, and "A failure to create the file or its parent is `None` as well and never reaches the command" ([identity.rs:19-70](/home/mherwig/dev/ocx-sh/ocx/crates/ocx_telemetry/src/identity.rs)). It also creates the file only for an armed run with a destination ("an unarmed run ... must leave no state behind").
- **Counter-example.** dotnet writes with plain `File.WriteAllText` (L129; two first runs race and the last write wins). By reading (not run): with `XDG_CACHE_HOME` set on Linux the reader looks for `.../DeveloperTools/deviceid` (L56) but the writer writes `.../DeveloperTools/deviceId` (L104), so on a case-sensitive filesystem the cached id is never found and every run generates and sends a fresh GUID. Treat as UNVERIFIED at runtime; the source lines are quoted from the fetched file.
- **Never send an id that failed to persist.** dotnet returns `""` on a failed cache write with the comment "return empty string to avoid sending a non-stored id" (L29-30); Next.js disables telemetry when `conf` is unavailable; ocx omits the attribute ("`None` ... the attribute is omitted"). gh instead sends the literal `<unknown>` (L223): every failing machine collapses into one device, inflating that bucket's counts and retention.
- **Location.** State, not cache: dotnet stores in `~/.cache/deviceid` (cache dirs are routinely wiped, so the "installation" re-registers); gh uses a state dir; ocx and grim use `$OCX_HOME/state/telemetry/` and `$GRIM_HOME/telemetry/`. Use the platform state directory (`XDG_STATE_HOME`, `~/Library/Application Support`, `%LOCALAPPDATA%`), honour the tool's own home override.
- **Rotation.** No exemplar rotates automatically. Decision: no timed rotation (it breaks retention questions and adds no privacy beyond reset), but (a) deleting the file resets (document it; ocx's docs do), (b) opt-out deletes the id (brew `disable!` deletes its legacy uuid per the [exemplar audit](../telemetry-audit/exemplars.md) §1.1, verified at [analytics.sh:8-17](https://raw.githubusercontent.com/Homebrew/brew/HEAD/Library/Homebrew/utils/analytics.sh)), (c) a `telemetry reset` subcommand is optional.
- **Operator override.** ocx lets `OTEL_RESOURCE_ATTRIBUTES` override derived keys "ids included" (`resource.rs` doc comment); acceptable for operators who run their own collector, but then the vendor endpoint must not be the destination.

Correct and incorrect:

```rust
// correct: omit on failure, never a placeholder
let id: Option<String> = installation_id(&path).await; // None => no attribute at all
if let Some(id) = id { resource.insert("acme.installation.id", id); }

// incorrect: placeholder pools every failing machine into one "device"
let id = installation_id(&path).await.unwrap_or_else(|| "<unknown>".into());
```

### 3. Hashing: salt or nothing

- OTel's sensitive-data page shows hashing `user.id` with `transform` and then warns "hashes are reversible in practice if the input space is small and predictable" (numeric ids named as the example) and offers truncation (keep year/month, domain only, drop last IPv4 octet or last 80 bits of IPv6) as the alternative ([OTel](https://opentelemetry.io/docs/security/handling-sensitive-data/)). A MAC address (2^48, structured vendor prefix), a cwd, an email or a git remote are all low-entropy and enumerable.
- Correct form: `sha256(per_installation_secret_salt || value)`, salt random, generated once, stored with the id, never sent. Next.js: "Always prepend the payload value with salt. This ensures the hash is truly one-way" (`oneWayHash`, L180-190). turborepo hashes the id itself, task names and package names the same way ([config.rs:31-35](https://raw.githubusercontent.com/vercel/turborepo/main/crates/turborepo-telemetry/src/config.rs)).
- Fallback: when the salt cannot be loaded, turborepo hashes with a fresh salt per call ("each call will generate a new salt", L130-138), making the values unlinkable rather than reversible.
- Price of the salt: hashed values are comparable only within one installation. You cannot count distinct repositories or packages across users from salted hashes. If a cross-installation count is the question, send a closed-set category (`public registry: yes|no`, `package kind`) instead, or the public identifier itself when the registry is public (brew sends tap names only for public taps, per [exemplar audit](../telemetry-audit/exemplars.md) §1.1).
- Incorrect (seen in the wild):

```csharp
// dotnet TelemetryCommonProperties.cs:73,116 - unsalted, enumerable
{ "Current Path Hash", _hasher(_getCurrentDirectory()) }
return _getMACAddress() is { } mac ? _hasher(mac) : Guid.NewGuid().ToString();
```
```go
// dagger analytics.go:148-153 - hex(base64(remote)) is an encoding, not a hash
ev.GitRemoteEncoded = fmt.Sprintf("%x", base64.StdEncoding.EncodeToString([]byte(remote)))
ev.GitAuthorHashed  = fmt.Sprintf("%x", sha256.Sum256([]byte(author))) // unsalted
```
- Microsoft's own page lists "Hashed Media Access Control (MAC) address (SHA256)" and "Hashed current working directory" as collected ([.NET telemetry](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry), dated 2026-10-01 in its front matter), so the unsalted hash is documented policy, not an accident; the catalog should still not copy it.

### 4. Installation identity versus run identity

- Installation id answers "how many installs, do they come back". Run id answers "which events belong to one invocation" and drives sampling. gh carries both as separate dimensions (`device_id`, `invocation_id`, [telemetry.go:213-232](https://raw.githubusercontent.com/cli/cli/trunk/internal/telemetry/telemetry.go)).
- Semconv: `service.instance.id` "MUST be unique for each instance of the same `service.namespace,service.name` pair" and SDKs "are recommended to generate a random Version 1 or Version 4" UUID; underlying data like pod name "should be treated as confidential" ([service registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/service/), Stable). A one-shot CLI process is one service instance, so the per-process run id maps to `service.instance.id`. ocx deliberately omits it ("`sh.ocx.installation.id` identifies an installation, not an instance", [telemetry.md otel-names](/home/mherwig/dev/ocx-sh/ocx/website/src/content/docs/reference/telemetry.md)); that is consistent only if the run id is supplied some other way. Decision: emit `service.instance.id = run id` (random UUID v4, per process); keep the installation id as a vendor-namespaced attribute (no installation-level key exists in the `service` or `host` registries as fetched on 2026-12-04; `host.id` is machine-derived and so forbidden here, see section 5).
- Never derive one from the other (no `run = hash(installation, counter)`): it lets any run id be linked back to an installation by anyone holding one pair.
- Correlation across processes in one pipeline (run id shared across machines and retries) is the correlation group's job (`cicd.pipeline.run.id`, `TRACEPARENT`); this dive only fixes that those keys are public pipeline metadata, not installation identity, and that they replace the installation id in CI (section 11).

### 5. Fingerprinting fields and the never-collected list

Fields measured in exemplars: Next.js sends `cpuModel`, `cpuSpeed`, `memoryInMb` and `systemRelease` on every payload ([exemplar audit](../telemetry-audit/exemplars.md) §1.2, `anonymous-meta.ts:10-23`); dotnet sends kernel version, libc release/version and the 3-octet IP prefix "used to determine the geographical location" ([.NET telemetry](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry)); ocx sends `host.name`, `process.pid`, `process.parent.pid` ([resource.rs:68-90](/home/mherwig/dev/ocx-sh/ocx/crates/ocx_telemetry/src/resource.rs)). Semconv marks `host.*` Development, defines `host.name` as "what the hostname command returns, or the fully qualified hostname", `host.mac` and `host.ip` as raw addresses, and says detectors "MUST NOT collect `host.id` from privileged sources" ([host registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/host/)). `process.command_args` and `process.command_line` carry the note "SHOULD NOT be collected by default unless there is sanitization that excludes sensitive data" ([process registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/process/), all `process.*` still Release Candidate on 2026-12-04, including `process.owner`, `process.working_directory`, `process.executable.path`, `process.environment_variable.<key>`, none of which carry a sensitivity note there, though they obviously are).

Apple's required-reason page (fetched via the DocC JSON, since the HTML needs JavaScript) states: the covered APIs "have the potential of being misused to access device signals to try to identify the device or user, also known as fingerprinting. Regardless of whether a user gives your app permission to track, fingerprinting is not allowed", declared reasons are the only permitted use, "you may not use the APIs or derived data for tracking", and "Starting May 1, 2024, apps that don't describe their use of required reason API in their privacy manifest file aren't accepted by App Store Connect" ([Apple](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api)). Its per-category identifiers (file timestamp, boot time, disk space, active keyboards, user defaults) live on child pages that I did not fetch: the scout's list is UNVERIFIED and omitted here. The verified, relevant consequence: an Apple-platform SDK must not read boot time, disk space or similar to enrich telemetry.

Decision - the **never-collected list** (every usage and crash payload; a payload field not on the allow-list is forbidden by default, so this list is for review and docs):

1. argv, flag values, positional arguments, subcommand arguments (only the CLI's own subcommand path from a closed table is allowed);
2. environment variable values (names are readable only to compute a fixed boolean such as `ci`, `agent`);
3. the working directory, any absolute or relative path, home directory, user name, uid, `process.owner`, `process.executable.path`, `process.working_directory`;
4. `host.name`, `host.ip`, `host.mac`, `host.id`, `host.cpu.model.name`, serials, machine-id, exact memory, kernel/libc strings, exact CPU speed;
5. client IP: the receiving gateway must not store it (Go: the server "sees the source IP during upload but does not store it with the data", [swtch](https://research.swtch.com/telemetry-design)); dotnet's 3-octet retention is geo-grade and is not adopted;
6. git remote, branch, commit author, email, commit SHA, repository name or owner;
7. registry URLs with userinfo or query, tokens, headers, cookies, credentials;
8. package, artifact, repository or tap names unless the registry is public (brew rule); private-registry names reveal a customer;
9. error message text, exception `Message`, panic message, stack-frame arguments, stdout, stderr, log tails, file contents.

### 6. The defence: allow-list versus redactor, per channel

The catalog split (catalog-inventory "Redactor versus allow-list"): C# `CS-OBS-20` makes exported span and metric attributes "a closed, checked-in allow-list" and states "a redactor fails open on a secret it does not know, an allow-list cannot"; Rust `OBS-22` records `url.full` after a redaction function; `PY-OBS-06` and `SW-SEC-14` redact logs and error text. These do not conflict once channel is fixed:

| Channel | Defence | Why |
|---|---|---|
| Resource and span/metric/log-record attributes that leave the process (usage telemetry, OTLP to a vendor or shared collector) | **Allow-list**, enforced where attributes are built (static key constants, closed value sets, bounded numeric types) and re-enforced at the first Collector hop (`redaction` processor with `allow_all_keys: false`) | A key not on the list cannot leak; experiment 8: allow-list B leaked 0 of 5 attribute canaries, blocklist A leaked every canary that did not match a pattern |
| Span names, log bodies, exception messages, panic messages in exported telemetry | **Do not export** (closed-table span names, empty body) | Free text has no key to allow-list; experiment 8: both configs left the span-name and body canaries (1 hit each in A and B) |
| URLs that must appear (an operator's own observability, never usage telemetry) | Allow-list decides the attribute may exist; **redactor shapes its value**: userinfo and sensitive query values removed, keys kept | Semconv: "`url.full` MUST NOT contain credentials ... SHOULD be `https://REDACTED:REDACTED@www.example.com/`"; sensitive query keys (`X-Amz-Signature`, `Signature`, `sig`, `X-Goog-Signature`, `AWSAccessKeyId`, `X-Amz-Credential`, `X-Amz-Security-Token`) "SHOULD be redacted ... replaced by the value `REDACTED`", matched case-sensitively, but that key list is Development and "subject to change" ([http-spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)). OBS-22 stays valid for this case |
| Local logs, stderr, error text, captured subprocess output | **Redactor** (one function, applied at the sink) plus a canary test | The text is free-form and stays on the machine or goes to the user's own log pipeline; PY-OBS-06 and SW-SEC-14 stay |
| Crash reports | **Allow-list of fields** (section 9) | A crash payload is structured; Sentry's server-side scrubbing covers "only a select set of fields" and does not remove data already sent ([Sentry](https://docs.sentry.io/security-legal-pii/scrubbing/server-side-scrubbing/)) |

Collector facts (fetched 2026-12-04): the `redaction` processor "deletes span, log, and metric datapoint attributes that don't match a list of allowed attributes", "The list is designed to fail closed", an empty `allowed_keys` keeps nothing, `allow_all_keys: true` turns the allow-list off; stability is alpha for logs and metrics, beta for traces; value masking via `blocked_values`, `blocked_key_patterns`, optional `hash_function` (md5/sha1 are rejected in FIPS mode; `hmac-sha256` available) ([README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/redactionprocessor/README.md), [OTel config best practices](https://opentelemetry.io/docs/security/config-best-practices/)). The processor reports map-type log bodies only through `redaction.body.*` audit attributes; the README does not say it rewrites body text - treat the body as unprotected (consistent with experiment 8). OTel itself puts responsibility on the implementer: "the best way to prevent the collection of sensitive data is not to collect data that might be sensitive" ([OTel](https://opentelemetry.io/docs/security/handling-sensitive-data/)).

The allow-list must also constrain **SDK auto-detected resources**. Python's `ProcessResourceDetector` sets `process.command`, `process.executable.path`, `process.pid` and (with psutil) `process.owner`, and sets `process.command_line` and `process.command_args` only with `include_command_args=True`, because they "can contain sensitive command-line values"; the host detector (`host.name`, `host.id`) and process detector need `OTEL_EXPERIMENTAL_RESOURCE_DETECTORS`; the default resource carries `service.instance.id`, `telemetry.sdk.*`, `service.name` ([opentelemetry-python `resources/__init__.py` at main](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/opentelemetry-sdk/src/opentelemetry/sdk/resources/__init__.py), summarised from a fetch; other SDKs UNVERIFIED). Enabling "all detectors" in a CLI therefore silently adds `process.owner` and `process.executable.path`.

### 7. Experiment: canary harness against ocx and grim

Files: `.agents/research/telemetry-usage/scratch/identity-and-payload/harness/{canary.sh,rawcap.py,collector-canary.yaml,leaky-toy.sh}`; outputs in `.../out/{grim-1,grim-2,ocx-1,toy-leaky}/`.

Design: random-suffixed canaries `cnryargv<hex>`, `cnryenv<hex>`, `cnrycwd<hex>`, `cnryurl<hex>`; the CLI runs in a directory named after the cwd canary (outside any repo), with the argv canary inside an argument, the env canary in `SECRET_TOKEN` and `CANARY_ENV`, the URL canary in `HTTPS_PROXY=http://user:<c>@127.0.0.1:9/?sig=<c>`, in `CANARY_URL=https://user:<c>@example.invalid/p?sig=<c>&X-Amz-Signature=<c>` and in the cwd's git `origin` (userinfo and `?sig=`). A Python raw-capture proxy (decompresses gzip, saves every request body byte, forwards) sits in front of `otel/opentelemetry-collector-contrib` (`otelcol-contrib 0.166.0`) running with the `debug` exporter at `verbosity: detailed` and a `file` exporter. The check greps three artefacts (`raw.bin`, `exported.jsonl`, `collector.log`) for each canary with `grep -a -F`, and fails when any canary appears or when nothing reached the collector (a vacuous pass is a failure).

Run (grim 0.16.0, armed for project scope with repository attribution on, the maximum exposure):

```
cd .../scratch/identity-and-payload
export TMPDIR=<scratch>/cw ARM_ENV='GRIM_HOME=@OUT@/home GRIM_TELEMETRY=1 GRIM_TELEMETRY_REPOSITORY=1 OTEL_EXPORTER_OTLP_ENDPOINT=@ENDPOINT@' GIT_REMOTE=1 PRE_CMD='grim init'
./harness/canary.sh out/grim-2 -- grim search CANARY_ARGV
```
Observed: `bytes: raw=673 exported=1166 collector.log=3105` ... `PASS`. Exported resource (decoded from `out/grim-2/exported.jsonl`): `service.name=grim, service.version=0.16.0, os.type=linux, host.arch=amd64, grim.installation.id=<uuid>, vcs.repository.url.full=https://github.com/acme/repo, vcs.repository.name=repo, vcs.owner.name=acme, vcs.provider.name=github`; the planted remote `https://user:cnryurl...@github.com/acme/repo.git?sig=cnryurl...` arrived with userinfo, `?sig=` and `.git` removed; log record `grim.command` carries name, duration, exit code, `grim.ci`, `grim.scope`. The argv canary (the search term) is absent, matching grim's documented never-collected list ([telemetry.md:383-399](/home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/telemetry.md)).

Positive control (the harness must be able to fail): `leaky-toy.sh` posts argv, `$PWD`, `$CANARY_URL` and `$SECRET_TOKEN` as OTLP JSON. Observed: 12 `LEAK` lines (4 canaries x 3 artefacts) and `FAIL`, harness exit 1.

Vacuous-run control: the installed `ocx` on this machine is 0.6.8 and `grep -a -c OCX_TELEMETRY` on its binary returns 0 (no telemetry code; the docs describe a later source tree, `v0.6.8-72`), so no request reached the collector and the harness reported `VACUOUS: no request reached the collector` / `FAIL` (`out/ocx-1`). Findings: ocx's payload could not be tested locally; the canary run for ocx must wait for a build with `OCX_TELEMETRY`. Reading the documented ocx resource, the canary-relevant risks are `host.name` (section 12) and `sh.ocx.package` (the `pkg:oci` purl "as plain text", i.e. the argv-derived package reference including a private registry or repository name; the "Never collected" list names argv, cwd, paths and credentials but not registry or repository names).

The harness as a reusable check specification:

1. Preconditions: Docker, `otel/opentelemetry-collector-contrib` with `debug` (verbosity `detailed`) and `file` exporters; loopback-only receivers (`127.0.0.1`, per [Collector config best practices](https://opentelemetry.io/docs/security/config-best-practices/): default host is `localhost` from v0.110.0).
2. Generate four unique lowercase-hex canaries per run (lowercase because some CLIs validate identifiers).
3. Plant: argv value, env var value, cwd directory name, URL with userinfo plus query (also in `*_PROXY`, a git remote and a config file path if the CLI reads any).
4. Arm the CLI with the minimum environment (own switch plus OTLP endpoint) and unarm every setup step (`DO_NOT_TRACK=1`) so only the measured run exports.
5. Capture raw request bytes (decompressed) and Collector `debug` plus file output.
6. Assert: capture non-empty; no canary in any artefact. Also assert the positive control fails.
7. Run it for each exported signal and for the crash path (force a panic with the canaries in the panic message and the arguments).

### 8. Experiment: redactor versus allow-list in the Collector

Files: `.../scratch/identity-and-payload/redaction/{cfgA.yaml,cfgB.yaml,send.py,result.txt,A.jsonl,B.jsonl}`. `send.py` posts one span and one log record (OTLP/JSON) whose resource and record both carry: `app.command=install`, `process.command_args` (argv canary), `x.unknown` (opaque canary), `url.full` with userinfo and `sig=` canary, `host.name` canary, `process.working_directory` canary; span name and log body carry two more canaries.

- Config A, a realistic redactor: `allow_all_keys: true`, `blocked_key_patterns: ['(?i).*(token|secret|password|auth).*']`, `blocked_values: ['ghp_[A-Za-z0-9]{36}', '(?i)bearer\s+\S+']`.
- Config B, allow-list: `allow_all_keys: false`, `allowed_keys: [app.command, error.type, process.exit.code]`.

Observed hit counts per canary in the exported file (`result.txt`): A: argv 4, unknown 4, url 8, span-name 1, body 1, host 4, cwd 4 (every canary survived); B: argv 0, unknown 0, url 0, host 0, cwd 0, but span-name 1 and body 1. Reading: (1) the redactor leaks everything that does not match a pattern it was given; (2) the allow-list removes unlisted attributes on resource, span and log record alike; (3) neither touches span name or log body, so the SDK must not put free text there. Collector 0.166.0, `redaction` processor, 2026-12-04.

### 9. Crash reports

- Separate consent and level. VS Code's setting `telemetry.telemetryLevel` has four values: `all` (crash, error, usage), `error`, `crash` (crash reports only), `off`; crash is the narrowest level above off ([VS Code](https://code.visualstudio.com/docs/configure/telemetry)). Go's `stack counters` hold "only the names and line numbers of functions within Go toolchain programs" ([Go](https://go.dev/doc/telemetry)).
- Content that is safe: exception or error type name, frames from own code only (module and function, line), tool version, os family, arch, run id. .NET sends "the name of the exception and the stack trace of the CLI or SDK code" for CLI/SDK exceptions only, not the application's ([.NET](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry)).
- Known leaks: (a) .NET warns that for a custom build "the SDK source file path from the build machine is collected as part of the stack trace and isn't hashed" ([.NET](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry)); (b) Rust: experiment below; (c) Sentry sends by default the request URL and query string for its web integrations ("always sent to Sentry") and loaded-library metadata (`debug-images` feature), and sends no IP, cookies, user or `server_name` unless set (`send_default_pii` defaults to false; "When not set, the server name is not sent") ([Sentry data](https://docs.sentry.io/platforms/rust/data-management/data-collected/), [options](https://docs.sentry.io/platforms/rust/configuration/options/)); its server-side scrubbing is on by default for password-like keys and card-number-like values but covers "only a select set of fields", keeps geo derived from the IP unless a rule removes it, and "Data already sent is not removed" ([scrubbing](https://docs.sentry.io/security-legal-pii/scrubbing/server-side-scrubbing/)). A hosted service's server-side scrubbing is therefore a backstop, not the defence.
- Rust panic experiment (rustc 1.100.1, `.../scratch/identity-and-payload/panic/result.txt`): a plain build prints `panicked at /tmp/.../cw/p2.rs:1:83:` and `strings` finds the build directory in the binary (count 1); with `rustc --remap-path-prefix=$PWD=/src` the location reads `/src/p2.rs:1:83` and the count is 0. The panic message itself is free text (`called Result::unwrap() on an Err value: Os { ... }`) and can embed anything the failing call formatted.
- Decision (revised OBS-13): remote crash reporting stays off by default and makes zero network calls unless a **separate crash-report consent** is on (own switch, not implied by usage consent; `DO_NOT_TRACK` and the usage opt-out both override it); the report is a fixed-schema allow-list (type, own-code frames with remapped paths, version, os, arch, run id); the panic message, arguments, environment, breadcrumbs and log tail are never included; the local report file (human-panic style) is written first and is what the user can inspect before any upload; the build uses `--remap-path-prefix` (Cargo `trim-paths` where stable, UNVERIFIED here) so no build-machine path ships.

### 10. Counters versus events, and sampling

- Counters need no id and no event log: Go stores "64-bit counter totals per week", "never having any kind of event log or trace also reduces the privacy impact", uploads only counters listed in an approved upload config, once a week, with random skipping, and has no linkable identifier week to week ([swtch](https://research.swtch.com/telemetry-design), [Go](https://go.dev/doc/telemetry)). The design started opt-out and was changed to opt-in on 2023-02-24; Go's current default mode is `local` (collected, never uploaded).
- Events are needed when a question joins fields (command by duration by error type) or follows one invocation. Then use one event per invocation, not per step, and keep the field set closed.
- Sampling by invocation id: gh derives the bucket as `uuid.NewSHA1(uuid.Nil, invocationID)` first four bytes mod 100 and includes the event only if `bucket < sampleRate`; "an entire invocation will be included or excluded as a whole", and it records `sample_rate` as a common dimension ([telemetry.go:161-166,236-237,316,330](https://raw.githubusercontent.com/cli/cli/trunk/internal/telemetry/telemetry.go)). nx samples perf spans at 0.1 per session (exemplar audit §1.6). Go draws a per-installation random number weekly.
- Decision: choose counters when the question is "how many" (feature adoption); one event per invocation when the question is "what happened" (failure rate by command); sample on a hash of the run id, never on the installation id (that would make a fixed set of installs permanently invisible), always emit the sample rate, and never sample crash reports.

### 11. CI and survivorship pollution

- Ephemeral runners and containers create a fresh installation id every run, so "installations" count equals runs. nx drops the user id in CI because baked-in `/etc/machine-id` "would collapse whole fleets into one GA user" ([analytics.ts:89-92](https://raw.githubusercontent.com/nrwl/nx/master/packages/nx/src/analytics/analytics.ts)); dotnet tags CI and Docker, and in CI flushes synchronously with no persist ([.NET](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry) for the CI detection table; behaviour per exemplar audit §1.3); turborepo gates events per `send_in_ci`.
- Decision: in CI send no installation id and no state file, tag `ci=true` (closed-set provider name allowed), and count CI usage by pipeline run id (public metadata) rather than installations. Agent-driven runs are also not humans: dotnet and Next.js record the detected AI agent name from a closed set of env variables (`CLAUDECODE`, `CURSOR_EDITOR`, `GEMINI_CLI`, `GITHUB_COPILOT_CLI_MODE` per [.NET](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry)); a closed `agent` dimension is permitted, values never.
- Survivorship: opt-out users, offline machines, short processes that exit before the flush (dotnet gives 100 ms on a successful local run) and crashes before send are all missing from the data; a count of events is a lower bound, and unsampled error rates are biased low. State this next to every published figure.

### 12. Owner finding: ocx `host.name` versus grim's promise

Fact: ocx emits `host.name` ("the host name", best-effort) in its resource ([resource.rs:68-90](/home/mherwig/dev/ocx-sh/ocx/crates/ocx_telemetry/src/resource.rs); table row in [telemetry.md:20](/home/mherwig/dev/ocx-sh/ocx/website/src/content/docs/reference/telemetry.md)), plus `process.pid` and `process.parent.pid`; its "Never collected" list omits the host name. grim promises "Host name and user name" are never collected ([telemetry.md:383-389](/home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/telemetry.md)); grim's harness run above shows no `host.name`. Same organisation, two products, opposite policy, and the fleet inventory records it as a design choice rather than drift.

Verdict: remove `host.name` from the ocx default resource. Reasons: (1) semconv defines it as possibly the "fully qualified hostname" and it is routinely a person's name or a customer's internal machine name (this is the field on the section 5 list); (2) the join it exists for - process tree on one host via `process.parent.pid` - is already unique per installation when paired with `sh.ocx.installation.id` and a timestamp, so the host name adds no join power; (3) an operator who wants it can still set `OTEL_RESOURCE_ATTRIBUTES=host.name=...` (documented operator-key path), so the loss is opt-in rather than gone. Second finding for the same owner: `sh.ocx.package` carries the full purl of what the user typed; apply the brew rule (send only for the public default registry, otherwise omit or salted-hash).

### 13. Scout items settled or dropped

- No scout conflict (table rows 1-22 in the topic map) names this slug as owner. Related and touched: row 20 (usage default) is the consent dive's.
- Apple required-reason API (scout wrote from memory): verified in part (fingerprinting ban, declared-reason-only use, 2024-05-01 enforcement); category identifiers UNVERIFIED and dropped.
- Audit statement "gh falls back to `<unknown>`" confirmed at `telemetry.go:223` (audit said ~231). Audit's dotnet unsalted-hash finding confirmed at `TelemetryCommonProperties.cs:73,116`; Microsoft's doc names both.
- Not available: the exemplar clones at `~/.cache/research-lang/exemplars/telemetry/` did not exist on this machine; raw files were fetched from each project's default branch instead (dated 2026-12-04). Line numbers in sections 1-3 refer to those fetched copies (kept in `scratch/identity-and-payload/src/`, untrusted, never executed).

## Normative guidance candidates

Ids are provisional (`IP-` for identity and payload; the checker rejects duplicate ids, so the authoring pass must rename). Verifications use portable `grep -E` only.

1. **Default to no identifier.** A usage payload carries no installation id unless a written question needs one. Why: counters answer adoption questions with no id (Go). Verify: the payload schema lists no `*.installation.id` field, or links the question that needs it.
2. **The only stable id is a random 128-bit installation id from the OS CSPRNG** (UUID v4 or 32+ hex). Why: hardware- or user-derived ids cannot be reset and are linkable. Verify: `git ls-files -z -- '*.rs' '*.go' '*.py' '*.ts' '*.cs' | xargs -0 -r grep -n -E 'machine[-_ ]?id|MachineId|MacAddress|GetMACAddress|ProtectedID|/etc/machine-id|node-machine-id|getmac'` in the telemetry module prints nothing.
3. **Create the id file no-clobber**: write a temp file in the same directory, then `link`/rename-noreplace, or `create_new`/`O_EXCL`; the loser reads the winner's value. Why: first-run races (parallel CI steps) otherwise fork the id. Verify: reading the creation function shows `create_new`, `O_EXCL`, `os.Link`, `persist_noclobber` or `RENAME_NOREPLACE`, not `File.WriteAllText`/`write_text`/`fs::write` straight onto the final path.
4. **Refuse a symlink, a non-regular file, an oversize file and a malformed value** when reading the id; treat as "no id". Why: the path is user-writable state. Verify: read the reader for a `symlink_metadata`/`lstat`/`O_NOFOLLOW` check and a length and format check; a unit test with a symlink and a 1 MiB file asserts `None`.
5. **Omit the id attribute when it cannot be read or created; never send `""`, `"<unknown>"`, `"unknown"` or `"null"`.** Why: a placeholder pools failing machines into one fake device. Verify: `git ls-files -z | xargs -0 -r grep -n -E '"<unknown>"|unwrap_or\(.unknown|unwrap_or_else\(\|\| *"unknown'` near the id code prints nothing.
6. **Store the id in the state directory, not the cache directory**, under the tool's own home override. Why: cache wipes re-register the installation. Verify: the path resolver uses `XDG_STATE_HOME`/`Application Support`/`LocalAppData` or the tool's `*_HOME/state`; grep for `.cache/`, `XDG_CACHE_HOME`, `user_cache_dir` in the id path prints nothing.
7. **Create state only for an armed run that has a destination**; an unarmed run leaves no id file. Why: consent must precede identity. Verify: a test runs the CLI unarmed in a temp home and asserts the telemetry directory does not exist.
8. **Opt-out deletes the id and the salt; deleting the file is the documented reset.** Why: reset is the user's remedy for a pseudonymous id. Verify: the opt-out code path calls remove; the telemetry doc names the file path and says "delete it to reset".
9. **Run id is a separate per-process random value, never derived from the installation id**, used for sampling and `service.instance.id`. Why: a derivable run id links every run to an installation. Verify: grep the telemetry module for a hash or concatenation that takes both ids as input; none.
10. **Never send an unsalted hash of MAC, hostname, cwd, path, email, user name, repository URL or package name.** Why: low-entropy inputs are enumerable ([OTel](https://opentelemetry.io/docs/security/handling-sensitive-data/)). Verify: `git ls-files -z | xargs -0 -r grep -n -E 'sha256|Sha256|SHA256|createHash|md5|sha1' ` in the telemetry module; every hit takes a salt argument, and the salt comes from the id store, not a constant.
11. **A hash is `H(salt || value)` with a per-installation random salt that is never serialised into a payload**; if the salt cannot be loaded, use a fresh salt per call or drop the field. Why: unlinkable on failure, not reversible. Verify: the payload serializer has no `salt` field; a test with an unreadable salt asserts two hashes of one input differ.
12. **"Encoded" is not "hashed".** Base64, hex, URL-encoding and XOR of a value are plaintext; never use them as anonymisation. Why: dagger's `git_remote_encoded`. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'base64|b64encode|Base64|btoa' ` in the telemetry module has no hit on a payload field.
13. **Treat the installation id and every salted hash as personal data**: document it in the privacy notice, expose reset, and give the receiving endpoint a retention limit. Why: Recital 30, Art. 4(5). Verify: the telemetry doc has a section naming the id, its purpose, the reset step and a retention period.
14. **Payload fields are an allow-list defined in one checked-in constants module; keys are literals.** Why: a key not on the list cannot leak. Verify: every attribute key at an emission site is a constant from that module (`CS-OBS-20`-style grep: no string-interpolated or variable keys in `set_attribute`/`SetTag`/`fields(` calls); a unit test enumerates the payload keys and compares to the documented table.
15. **Enforce the allow-list a second time at the first Collector hop** (`redaction` with `allow_all_keys: false` and explicit `allowed_keys`) when a shared collector or vendor gateway receives the data. Why: defence in depth against SDK or instrumentation changes. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'allow_all_keys: *true'` on collector configs prints nothing for pipelines carrying usage telemetry.
16. **Exported span names are closed-table constants and exported log bodies are empty** for usage telemetry; no error, panic, stdout or stderr text is exported. Why: neither the SDK allow-list nor the Collector's key allow-list covers free text (experiment 8). Verify: the canary harness; plus grep for `record_exception|AddException|recordException|set_status\(.*format|body\(.*format!` in the telemetry module.
17. **A redactor is mandatory wherever free text or a URL is rendered locally** (logs, error text, stderr, `url.full` in an operator's own traces): userinfo removed, sensitive query values replaced by `REDACTED` with keys kept, case-sensitive key list plus the project's own list. Why: semconv `url.full` MUST NOT hold credentials. Verify: a unit test feeds `https://user:pw@h/p?sig=x&q=1` and asserts the output contains neither `pw` nor `sig=x`; existing OBS-22, PY-OBS-06, SW-SEC-14 checks stay.
18. **Never record `process.command_line`, `process.command_args`, `process.executable.path`, `process.working_directory`, `process.owner`, `process.environment_variable.*`, `host.name`, `host.ip`, `host.mac`, `host.id`, `host.cpu.model.name`** in usage or crash telemetry. Why: sensitive or fingerprinting-grade (section 5). Verify: `git ls-files -z | xargs -0 -r grep -n -E 'process\.command_(line|args)|process\.executable\.path|process\.working_directory|process\.owner|process\.environment_variable|host\.(name|ip|mac|id|cpu)'` outside the never-collected docs and tests prints nothing.
19. **Disable ambient SDK resource detectors** (or list detectors explicitly); never set "all detectors" in a CLI. Why: Python's process detector adds `process.owner` and executable path when enabled via `OTEL_EXPERIMENTAL_RESOURCE_DETECTORS`. Verify: grep for `OTEL_EXPERIMENTAL_RESOURCE_DETECTORS\s*[:=]\s*[*"']?\*` and for a resource builder that merges `Resource::default()`/`Resource.detect()` unfiltered; the canary run shows the resource keys equal the documented table.
20. **Fingerprint fields are bucketed or closed-set**: os family and major version, arch, CPU-count bucket, memory in power-of-two GiB buckets; never CPU model, speed, exact memory, kernel string. Why: stacks to a near-unique device key even with no id. Verify: payload schema review; grep `cpuModel|cpu_model|memoryInMb|total_memory|kernel_version|uname` in the telemetry module prints nothing.
21. **The never-collected list is published in the user doc and matches the schema**, including host name, registry and repository names, and error text; each item is covered by a canary. Why: ocx's list omits host name and package names; grim's matches. Verify: diff the doc list against the section 5 list; the harness plants a canary for each listed item that the CLI can read.
22. **Registry, repository, tap or package names are sent only for the public default registry**; otherwise omitted or salted-hashed. Why: private names identify customers (brew public-only rule). Verify: a test with a private registry reference asserts the payload has no repository string.
23. **Run the canary harness in CI for every telemetry-bearing CLI**: four unique canaries in argv, env, cwd name and URL userinfo plus query; Collector with `debug` at `detailed` and a `file` exporter; assert zero hits and a non-empty capture; include the leaky-toy positive control. Why: reading the code cannot prove the absence of a leak. Verify: the CI job exists, and removing the redaction makes it fail.
24. **Crash reporting is off by default with zero network calls, and has its own consent switch** (not implied by usage consent; any `DO_NOT_TRACK`/usage opt-out wins). Why: crash text is the highest-risk payload. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'sentry::init|Sentry\.Init|sentry_sdk\.init|Sentry\.init|init\(\{ *dsn'` hits only code guarded by the crash consent read.
25. **Crash payload = fixed schema**: error type name, own-code frames (function and line, remapped path), tool version, os, arch, run id; never message, args, env, breadcrumbs or log tail; set `send_default_pii=false` and drop `server_name`, request URL/query and debug-image attachments when using Sentry. Why: Sentry's server scrubbing is partial and post-hoc. Verify: schema review; a crash canary test (panic with canaries in message and args) finds none in the captured request.
26. **Build release binaries with path remapping** (`--remap-path-prefix=$PWD=/src`, `$CARGO_HOME`, and Cargo `trim-paths` where stable) and strip build-machine paths in every language's release build. Why: experiment 9 and .NET's custom-build warning. Verify: `strings <release-binary> | grep -c "$BUILD_DIR"` prints 0 in the release job.
27. **Sample by a hash of the run id, record `sample_rate` in the payload, never sample crashes, never sample by installation id.** Why: whole invocations are in or out; rates stay scalable. Verify: the sampling function takes the run id; the payload schema has `sample_rate`.
28. **In CI send no installation id and create no id file; tag `ci` and count by pipeline run id.** Why: ephemeral runners inflate installs; baked machine ids collapse fleets (nx). Verify: a test with `CI=true` in a fresh temp home asserts no id attribute and no state file.
29. **Receiving gateways drop `client.address` and do not log the source IP**; state it in the privacy notice. Why: IP is an online identifier (Recital 30); dotnet's 3-octet retention is geo data. Verify: collector config has a processor deleting `client.address`/`net.peer.ip`; the notice states IP handling.
30. **State survivorship next to every published number**: opted-out, offline, short-lived-exit and crash-before-send runs are missing; counts are lower bounds. Why: avoids false precision. Verify: the dashboard or report template carries the caveat.

## AI-agent angle

- **Hashing as anonymisation.** Models write `sha256(email)` or `hashlib.sha256(machine_id)` and call it anonymous. Check: grep for a hash call in the telemetry module whose input is not a salted construction (rule 10, 11).
- **Hardware-derived "stable" ids.** Models reach for `node-machine-id`, `machineid`, `uuid.getnode()` (MAC), `/etc/machine-id`. Check: rule 2 grep.
- **Placeholder fallbacks.** `unwrap_or("unknown")`, `or "unknown"`, empty string on id failure. Check: rule 5 grep.
- **Plain `write_text`/`fs::write` for the id file** (non-atomic; races in CI matrix steps). Check: rule 3 read of the creation function.
- **Enabling every SDK detector or `Resource.detect()`** because it "gives richer telemetry"; this adds `process.owner`, executable path, host name. Check: rule 18, 19 greps.
- **Recording `url.full` or `exception.message` on spans** by default, e.g. `span.record_exception(err)` / `AddException`. Check: rule 16 grep; the canary harness with a failing command whose error message contains a canary.
- **A regex redactor as the only control**, sized to the secrets the model happens to know (`ghp_`, `Bearer`). It fails open (experiment 8, config A). Check: collector config has `allow_all_keys: false`; harness.
- **Including cpu model, memory, kernel and hostname "for debugging"**; and **`sys.argv` as `process.command_args`**. Check: rule 18, 20 greps.
- **Base64 "obfuscation"** of a URL or repository. Check: rule 12 grep.
- **Dropping the salt next to the id in the payload "for debugging"**. Check: the payload key test (rule 11).
- **Assuming hosted scrubbing (Sentry, vendor) cleans the payload.** It covers a select set of fields and not data already sent. Check: crash canary test.
- **Leaving Docker or CI runs counting as installs.** Check: rule 28 test.
- **Believing the OTel semconv URL redaction list is stable.** It is marked Development ("subject to change"); a hardcoded list rots. Check: the redactor's key list lives in one constants module with a dated comment and the project's own additions.

## Contested / evolving

- **Opt-in versus opt-out and ids versus counters.** Go moved from opt-out to opt-in in 2023-02 and stores no id; 7 of 10 surveyed tools remain opt-out with ids ([exemplar audit](../telemetry-audit/exemplars.md)). Trend: id-less counters for open-source CLIs; ids only where retention or fleet size is the question. The consent dive owns the default.
- **Hash versus truncate.** OTel's page offers both and warns about hashes of small domains; practice (Next.js, turborepo) is salted hashes. No consensus on whether a per-installation salt is "anonymous" under GDPR; Art. 4(5) says pseudonymised data remains personal data. Treat as personal data (rule 13).
- **Semconv stability.** `process.*` and `host.*` are Release Candidate and Development on 2026-12-04; the `url.full` sensitive-query key list is Development. Names and the redaction list may change; pin by date (checked 2026-12-04).
- **Collector `redaction` stability.** Alpha for logs and metrics, beta for traces; behaviour for log bodies is only documented through audit attributes. Re-fetch before relying on it for logs.
- **Installation-level semconv key.** None found in the `service` and `host` registries as fetched; vendor-namespaced attribute is the practice (ocx, grim). Watch for a registry proposal.
- **Rust path trimming.** `--remap-path-prefix` verified here; Cargo's `trim-paths` stability not verified in this dive (UNVERIFIED).
- **ocx payload verification** is pending an ocx build that contains the telemetry code (installed 0.6.8 has none).

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/process/ | semconv `process.*` registry | fetched 2026-12-04; RC | sensitivity notes on `command_args`/`command_line` |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/service/ | semconv `service.*` registry | 2026-12-04; Stable | `service.instance.id` uniqueness and UUID guidance |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/host/ | semconv `host.*` registry | 2026-12-04; Development | `host.name`, `host.id` privileged-source MUST NOT |
| https://opentelemetry.io/docs/specs/semconv/http/http-spans/ | semconv HTTP spans, `url.full` | 2026-12-04; Stable, redaction list Development | MUST NOT credentials, REDACTED key list |
| https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/redactionprocessor/README.md | Collector `redaction` processor README | 2026-12-04; alpha/beta | fail-closed allow-list, config keys |
| https://opentelemetry.io/docs/security/handling-sensitive-data/ | OTel sensitive-data guidance | 2026-12-04 | hashing warning, truncation, minimisation |
| https://opentelemetry.io/docs/security/config-best-practices/ | Collector security best practices | 2026-12-04 | scrub processors, localhost default (v0.110.0) |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/opentelemetry-sdk/src/opentelemetry/sdk/resources/__init__.py | Python SDK resource detectors | main, 2026-12-04 (fetch summary) | which detectors add `process.owner`, command args |
| https://docs.sentry.io/security-legal-pii/scrubbing/server-side-scrubbing/ | Sentry server-side scrubbing | 2026-12-04 | what scrubbing misses |
| https://docs.sentry.io/platforms/rust/data-management/data-collected/ | Sentry Rust data collected | 2026-12-04 | default data, `send_default_pii` gating |
| https://docs.sentry.io/platforms/rust/configuration/options/ | Sentry Rust options | 2026-12-04 | `send_default_pii=false`, `server_name` unset |
| https://gdpr-info.eu/recitals/no-30/ | GDPR Recital 30 | (fetch gave excerpts only) | online identifiers can identify people |
| https://gdpr-info.eu/art-4-gdpr/ | GDPR Article 4 definitions | 2026-12-04 | personal data, pseudonymisation |
| https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry | .NET SDK telemetry page | updated 2026-10-02 | MAC and cwd hashes, 3-octet IP, crash stack, CI/LLM detection |
| https://code.visualstudio.com/docs/configure/telemetry | VS Code telemetry | 2026-12-04 | telemetry levels, MAC-hash machine id, "not unique" |
| https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api | Apple required-reason API (DocC JSON) | 2026-12-04; enforced 2024-05-01 | fingerprinting ban, declared-reason-only use |
| https://go.dev/doc/telemetry | Go telemetry doc | 2026-12-04 | counters, modes, sampling |
| https://research.swtch.com/telemetry-design | Go transparent telemetry design | 2023-02, updated opt-in | no IDs, counters, sampling math, IP not stored |
| https://raw.githubusercontent.com/vercel/next.js/canary/packages/next/src/telemetry/storage.ts | Next.js id, salt, hash | HEAD 2026-12-04 | `anonymousId`, `salt`, `oneWayHash` |
| https://raw.githubusercontent.com/vercel/next.js/canary/packages/next/src/telemetry/project-id.ts | Next.js project id source | HEAD 2026-12-04 | git remote or cwd then salted hash |
| https://raw.githubusercontent.com/vercel/turborepo/main/crates/turborepo-telemetry/src/config.rs | turborepo id and salt | HEAD 2026-12-04 | throwaway-salt fallback |
| https://raw.githubusercontent.com/dotnet/sdk/main/src/Cli/dotnet/Telemetry/DevDeviceIDGetter.cs | dotnet device id | HEAD 2026-12-04 | never-send-unstored id, case mismatch, non-atomic write |
| https://raw.githubusercontent.com/dotnet/sdk/main/src/Cli/dotnet/Telemetry/TelemetryCommonProperties.cs | dotnet common properties | HEAD 2026-12-04 | unsalted MAC and cwd hash |
| https://raw.githubusercontent.com/cli/cli/trunk/internal/telemetry/telemetry.go | gh telemetry | HEAD 2026-12-04 | atomic id creation, `<unknown>`, hash-bucket sampling |
| https://raw.githubusercontent.com/dagger/dagger/main/analytics/analytics.go | dagger analytics | HEAD 2026-12-04 | reversible remote encoding, unsalted author hash |
| https://raw.githubusercontent.com/nrwl/nx/master/packages/nx/src/analytics/analytics.ts | nx analytics | HEAD 2026-12-04 | no user id in CI |
| https://raw.githubusercontent.com/Homebrew/brew/HEAD/Library/Homebrew/utils/analytics.sh | brew analytics setup | HEAD 2026-12-04 | deletes legacy uuid |
| /home/mherwig/dev/ocx-sh/ocx/crates/ocx_telemetry/src/identity.rs | ocx installation id (local, read-only) | HEAD of local checkout 2026-12-04 | no-clobber, symlink refusal, omit-on-failure |
| /home/mherwig/dev/ocx-sh/ocx/website/src/content/docs/reference/telemetry.md | ocx telemetry reference (local) | v0.6.8-72 | field table, never-collected list, `host.name` |
| /home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/telemetry.md | grim telemetry doc (local) | grim 0.16.0 | never-collected list, repository redaction |
| .agents/research/telemetry-audit/{exemplars,fleet-inventory,catalog-inventory}.md | grounding audits | 2026-12-03 | exemplar and fleet evidence, catalog split |
