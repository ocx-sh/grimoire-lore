---
title: Crash reporting, law and governance for usage telemetry of developer tools
topic: telemetry-usage / crash-and-law
agent: deep-dive researcher (crash-and-law)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 38
scope: |
  Covers what a crash report carries and how to scrub it, Sentry SDK defaults as of 2026-12, self-hosted
  alternatives, five exemplar crash flows, the EU/UK/California legal frame as it bears on CLI telemetry,
  and governance (public telemetry page, change control, installers, enterprise switches, Go as exemplar).
  Not legal advice: engineering guidance, EU/UK/California only, dated 2026-12-04. Does not cover
  consent defaults or id design (see telemetry-usage.md: TEL-USE, TEL-PRIV) nor OTel SDK wiring.
---

# Crash reporting, law and governance for usage telemetry

**This is engineering guidance, not legal advice.** Jurisdictions: EU (GDPR, ePrivacy), UK (PECR as
amended by the Data (Use and Access) Act 2025), California (CCPA/CPRA). State as of 2026-12-04.
Wave-1 decisions (TEL-USE-*, TEL-PRIV-*, [telemetry-usage.md](../telemetry-usage.md)) are built on, not
re-argued. New rule ids use `TEL-CRASH-`, `TEL-LAW-`, `TEL-GOV-` (proposed, not yet registered).

## Table of contents

1. Summary
2. Findings
   1. What a crash report carries (measured)
   2. Scrubbing and path remapping
   3. Sentry SDK defaults, 2026-12
   4. Self-hosted and server-side options
   5. Exemplar crash flows (rustc, human-panic, dotnet, VS Code, Go, Next.js, Homebrew)
   6. Symbolication without shipping symbols
   7. GDPR: when an installation id is personal data
   8. ePrivacy Art. 5(3) and EDPB Guidelines 2/2023
   9. UK PECR and the Data (Use and Access) Act 2025
   10. CCPA/CPRA and Global Privacy Control
   11. IP addresses at the collector
   12. Processors, records, retention, deletion requests
   13. Enterprise, employee and children angles; US export
   14. Governance: the public telemetry page and change control
   15. Install-time collection and update checks
   16. Go telemetry as the transparent-by-design exemplar
   17. TELEMETRY.md template and review checklist
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- A Rust panic message embeds the build machine's absolute source path; measured: `panicked at /home/<user>/.../main.rs:3:21` without remapping, `/home/user/proj/src/main.rs` with `--remap-path-prefix` ([experiment](#11-what-a-crash-report-carries-measured)).
- A release binary built without remapping carries the builder's home path in DWARF (`grep -c alice-secret` gave 1) and 0 with remapping or `-C strip=symbols`.
- Cargo `trim-paths` is still listed under unstable features in the Cargo reference as of 2026-12; use `--remap-path-prefix` via `RUSTFLAGS` instead.
- Send crash reports only through a separate consent switch, as a fixed schema (error type, own-code frames, version, os, arch); never message text, argv, env, breadcrumbs, or locals.
- Sentry SDKs now collect rich context by default: JS `dataCollection` (since 10.57.0) defaults `userInfo`, `cookies`, `httpHeaders`, `httpBodies`, `stackFrameVariables` to on and 5 `frameContextLines`; Python SDK 3.0 `data_collection` is "more permissive than `send_default_pii=False`". An old `sendDefaultPii: false` mental model is outdated.
- Python `sentry_sdk` sets `server_name = socket.gethostname()` when unset; Rust `server_name` defaults to unsent. Set it explicitly to a constant or drop it.
- Sentry self-hosted wants 4 cores, 16 GB RAM + 16 GB swap, is FSL-licensed, and "comes with no guarantees or dedicated support"; GlitchTip needs Postgres 14+ and 512 MB RAM recommended. Neither is a default for a small CLI; a file the user attaches (rustc, human-panic model) needs no backend.
- EDPB Guidelines 2/2023 are final: Version 2.0 adopted 7 October 2024 after consultation. Para. 33 says distributed software that "will then proactively call an API endpoint" is covered by Art. 5(3); para. 55 covers client IP addresses; para. 60 covers cached reporting.
- Art. 5(3) exempts only what is "strictly necessary" for a service the user "explicitly requested"; usage analytics and crash upload are not that, so opt-in is the safe default in the EU.
- A random installation id is an online identifier (Recital 30). The CJEU judgment of 4 September 2025 (C-413/23 P, EDPS v SRB) says identifiability is assessed per recipient and the duty to inform arises at collection from the controller's viewpoint (paras. 102, 110-111): do not rely on "pseudonymised, therefore out of scope" in the privacy notice.
- UK: since 5 February 2026 PECR reg. 6 is "subject to Schedule A1", which allows a statistics-only exception (sole purpose, clear information, free objection). It reads as aimed at information society services, so it is a fallback to cite, not a licence to default-on a CLI. UNVERIFIED for CLIs; ICO final guidance could not be fetched (HTTP 403).
- California: a GPC signal "must be honored" as an opt-out of sale or sharing; GPC defines no CLI channel, so map it to the tool's off switch only if the tool sells or shares, otherwise honour `DO_NOT_TRACK`.
- Drop the client IP at the first hop; Breyer (C-582/14) makes dynamic IPs personal data where the provider has legal means to link them.
- Under Art. 11(2) GDPR a controller that cannot identify the person need not honour Arts. 15-20; offer a way to prove control of the id (the id value) so a deletion request is answerable.
- Publish one telemetry page with field list, purpose, retention, opt-out, inspect method, and data publication; adding a field is a re-notice and, for opt-in, a re-consent event.
- Go is the exemplar: local counters, upload only for counters named in a public config, at most 10 percent sampling, no ids, daily raw reports published, opt-in since 2023-02-24, default mode `local`.
- Enterprise: VS Code `TelemetryLevel` policy (since 1.99) forces a level; ship an equivalent managed-config key plus an env variable, and make both lower-only (they may turn telemetry off, never on).

## Findings

### 1.1 What a crash report carries (measured)

A crash report is a dump of process state. The risk classes, from the fetched exemplars: file paths with
the user name ([rustc ICE file in the cwd](https://rustc-dev-guide.rust-lang.org/compiler-debugging.html)),
the panic or exception message (which interpolates user data), arguments, environment, memory (minidumps
carry thread stacks, [Sentry native](https://docs.sentry.io/platforms/native/data-management/data-collected/)),
local variable values ([Sentry Python](https://docs.sentry.io/platforms/python/data-management/data-collected/):
"Local variable values aren't scrubbed by default"), and hostnames.

Experiment (script and output in `.agents/research/telemetry-usage/scratch/crash-and-law/panic-paths.sh`
and `panic-paths.out`; rustc 1.100.1, built outside the worktree under
`~/.cache/research-lang/telemetry-tools/crash-and-law/exp/`):

```
== plain: occurrences of 'alice-secret' in binary ==        1
== remap: occurrences of 'alice-secret' in binary ==        0
== stripped (-C strip=symbols): occurrences ==              0
-- abs: panic line
thread 'main' panicked at <HOME>/.cache/.../home/alice-secret/proj/src/main.rs:3:21:
-- abs2 (remapped): panic line
thread 'main' panicked at /home/user/proj/src/main.rs:3:21:
```

Standard-library frames print `/rustc/<40-hex-commit>/library/...`, which is not personal. Registry
dependencies build with absolute paths (`~/.cargo/registry/src/...`), so the home path reaches the panic
line unless remapped. This is why dotnet warns that a self-built SDK sends un-hashed source paths in a
crash ([dotnet](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry), "Crash exception telemetry").

### 1.2 Scrubbing and path remapping

```sh
# Correct (stable): release build in CI, fixed prefixes
RUSTFLAGS="--remap-path-prefix=$PWD=/src --remap-path-prefix=$HOME/.cargo=/cargo --remap-path-prefix=$HOME/.rustup=/rustup" \
  cargo build --release
# Incorrect: relying on the unstable profile key, or no remap at all
cargo-features = ["trim-paths"]   # nightly only as of 2026-12
```

`--remap-path-prefix FROM=TO` rewrites "compiler diagnostics, debug information, macro expansions"
([rustc book](https://doc.rust-lang.org/rustc/command-line-arguments.html#--remap-path-prefix-remap-source-names-in-output)).
`trim-paths` appears under unstable features with tracking issue
[cargo#12137](https://github.com/rust-lang/cargo/issues/12137) ([Cargo reference](https://doc.rust-lang.org/cargo/reference/unstable.html)); the
profiles page has no `trim-paths` section. Recheck per release; I could not locate a stabilization note.

Scrubbing rule of thumb: remap at build time (cheap, total), build the payload from a fixed schema
(never scrub free text after the fact), and keep server scrubbing as a second layer only. Sentry's
server-side scrubbers match key names and credit-card shapes (`password`, `secret`, `token`, `bearer`...)
and the page says nothing about usernames in paths ([Sentry server-side scrubbing](https://docs.sentry.io/security-legal-pii/scrubbing/server-side-scrubbing.md)).

### 1.3 Sentry SDK defaults, 2026-12

| Setting | Finding | Source |
|---|---|---|
| JS `dataCollection` (since 10.57.0) | Defaults on: `userInfo`, `cookies`, `httpHeaders`, `httpBodies`, `urlQueryParams`, `databaseQueryData`, `stackFrameVariables`, `frameContextLines: 5`; v10 applies them only when `dataCollection` is set, v11 always | [JS options](https://docs.sentry.io/platforms/javascript/configuration/options/) |
| JS `sendDefaultPii` | "deprecated"; controls collection only when `dataCollection` is unset | same |
| Python `data_collection` | Before 3.0 defaults apply only if the dict is passed, "more permissive than `send_default_pii=False`"; setting both ignores `send_default_pii` with a `DeprecationWarning` | [Python options](https://docs.sentry.io/platforms/python/configuration/options/) |
| Python `server_name` | `if rv["server_name"] is None and hasattr(socket, "gethostname"): rv["server_name"] = socket.gethostname()` | [client.py](https://raw.githubusercontent.com/getsentry/sentry-python/master/sentry_sdk/client.py) |
| Rust `send_default_pii` | `bool`, default `false`; `server_name` "not sent" if unset; `max_breadcrumbs` 100; `attach_stacktrace` false | [Rust options](https://docs.sentry.io/platforms/rust/configuration/options/) |
| Python data page | Request URL "always sent"; local variables sent with unhandled errors; IP "sent by default depending on the integration"; setting `user_info` false still leaves IPs reachable via headers, cookies, query | [data collected](https://docs.sentry.io/platforms/python/data-management/data-collected/) |
| Native | `crashpad`/`breakpad` send thread stacks, dropped after processing; `inproc` sends stack traces only; minidump storage off by default | [native data](https://docs.sentry.io/platforms/native/data-management/data-collected/) |

Correct vs incorrect for a CLI (Python):

```python
# Incorrect: defaults + a stale PII flag believed to be sufficient
sentry_sdk.init(dsn=DSN, send_default_pii=False)

# Correct: explicit minimum, constant server_name, no breadcrumbs, schema-only event
sentry_sdk.init(
    dsn=DSN, server_name="",            # constant: never the hostname
    max_breadcrumbs=0, include_local_variables=False,
    data_collection={"user_info": False},   # check the full key list for your SDK version
    before_send=lambda ev, hint: build_fixed_schema_event(ev),  # returns new dict or None
)
```

`include_local_variables` and the exact key spellings: UNVERIFIED in this dive (only the keys shown on
the fetched pages were confirmed); verify against the installed SDK version.

### 1.4 Self-hosted and server-side options

- Sentry self-hosted: "4 CPU Cores", "16 GB RAM + 16 GB swap", "20 GB Free Disk Space"; FSL licence that "becomes Apache 2.0 licensed after 2 years"; "no guarantees or dedicated support"; it phones home unless `SENTRY_BEACON = False` and recommends `SENTRY_AIR_GAP` for air gaps ([self-hosted](https://develop.sentry.dev/self-hosted/)).
- GlitchTip: PostgreSQL 14+, Valkey/Redis optional, 512 MB RAM recommended, about 30 GB per 1 million events a month ([install](https://glitchtip.com/documentation/install)). Sentry-SDK compatibility and minidump support are not stated on the pages read: UNVERIFIED.
- No-backend model: write a report file the user attaches to an issue (rustc, human-panic; section 1.5). This needs no consent text beyond "nothing is sent".

### 1.5 Exemplar crash flows

| Tool | Flow | Source |
|---|---|---|
| rustc | On an internal compiler error writes `rustc-ice-<timestamp>-<pid>.txt` into the cwd; `RUSTC_ICE=0` suppresses it; the page mentions no upload | [dev guide](https://rustc-dev-guide.rust-lang.org/compiler-debugging.html) |
| human-panic (Rust crate) | Writes a report to a temp file and prompts the user to send it; "do not perform any automated error collection"; fields: name, os, version, explanation, method, backtrace | [repo](https://github.com/rust-cli/human-panic) |
| dotnet CLI | On crash sends exception type and CLI/SDK-only stack; covered by the same opt-out (`DOTNET_CLI_TELEMETRY_OPTOUT` `1`/`true`); first-run notice on stderr; self-built SDK paths are not hashed | [docs](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry) |
| VS Code | One setting, four levels: `all`, `error`, `crash`, `off`; crash is separable from usage; `Developer: Show Telemetry` and `code --telemetry` list events; policy `TelemetryLevel` since 1.99 | [telemetry](https://code.visualstudio.com/docs/configure/telemetry), [enterprise](https://code.visualstudio.com/docs/enterprise/telemetry) |
| Go toolchain | Crash recorded as a stack counter `crash/crash` of function names and line offsets, local by default, only for toolchain programs | [go.dev/doc/telemetry](https://go.dev/doc/telemetry), [design](https://research.swtch.com/telemetry-design) ("Stacks are recorded only from unmodified, released tools") |
| Next.js | No crash upload; error feedback only on a thumbs click, sends an error code, "full error message cannot be reconstructed"; `NEXT_TELEMETRY_DEBUG=1` prints, sends nothing | [telemetry](https://nextjs.org/telemetry) |
| Homebrew | Build-error events "do not include build logs or exception details"; no user id or IP field in payload; 365-day retention in InfluxDB | [analytics](https://docs.brew.sh/Analytics) |
| Deno | UNVERIFIED: the docs URL tried returned 404 | n/a |

Pattern across exemplars: the strongest privacy shapes are (a) never upload (rustc, human-panic), (b)
upload only closed-vocabulary data (Go counters, Homebrew event fields), (c) separable crash level (VS Code).

### 1.6 Symbolication without shipping symbols

Ship builds with debug info stripped (`-C strip=symbols`; measured: panic backtrace lines vanish, leaving only the panic line) and send addresses plus a build id; symbolicate server-side or locally from the symbol file you keep per release.
Go avoids the problem by sending function names and line offsets of toolchain code only ([design](https://research.swtch.com/telemetry-design)). For a Rust CLI that wants function names without file paths, emit own-crate frames as `module::function` taken from the backtrace frames, after remapping. Debuginfod and Sentry's Symbolicator workflows were not fetched in this dive: UNVERIFIED.

### 1.7 GDPR: when an installation id is personal data

- Art. 6(1)(a) consent and (f) legitimate interest are the two usable bases ([Art. 6](https://gdpr-info.eu/art-6-gdpr/)). Where Art. 5(3) ePrivacy requires consent for storing or reading on the device, consent is the practical basis for the associated processing too (secondary view: Lewis Silkin on the UK analogue, not fetched).
- Recital 26: identifiability counts "all the means reasonably likely to be used, such as singling out", including time and cost ([Recital 26](https://gdpr-info.eu/recitals/no-26/)).
- Recital 30: "Natural persons may be associated with online identifiers provided by their devices, applications, tools and protocols", and traces "combined with unique identifiers ... may be used to create profiles" ([Recital 30](https://gdpr-info.eu/recitals/no-30/)). A random UUID in a state file fits "other identifiers".
- Breyer (C-582/14): a dynamic IP is personal data for a provider that has "legal means which enable it to identify the data subject"; exclusion only where identification is "prohibited by law or practically impossible" ([EUR-Lex](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:62014CJ0582), paras. 42-49 as reported by the fetch).
- EDPS v SRB (C-413/23 P, 4 September 2025): pseudonymised data is "not ... in all cases and for every person, personal data" (para. 86) but is personal where the recipient could re-identify (para. 85); the duty to inform "must be provided ... when those data are collected" and the identifiable nature "must be assessed at the time of collection" from the controller's point of view (paras. 102, 111), so a later recipient's inability to identify does not excuse the notice (para. 113) ([judgment, EUR-Lex HTML](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:62023CJ0413); summary [Clifford Chance](https://www.cliffordchance.com/insights/resources/blogs/talking-tech/en/articles/2025/09/pseudonymized-data-after-edps-v-srb.html), secondary). Paragraph numbers come from the fetch tool's extraction; re-check against the official text before quoting. The case concerned Regulation 2018/1725, whose definitions mirror the GDPR.
- Consequence for a CLI: the operator of the collector holds the id, the endpoint log and often the IP, so the id is personal data for the operator. Treat the installation id as personal data; use Art. 11 for rights handling (section 1.12).

### 1.8 ePrivacy Art. 5(3) and EDPB Guidelines 2/2023

- Text as amended by Directive 2009/136/EC: storing or gaining access to information on terminal equipment "is only allowed on condition that the subscriber or user concerned has given his or her consent, having been provided with clear and comprehensive information"; exempt are transmission of a communication and what is "strictly necessary in order for the provider of an information society service explicitly requested by the subscriber or user to provide the service" ([Directive 2009/136/EC Art. 2](https://www.legislation.gov.uk/eudr/2009/136/article/2)).
- Status of the EDPB guidelines: Version 1.0 adopted 14 November 2023 for public consultation; **Version 2.0 adopted 7 October 2024 "after public consultation"** ([PDF version history](https://www.edpb.europa.eu/system/files/2024-10/edpb_guidelines_202302_technical_scope_art_53_eprivacydirective_v2_en_0.pdf)). The EDPB web page itself labels neither version ([page](https://www.edpb.europa.eu/our-work-tools/documents/public-consultations/2023/guidelines-22023-technical-scope-art-53-eprivacy_en)), so cite the PDF. That settles "draft versus final": final.
- Para. 33: "the accessing entity distributes software on the terminal equipment of the user that is stored and will then proactively call an Application Programming Interface ('API') endpoint over the network ... Such access clearly falls within the scope of Article 5(3)". A CLI that posts events is this case.
- Para. 36: storage includes instructing "software on the terminal equipment to generate specific information", with no minimum duration (para. 37). A state file holding an id is storage.
- Para. 55: IP addresses trigger Art. 5(3) where they originate from the terminal (static outbound IPv4 from the user's router; IPv6), unless the entity can ensure otherwise.
- Para. 56: the guidelines "do not analyse the application of the exemptions"; applicability "does not systematically mean that consent needs to be collected".
- Para. 60: cached or intermittent reporting from a device does not change the analysis. An offline spool that uploads later is still access.
- Digital Omnibus: Council mandate 2026-10-21; not law as of the last dated report I found. Not fetched primary: the evidence is a [search result summary](https://ppc.land/eu-council-agrees-4-month-cookie-re-ask-wait-for-digital-omnibus-talks/) (secondary). State "proposal, not law" and re-check the Council and Parliament registers.

### 1.9 UK PECR and the Data (Use and Access) Act 2025

- DUAA 2025 s.112 rewrites PECR reg. 6 so the ban applies "Subject to Schedule A1", widens "access" to include "instigating" it and collecting what terminal equipment emits automatically, and adds a power to add exceptions by statutory instrument; the remainder commenced on 5 February 2026 under S.I. 2026/82 ([s.112](https://www.legislation.gov.uk/ukpga/2025/18/section/112)).
- Schedule 12 inserts Schedule A1; para. 5 "Collecting information for statistical purposes" requires: an information society service provider; sole purpose of statistics on how the service or website is used, to improve it; data not shared except to help make those improvements; clear and comprehensive information; and a simple, free means of objecting that the user has not used ([Schedule 12](https://www.legislation.gov.uk/ukpga/2025/18/schedule/12), as extracted by the fetch tool).
- ICO final guidance was reported published in spring 2026 (search results only; the ICO pages returned HTTP 403): UNVERIFIED. A reviewer should read the ICO text before relying on the exception for a CLI.
- Engineering consequence: UK law offers a narrow no-consent route for first-party product statistics with an objection right. A tool that shares data with anyone beyond improvement, adds an advertising use, or collects for a second purpose loses it. The published default stays opt-in (TEL-USE-01); this route lets a UK-only tool document why a notice plus easy objection is lawful, not why it should skip the notice.

### 1.10 CCPA/CPRA and Global Privacy Control

- Applicability thresholds listed by the California AG: gross annual revenue over $25 million (the figure is indexed; check the current number), buy, sell or share data of 100,000 or more residents or households, or 50 percent of revenue from selling personal information ([CCPA page](https://oag.ca.gov/privacy/ccpa)).
- Rights: know, delete, correct, limit use of sensitive data, opt out of sale or sharing "including through a user-enabled global privacy control" (same page). CPRA amendments took effect 2023-01-01.
- GPC "must be honored by covered businesses as a valid consumer request" to stop sale or sharing (same page; [globalprivacycontrol.org](https://globalprivacycontrol.org/)). GPC is described as a browser or mobile-device setting; no CLI definition was found, so a CLI has no `Sec-GPC` to read. If the collector forwards data to a third party for its own use, that is "sharing": do not.
- A small open-source tool is usually below the thresholds, but the engineering default (no sale, no sharing, delete on request, honour `DO_NOT_TRACK`) satisfies the principle at no cost.

### 1.11 IP addresses at the collector

Treat the source address as personal data in transit (Recital 30; Breyer; EDPB para. 55). Concrete defence: terminate TLS at a proxy that does not log the address, drop `client.address` and `net.peer.*` in the Collector, and publish this. Go says the server "sees the source IP of the upload session but does not record it with the report" ([design](https://research.swtch.com/telemetry-design)); dotnet keeps "three octet IP address used to determine the geographical location"; Homebrew's payload "has no IP-address field". Geolocation from the IP happens before dropping it: Sentry still extracts geography with IP storage off ([scrubbing](https://docs.sentry.io/security-legal-pii/scrubbing/server-side-scrubbing.md)), so disclose geo if you derive it. Verification config lives in TEL-PRIV-15; this dive adds only the publication duty.

### 1.12 Processors, records, retention, deletion requests

- DPA with a telemetry vendor: Art. 28(3) requires documented instructions, confidentiality, Art. 32 security, sub-processor conditions, help with data-subject requests and Arts. 32-36, deletion or return at end, and audit information ([Art. 28](https://gdpr-info.eu/art-28-gdpr/)). Self-hosting the collector removes a processor, not the controller duties.
- Records of processing: contents listed in Art. 30(1); the under-250-employees exemption does not apply where processing is "not occasional" ([Art. 30](https://gdpr-info.eu/art-30-gdpr/)); continuous telemetry is not occasional, so keep a record.
- Retention: no statutory number; pick one and publish. Exemplar values found: Homebrew 365 days ([analytics](https://docs.brew.sh/Analytics)); VS Code "valid data retention policies" with no figure; Go page gives none. UNVERIFIED for other exemplars.
- Deletion: Art. 17(1)(a)-(b) (purpose ended, consent withdrawn) ([Art. 17](https://gdpr-info.eu/art-17-gdpr/)). With a random id nobody can search by name, so use Art. 11(2): if the controller "is not in a position to identify the data subject", Arts. 15-20 "shall not apply except where the data subject ... provides additional information enabling his or her identification" ([Art. 11](https://gdpr-info.eu/art-11-gdpr/)). Practical form: `tool telemetry id` prints the id; the user mails it; the operator deletes rows by that id within the stated period.

### 1.13 Enterprise, employee and children angles; US export

- Enterprise: VS Code's `TelemetryLevel` policy maps to `telemetry.telemetryLevel`, `off` stops product telemetry, and `Developer: Policy Diagnostics` shows the effective value; it does not control extensions ([enterprise](https://code.visualstudio.com/docs/enterprise/telemetry)). Copy the shape: a managed key and an env variable that only lower the level.
- Employee monitoring: telemetry from employees' machines under enterprise rollout can become workplace monitoring under national law (Art. 88 GDPR). The primary text was not fetched: UNVERIFIED. Engineering stance: the org-wide off switch must exist, and the payload must carry no user name, hostname or path (TEL-PRIV-09).
- Children: Art. 8 GDPR and Recital 38 were not fetched: UNVERIFIED. A developer tool collecting no id by default avoids the issue; do not target under-16s.
- US export: the Commission adopted the EU-US DPF adequacy decision on 10 July 2023 ([Commission](https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/eu-us-data-transfers_en)); the General Court dismissed Latombe's action T-553/23 on 3 September 2025 ([eucrim](https://eucrim.eu/news/general-court-confirms-adequacy-of-us-data-protection/)); a search result reports an appeal registered as C-703/25 P (secondary, unconfirmed on a court page). Engineering consequence: prefer an EU-hosted or self-hosted collector, and check the vendor's DPF certification or SCCs if US-hosted.

### 1.14 Governance: the public telemetry page and change control

Exemplar page contents (fetched): Next.js lists collected items and "do not collect" items with a debug mode; Homebrew lists events, non-collected items, opt-out commands, retention (365 days), transport and public data URL; dotnet lists data per SDK version and a first-run disclosure; Go publishes a counter config and the raw daily reports. Required fields for ours: (1) exact field list, (2) purpose per field, (3) never-collected list, (4) retention, (5) recipient and location, (6) IP handling, (7) how to opt out (env, command, config, managed policy), (8) how to inspect (`log` mode prints exactly what would be sent), (9) id file path and how to reset, (10) crash reporting as its own consent, (11) version and date of the page, (12) contact.

Change control: a new field, purpose, recipient or retention change is a notice event; for opt-in tools, re-ask consent when the new data is not covered by what the user agreed to (the EDPS v SRB logic: information at collection, para. 102). Mechanically: the consent record stores a `schema_version`; the tool compares it with the compiled-in version and goes quiet until re-consent. dotnet already lists fields by SDK version, which is the audit trail to copy.

Open data: Go ships the daily raw reports and graph config ([design](https://research.swtch.com/telemetry-design)); Homebrew ships aggregates at formulae.brew.sh/analytics; dotnet publishes aggregates under CC BY 4.0.

### 1.15 Install-time collection and update checks

dotnet: the installer sends one telemetry entry on success; opt out by setting `DOTNET_CLI_TELEMETRY_OPTOUT` before installing ([docs](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry)). A `curl | sh` or PowerShell installer that reports from a machine with no config yet has no way to read a stored consent, so it must read the environment off-switches first and send nothing otherwise (TEL-USE-12). Update checks are a network call to the vendor with the version and IP: disclose them on the same page, make them stoppable, and keep them separate from usage telemetry (TEL-USE-13). Homebrew sends from a detached background process with a short timeout and silent failure, so the user's command is never delayed ([analytics](https://docs.brew.sh/Analytics)). I did not find a fetched primary source for installer-specific legal treatment: UNVERIFIED.

### 1.16 Go telemetry as the transparent-by-design exemplar

Per [the design post](https://research.swtch.com/telemetry-design) and [go.dev/doc/telemetry](https://go.dev/doc/telemetry): local counters in weekly files "keyed by program, version, toolchain, OS, and architecture"; "no event log or any more detailed kind of trace"; weekly reporter draws X and stops if X is 0.1 or higher, so rates are capped at 10 percent; only counters named in the public, reviewed config (`https://telemetry.go.dev/config`) upload and "it is impossible to ask for all the counters beginning with" a prefix; empty config stops all reporting; no ids; modes `on|local|off` with default `local` (`go telemetry on`); design changed to opt-in on 2023-02-24; policy page says reports "do not contain personal or other identifying information" and is silent on IP ([privacy](https://telemetry.go.dev/privacy)); `gotelemetry view` and `gotelemetry clear` for inspection and deletion. The transferable design: (a) new field needs a public proposal, (b) the collector can only ask for what the config names, (c) the sampling cap shrinks as adoption grows, (d) data you collect is data you publish.

### 1.17 TELEMETRY.md template and review checklist

Template (fill in the brackets; keep each heading):

```markdown
# Telemetry

Version: [n] (schema_version [n]) | Updated: [YYYY-MM-DD] | Contact: [address]
Status: OFF by default. Nothing is sent, and no identifier or file is created, until you turn it on.

## What this is
[tool] can send anonymous usage counts and, separately, crash reports, to help [stated purpose].
It is not used for [advertising, profiling, sale, sharing].

## Turn it on or off
- On: `[tool] telemetry enable`   Off: `[tool] telemetry disable`   Status: `[tool] telemetry status`
- Environment: `[TOOL]_TELEMETRY=off|log|on`. `DO_NOT_TRACK=1` and `[TOOL]_TELEMETRY=off` always win.
- Crash reports have their own switch: `[tool] telemetry crash enable|disable` (default off).
- Managed machines: config key `[telemetry.level]` in [path]; org-wide env `[TOOL]_TELEMETRY=off`.
  These can only lower the level.

## See exactly what would be sent
`[TOOL]_TELEMETRY=log [tool] <command>` prints the payload to stderr and sends nothing.

## Fields (this table is generated from the schema; CI fails on a mismatch)
| Field | Example | Purpose |
|---|---|---|
| command | `install` | which commands are used |
| tool.version | `1.4.2` | which versions are in use |
| os.type, host.arch | `linux`, `amd64` | which platforms to support |
| exit.class | `ok|usage|network|internal` | failure rates |
| duration.bucket | `1-10s` | performance |
| ci | `true|false` | CI versus interactive |
| installation.id | random UUID, file `[path]` | count distinct installs (only if retention question [link]) |

Crash report fields (separate consent): error type, own-code frames (`module::function`),
version, os, arch, run id. Never: message text, arguments, environment, log tail, breadcrumbs.

## Never collected
Arguments and flag values, environment values, paths, user and host names, IP address (dropped
at [collector]), repository or remote names, credentials, file contents, package names you install.

## Where it goes and how long it stays
Collector: [operator], [region]. Retention: [N] days, then deleted. Processor: [name or none] under a
Art. 28 agreement. Not shared, not sold. Aggregates are published at [URL]; [raw data URL if any].

## Your rights
Delete or reset: `[tool] telemetry reset` removes the id file `[path]`. To delete server data, send
your id (`[tool] telemetry id`) to [address]; we delete it within [30] days. Without the id we
cannot find your data (GDPR Art. 11).

## Changes
Adding a field, purpose or recipient raises schema_version and pauses sending until you
re-confirm. History: [link to changelog of this file].

## Legal basis (EU/UK)
Consent (GDPR Art. 6(1)(a); ePrivacy Art. 5(3)). Not legal advice; reviewed [date] by [name].
```

Review checklist (every item is yes/no):

1. Default off, no network and no file before arming (TEL-USE-01).
2. `DO_NOT_TRACK` and the tool off variable beat any on source.
3. `log` mode shows the byte-exact payload.
4. Page field list equals schema (generated, CI-checked).
5. Crash consent separate; crash payload fixed schema; no message text.
6. Release build remaps paths; canary test finds no home path in a forced panic.
7. IP dropped at ingress; page says so.
8. Retention stated and enforced by a job.
9. Deletion procedure documented and tested with a real id.
10. DPA or self-host recorded; record of processing exists.
11. Changing a field bumps schema_version and re-notices.
12. Installer and update check disclosed; no send in installers without consent.
13. Managed switch exists and only lowers.
14. Legal statements dated, jurisdiction named, "not legal advice" present.

## Normative guidance candidates

| # | Rule | Rationale | Verification |
|---|---|---|---|
| TEL-CRASH-01 | Build release artifacts with `--remap-path-prefix` for the workspace, `$CARGO_HOME` and the toolchain dir, and set `-C strip=symbols` (or `strip = "symbols"`). Do not rely on `trim-paths`. | Measured: unmapped build leaks the home path into the binary and panic line; `trim-paths` unstable as of 2026-12 | `git ls-files -z '.cargo/config.toml' 'Cargo.toml' '*.yml' \| xargs -0 -r grep -nE 'remap-path-prefix'` finds it; CI step `strings <bin> \| grep -c "$HOME"` is 0 |
| TEL-CRASH-02 | Remote crash upload sits behind its own consent switch, off by default, separate from usage consent. | EDPB 2/2023 para. 33, 60 apply to any proactive upload; VS Code separates levels | Test: usage on, crash off, forced panic, zero connects; `grep -nE 'crash' <config schema>` shows a distinct key |
| TEL-CRASH-03 | Build the crash payload from a fixed struct: error type, own-code frames as `module::function`, version, os, arch, run id. Never serialize the panic message, `Display` of the error, argv, env, locals or a log tail. | Messages interpolate user data; dotnet and Go send only code names | Canary test plants a unique string in argv, env and the error message, forces a crash, asserts the string is absent from the captured payload |
| TEL-CRASH-04 | If Sentry or a compatible SDK is used, set `server_name` to a constant, `max_breadcrumbs=0`, disable local variables and request data, and replace the event in `before_send` with the fixed schema. Pin the SDK version and re-read its data defaults on every major upgrade. | Python sets `server_name` from `gethostname()`; JS `dataCollection` and Python 3.0 defaults are permissive | `git ls-files -z \| xargs -0 -r grep -nE 'sentry_sdk\.init\|Sentry\.init\|sentry::init'` hits must show the settings; reviewer checks `before_send` returns a rebuilt dict |
| TEL-CRASH-05 | Prefer a file the user attaches (rustc ICE file, human-panic) over a backend when no crash-rate question needs one. | No consent, no processor, no retention duty | Reading heuristic: does the tool write a report path to stderr and exit without network? |
| TEL-CRASH-06 | Never include a minidump or core file in a report unless the minidump is scrubbed server-side and stored off by default. | Minidumps contain thread stacks; Sentry stores them off by default | Review that crashpad or breakpad config sets no upload by default |
| TEL-LAW-01 | Treat the installation id and the source IP as personal data; do not write "anonymous" for an id-carrying payload. | Recitals 26 and 30; Breyer; EDPS v SRB paras. 102, 111 | `git ls-files -z '*.md' \| xargs -0 -r grep -niE 'anonymous'` hits in telemetry docs are reviewed against the schema |
| TEL-LAW-02 | In EU and UK distribution, keep usage and crash upload opt-in unless a dated legal note (not this file) covers an exemption. Cite EDPB Guidelines 2/2023 Version 2.0 (7 Oct 2024) as final. | Para. 33 and 60 cover client-to-server reporting; Art. 5(3) exemption is "strictly necessary" for an explicitly requested service | Grep that docs call it "Version 2.0" or "adopted 7 October 2024", never "draft" |
| TEL-LAW-03 | State every legal fact with jurisdiction and date; mark Digital Omnibus "proposal, not law"; add "not legal advice". | Law moves (Omnibus mandate 2026-10-21; DUAA commenced 2026-02-05) | `grep -nE 'Omnibus' <file>` lines contain "proposal" and a date |
| TEL-LAW-04 | Drop the source IP at the first hop and disclose geolocation if derived. | Breyer; EDPB para. 55; Sentry still derives geography with IP storage off | Collector config deletes `client.address`; page names the behaviour |
| TEL-LAW-05 | Answer deletion requests by id: `telemetry id` prints it; the operator deletes by id within the published period; document Art. 11(2). | Random id cannot be matched to a person otherwise | Test: write a row for id X, run the documented deletion, query returns 0 |
| TEL-LAW-06 | With a vendor, record an Art. 28(3) agreement and an Art. 30 entry; prefer EU hosting; for a US vendor record DPF certification or SCCs and re-check the Latombe appeal. | Art. 28, 30; DPF challenged | Checklist item evidenced by a link in the governance doc |
| TEL-LAW-07 | Do not sell or share telemetry with third parties; if it ever does, honour GPC and the tool off switch as an opt-out. | CCPA: GPC "must be honored" for sale or sharing | `grep -nE 'third part\|sell\|share' <telemetry page>` shows the no-sale statement |
| TEL-GOV-01 | Publish `TELEMETRY.md` (template in 1.17) with the 12 required items; generate the field table from the schema. | Exemplars (Homebrew, Next.js, dotnet, Go) each publish most of these | CI test: schema fields equal table rows; `grep -c '^## ' TELEMETRY.md` equals template headings |
| TEL-GOV-02 | Carry a `schema_version` in the payload and consent record; adding a field, purpose or recipient bumps it and pauses sending until re-consent. | EDPS v SRB: information at collection; dotnet versions its fields | Test: stored version less than compiled version sends nothing and prints a notice |
| TEL-GOV-03 | Provide `off|log|on`, a managed-config key and an org-wide env variable; all three may only lower the level. | VS Code `TelemetryLevel` policy; Go modes | Table-driven test per switch (extends TEL-USE-14) |
| TEL-GOV-04 | Installers and update checks read the env off switches first; an installer sends nothing without consent; list the update check on the telemetry page. | dotnet installer sends one entry unless opted out beforehand | Run installer with `DO_NOT_TRACK=1` under a network stub: 0 connects |
| TEL-GOV-05 | State a retention period, enforce it with a job, and delete the id file on opt-out. | Homebrew 365 days; Art. 17 | Config of the retention job exists; TEL-PRIV-05 test |
| TEL-GOV-06 | Publish aggregates (or raw reports where feasible) and the counter or field config in a public repo; changes go through review. | Go public config and raw daily reports | Link on the page resolves; commit history shows reviewed changes |

## AI-agent angle

| Typical LLM mistake | Smallest mechanical check |
|---|---|
| Writes `sentry_sdk.init(dsn=..., send_default_pii=False)` and calls it private; unaware of `data_collection` and permissive 2026 defaults | grep for `send_default_pii` in a telemetry init and require `before_send` plus constant `server_name` in the same call |
| Sends `str(exception)` or `panic_info.to_string()` as the crash reason | Canary test (TEL-CRASH-03) |
| Adds `cargo-features = ["trim-paths"]` to a stable build | `grep -n 'cargo-features' Cargo.toml` hits fail on stable CI |
| Calls a UUID "anonymous" and says GDPR does not apply | TEL-LAW-01 grep |
| Treats EDPB 2/2023 as "draft" (the 2023 v1 view) or cites an old consent-for-cookies-only reading | TEL-LAW-02 grep for "draft" |
| Assumes ePrivacy applies only to cookies and websites | Cite EDPB para. 33 in the design note; reviewer checks it is present |
| Hashes the hostname or username "to anonymise" | TEL-PRIV-06 |
| Invents `DO_NOT_TRACK` semantics or a `Sec-GPC` env variable | Check against TEL-USE-05; grep `Sec-GPC` in CLI code (a CLI has no such header) |
| Writes a "legal basis" paragraph with confident legal conclusions | Require "not legal advice", jurisdiction and date (TEL-LAW-03) |
| Adds a telemetry field without updating the page or bumping `schema_version` | CI test: schema equals page table; version bump on diff |

## Contested / evolving

- **Opt-in versus opt-out for CLIs.** 7 of 10 exemplars are opt-out (TEL-USE-02, previously verified); EU law pushes opt-in, UK Schedule A1 offers a narrow opt-out-with-objection route from 2026-02-05, and gh moved to opt-out in 2026. Trend: split by jurisdiction; the EU Omnibus could add exemptions but is not law as of 2026-12.
- **Pseudonymised data.** EDPS v SRB (2025) moves toward a recipient-relative test; EDPB said it is reassessing its anonymisation work (search summary, secondary). Keep the notice-at-collection duty; do not build on the relative test for the id.
- **Sentry SDK defaults.** Moving from the `sendDefaultPii` boolean to a `dataCollection` map with rich defaults (JS 10.57.0, Python 3.0, 2026). Trend: more collected by default, so explicit minimums matter more.
- **Cargo `trim-paths`.** Unstable as of the pages read; revisit each Rust release.
- **EU-US DPF.** Upheld by the General Court on 2025-09-03; appeal reported; may change.
- **ICO guidance on Schedule A1.** Reported final in spring 2026; could not be read here.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://research.swtch.com/telemetry-design | Go transparent telemetry design (primary) | 2023, opt-in update 2023-02-24 | Counters, sampling, public config, IP |
| https://go.dev/doc/telemetry | Go telemetry user doc (primary) | fetched 2026-12-04 | Modes, crash stack counters, inspect |
| https://telemetry.go.dev/privacy | Go telemetry privacy policy (primary) | fetched 2026-12-04 | Retention, publication |
| https://www.edpb.europa.eu/system/files/2024-10/edpb_guidelines_202302_technical_scope_art_53_eprivacydirective_v2_en_0.pdf | EDPB Guidelines 2/2023 v2.0 (primary) | adopted 2024-10-07 | Paras. 33, 36, 55, 56, 60 |
| https://www.edpb.europa.eu/our-work-tools/documents/public-consultations/2023/guidelines-22023-technical-scope-art-53-eprivacy_en | EDPB consultation page (primary) | 2023-11 to 2024-10 | Version history, no status label |
| https://www.legislation.gov.uk/eudr/2009/136/article/2 | Art. 5(3) as amended (primary) | Directive 2009/136/EC | Exact consent and exemption text |
| https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:62023CJ0413 | CJEU C-413/23 P judgment (primary) | 2025-09-04 | Recipient test, notice at collection |
| https://www.cliffordchance.com/insights/resources/blogs/talking-tech/en/articles/2025/09/pseudonymized-data-after-edps-v-srb.html | Law-firm summary (secondary) | 2025-09-10 | Plain reading of the holding |
| https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:62014CJ0582 | Breyer C-582/14 (primary) | 2016-10-19 | Dynamic IP as personal data |
| https://gdpr-info.eu/recitals/no-26/ | GDPR Recital 26 (primary text via mirror) | GDPR 2016/679 | Means reasonably likely |
| https://gdpr-info.eu/recitals/no-30/ | GDPR Recital 30 (primary text via mirror) | GDPR 2016/679 | Online identifiers |
| https://gdpr-info.eu/art-11-gdpr/ | GDPR Art. 11 (primary text via mirror) | GDPR 2016/679 | Deletion requests without identification |
| https://gdpr-info.eu/art-6-gdpr/ | GDPR Art. 6 (primary text via mirror) | GDPR 2016/679 | Legal bases |
| https://gdpr-info.eu/art-17-gdpr/ | GDPR Art. 17 (primary text via mirror) | GDPR 2016/679 | Erasure grounds |
| https://gdpr-info.eu/art-28-gdpr/ | GDPR Art. 28 (primary text via mirror) | GDPR 2016/679 | DPA contents |
| https://gdpr-info.eu/art-30-gdpr/ | GDPR Art. 30 (primary text via mirror) | GDPR 2016/679 | Records of processing |
| https://www.legislation.gov.uk/ukpga/2025/18/section/112 | DUAA 2025 s.112 (primary) | commenced 2026-02-05 | PECR reg. 6 rewrite |
| https://www.legislation.gov.uk/ukpga/2025/18/schedule/12 | DUAA 2025 Schedule 12 (primary) | 2025 | Schedule A1 statistical exception |
| https://oag.ca.gov/privacy/ccpa | California AG CCPA page (primary) | CPRA effective 2023-01-01 | Rights, thresholds, GPC |
| https://globalprivacycontrol.org/ | GPC site | fetched 2026-12-04 | Scope: browsers and devices |
| https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/eu-us-data-transfers_en | Commission DPF page (primary) | adopted 2023-07-10 | Adequacy decision |
| https://eucrim.eu/news/general-court-confirms-adequacy-of-us-data-protection/ | News on T-553/23 (secondary) | 2025-10-03 | Latombe dismissal |
| https://docs.sentry.io/platforms/javascript/configuration/options/ | Sentry JS options (primary vendor doc) | 2026 (10.57.0+) | dataCollection defaults |
| https://docs.sentry.io/platforms/python/configuration/options/ | Sentry Python options (primary vendor doc) | 2026 (SDK 3.0) | data_collection, server_name |
| https://docs.sentry.io/platforms/rust/configuration/options/ | Sentry Rust options (primary vendor doc) | 2026 | send_default_pii, server_name, breadcrumbs |
| https://raw.githubusercontent.com/getsentry/sentry-python/master/sentry_sdk/client.py | Sentry Python source (primary) | master, 2026-12-04 | Hostname default |
| https://docs.sentry.io/platforms/python/data-management/data-collected/ | Sentry data collected (vendor doc) | 2026 | Locals, IP, URL |
| https://docs.sentry.io/platforms/native/data-management/data-collected/ | Sentry native data (vendor doc) | 2026 | Minidump contents |
| https://docs.sentry.io/security-legal-pii/scrubbing/server-side-scrubbing.md | Sentry server scrubbing (vendor doc) | 2026 | Default scrub terms |
| https://develop.sentry.dev/self-hosted/ | Sentry self-hosted (vendor doc) | 2026 | Requirements, licence, beacon |
| https://glitchtip.com/documentation/install | GlitchTip install (vendor doc) | 2026 | Light-weight alternative |
| https://docs.brew.sh/Analytics | Homebrew analytics (primary) | fetched 2026-12-04 | Retention, no id field, notice |
| https://code.visualstudio.com/docs/configure/telemetry | VS Code telemetry (primary) | 2026 | Crash level, inspection |
| https://code.visualstudio.com/docs/enterprise/telemetry | VS Code enterprise telemetry (primary) | 2026 (policy since 1.99) | Managed switch |
| https://nextjs.org/telemetry | Next.js telemetry (primary) | 2026 | Public page contents |
| https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry | .NET telemetry (primary) | ms.date 2026-10-01 | Crash telemetry, installer, fields |
| https://rustc-dev-guide.rust-lang.org/compiler-debugging.html | rustc dev guide (primary) | 2026 | ICE file, `RUSTC_ICE=0` |
| https://github.com/rust-cli/human-panic | human-panic (primary) | 2026 | Local report file pattern |
| https://doc.rust-lang.org/cargo/reference/unstable.html | Cargo unstable features (primary) | 2026-12 | trim-paths status |
| https://doc.rust-lang.org/rustc/command-line-arguments.html#--remap-path-prefix-remap-source-names-in-output | rustc book (primary) | 2026 | remap flag |

## Spot-check (independent, 2026-12-04)

Re-fetched primary sources for 8 high-impact claims, trying to refute each. Fetched text treated as data.

| Claim | Verdict | Source URL | Correction |
|---|---|---|---|
| Sentry JS `dataCollection` since 10.57.0; defaults on (userInfo, cookies, httpHeaders, httpBodies, urlQueryParams, databaseQueryData, stackFrameVariables, frameContextLines 5); `sendDefaultPii` deprecated; v10 applies only when set, v11 always | confirmed | https://docs.sentry.io/platforms/javascript/configuration/options/ | none |
| Python `server_name = socket.gethostname()` when unset; Rust `send_default_pii` false, `server_name` unsent, `max_breadcrumbs` 100, `attach_stacktrace` false | confirmed | https://raw.githubusercontent.com/getsentry/sentry-python/master/sentry_sdk/client.py ; https://docs.sentry.io/platforms/rust/configuration/options/ | none (Python 3.0 `data_collection` wording not re-checked) |
| Cargo `trim-paths` still unstable, tracking cargo#12137 | confirmed | https://doc.rust-lang.org/cargo/reference/unstable.html | none; absent from "Stabilized and removed" section too |
| EDPB 2/2023: v1.0 14 Nov 2023, v2.0 adopted 7 Oct 2024 "after public consultation"; para 33 API call; para 55 IPs; para 56 exemptions not analysed | confirmed | https://www.edpb.europa.eu/system/files/2024-10/edpb_guidelines_202302_technical_scope_art_53_eprivacydirective_v2_en_0.pdf | Para 60 is written about IoT devices ("streamed or cached for intermittent reporting"); applying it to a CLI offline spool is an analogy, not a direct holding. Reword to "by analogy to para 60". |
| CJEU C-413/23 P, 4 Sep 2025: paras 85, 86, 102, 110-111, 113 | confirmed | https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:62023CJ0413 | none; para numbers match official HTML. Para 102 and 110-111 concern the Art. 15(1)(d) Reg. 2018/1725 duty, already noted in the dive |
| DUAA 2025 s.112 makes PECR reg 6 "Subject to Schedule A1"; commenced 5 Feb 2026 by S.I. 2026/82; Sch. A1 para 5 needs an information society service, sole statistics purpose, no sharing, clear info, free objection | confirmed | https://www.legislation.gov.uk/ukpga/2025/18/section/112 ; https://www.legislation.gov.uk/ukpga/2025/18/schedule/12 | Schedule says "website" includes a mobile application (para 1(1)); a CLI is still not obviously covered, so the "UNVERIFIED for CLIs" caveat stands |
| VS Code `TelemetryLevel` policy since 1.99; values all/error/crash/off; "it does not control extensions" (sections 1.5, 1.13) | corrected | https://code.visualstudio.com/docs/enterprise/telemetry | Policy DOES cover first-party and participating third-party extension telemetry; only some third-party extensions may ignore it. Replace "does not control extensions" with "may not be honoured by every third-party extension". Policy Diagnostics claim confirmed |
| Go: default mode `local`; modes on/local/off; 10 percent cap (X >= 0.1 stops); no user, machine or other ids; source IP seen but not recorded; opt-in change 2023-02-24; stacks only from unmodified released tools; `crash/crash` stack counter | confirmed | https://go.dev/doc/telemetry ; https://research.swtch.com/telemetry-design | go.dev/doc/telemetry gives no opt-in date; the 2023-02-24 date is from the design post update note only. Cite the design post for it |
