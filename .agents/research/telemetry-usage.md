---
title: "Usage telemetry: consent, opt-out, identity, payload, privacy, crash reporting, law and governance (consolidated)"
topic: telemetry-usage
model: claude-opus-5-5
consolidates:
  - .agents/research/telemetry-usage/consent-and-optout.md
  - .agents/research/telemetry-usage/identity-and-payload.md
  - .agents/research/telemetry-usage/crash-and-law.md
  - .agents/research/telemetry-audit/exemplars.md
  - .agents/research/telemetry-audit/fleet-inventory.md
  - .agents/research/telemetry-audit/catalog-inventory.md
  - .agents/research/telemetry-audit/invocation-chains.md
reconciles_with:
  - .agents/research/telemetry-correlation.md (TEL-CORR-11)
  - .agents/research/telemetry-runtime.md (TEL-RUN-12, -13, -14; TEL-CFG-04, -05)
  - .agents/research/telemetry-schema.md (TEL-ATTR-03)
date: 2026-12-04
revision: "3 (adversarial review 2026-12-04 applied; IDs unchanged, no gaps; see Review log)"
---

# Usage telemetry: consent, opt-out, identity, payload, privacy, crash reporting, law and governance

ID families: `TEL-USE-*` consent and opt-out, `TEL-PRIV-*` identity, payload
and privacy ([topic map, "ID prefixes"](telemetry-topic-map.md)). Wave 2 adds
`TEL-CRASH-*` (crash reporting) and `TEL-GOV-*` (governance and disclosure).
The dive's proposed `TEL-LAW-*` family is **not** registered: each of its rows
is folded into a `TEL-PRIV`, `TEL-GOV` or amended rule (mapping in "Wave-2
merge log"). Dive shorthands: [consent] =
[consent-and-optout](telemetry-usage/consent-and-optout.md), [ident] =
[identity-and-payload](telemetry-usage/identity-and-payload.md), [crash] =
[crash-and-law](telemetry-usage/crash-and-law.md), [ex] =
[exemplars audit](telemetry-audit/exemplars.md), [fleet] =
[fleet-inventory](telemetry-audit/fleet-inventory.md), [chains] =
[invocation-chains](telemetry-audit/invocation-chains.md), [cat] =
[catalog-inventory](telemetry-audit/catalog-inventory.md), [corr] =
[telemetry-correlation](telemetry-correlation.md), [run] =
[telemetry-runtime](telemetry-runtime.md), [schema] =
[telemetry-schema](telemetry-schema.md).

**Legal content in this file is engineering guidance, not legal advice.**
Jurisdictions: EU (GDPR, ePrivacy), UK (PECR as amended by the Data (Use and
Access) Act 2025), California (CCPA/CPRA). State as of 2026-12-04.

## Verdict

1. **The published default is OFF for any adopter**: no usage byte leaves, and no identifier or marker file is written, until an explicit arming act (a tool variable, a config key, `telemetry enable`, a committed project config). Opt-in (Nx, Angular) or local-only with opt-in upload (Go) both satisfy it (TEL-USE-01). Wave 2 adds the regulator text: EDPB Guidelines 2/2023 **Version 2.0 (final, adopted 7 October 2024)** para. 33 says software that "will then proactively call an Application Programming Interface ('API') endpoint" "clearly falls within the scope of Article 5(3)" ([crash] §1.8, spot-checked).
2. **Opt-out has no quoted legal basis for EU or UK users, with or without an id.** ePrivacy Art. 5(3) as amended in 2009 allows storing or accessing information on a user's terminal "only ... on condition that the subscriber or user concerned has given his or her consent" ([2009/136/EC art. 2(5)](https://www.legislation.gov.uk/eudr/2009/136/article/2)); EDPB para. 33 puts the proactive API call itself in scope, and para. 56 leaves the exemptions unanalysed. So the brew shape (opt-out, no stored id) is not shown lawful for EU or UK users either. TEL-USE-02 (SHOULD) states the brew-shape conditions only for a deployment that serves no EU or UK user, which a globally distributed CLI cannot claim. Supporting, not decisive: the [Linux Foundation policy](https://www.linuxfoundation.org/legal/telemetry-data-policy) (policy default: projects "should not collect"; consent "prior to any Telemetry Data collection being initiated"), Go's switch to opt-in ([Cox](https://research.swtch.com/telemetry-opt-in)), and GitLab's 2019 rollback ([GitLab](https://about.gitlab.com/blog/update-free-software-and-telemetry/)). **The UK statistics exception (PECR Schedule A1, in force 2026-02-05) does not change this**: it is drafted for an "information society service", a CLI's coverage is unverified, and it would at most document an objection route, never a silent default-on.
3. **The 7-of-10 opt-out majority is real but is not evidence for a default an agent should copy.** Six of the seven store a device id under opt-out (brew alone stores none). The fleet's opt-in default (ocx, grim) is covered by TEL-USE-01 and needs no decision; switching either tool to opt-out would need the TEL-USE-02 owner record and a deployment that serves no EU or UK user.
4. **Any off source beats any on source.** `DO_NOT_TRACK` beats the tool's own "on". gh's opposite ranking is rejected. Wave 2 adds `OTEL_<SIGNAL>_EXPORTER=none` to the ladder one rung below `OTEL_SDK_DISABLED`, as TEL-CFG-05 decided ([run] owner question 8, now closed).
5. **Parsing fails toward off.** `DO_NOT_TRACK`: `1|true|yes|on` means off; unset, empty, `0|false|no|off` carry no opinion; anything else means off plus one warning.
6. **Identity is minimal and earned.** The only stable id allowed is a random UUID v4 in a state file, created only on an armed run that has a destination. The per-process run id is TEL-ATTR-03's `service.instance.id`, which is also the record's dedup key (TEL-RUN-12). **An id-carrying payload is never called "anonymous"** (TEL-PRIV-16): the id seen together with the source IP is personal data for whoever runs the collector (GDPR Recital 30; Breyer). The id alone, held by a recipient with no IP or other linkable data, may not be (EDPS v SRB, read through commentary only).
7. **Payload defence by channel.** Exported attributes are an allow-list; free text is never exported; a redactor is for local text and URL values only. Usage records carry no trace context and, in CI, no installation id (TEL-CORR-11).
8. **Crash reporting is a separate consent level**, off by default, with a fixed-schema payload and no message text (TEL-PRIV-12). Wave 2 makes it buildable: remap three path prefixes at build time (measured: 1 leak plain, 0 remapped), pin and override Sentry's 2026 defaults (JS `dataCollection` collects user info, headers, bodies and frame variables by default in v10 when the option is set and always in v11; Python 3.x `data_collection` replaces `include_local_variables` with `stack_frame_variables`; Python sets `server_name` to the hostname), never upload a minidump, and prefer a local report file the user attaches when no crash-rate question needs a backend.
9. **Legal duties attach to whoever runs the collector.** Neither fleet tool has a default endpoint or a maintainer-run collector, so retention, a record of processing, a processor agreement, IP dropping and deletion-by-id are the **operator's** duties today; the page's job is to say so plainly (TEL-GOV-02). The day either tool ships a default endpoint, those duties become the maintainer's, and TEL-GOV-02 and TEL-GOV-05 switch on.
10. **Governance is mechanical, not prose.** One public telemetry page with fixed contents (TEL-GOV-01), a field table CI-checked against the attribute constants, a schema version bumped with every field, purpose or recipient change (TEL-GOV-03), and managed switches that may disarm everywhere but arm only toward an operator-owned destination (TEL-GOV-04). The update check is disclosed with its own switch (TEL-USE-13, raised to SHOULD), and installers send nothing unless armed (TEL-USE-12, raised to MUST).
11. **Catalog changes this group owns**: the three dangling `ux-cli` pointers in `marketing-measurement` point at TEL-USE. OBS-13 gets its consent definition from TEL-USE-01 and TEL-PRIV-12, and its build step from TEL-CRASH-01. Dated law statements stay under MKT-MEAS-02 ("proposal, not law" for the Omnibus).

### Audit spot-check (revision 1)

The audit's clones are gone, so each claim was re-read at upstream HEAD on 2026-12-04 through the GitHub API (`gh api repos/<r>/contents/<path>`). `DO_NOT_TRACK` presence was checked with GitHub code search (`repo:<r> DO_NOT_TRACK`). SHAs are the default-branch HEADs read.

| # | Audit claim ([ex] line) | Upstream evidence | Result |
|---|---|---|---|
| 1 | brew: opt-out; `HOMEBREW_NO_ANALYTICS` env beats stored `analyticsdisabled`; notice run sends nothing; no `DO_NOT_TRACK` (:34) | [analytics.rb#L266-L270](https://github.com/Homebrew/brew/blob/9891bdc/Library/Homebrew/utils/analytics.rb#L266-L270) `return true if Homebrew::EnvConfig.no_analytics?` then `config_true?(:analyticsdisabled)`; [update-report.rb#L482-L497](https://github.com/Homebrew/brew/blob/9891bdc/Library/Homebrew/cmd/update-report.rb#L482-L497) sets `HOMEBREW_NO_ANALYTICS_THIS_RUN`, "No analytics have been recorded yet", marks seen `if $stdout.tty?`; code search 0 hits | confirmed |
| 2 | next.js: opt-out; `NEXT_TELEMETRY_DISABLED` any truthy; env before stored preference; no `DO_NOT_TRACK` (:44) | [storage.ts#L156-L163](https://github.com/vercel/next.js/blob/806124b/packages/next/src/telemetry/storage.ts#L156-L163): `!!this.NEXT_TELEMETRY_DISABLED` first, then `conf.get('telemetry.enabled', true) === false`; code search 0 hits | confirmed |
| 3 | dotnet: opt-out (compiled default, Microsoft builds only); `DOTNET_CLI_TELEMETRY_OPTOUT` `1` or `true`; no `DO_NOT_TRACK` (:54) | [TelemetryClient.cs#L180-L183](https://github.com/dotnet/sdk/blob/cb0e97e/src/Cli/dotnet/Telemetry/TelemetryClient.cs#L180-L183) with `defaultValue: CompileOptions.TelemetryOptOutDefault`; [CompileOptions.cs#L12-L17](https://github.com/dotnet/sdk/blob/cb0e97e/src/Common/CompileOptions.cs#L12-L17) `false` only `#if MICROSOFT_ENABLE_TELEMETRY`; [EnvironmentProvider.cs#L112-L133](https://github.com/dotnet/sdk/blob/cb0e97e/src/Cli/Microsoft.DotNet.Cli.Utils/EnvironmentProvider.cs#L112-L133) accepts `true`, `1`, **`yes`** (case-insensitive) and returns the default for anything else; code search 0 hits | **corrected**: values are `1`, `true`, `yes`, not `1`, `true`; an unrecognised value keeps telemetry on in Microsoft builds. Default and DNT claims stand |
| 4 | turborepo: `telemetry_enabled` default true; `DO_NOT_TRACK` or `TURBO_TELEMETRY_DISABLED` exactly `1`/`true` beat the file (:74) | [config.rs#L49](https://github.com/vercel/turborepo/blob/66c6d8a/crates/turborepo-telemetry/src/config.rs#L49), [#L198](https://github.com/vercel/turborepo/blob/66c6d8a/crates/turborepo-telemetry/src/config.rs#L198) `!is_disabled_by_env() && self.config.telemetry_enabled`, [#L265-L268](https://github.com/vercel/turborepo/blob/66c6d8a/crates/turborepo-telemetry/src/config.rs#L265-L268) `Ok("1" \| "true")` | confirmed (case-sensitive) |
| 5 | gh: default `enabled`; `GH_TELEMETRY` > `DO_NOT_TRACK` (`1\|true`) > config (:114) | [config.go#L1020-L1023](https://github.com/cli/cli/blob/9171e63/internal/config/config.go#L1020-L1023) `DefaultValue: "enabled"`; [telemetry.go#L104-L131](https://github.com/cli/cli/blob/9171e63/internal/telemetry/telemetry.go#L104-L131); [help_topic.go#L125-L129](https://github.com/cli/cli/blob/9171e63/pkg/cmd/root/help_topic.go#L125-L129) "Takes precedence over `DO_NOT_TRACK`" | confirmed. Extra: an unrecognised `GH_TELEMETRY` value means **enabled** (L121) |
| 6 | dagger: opt-out; only `DO_NOT_TRACK == "1"` (:124) | [analytics.go#L74-L76](https://github.com/dagger/dagger/blob/619f6bd/analytics/analytics.go#L74-L76) `return os.Getenv("DO_NOT_TRACK") == "1"` | confirmed |
| 7 | nx: opt-in, `analytics === true`; no prompt in CI or non-TTY; no env var; no `DO_NOT_TRACK` (:84) | [analytics-enabled.ts](https://github.com/nrwl/nx/blob/336a4c9/packages/nx/src/utils/analytics-enabled.ts) `return nxJson?.analytics === true`; [analytics-prompt.ts#L22-L29](https://github.com/nrwl/nx/blob/336a4c9/packages/nx/src/utils/analytics-prompt.ts#L22-L29) `if (!interactive \|\| isCI()) return 'unset'`; code search 0 hits | confirmed |
| 8 | Go telemetry: modes `on\|local\|off`, default `local`, no `DO_NOT_TRACK` (:64) | [dir.go#L79-L93](https://github.com/golang/telemetry/blob/a64a06f/internal/telemetry/dir.go#L79-L93), [#L124-L130](https://github.com/golang/telemetry/blob/a64a06f/internal/telemetry/dir.go#L124-L130) `return "local", ... // default`; code search 0 hits | confirmed |
| 9 | angular: opt-in TTY prompt, default No; `NG_CLI_ANALYTICS=0\|false` (:94) | [analytics.ts#L77-L86](https://github.com/angular/angular-cli/blob/637f4b6/packages/angular/cli/src/analytics/analytics.ts#L77-L86) `askConfirmation(..., false)` only `if (force \|\| isTTY())`; [environment-options.ts#L46-L47](https://github.com/angular/angular-cli/blob/637f4b6/packages/angular/cli/src/utilities/environment-options.ts#L46-L47); code search 0 hits | confirmed |
| 10 | VS Code: default level usage (on); no `DO_NOT_TRACK` (:104) | [telemetryUtils.ts#L138-L151](https://github.com/microsoft/vscode/blob/db3bca9/src/vs/platform/telemetry/common/telemetryUtils.ts#L138-L151) returns `TelemetryLevel.USAGE`; code search 0 hits | confirmed |

Net: 7 of 10 are opt-out (brew, next.js, dotnet, turborepo, VS Code, gh, dagger). 3 of 10 honour `DO_NOT_TRACK` (turborepo, gh, dagger). brew is a volunteer project, not "a vendor with a legal team" ([consent] Summary corrected).

### Wave-2 spot-check applied, and settlement attempts

The [crash] dive's own spot-check (8 claims re-fetched) overrides its body. Applied here:

| Dive claim | Correction applied |
|---|---|
| EDPB para. 60 covers a CLI offline spool | Para. 60 is written about IoT devices ("streamed or cached for intermittent reporting"). This file applies it to a spool **by analogy only**. It changes nothing: TEL-USE-01 already forbids any file before arming, and TEL-RUN-13 keeps interactive runs spool-free. |
| VS Code `TelemetryLevel` policy "does not control extensions" | Wrong. The policy covers first-party and participating third-party extension telemetry; only some third-party extensions may ignore it. TEL-GOV-04 cites the corrected reading. |
| Go opt-in date 2023-02-24 from go.dev | go.dev/doc/telemetry gives no date; the date comes from the [design post](https://research.swtch.com/telemetry-design) update note. Cited there. |
| PECR Sch. A1 for CLIs | Schedule says "website" includes a mobile application; a CLI is still not obviously covered. Caveat stands. |

Settlement attempts on 2026-12-04, all left open: ICO storage-and-access guidance returned HTTP 403 (second attempt this program); the European Parliament legislative-train page for the Digital Omnibus returned an empty body; a web search found the Council mandate (2026-10-21) only through a secondary source ([ppc.land](https://ppc.land/eu-council-agrees-4-month-cookie-re-ask-wait-for-digital-omnibus-talks/)) and no Parliament position. The Omnibus stays "proposal, not law"; no rule rests on it.

## The ruleset

### Legal frame the rules rest on

Engineering guidance, not legal advice. EU, UK, California. As of 2026-12-04.
Contract applied: a legal rule is MUST only where the fetched text is quoted
here; otherwise SHOULD or CONSIDER. An engineering rule is MUST only where a
primary source or a measurement backs it; a rule argued from linkability or
reset is marked so. Table cells name checks; the commands are in
[Checks](#checks), where `|` is a plain shell pipe or ERE alternation.

| Jurisdiction | Instrument, status, date | Text relied on (quoted from the fetch) | Engineering consequence | Rules |
|---|---|---|---|---|
| EU | ePrivacy Art. 5(3) as amended by Directive 2009/136/EC; in force | storing or accessing information on terminal equipment "is only allowed on condition that the subscriber or user concerned has given his or her consent, having been provided with clear and comprehensive information"; exempt: what is "strictly necessary in order for the provider of an information society service explicitly requested by the subscriber or user to provide the service" | Opt-in. Disclosure at arming. The id file, the usage ping, the crash upload and the update check are not "explicitly requested" | TEL-USE-01, -08, -13; TEL-PRIV-12 |
| EU | EDPB Guidelines 2/2023 on the technical scope of Art. 5(3), **Version 2.0 adopted 7 October 2024 "after public consultation"** (final; cite the PDF, the web page labels no version) | para. 33: software "that is stored and will then proactively call an Application Programming Interface ('API') endpoint over the network ... clearly falls within the scope of Article 5(3)"; para. 36: storage includes instructing software "to generate specific information"; para. 55: IP addresses originating from the terminal; para. 56: exemptions "not analysed"; para. 60 (IoT; applied to a spool by analogy only) | A CLI that posts events, crash reports or update checks is in scope. A state-file id is storage | TEL-USE-01, -13; TEL-CRASH-*; TEL-PRIV-15 |
| EU | GDPR Recital 30; Breyer C-582/14 (2016-10-19); EDPS v SRB C-413/23 P (2025-09-04, on Reg. 2018/1725 whose definitions mirror the GDPR) | Recital 30: "Natural persons may be associated with online identifiers provided by their devices, applications, tools and protocols"; Breyer: dynamic IP is personal data for a provider with "legal means which enable it to identify the data subject"; SRB: judgment text not re-read (eur-lex returned an empty body twice), so paras. 85-86, 102 and 110-111 are UNVERIFIED; commentary reads SRB as holding that pseudonymised data is not automatically personal data for every recipient | The installation id seen with the source IP is personal data for the collector operator (Recital 30, Breyer). The id alone, for a recipient with no IP or other linkable data, may not be. Never "anonymous" in the tool's own docs, because the tool cannot know who receives it. Notice at collection | TEL-PRIV-16, -15; TEL-GOV-03 |
| EU | GDPR Arts. 11(2), 17, 28(3), 30 | Art. 11(2): where the controller "is not in a position to identify the data subject", Arts. 15-20 "shall not apply except where the data subject ... provides additional information enabling his or her identification"; Art. 30(5) exemption lost where processing is "not occasional" | Rights by id; a record of processing for continuous telemetry; a processor agreement with any vendor | TEL-GOV-02, -05 |
| UK | PECR reg. 6 as amended by DUAA 2025 s.112, commenced 2026-02-05 by [S.I. 2026/82](https://www.legislation.gov.uk/uksi/2026/82) reg. 2(w) ("section 112 (storing information in the terminal equipment of a subscriber or user)", re-read 2026-12-04); Sch. A1 para. 5 inserted by Sch. 12 | reg. 6 "Subject to Schedule A1"; para. 5 needs an information society service, sole purpose of statistics to improve the service, no sharing beyond that, clear and comprehensive information, and a simple, free means of objecting. ICO final guidance: UNVERIFIED (HTTP 403) | Not a basis for default-on. At most a documented objection route for a UK-only, first-party, statistics-only tool | TEL-USE-01, -02 |
| California | CCPA as amended by CPRA (effective 2023-01-01); AG page | GPC "must be honored by covered businesses as a valid consumer request" to stop sale or sharing; thresholds include gross revenue over $25 million (indexed) or 100,000 residents | No sale, no sharing, stated on the page. GPC defines no CLI channel: never invent a `Sec-GPC` variable | TEL-GOV-01 |
| EU-US | DPF adequacy decision 2023-07-10; General Court dismissed T-553/23 on 2025-09-03; appeal C-703/25 P filed 2025-10-31, notice in the Official Journal ([OJ C/2025/6610](https://eur-lex.europa.eu/eli/C/2025/6610/oj); link from review, body empty on re-fetch 2026-12-04) | adequacy decision adopted (Commission page) | Prefer EU-hosted or self-hosted; with a US vendor, record DPF certification or SCCs | TEL-GOV-02 |
| EU | Digital Omnibus: Council mandate 2026-10-21 (secondary source only); Parliament position not found | none quoted | **Proposal, not law.** No rule rests on it | none |

### Consent and opt-out (`TEL-USE`)

Rows marked "rev. 2" changed text or severity in this revision; the reason is in the row.

| ID | Rule | Rationale | Verification | Sev |
|---|---|---|---|---|
| TEL-USE-01 | Unless TEL-USE-02 applies, send no usage telemetry, create no identifier or marker file, and open no telemetry connection until a user, operator or committed config explicitly arms it. The default is off: opt-in, or local-only with opt-in upload. | Prevents an agent from copying the opt-out majority into a tool that then stores an id or calls home without the consent ePrivacy 5(3) requires ([2009/136/EC](https://www.legislation.gov.uk/eudr/2009/136/article/2)). EDPB 2/2023 v2.0 paras. 33 and 36 put the proactive API call and the state-file id inside Art. 5(3) ([PDF](https://www.edpb.europa.eu/system/files/2024-10/edpb_guidelines_202302_technical_scope_art_53_eprivacydirective_v2_en_0.pdf)). The MUST rests on these two. Rev. 3: the [LF policy](https://www.linuxfoundation.org/legal/telemetry-data-policy) is a policy default ("should not collect"; consent "prior to any Telemetry Data collection being initiated"), cited as support only. | Runtime check: Checks TEL-USE-01 (fresh `HOME`, `env -i`, `strace` connect filter excluding DNS and loopback, `find -newer` marker) prints nothing ([consent] §2.10 harness). | MUST |
| TEL-USE-02 | An opt-out default is not covered for a build that serves EU or UK users (TEL-USE-01 applies there). For a deployment that serves no EU or UK user, ship an opt-out default only with an owner decision recorded in the tool's telemetry page (who, when, jurisdictions served), and only when all of these hold: (a) no identifier is stored on the device; (b) a stderr notice naming what is sent and the off switch precedes the first send, the run that prints it sends nothing, and the "seen" marker is written only when the notice reached a TTY; (c) TEL-USE-03 to 05 hold; (d) the payload is allow-listed technical or interaction data (TEL-PRIV-07, -09) and the receiver retains no IP (TEL-PRIV-15). A UK Schedule A1 reading never replaces (a) to (d). Rev. 3: downgraded from MUST and scoped. | Opt-out with a stored id is the pattern the consent law targets. brew shows opt-out can be done without one ([analytics.rb#L266-L270](https://github.com/Homebrew/brew/blob/9891bdc/Library/Homebrew/utils/analytics.rb#L266-L270), [update-report.rb#L482-L497](https://github.com/Homebrew/brew/blob/9891bdc/Library/Homebrew/cmd/update-report.rb#L482-L497)). No quoted text makes the brew shape lawful for EU or UK users: EDPB para. 33 covers the proactive call even without an id, and para. 56 leaves the exemptions unanalysed. | Checks TEL-USE-02 locates the page and its decision line. Runtime: fresh `HOME`, first run under a pty (`script -qec`): 0 connects, notice on stderr. First run without a TTY: 0 connects and no marker file. | SHOULD |
| TEL-USE-03 | Apply the off sources as one ladder where any off beats any on, in this order: never-send command set, `DO_NOT_TRACK`, `OTEL_SDK_DISABLED`, `OTEL_<SIGNAL>_EXPORTER=none` for that signal (TEL-CFG-05), tool variable off or invalid, offline mode, system lock, then the arming sources (tool variable on, config on), then default off. Never let the tool's own "on" variable override `DO_NOT_TRACK`. Rev. 2: the exporter-`none` rung added. | gh's ranking sends after a global opt-out (`GH_TELEMETRY=enabled DO_NOT_TRACK=1`, [telemetry.go#L104-L131](https://github.com/cli/cli/blob/9171e63/internal/telemetry/telemetry.go#L104-L131)). The rung closes [run] owner question 8. | Runtime check only. Matrix row `TOOL_TELEMETRY=1 DO_NOT_TRACK=1`: 0 connects. One such row per off source crossed with the arming variable, including `OTEL_LOGS_EXPORTER=none` for a logs exporter. Locator for the exporter rung: [run] Checks TEL-CFG-05. | MUST |
| TEL-USE-04 | Treat an unrecognised, empty-after-trim-but-set, or non-UTF-8 value of the tool's own telemetry variable as off, and print one stderr warning that names the variable, never its value. | A typo must not arm consent. gh treats unknown `GH_TELEMETRY` as enabled ([telemetry.go#L121](https://github.com/cli/cli/blob/9171e63/internal/telemetry/telemetry.go#L121)). | Runtime check only: Checks TEL-USE-04 (`garbage` and `$'\xff'` rows): 0 connects; the variable name appears once on stderr; the value string never. | MUST |
| TEL-USE-05 | Parse `DO_NOT_TRACK` after trim and lowercase. `1`, `true`, `yes`, `on` mean off. Unset, empty, `0`, `false`, `no`, `off` carry no opinion. Any other value means off plus one warning naming the variable. | The spec defines only `1` ([donottrack.sh](https://donottrack.sh/)). Of the three exemplars that honour it, none accepts `yes`; only `1` is spec-defined, and `true` is accepted by two (turborepo, gh). So a user's `DO_NOT_TRACK=yes` sends in all three. Rev. 3: arithmetic corrected. | Checks TEL-USE-05 (locator) lists the source files that read the variable: expect the one parser module plus the variable declaration. The verification is the matrix rows `1`, `true`, `TRUE`, `yes`, `on`, `garbage`: 0 connects each. | MUST |
| TEL-USE-06 | Read `OTEL_SDK_DISABLED` in the tool's own gate, outside any SDK. Case-insensitive `true` means off. In the tool's own gate only, `1`, `yes` and `on` may also mean off; never widen it in an SDK wrapper or in config passed to an SDK. No value ever arms. Rev. 3: gate-only scope stated. | The spec makes only `true` effective and says "An implementation MUST NOT extend this definition and define additional values that are interpreted as true" (env spec, Boolean, re-read 2026-12-04). That binds SDKs; a tool's own off gate is not an SDK, and reading more values as off only fails safe. A tool that hand-builds records gets no SDK to honour it. TEL-CFG-04 covers the write side (never write `1` for a child). | Checks TEL-USE-06 (locator) finds the read in the gate module. Matrix rows `true`, `TRUE`, `1`: 0 connects. | MUST |
| TEL-USE-07 | Never arm from `OTEL_*` variables alone. An endpoint, headers or protocol variable says where to send, never whether. | CI setup actions export `OTEL_EXPORTER_OTLP_ENDPOINT` and headers to every later step ([fleet] N5). dotnet switches its OTLP exporter on when any `OTEL_EXPORTER_OTLP_*` is set ([TelemetryClient.cs#L46-L56](https://github.com/dotnet/sdk/blob/cb0e97e/src/Cli/dotnet/Telemetry/TelemetryClient.cs#L46-L56)). | Runtime check only. Matrix row: `OTEL_EXPORTER_OTLP_ENDPOINT` set to a local listener, no tool variable, no config: 0 listener hits, 0 connects. | MUST |
| TEL-USE-08 | In an opt-in tool, print the disclosure (what is sent, where, the id and how to reset it, the off switch, the docs URL) to stderr at the arming step. An unarmed run prints nothing about telemetry. | Consent needs "clear and comprehensive information" at the moment it is given ([2009/136/EC](https://www.legislation.gov.uk/eudr/2009/136/article/2)). | Runtime check only. Unarmed run with stderr in `stderr.txt`: `grep -ci telemetry stderr.txt` = 0. The first armed run (fresh `HOME`) shows the disclosure once; the second does not. | SHOULD |
| TEL-USE-09 | Give the switch a third state (`off`, `log`, `on`). `log` prints the exact serialised payload to stderr and opens no socket. A debug flag never also sends. | It makes the privacy claim checkable. gh `log` and Next `NEXT_TELEMETRY_DEBUG` never send; brew's debug flag does ([consent] §2.5). | Runtime check only. Matrix row `TOOL_TELEMETRY=log`: 0 connects, and stderr parses as the documented payload. | SHOULD |
| TEL-USE-10 | Treat CI and AI-agent callers as tags, never as consent inputs. Derive a boolean or a closed enum from a fixed variable list (`CI`, `GITHUB_ACTIONS`, `GITLAB_CI`, `TF_BUILD` ...; agents `CLAUDECODE`, `CURSOR_EDITOR`, `GEMINI_CLI`, `GITHUB_COPILOT_CLI_MODE`, as of 2026-12). Never copy a variable's value into the payload. Never prompt in CI. Never arm because of CI. | Values leak. nx and .NET show the pattern ([analytics-prompt.ts#L22-L29](https://github.com/nrwl/nx/blob/336a4c9/packages/nx/src/utils/analytics-prompt.ts#L22-L29); [.NET docs](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry)). | Checks TEL-USE-10 (locator, code only, tests excluded): read each hit for a value copy (a `var("...")` or `getenv` result flowing into an attribute); a presence or boolean test passes. Row `CI=true`, unarmed: 0 connects. | MUST |
| TEL-USE-11 | Pass `DO_NOT_TRACK` and the tool's own off variable through to children unchanged, except under an explicitly user-requested clean environment. A shipped wrapper never silently sets another tool's switch on a user's machine. The project's own build and CI scripts may set third-party off switches explicitly. | Stripping the child env breaks inherited opt-out ([consent] §2.8). | A child that prints `env` shows `DO_NOT_TRACK` unchanged. Checks TEL-USE-11 (locator): each `env_clear` site re-adds the off variables or is a user-requested clean env; any `env_remove` of an off variable is a finding. | SHOULD |
| TEL-USE-12 | An installer, bootstrap script or postinstall hook sends nothing and writes no id file unless the tool's own arming variable is set in its environment, and then only after the TEL-USE-03 ladder finds no off source. It never sends before the TEL-USE-08 disclosure. Rev. 2: raised from SHOULD to MUST and narrowed from "reads the ladder" to "nothing unless armed". | An installer is TEL-USE-01 applied to a process with no config yet. dotnet's installer sends one event unless the user opts out beforehand ([.NET docs](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry)), the opt-out shape TEL-USE-01 forbids. | Decisive, runtime: run the installer in a fresh `HOME` with no variables under `strace -f -qq -e trace=connect`: 0 connects to any host except the download host. Checks TEL-USE-12 (locator) runs in the repository that holds the installers (for ocx: `www-setup`, not `ocx`, which tracks no installer script); its hits are reviewed. | MUST |
| TEL-USE-13 | List every default-on network call that is not a user request (update check, config refresh) in the telemetry page with what it reveals (IP, version, time) and its own off switch, and gate it by offline mode. Rev. 2: raised from CONSIDER to SHOULD. | EDPB 2/2023 para. 33 names software that "proactively call[s] an ... API endpoint" as within Art. 5(3), which an update check literally is; para. 55 adds the IP. Whether an exemption applies is not analysed (para. 56), hence SHOULD. ocx's check is default on and absent from its telemetry docs ([fleet] N6). | Checks TEL-USE-13: the page (`$PAGE`, from the TEL-GOV-01 locator) has an "update check" line and names the switch. Runtime: an `--offline` run shows 0 connects. | SHOULD |
| TEL-USE-14 | Ship a table-driven test with one row per documented off source, each asserting zero outbound connections, plus a positive control that must reach a local listener. Rev. 3: MUST to SHOULD. | A ladder nobody exercises drifts: the harness found `OTEL_LOGS_EXPORTER=none` honoured by ocx and ignored by grim ([consent] §2.10). One internal finding, no external source, hence SHOULD; TEL-USE-03 (MUST) still requires every rung to hold. | Checks TEL-USE-14: every off-source name occurs in the matrix test file (`$MATRIX`); prints the missing ones. Deleting one gate branch turns the suite red. | SHOULD |

### Identity, payload and privacy (`TEL-PRIV`)

| ID | Rule | Rationale | Verification | Sev |
|---|---|---|---|---|
| TEL-PRIV-01 | Send no identifier unless a written question (installs, retention) needs one. Prefer aggregate counters, which need none. | Go answers adoption questions with counters and "no user IDs, machine IDs, or any other kind of ID" ([design](https://research.swtch.com/telemetry-design)). Argued, not measured, for small tools. | Manual: the payload schema has no `*.installation.id`, or it links the recorded question. | CONSIDER |
| TEL-PRIV-02 | Make the only stable id a random 128-bit value from the OS CSPRNG (UUID v4). Never derive it from hardware, machine-id, user, repository or path. | Argued from reset and linkability, not from a regulator text: a derived id survives deletion of the id file, so opt-out (TEL-PRIV-05) cannot reset it, and the same source yields the same value in other products ([ident] §1). Exemplars differ (Go sends no id; dotnet hashes a MAC address). Kept MUST as a program decision. Rev. 3: rationale reworded. | Checks TEL-PRIV-02 prints nothing; its control line (`uuid` in the same files) must print the id module. | MUST |
| TEL-PRIV-03 | Create the id file only on an armed run that has a destination. Create it no-clobber (temp file then `link` or rename-noreplace, or `O_EXCL`/`create_new`). Keep it in the platform state directory or under the tool's `*_HOME`, never a cache directory. | Consent precedes identity (TEL-USE-01). Parallel CI first runs fork the id. Cache wipes re-register the installation ([ident] §2). | Runtime: unarmed run, and armed run with no endpoint, in a fresh temp home: the telemetry directory does not exist. Static anchor: Checks TEL-PRIV-03 must print the creation call (2026-12-04: ocx `identity.rs:139` `persist_temp_file_noclobber`; grim 0 hits, its id is written by `atomic_write`, no-clobber not shown). | MUST |
| TEL-PRIV-04 | When reading the id, refuse a symlink, a non-regular file, an oversize file or a malformed value. If the id cannot be read or created, omit the attribute. Never send `""`, `"<unknown>"`, `"unknown"` or `"null"`. | A placeholder pools every failing machine into one fake device (gh, [ident] §2). | Checks TEL-PRIV-04 prints nothing (telemetry paths, docs excluded). Unit tests with a symlink and a 1 MiB file assert no id. | MUST |
| TEL-PRIV-05 | Opting out deletes the id and the salt. The telemetry page names the file and says that deleting it resets the id. | The id is pseudonymous personal data ([GDPR Art. 4](https://gdpr-info.eu/art-4-gdpr/)); Art. 17(1)(b) erasure on consent withdrawal ([crash] §1.12). | Runtime: run the opt-out command, then check that the file is gone. Checks TEL-PRIV-05: the page's reset or delete lines name the path. | SHOULD |
| TEL-PRIV-06 | Hash only as `H(salt, value)` (salt concatenated before the value) with a random per-installation salt that is never serialised. If the salt cannot be loaded, use a fresh salt per call or drop the field. Never hash a low-entropy value unsalted. Never treat base64, hex or URL-encoding as anonymisation. | Unsalted hashes of small domains "are reversible in practice" ([OTel](https://opentelemetry.io/docs/security/handling-sensitive-data/)). | Checks TEL-PRIV-06 (locator, docs and workflow YAML excluded): review each hash call for the stored salt; digest-string test fixtures pass. A test with an unreadable salt asserts two hashes of one input differ. | MUST |
| TEL-PRIV-07 | Define exported attribute keys as an allow-list in one checked-in constants module, with literal keys and closed-set or bounded values. Never export free text in usage telemetry. Use a redactor only for text that stays local and for URL values an operator's own traces must carry. | Measured: blocklist config A leaked 7 of 7 canaries, allow-list B 0 of 5 ([ident] §8). Resolves CS-OBS-20 versus OBS-22, PY-OBS-06 and SW-SEC-14 by channel. | A unit test enumerates payload keys against the documented table. Checks TEL-PRIV-07 prints nothing. | MUST |
| TEL-PRIV-08 | Where usage data passes a shared Collector or vendor gateway, enforce the allow-list again at the first hop (`redaction` processor, `allow_all_keys: false`, explicit `allowed_keys`). | Defence in depth. The processor fails closed for attributes; alpha for logs and metrics, beta for traces, as of 2026-12. | Checks TEL-PRIV-08 prints nothing; its control lists the Collector configs with a `redaction` processor. An empty control means the repository holds no such config and the rule is checked where the Collector config lives. | SHOULD |
| TEL-PRIV-09 | Never collect, and publish as a "never collected" list that matches the schema: argv and flag values; environment-variable values; cwd, paths, home, user name or uid; `host.name`, `host.ip`, `host.mac`, `host.id`, CPU model or speed, exact memory, kernel or libc strings; git remote, branch, author or commit; credentials, headers, URL userinfo or query; private registry, repository or package names; error and panic text. A listed field ships only behind its own documented switch, and then salted when private. | These fields identify a person or customer, or fingerprint a device. Semconv: `command_args` "SHOULD NOT be collected by default"; `host.name` may be the FQDN (as of 2026-12). | Checks TEL-PRIV-09 (code and JSON, docs and tests excluded) prints nothing. On 2026-12-04 it prints ocx `keys.rs:11` (`HOST_NAME`) and the `record/environment.rs` probes (execution records, not usage; reviewed separately). | MUST |
| TEL-PRIV-10 | List SDK resource detectors explicitly. Never enable "all" detectors or merge an unfiltered `Resource.detect()`/`Resource::default()` into a usage payload. | Python's process detector adds `process.owner` and `process.executable.path` ([ident] §6). | Checks TEL-PRIV-10 prints nothing; its locator lists the detector setup sites to read (empty in ocx and grim: both hand-build the resource). | SHOULD |
| TEL-PRIV-11 | Run a canary harness in CI for every CLI that carries telemetry. Plant unique canaries in argv, env, the cwd name, URL userinfo and query, `*_PROXY`, the git remote and the crash path. Export to a Collector `debug` plus `file` exporter. Fail on any canary byte or an empty capture. Keep a leaky positive control. Rev. 3: MUST to SHOULD. | Reading code cannot prove a leak is absent ([ident] §7). The harness design is this program's own; no external source requires it, hence SHOULD. TEL-PRIV-07 and -09 (MUST) carry the requirement it tests. | Checks TEL-PRIV-11 lists workflows that name both telemetry and a canary (empty in ocx and grim on 2026-12-04). Removing one field filter turns the job red. | SHOULD |
| TEL-PRIV-12 | Keep remote crash reporting off with zero network calls unless its own consent switch is on. Usage consent never implies it, and every TEL-USE-03 off source and the usage opt-out override it. Send a fixed schema only: error type, own-code frames with remapped paths, version, os, arch, run id (`service.instance.id`, TEL-ATTR-03). Never send the message, arguments, environment, breadcrumbs, locals or log tail. Build per TEL-CRASH-01. Rev. 2: run id named, build step routed. | Crash text is the highest-risk payload. VS Code ships a separate `crash` level ([docs](https://code.visualstudio.com/docs/configure/telemetry)). EDPB para. 33 covers any proactive upload. Revises OBS-13. | Checks TEL-PRIV-12 locates SDK init sites; reading that each is guarded by the crash-consent read is manual. Decisive, runtime: usage on, crash off, fresh `HOME`, forced panic: 0 connects. Crash canary test (canaries in argv, env and the panic message) finds none in the payload. | MUST |
| TEL-PRIV-13 | Keep the run (invocation) id a separate random value per process (TEL-ATTR-03 `service.instance.id`), never derived from the installation id. Sample on a hash of the run id, record `sample_rate` in the payload, and never sample crash reports or sample by installation id. Rev. 2: the attribute is settled by TEL-ATTR-03, and the same value is the record's dedup key (TEL-RUN-12). | A derived run id links every run back to an installation. Sampling by run id keeps whole invocations in or out ([telemetry.go](https://raw.githubusercontent.com/cli/cli/trunk/internal/telemetry/telemetry.go) L161-166). | Checks TEL-PRIV-13 (locator) lists where each id is minted; manual: neither is computed from the other, and the sampling function's input is the run id. The schema has `sample_rate`. | SHOULD |
| TEL-PRIV-14 | In CI, send no installation id and create no id file. Tag `ci`, and count CI usage by pipeline run id. Rev. 2: where the record carries `cicd.pipeline.run.id`, TEL-CORR-11 (MUST) makes dropping the id mandatory; this row covers the remaining CI records. | Ephemeral runners make installs equal runs; a persistent id next to a public run id links the installation to a GitHub actor ([corr] TEL-CORR-11). | Runtime check only: Checks TEL-PRIV-14 (armed, `CI=true`, fresh temp home) leaves no state file, and the `log` payload has no id attribute. | SHOULD |
| TEL-PRIV-15 | Make the receiving collector drop the client address (`client.address`, `net.peer.*`, source IP in access logs) before storage. State IP handling on the telemetry page, and state it when geography is derived from the IP before it is dropped. Rev. 2: geography disclosure added. | IP is personal data (Breyer, "legal means"); EDPB para. 55. Go "does not record it with the report"; Sentry still derives geography with IP storage off ([crash] §1.11). | Checks TEL-PRIV-15: the collector config deletes `client.address` (run where that config lives), and the page has an "IP address" line, with geography if derived. | SHOULD |
| TEL-PRIV-16 | Never describe a payload that carries an installation id, a run id or any per-device value as "anonymous" or "anonymised": in docs, help text, changelogs, prompts and config descriptions. Say "pseudonymous" or describe the fields. | Recital 30: persons "may be associated with online identifiers provided by their devices, applications, tools and protocols". Whoever runs the collector holds the id with the source IP, so for them the id is personal data (Breyer). The MUST rests on that pairing: the id alone, held by a recipient with no IP or other linkable data, may not be personal data for that recipient (EDPS v SRB, paras. UNVERIFIED, read through commentary). A tool cannot know who receives its records, so its docs never say "anonymous". Rev. 3: SRB no longer cited as support. | Checks TEL-PRIV-16: with an id in the schema it prints nothing. On 2026-12-04: grim 4 hits, ocx 0. | MUST |

### Crash reporting (`TEL-CRASH`)

TEL-PRIV-12 sets consent and payload. These rows add the build and SDK specifics.

| ID | Rule | Rationale | Verification | Sev |
|---|---|---|---|---|
| TEL-CRASH-01 | Build every release binary with `--remap-path-prefix` for the workspace, `$CARGO_HOME` and the toolchain directory (`RUSTFLAGS="--remap-path-prefix=$PWD=/src --remap-path-prefix=$HOME/.cargo=/cargo --remap-path-prefix=$HOME/.rustup=/rustup"`). Do not use Cargo `trim-paths` on stable (unstable as of 2026-12). Stripping (`-C strip=symbols`) is optional and not a privacy control: a stripped build that reports frames sends addresses plus a build id and keeps the symbol file per release. | Measured on rustc 1.100.1: a plain build carries the builder's home path once and prints it in the panic line; remapped and stripped builds carry it 0 times ([crash] §1.1, `scratch/crash-and-law/panic-paths.out`). Registry dependencies build from `~/.cargo/registry`, so the workspace prefix alone is not enough. | Decisive, on the release binary built by the release job: Checks TEL-CRASH-01 (release) prints 0. Locator: Checks TEL-CRASH-01 (static) lists remap, trim-paths and strip settings in build scripts, manifests, workflows and `.bazelrc`; read whether each remap hit is on the release build path. Any `trim-paths` hit fails on a stable build. | MUST |
| TEL-CRASH-02 | If a Sentry (or Sentry-compatible) SDK is used, set `server_name` to a constant, set `max_breadcrumbs` to 0, set the SDK's data-collection option explicitly with every category off (JS `dataCollection`, Python 3.x `data_collection`, local variables via `data_collection.stack_frame_variables=False`), and on SDKs that predate that option also keep `sendDefaultPii`/`send_default_pii` false; replace the event in `before_send` with a newly built fixed-schema event. Pin the SDK version and re-read its data-collection defaults on every major upgrade. Rev. 3: version-qualified. | JS `dataCollection` (since 10.57.0) defaults `userInfo`, `cookies`, `httpHeaders`, `httpBodies`, `stackFrameVariables` on; "In version 10 of the SDK, the defaults below apply only when you set the dataCollection option. Without it, the deprecated sendDefaultPii option controls data collection. Starting with version 11, the defaults always apply." So `send_default_pii=False` alone is insufficient on JS v11 and on v10 with `dataCollection` set. Python: `include_local_variables` is "Only available in SDK versions prior to 3.0. Use the stack_frame_variables setting of data_collection instead"; Python sets `server_name = socket.gethostname()` when unset (both re-read 2026-12-04). | Checks TEL-CRASH-02: each init block contains `server_name`, `before_send` (or the SDK's equivalent) and the data-collection option. The lockfile pins the SDK; the option keys match the pinned version's options page. | MUST |
| TEL-CRASH-03 | When no written crash-rate question needs a backend, write the crash report to a local file, print its path on stderr, and send nothing (rustc ICE file, human-panic). The file holds the TEL-PRIV-12 fields plus what the user already saw on stderr, never environment values or credentials, and the message says "review before attaching". | No upload means no consent, no collector and no retention duty. rustc and human-panic "do not perform any automated error collection" ([crash] §1.5). Argued, not measured, as the better default. | Runtime check only. Forced panic under `strace -f -qq -e trace=connect`: 0 connects; stderr names a report path; the file contains no canary from the env. | CONSIDER |
| TEL-CRASH-04 | Never attach a minidump, core file or memory snapshot to an uploaded report by default. If one is ever needed, it sits behind its own switch and is processed and dropped server-side. | Minidumps carry thread stacks; Sentry native stores them off by default ([native data](https://docs.sentry.io/platforms/native/data-management/data-collected/)). | Checks TEL-CRASH-04 (code and manifests, docs and agent files excluded): every hit is reviewed for default-off upload. Empty in ocx and grim on 2026-12-04. | SHOULD |

Crash reports follow the runtime rules unchanged: interactive and offline means drop, no spool (TEL-RUN-13); any stored report holds the payload only, never headers or tokens (TEL-RUN-14).

### Governance and disclosure (`TEL-GOV`)

| ID | Rule | Rationale | Verification | Sev |
|---|---|---|---|---|
| TEL-GOV-01 | Publish one telemetry page per tool (the template below) with: (1) exact field table, generated from or CI-checked against the attribute constants module; (2) purpose per field; (3) the never-collected list (TEL-PRIV-09); (4) who runs the collector, retention and recipient, or "no default endpoint" (TEL-GOV-02); (5) IP handling (TEL-PRIV-15); (6) every off switch, including `DO_NOT_TRACK` and the managed key; (7) inspect mode (TEL-USE-09); (8) id file path and reset (TEL-PRIV-05); (9) crash reporting and its own switch, or "no crash reporting"; (10) update checks and installers (TEL-USE-12, -13); (11) page version, schema version and date; (12) contact; (13) a legal-basis paragraph naming jurisdiction and date and saying "not legal advice"; (14) "not sold, not shared". Items 1-6 and 14 are MUST; items 7-13 are SHOULD. Rev. 3: severity split. | Items 1-6: consent needs "clear and comprehensive information" (Art. 5(3), quoted) about what is sent, why, to whom, and how to refuse. Item 14: CCPA, GPC "must be honored" for sale or sharing (AG page, quoted). Items 7-13 rest on exemplar practice: Homebrew, Next.js, dotnet and Go each publish most of these items ([crash] §1.14), hence SHOULD. An unchecked field table drifts from the code. | Checks TEL-GOV-01: the locator sets `$PAGE`; the per-item loop prints every item with 0 hits (prints nothing when complete). Pending: a CI test comparing the page's field rows with the constants module. | MUST (1-6, 14); SHOULD (7-13) |
| TEL-GOV-02 | Name the controller on the page. With no compiled-in endpoint, say "no default endpoint; the collector's operator decides retention and is responsible for the data". With a default or maintainer-run endpoint, before it ships: publish operator, region and retention; enforce retention with a deletion job; keep a GDPR Art. 30 record; sign an Art. 28(3) agreement with any processor; prefer an EU-hosted or self-hosted collector, and with a US vendor record DPF certification or SCCs. | Legal duties attach to whoever runs the collector. Art. 30's small-organisation exemption is lost when processing is "not occasional", and continuous telemetry is not occasional. DPF survived T-553/23 (2025-09-03); appeal C-703/25 P is pending (OJ C/2025/6610) ([crash] §1.12-1.13). Retention numbers are policy, not statute (Homebrew: 365 days). | Checks TEL-GOV-02 (locator: default-endpoint constants and collector-looking URLs in code, `tests/` trees excluded): review each hit outside `#[cfg(test)]` modules. No production hit, and the page says "no default endpoint"; or a hit, and the page has operator, region and retention lines and the governance doc links the Art. 30 record. | SHOULD |
| TEL-GOV-03 | Carry a `schema_version` in the payload, on the page and in any stored interactive consent record. Any change to fields, purpose, recipient or retention bumps it and updates the page in the same change. A stored interactive consent with an older version stops sending and prints one notice until re-confirmed. Env-variable and config arming are standing operator instructions: they are not paused, and the changelog entry is their notice. | Information is owed at collection (GDPR Art. 13; EDPS v SRB para. 102 per the dive, UNVERIFIED in rev. 3). dotnet lists fields per SDK version ([.NET docs](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry)). A "keys can be renamed in any minor release" policy defeats any consent the user gave. | Static anchor: Checks TEL-GOV-03 must print a `schema_version` in the telemetry code (ocx and grim: none for usage records on 2026-12-04). Pending: a CI test recording a hash of the constants module next to the page's schema version, failing on a change without a bump. Unit test: stored consent version < compiled version gives 0 connects and one notice. | SHOULD |
| TEL-GOV-04 | Provide a machine-wide or managed config key and document the org-wide environment off switch (`DO_NOT_TRACK=1` or `TOOL_TELEMETRY=off`; never `OTEL_SDK_DISABLED=1`, per TEL-CFG-04). A managed or system source may always disarm. It may arm only toward an operator-named destination, never toward a maintainer default endpoint, and every user-side off source in TEL-USE-03 still wins over it. | VS Code's `TelemetryLevel` policy (since 1.99) lowers the level fleet-wide and covers first-party and participating extensions ([enterprise](https://code.visualstudio.com/docs/enterprise/telemetry), spot-check corrected). The dive's "lower-only" rule fits a vendor collector; an operator arming its own fleet to its own collector is the operator's processing, as ocx's managed config does. Employee-monitoring law (GDPR Art. 88) is unread: UNVERIFIED. | Runtime check only. Matrix rows: managed off plus user `TOOL_TELEMETRY=1` gives 0 connects; managed on plus user `DO_NOT_TRACK=1` gives 0 connects; managed on with no operator endpoint gives 0 connects. | SHOULD |
| TEL-GOV-05 | When a maintainer-run collector exists, make deletion answerable by id: `tool telemetry id` prints the id, the page names where to send it, and the operator deletes rows by id within the published period. Opting out also deletes the local file (TEL-PRIV-05). | Art. 11(2): without "additional information enabling his or her identification" the controller cannot act on Arts. 15-20; the id is that information. Art. 17(1)(b) gives erasure on consent withdrawal. | Runtime check only. Integration test: write a row for id X, run the documented deletion, the store returns 0 rows for X. | SHOULD |
| TEL-GOV-06 | Publish the collected-field config in a reviewed public file, and publish aggregates (or raw reports where feasible). | Go uploads only counters named in its public config and publishes daily raw reports; Homebrew and dotnet publish aggregates ([crash] §1.16). Argued as best practice, not required. | Manual: the page links the config file and the published data; the config file's history shows reviewed changes. | CONSIDER |

### Checks

Run each block with bash from the repository root (`git ls-files` prints paths relative to the current directory). Every `grep` carries `-I -s`, so gitlinks (ocx `external/*`) and binaries add no noise and no `xargs` exit 123. Pathspec arrays keep research notes, agent files, docs and tests out of code checks. Pipes and alternations are plain shell and ERE; nothing here is a table escape. A *locator* lists sites a reviewer must read; an *anchor* must print something; "prints nothing" checks start with the control line, which proves the pathspecs see the telemetry code. Lines with `<...>` placeholders are runtime checks and need a built tool.

```bash
X=(':!.agents' ':!.claude' ':!docs' ':!*.md' ':!*.mdx')
SRC=('*.rs' '*.go' '*.py' '*.ts' '*.js' '*.cs')
T=(':!*/tests/*' ':!tests/*' ':!test/*' ':!*_test.*' ':!*test_*')
DOCS=('*.md' '*.mdx' ':!.agents' ':!.claude')

# Control: the scoped checks below are vacuous if this lists nothing.
git ls-files -- '*telemetry*' "${X[@]}"

# TEL-USE-01 (runtime): fresh HOME, no variables. Both commands print nothing.
H=$(mktemp -d); touch "$H/marker"
env -i PATH="$PATH" HOME="$H" strace -f -qq -e trace=connect -o "$H/c.txt" <tool> <cmd>
grep -E 'sin6?_port=htons\(' "$H/c.txt" | grep -v -E 'htons\(53\)|127\.0\.0\.|"::1"'
find "$H" -type f -newer "$H/marker" ! -name marker ! -name c.txt

# TEL-USE-02 (locator): the telemetry page(s), then their decision lines.
git ls-files -z -- "${DOCS[@]}" | xargs -0 -r grep -lIsi --null 'never collected' \
  | xargs -0 -r grep -nIsiE -e 'decision' -e 'opt-out default' -e 'jurisdiction'

# TEL-USE-04 (runtime): prints 1, then 0.
env -i PATH="$PATH" HOME="$H" TOOL_TELEMETRY=garbage <tool> <cmd> 2> "$H/err.txt"
grep -c TOOL_TELEMETRY "$H/err.txt"; grep -c garbage "$H/err.txt"

# TEL-USE-05 (locator): files that read DO_NOT_TRACK; expect the parser module and the declaration.
git ls-files -z -- "${SRC[@]}" "${X[@]}" "${T[@]}" | xargs -0 -r grep -lIs 'DO_NOT_TRACK'

# TEL-USE-06 (locator): the read must be in the gate module.
git ls-files -z -- "${SRC[@]}" "${X[@]}" "${T[@]}" | xargs -0 -r grep -nIs 'OTEL_SDK_DISABLED'

# TEL-USE-10 (locator): read each hit for a value copy into an attribute.
git ls-files -z -- "${SRC[@]}" "${X[@]}" "${T[@]}" | xargs -0 -r grep -nIsE \
  -e 'CLAUDECODE' -e 'CURSOR_EDITOR' -e 'GEMINI_CLI' -e 'GITHUB_COPILOT_CLI_MODE' -e 'GITLAB_CI' -e 'TF_BUILD'

# TEL-USE-11 (locator): env_clear sites must re-add the off variables; an env_remove hit is a finding.
git ls-files -z -- "${SRC[@]}" "${X[@]}" "${T[@]}" | xargs -0 -r grep -nIsE \
  -e 'env_clear\(' -e 'env_remove\("?(DO_NOT_TRACK|[A-Z]+_TELEMETRY)' -e '(^|[^A-Za-z_])env=\{\}'

# TEL-USE-12 (locator): run from the root of the repository that holds the installers.
git ls-files -z -- '*.sh' '*.ps1' '*.psm1' ':!*lock*' | xargs -0 -r grep -lIsi -e telemetry -e analytics -e DO_NOT_TRACK

# TEL-USE-13 and TEL-GOV-01: set PAGE to the tool's telemetry page from this locator.
git ls-files -z -- "${DOCS[@]}" | xargs -0 -r grep -lIsi 'never collected'
PAGE=<path from the locator>
grep -niE -e 'update check' "$PAGE"

# TEL-USE-14: prints each off source missing from the matrix test file (prints nothing when complete).
# TOOL_TELEMETRY stands for the tool's own variable (OCX_TELEMETRY, GRIM_TELEMETRY) here and in TEL-USE-04.
MATRIX=<matrix test file>
for s in DO_NOT_TRACK OTEL_SDK_DISABLED OTEL_LOGS_EXPORTER TOOL_TELEMETRY offline; do
  grep -qF -e "$s" "$MATRIX" || echo "missing: $s"; done

# TEL-PRIV-02: prints nothing. Control: the second command prints the id module.
git ls-files -z -- '*telemetry*' "${X[@]}" | xargs -0 -r grep -nIsE -e 'machine[-_]?id' -e 'MachineId' \
  -e 'getmac' -e 'GetMACAddress' -e 'uuid\.getnode' -e 'ProtectedID' -e 'node-machine-id'
git ls-files -z -- '*telemetry*' "${X[@]}" | xargs -0 -r grep -lIsi 'uuid'

# TEL-PRIV-03 (anchor): must print the no-clobber creation call.
git ls-files -z -- '*telemetry*' "${X[@]}" | xargs -0 -r grep -nIsE \
  -e 'create_new' -e 'O_EXCL' -e 'noclobber' -e 'RENAME_NOREPLACE' -e 'os\.Link'

# TEL-PRIV-04: prints nothing. [|][|] is a literal "||".
git ls-files -z -- '*telemetry*' "${X[@]}" | xargs -0 -r grep -nIsE \
  -e '"<unknown>"' -e 'unwrap_or\("unknown' -e '[|][|] *"unknown"' -e 'or "unknown"'

# TEL-PRIV-05: the page's reset or delete lines name the id path.
grep -niE -e 'reset' -e 'delete' "$PAGE"

# TEL-PRIV-06 (locator): each hash call must take the stored salt.
git ls-files -z -- '*telemetry*' "${X[@]}" ':!*.yml' ':!*.yaml' | xargs -0 -r grep -nIsiE \
  -e 'sha-?(1|256|512)' -e 'md5' -e 'blake' -e 'createHash' -e 'base64' -e 'b64encode' -e 'btoa'

# TEL-PRIV-07: prints nothing.
git ls-files -z -- '*telemetry*' "${X[@]}" ':!*.yml' ':!*.yaml' | xargs -0 -r grep -nIsE \
  -e 'record_exception' -e 'recordException' -e 'AddException' -e 'set_status\(.*format!'

# TEL-PRIV-08: prints nothing. Control: Collector configs with a redaction processor (empty: rule checked elsewhere).
git ls-files -z -- '*.yaml' '*.yml' "${X[@]}" | xargs -0 -r grep -nIsE 'allow_all_keys: *true'
git ls-files -z -- '*.yaml' '*.yml' "${X[@]}" | xargs -0 -r grep -lIs 'redaction'

# TEL-PRIV-09: prints nothing.
git ls-files -z -- "${SRC[@]}" '*.json' "${X[@]}" "${T[@]}" | xargs -0 -r grep -nIsE \
  -e 'process\.(command_line|command_args|executable\.path|working_directory|owner|environment_variable)' \
  -e 'host\.(name|ip|mac|id)([^a-z_.]|$)' -e 'host\.cpu\.model' -e 'cpuModel' -e 'memoryInMb'

# TEL-PRIV-10: prints nothing; then the detector setup sites to read.
git ls-files -z -- "${SRC[@]}" "${X[@]}" | xargs -0 -r grep -nIsE 'OTEL_EXPERIMENTAL_RESOURCE_DETECTORS.{0,4}(all|\*)'
git ls-files -z -- "${SRC[@]}" "${X[@]}" "${T[@]}" | xargs -0 -r grep -nIsE \
  -e 'OTEL_EXPERIMENTAL_RESOURCE_DETECTORS' -e 'Resource::default\(' -e 'Resource\.detect' -e 'detectResources'

# TEL-PRIV-11: workflows naming both telemetry and a canary; must print the harness job.
git ls-files -z -- '.github/workflows/*' | xargs -0 -r grep -lIsi --null 'telemetry' | xargs -0 -r grep -lIsi 'canary'

# TEL-PRIV-12 and TEL-CRASH-02 (locator): SDK init blocks; read each for the consent guard and the overrides.
git ls-files -z -- "${SRC[@]}" "${X[@]}" | xargs -0 -r grep -nIs -A12 \
  -e 'sentry::init' -e 'sentry_sdk\.init' -e 'Sentry\.init' -e 'SentrySdk\.Init'

# TEL-PRIV-13 (locator): where each id is minted.
git ls-files -z -- '*telemetry*' "${X[@]}" "${T[@]}" | xargs -0 -r grep -nIsE -e 'instance[._]id' -e 'installation[._]id'

# TEL-PRIV-14 (runtime): armed, CI=true, fresh home; prints nothing.
env -i PATH="$PATH" HOME="$H" CI=true <arm-env> <tool> <cmd>
find "$H" -type f -newer "$H/marker" ! -name marker ! -name '*.txt'

# TEL-PRIV-15: in the repository that holds the Collector config, then the page.
git ls-files -z -- '*.yaml' '*.yml' | xargs -0 -r grep -nIs 'client\.address'
grep -niE -e 'IP address' "$PAGE"

# TEL-PRIV-16: prints nothing when the schema carries an id.
git ls-files -z -- '*.md' '*.mdx' '*.rs' '*.py' '*.ts' ':!.agents' ':!.claude' \
  | xargs -0 -r grep -nIsiE 'anonym(ous|i[sz]ed?) +(usage|telemetry|analytics|data|statistics)'

# TEL-CRASH-01 (static locator): read whether each remap hit is on the release build path.
git ls-files -z -- '*.rs' '*.toml' '*.yml' '*.yaml' '*.bazelrc' 'Justfile' '*.sh' ':!.agents' ':!.claude' \
  | xargs -0 -r grep -nIsE -e 'remap-path-prefix' -e 'trim-paths' -e '-C ?strip' -e '^strip *='
# TEL-CRASH-01 (release, decisive): in the release job, on the built binary; prints 0.
grep -acF -e "$HOME" -e "$PWD" <bin>

# TEL-CRASH-04: every hit is reviewed for default-off upload.
git ls-files -z -- "${SRC[@]}" '*.toml' "${X[@]}" | xargs -0 -r grep -nIsE \
  -e 'crashpad' -e 'breakpad' -e 'minidump' -e 'core_?dump'

# TEL-GOV-01: prints each page item with 0 hits (prints nothing when complete).
for p in 'never collected' 'retention' 'IP address' 'DO_NOT_TRACK' 'reset' 'crash' 'update check' \
         'schema.version' 'contact' 'not legal advice' 'not sold'; do
  printf '%s: %s\n' "$p" "$(grep -ciE -e "$p" "$PAGE")"; done | grep -E ': 0$'

# TEL-GOV-02 (locator): reserved test hosts dropped; review each remaining hit outside #[cfg(test)] modules.
git ls-files -z -- "${SRC[@]}" "${X[@]}" "${T[@]}" | xargs -0 -r grep -nIsE \
  -e 'DEFAULT_(OTLP_)?ENDPOINT' -e 'https?://[^" ]*(otel|ingest|telemetry|collector)[^" ]*' \
  | grep -v -E '\.(example|test|invalid|internal)([:/"]|$)|localhost|127\.0\.0\.1|\[::1\]'

# TEL-GOV-03 (anchor): must print the usage schema version.
git ls-files -z -- '*telemetry*' "${X[@]}" | xargs -0 -r grep -nIsiE -e 'schema[._]?version' -e 'schema_url'

# AI failure mode 9: each prints nothing.
git ls-files -z -- "${DOCS[@]}" | xargs -0 -r grep -nIsE '2/2023.{0,80}[Dd]raft|[Dd]raft.{0,80}2/2023'
git ls-files -z -- "${DOCS[@]}" | xargs -0 -r grep -nIsE 'Omnibus' | grep -viE 'proposal|not law'
git ls-files -z -- "${SRC[@]}" "${X[@]}" | xargs -0 -r grep -nIsE -e 'Sec-GPC' -e 'SEC_GPC'
```

Tested 2026-12-04 on ocx (`e0cf652d`) and grim (`72d3fce1`), static lines only. Control: lists the telemetry modules in both. TEL-PRIV-02, -04, -07, -08, -10, TEL-CRASH-04 and failure mode 9 print nothing in both. TEL-PRIV-03 prints ocx `identity.rs:139`, nothing in grim. TEL-PRIV-11 prints nothing in both. TEL-PRIV-16 prints 4 grim lines (`telemetry.md:3`, `configuration.md:1460`, `changelog.md:666`, `catalog/skills/grim-usage/references/registries.md:50`), 0 in ocx. TEL-PRIV-09 prints ocx `keys.rs:11` (`HOST_NAME`) plus the execution-record probes. TEL-CRASH-01 (static) prints ocx `.bazelrc:125`, `Cargo.toml:45,61`, `taskfiles/rust.taskfile.yml:581,608`, and grim `Cargo.toml:171,196`, `build/embed.rs:209` and its tests. TEL-GOV-01 loop: see the fleet table. TEL-GOV-03 prints only an ocx execution-record fixture (`app/telemetry.rs:581`), nothing for usage records. TEL-GOV-02 prints ocx `scripts/bep_to_otlp.py:1500-1501` (`otel.ocx.sh`, the CI trace collector's test) and nothing in grim; before the reserved-host filter it printed 57 ocx lines, all inline test fixtures. TEL-USE-11 prints 18 ocx lines, 13 outside comments (hermetic `env_clear` spawns, each to read) and 1 grim line.

### Liftable: TELEMETRY.md template

Fill in the brackets and keep each heading. Pick one variant of "Where it goes".
Never write "anonymous" when the field table has an id (TEL-PRIV-16).

```markdown
# Telemetry

Page version [n] | schema_version [n] | Updated [YYYY-MM-DD] | Contact [address]

Status: OFF by default. Nothing is sent, and no identifier or file is created,
until you turn it on. Crash reports have a separate switch, also off.

## What this is
[tool] can send usage records and, separately, crash reports, to answer:
[the written questions, e.g. "which commands fail most", "which platforms to support"].
They are not used for advertising or profiling, and are not sold or shared.

## Turn it on or off
- On: `[tool] telemetry enable` or `[TOOL]_TELEMETRY=on`, plus a collector endpoint.
- Off: `[tool] telemetry disable` or `[TOOL]_TELEMETRY=off`. Status: `[tool] telemetry status`.
- These always win over any "on": `DO_NOT_TRACK=1`, `OTEL_SDK_DISABLED=true`,
  `OTEL_LOGS_EXPORTER=none`, `--offline`. An unrecognised value of
  `[TOOL]_TELEMETRY` means off.
- Crash reports: `[tool] telemetry crash enable|disable` (default off). Usage
  consent never turns them on.
- Managed machines: key `[telemetry.enabled]` in `[system config path]`. It can
  always turn telemetry off. It can turn it on only toward your own collector,
  and a user's `DO_NOT_TRACK=1` still wins. Org-wide off: `DO_NOT_TRACK=1`.

## See exactly what would be sent
`[TOOL]_TELEMETRY=log [tool] <command>` prints the payload to stderr and sends nothing.

## Fields (generated from the schema; CI fails on a mismatch)
| Field | Example | Purpose |
|---|---|---|
| `service.version` | `1.4.2` | which versions are in use |
| `os.type`, `host.arch` | `linux`, `amd64` | which platforms to support |
| `[tool].command` | `install` | which commands are used |
| `[tool].exit.class` | `ok`, `usage`, `network`, `internal` | failure rates |
| `[tool].duration.bucket` | `1-10s` | performance |
| `[tool].ci` | `true` | CI versus interactive; no id is sent in CI |
| `service.instance.id` | random UUID per run | joins one run's records; never reused |
| `[tool].installation.id` | random UUID, file `[path]` | distinct installs; only because of [question link]; pseudonymous, not anonymous |

Crash report fields (separate switch): error type, own-code frames as
`module::function` with remapped paths, version, os, arch, run id.
Never: message text, arguments, environment, log tail, breadcrumbs, memory.

## Never collected
Arguments and flag values, environment values, paths and the working directory,
user and host names, IP address (see below), git remotes, branches and authors,
credentials and headers, private registry, repository and package names, error
and panic text, file contents.

## Other network calls
- Update check: `[endpoint]`, reveals IP, version and time, [frequency].
  Off: `[switch]`; `--offline` stops it.
- Installer: sends nothing unless `[TOOL]_TELEMETRY=on` is set when it runs.

## Where it goes and how long it stays
Variant A (no default endpoint): There is no default endpoint and no collector
run by the maintainers. Records go only to the collector you configure. Its
operator decides retention and is responsible for the data.

Variant B (maintainer collector): Collector run by [operator] in [region].
The client IP is dropped at ingress [and used for country lookup first].
Retention: [N] days, then deleted by a scheduled job. Processor: [name or none]
under a GDPR Art. 28 agreement. Aggregates: [URL].

## Your rights
Reset: `[tool] telemetry disable` deletes the id file `[path]`. Variant B only:
to delete server data, send your id (`[tool] telemetry id`) to [address]; we
delete it within [30] days. Without the id we cannot find your data (GDPR Art. 11).

## Changes
Any new field, purpose, recipient or retention change raises schema_version
and is listed in [changelog link]. If you enabled telemetry with
`[tool] telemetry enable`, sending pauses until you confirm again.

## Legal basis
EU and UK: consent (GDPR Art. 6(1)(a); ePrivacy Art. 5(3); UK PECR reg. 6).
Engineering statement, not legal advice. Reviewed [YYYY-MM-DD] by [name].
```

### Liftable: review checklist

Each item is yes or no. A "no" names the rule to fix.

1. No byte, no id file, no marker before arming; control row 0 connects (TEL-USE-01).
2. Any off source beats any on source, `OTEL_<SIGNAL>_EXPORTER=none` included; one matrix row per source plus a positive control (TEL-USE-03, -14).
3. `DO_NOT_TRACK` and the tool variable parse toward off; invalid values warn by name only (TEL-USE-04, -05).
4. `OTEL_*` alone never arms; CI and agent are tags only (TEL-USE-07, -10).
5. `log` mode prints the byte-exact payload and opens no socket (TEL-USE-09).
6. Id is UUID v4, created armed-with-destination only, no-clobber, never in CI, deleted on opt-out (TEL-PRIV-02, -03, -05, -14).
7. Usage record has no trace context; run id is `service.instance.id` and the dedup key (TEL-CORR-11, TEL-ATTR-03, TEL-RUN-12).
8. Attribute allow-list; never-collected list matches the schema (TEL-PRIV-07, -09); canary harness in CI (TEL-PRIV-11, SHOULD).
9. No doc calls an id-carrying payload "anonymous" (TEL-PRIV-16).
10. Crash upload behind its own switch; fixed schema; no message text; Sentry overrides in place; no minidump (TEL-PRIV-12, TEL-CRASH-02, -04).
11. Release build remaps three path prefixes; `strings` finds no build path (TEL-CRASH-01).
12. Telemetry page has items 1-6 and 14 (MUST) and 7-13 (SHOULD); field table CI-checked (TEL-GOV-01).
13. Page names the controller; with a maintainer collector: retention job, Art. 30 record, Art. 28 agreement, transfer basis, IP drop, deletion by id (TEL-GOV-02, -05, TEL-PRIV-15).
14. Field change bumps `schema_version` and the page in one change (TEL-GOV-03).
15. Managed switch disarms everywhere, arms only toward an operator destination, loses to user off (TEL-GOV-04).
16. Installer sends nothing unless armed; update check listed with its own switch (TEL-USE-12, -13).
17. Every legal statement names jurisdiction and date and says "not legal advice"; the Omnibus is "proposal, not law"; EDPB 2/2023 is cited as Version 2.0, never "draft" (MKT-MEAS-02).

### Wave-2 merge log

| Dive candidate | Disposition |
|---|---|
| TEL-CRASH-01 remap + strip | TEL-CRASH-01; strip demoted to optional (see conflict 2) |
| TEL-CRASH-02 separate consent | already TEL-PRIV-12 (MUST); verification extended |
| TEL-CRASH-03 fixed struct | already TEL-PRIV-12; canary test kept there |
| TEL-CRASH-04 Sentry config | TEL-CRASH-02 |
| TEL-CRASH-05 local file | TEL-CRASH-03 (CONSIDER: argued) |
| TEL-CRASH-06 minidump | TEL-CRASH-04 |
| TEL-LAW-01 personal data, not "anonymous" | TEL-PRIV-16 |
| TEL-LAW-02 opt-in in EU and UK; EDPB final | TEL-USE-01 rationale; "never draft" in checklist item 17 |
| TEL-LAW-03 dated legal statements | routed to MKT-MEAS-02; page item 13 of TEL-GOV-01 |
| TEL-LAW-04 drop IP, disclose geo | TEL-PRIV-15 amended |
| TEL-LAW-05 deletion by id | TEL-GOV-05 |
| TEL-LAW-06 Art. 28, 30, DPF | TEL-GOV-02 |
| TEL-LAW-07 no sale; GPC | TEL-GOV-01 item 14; GPC invention in failure class 9 |
| TEL-GOV-01 page | TEL-GOV-01 |
| TEL-GOV-02 schema_version and pause | TEL-GOV-03, pause limited to interactive consent (conflict 5) |
| TEL-GOV-03 lower-only switches | TEL-GOV-04, may arm toward operator destination (conflict 1) |
| TEL-GOV-04 installers, update check | TEL-USE-12 (raised to MUST), TEL-USE-13 (raised to SHOULD) |
| TEL-GOV-05 retention, delete on opt-out | TEL-GOV-02 and TEL-PRIV-05 |
| TEL-GOV-06 publish config and data | TEL-GOV-06 (CONSIDER) |

Dropped as duplicates or routed (revision 1, unchanged): survivorship caveat (route to `telemetry-analysis` and MKT-MEAS-14); `service.instance.id` mapping (now settled by TEL-ATTR-03).

### Dated facts

| Fact | Value | URL | Source date |
|---|---|---|---|
| `DO_NOT_TRACK` defined values | only `1` ("disable all tracking") | https://donottrack.sh/ | undated, fetched 2026-12-04 |
| Exemplar consent defaults | 7 of 10 opt-out, 3 opt-in (nx, angular, Go upload) | spot-check table above | HEADs 2026-12-02 to 12-04 |
| Exemplars honouring `DO_NOT_TRACK` | 3 of 10 (turborepo `1\|true` case-sensitive, gh `1\|true`, dagger `1`) | spot-check rows 4-6 | 2026-12-04 |
| gh default and ranking | `enabled` (opt-out since v2.91.0); `GH_TELEMETRY` > `DO_NOT_TRACK` > config; `log` mode | https://github.com/cli/cli/blob/9171e63/internal/telemetry/telemetry.go#L104-L131 | 2026-12-03 HEAD; changelog 2026-04-22 |
| dotnet opt-out values and default | `1`, `true`, `yes` (code); docs list `1` or `true` only; on by default only in Microsoft-built binaries | values: https://github.com/dotnet/sdk/blob/cb0e97e/src/Cli/Microsoft.DotNet.Cli.Utils/EnvironmentProvider.cs#L112-L133 ; default: https://github.com/dotnet/sdk/blob/cb0e97e/src/Common/CompileOptions.cs#L12-L17 ; docs: https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry | 2026-12-03 HEAD |
| .NET agent-detection variables | `CLAUDECODE`, `CURSOR_EDITOR`, `GEMINI_CLI`, `GITHUB_COPILOT_CLI_MODE` (.NET 10+) | https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry | ms.date 2026-10-01 |
| Go telemetry default mode | `local`; other modes `on`, `off` | https://github.com/golang/telemetry/blob/a64a06f/internal/telemetry/dir.go#L124-L130 (`return "local", ... // default`); https://go.dev/doc/telemetry | 2026-12-04 HEAD |
| Go telemetry opt-in date | design changed to opt-in, update note dated 2023-02-24 | https://research.swtch.com/telemetry-design | fetched 2026-12-04 |
| `OTEL_SDK_DISABLED` parsing | only case-insensitive `true` effective | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md | main, 2026-12-04 |
| ePrivacy 5(3) as amended | consent, except transmission or strictly necessary for an explicitly requested service | https://www.legislation.gov.uk/eudr/2009/136/article/2 | Directive 2009/136/EC |
| EDPB Guidelines 2/2023 status | v1.0 2023-11-14 (consultation); **v2.0 adopted 2024-10-07, final** | https://www.edpb.europa.eu/system/files/2024-10/edpb_guidelines_202302_technical_scope_art_53_eprivacydirective_v2_en_0.pdf | 2024-10-07 |
| EDPS v SRB | C-413/23 P, judgment 2025-09-04; text not re-read (empty body), paragraph numbers UNVERIFIED; commentary: pseudonymised data not automatically personal data for every recipient | https://eur-lex.europa.eu/case/EN/C_413_23_P | 2025-09-04 |
| UK PECR reg. 6 rewrite | DUAA 2025 s.112 commenced 2026-02-05 by S.I. 2026/82 reg. 2(w) (made 2026-01-29); Sch. A1 statistics exception; ICO guidance unread (403) | https://www.legislation.gov.uk/ukpga/2025/18/section/112 ; https://www.legislation.gov.uk/uksi/2026/82/regulation/2/made | re-read 2026-12-04 |
| Digital Omnibus | Council mandate 2026-10-21; no Parliament position found; proposal, not law | https://ppc.land/eu-council-agrees-4-month-cookie-re-ask-wait-for-digital-omnibus-talks/ (secondary) | 2026-10-25; re-searched 2026-12-04 |
| EU-US DPF | adopted 2023-07-10; T-553/23 dismissed 2025-09-03; appeal C-703/25 P filed 2025-10-31 | https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/eu-us-data-transfers_en ; appeal notice: https://eur-lex.europa.eu/eli/C/2025/6610/oj (body empty on re-fetch 2026-12-04) | 2025-10 |
| CCPA threshold | gross annual revenue over $25 million (indexed), or 100,000 residents | https://oag.ca.gov/privacy/ccpa | fetched 2026-12-04 |
| Sentry JS data defaults | `dataCollection` since 10.57.0; `userInfo`, `cookies`, `httpHeaders`, `httpBodies`, `urlQueryParams`, `databaseQueryData`, `stackFrameVariables` on, `frameContextLines` 5; `sendDefaultPii` deprecated; v10 applies them only when `dataCollection` is set (else `sendDefaultPii` rules), v11 always | https://docs.sentry.io/platforms/javascript/configuration/options/ | fetched 2026-12-04 |
| Sentry Python `server_name` | `socket.gethostname()` when unset | https://raw.githubusercontent.com/getsentry/sentry-python/master/sentry_sdk/client.py | master, 2026-12-04 |
| Sentry Python local variables | `include_local_variables` only before 3.0; 3.x uses `data_collection` `stack_frame_variables` | https://docs.sentry.io/platforms/python/configuration/options/ | fetched 2026-12-04 |
| Sentry Rust defaults | `send_default_pii` false; `server_name` unsent; `max_breadcrumbs` 100 | https://docs.sentry.io/platforms/rust/configuration/options/ | fetched 2026-12-04 |
| Sentry self-hosted | 4 cores, 16 GB RAM + 16 GB swap, FSL licence, beacon on unless `SENTRY_BEACON = False` | https://develop.sentry.dev/self-hosted/ | fetched 2026-12-04 |
| Cargo `trim-paths` | unstable, tracking cargo#12137 | https://doc.rust-lang.org/cargo/reference/unstable.html | fetched 2026-12-04 |
| VS Code telemetry policy | `TelemetryLevel` policy since 1.99; levels `all`, `error`, `crash`, `off`; covers first-party and participating extensions | https://code.visualstudio.com/docs/enterprise/telemetry | fetched 2026-12-04 |
| Homebrew retention | 365 days | https://docs.brew.sh/Analytics | fetched 2026-12-04 |
| Collector `redaction` processor | alpha logs and metrics, beta traces; fails closed for attributes | https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/redactionprocessor/README.md | 2026-12-04 (0.166.0) |
| Semconv stability, privacy keys | `process.*` RC, `host.*` Development | https://opentelemetry.io/docs/specs/semconv/registry/attributes/process/ | 2026-12-04 |

## Applied to the fleet

The fleet is read-only. Violations are findings for the owner. ocx rows are read from source at the local checkout (revision 1: `v0.6.8-72`; revision 2 rows at `e0cf652d`); installed `ocx 0.6.8` has no telemetry code, so ocx was never run. grim rows come from code plus the 16-row harness on `grim 0.16.0` (revision 1) and docs at `72d3fce1` (revision 2).

| Rule | ocx | grim | Evidence |
|---|---|---|---|
| TEL-USE-01 default off | satisfied | satisfied | `fleet-inventory.md:111`; `consent-and-optout.md:209` |
| TEL-USE-03 off wins | satisfied, exporter-`none` rung included (`gate.rs:160-171`) | **violated (rev. 2)**: reads no `OTEL_LOGS_EXPORTER` | [run] TEL-CFG-05 row; `fleet-inventory.md:153` |
| TEL-USE-04 invalid fails off | satisfied (warns) | satisfied (warning not checked) | `consent-and-optout.md:225-226` |
| TEL-USE-05 `DO_NOT_TRACK` parsing | **violated**: unrecognised value is "not an opt-out" | partial: `garbage` untested | `consent-and-optout.md:136`, `fleet-inventory.md:235` |
| TEL-USE-06, -07 | satisfied | satisfied | `fleet-inventory.md:111-112,132` |
| TEL-USE-08 disclosure at arming | new commitment | new commitment | none |
| TEL-USE-09 `log` state | **not met** | **not met** | `fleet-inventory.md:238` |
| TEL-USE-10, -11 | satisfied | satisfied | `fleet-inventory.md:119,156,180`; `invocation-chains.md:59,148,177` |
| TEL-USE-12 installers | satisfied for `www-setup` by the rev. 2 read: the only hit outside agent config was `site/pnpm-lock.yaml` (rev. 3 Checks TEL-USE-12 excludes lockfiles); `ocx` itself tracks no installer script | same installers | rev. 2 check; strace row not run |
| TEL-USE-13 update check | **violated**: default on, not on the telemetry pages (`grep -n update` on `website/src/content/docs/reference/telemetry.md` and `guides/telemetry.mdx`: 0 hits); `DO_NOT_TRACK` does not stop it | not audited | `fleet-inventory.md:116,138` |
| TEL-USE-14 off-source matrix | partial (13 gate unit tests, no zero-connection row) | **violated in-repo** | `fleet-inventory.md:206` |
| TEL-PRIV-01 id question | open | open | `fleet-inventory.md:180-181` |
| TEL-PRIV-02 random id | satisfied | satisfied | `identity-and-payload.md:74-75` |
| TEL-PRIV-03 id armed with destination | satisfied: "With no destination OCX sends nothing and writes no state" (`guides/telemetry.mdx:26`) | **violated per docs (rev. 2)**: "Arming writes the installation ID file. No request goes out until an endpoint names a collector." (`docs/src/content/docs/telemetry.md:10-11`) | rev. 2 read |
| TEL-PRIV-07 allow-list | satisfied by design, unverified at runtime | satisfied (harness PASS) | `fleet-inventory.md:174-176` |
| TEL-PRIV-09 never-collected | **violated**: `host.name`; full purl incl. private registries | partial: `GRIM_TELEMETRY_REPOSITORY=1` sends private repository URL unhashed | `fleet-inventory.md:180,207-209`; `identity-and-payload.md:173,223` |
| TEL-PRIV-11 canary harness in CI | **violated** | **violated** | `identity-and-payload.md:160-187` |
| TEL-PRIV-12 crash consent | satisfied vacuously (no crash reporter) | same (quiet panic hook only) | `fleet-inventory.md:35,121,191` |
| TEL-PRIV-13 run id | **violated**: no per-process id (TEL-ATTR-03) | **violated** | [schema] TEL-ATTR-03 row |
| TEL-PRIV-14 / TEL-CORR-11 no id in CI | **violated**: `cicd.pipeline.run.id` next to `sh.ocx.installation.id` | **violated per docs** | [corr] TEL-CORR-11 row; `fleet-inventory.md:180-181` |
| TEL-PRIV-15 collector drops IP | n/a: no maintainer collector (operator's duty) | n/a, same | TEL-GOV-02 |
| TEL-PRIV-16 no "anonymous" | satisfied: 0 telemetry hits in `website/` and `crates/ocx_telemetry` | **violated (rev. 2)**: "Opt-in anonymous usage telemetry" (`docs/src/content/docs/telemetry.md:3`), "Opt in to anonymous usage telemetry" (`configuration.md:1460`), "Send anonymous usage telemetry" (`changelog.md:666`), while sending `grim.installation.id` | Checks TEL-PRIV-16 (grim also `catalog/skills/grim-usage/references/registries.md:50`) |
| TEL-CRASH-01 path remap | **not met**: no remap of the workspace or `$CARGO_HOME` on the release path. Hits are strip settings (`.bazelrc:125` `-Cstrip=symbols`, `Cargo.toml:45,61` `strip = "symbols"`, not a privacy control) and one remap for the rustc source dir only (`taskfiles/rust.taskfile.yml:608`). Low impact today: releases build on CI runners, so the embedded path is the runner's | **partial**: the nested `grim-hook` launcher build remaps all three prefixes (`build/embed.rs:209`); the `grim` binary itself has no remap (none in workflows, `Cargo.toml` or `.cargo`); `Cargo.toml:171,196` strip only | rev. 3 Checks TEL-CRASH-01 (static); release `grep -ac` not run; new commitment before any crash upload |
| TEL-CRASH-02..04 | n/a (no crash reporter, no Sentry) | n/a | `fleet-inventory.md:35,121` |
| TEL-GOV-01 page contents | partial: fields, never collected, arming, never-send (`reference/telemetry.md:9-183`). Loop finds 0 hits for retention, IP address, crash, update check, schema version, contact, not legal advice, not sold; missing MUST items: 4 (retention or "no default endpoint"), 5 (IP), 14 (not sold) | partial: fields, never collected, id, audit (`telemetry.md:317-441`). Loop finds 0 hits for the same eight plus reset; missing MUST items: 5 (IP), 14 (not sold); item 4 is met by "no default endpoint" | rev. 3 Checks TEL-GOV-01 on `reference/telemetry.md` and `docs/src/content/docs/telemetry.md` |
| TEL-GOV-02 controller named | partial: "a collector you run" (`guides/telemetry.mdx:10`), no explicit "no default endpoint" sentence | satisfied: "There is no default endpoint and no maintainer-run collector" (`telemetry.md:13`) | rev. 2 read |
| TEL-GOV-03 schema version | **violated**: no `schema_version` or `schema_url` in `crates/ocx_telemetry` | **violated**: none in the telemetry sources, and the page says "Keys can be added or renamed in any minor release" (`telemetry.md:521-522`) | rev. 2 check |
| TEL-GOV-04 managed switch | satisfied: managed config arms only toward the operator's collector; opt-outs "still win over a lock" (`guides/telemetry.mdx:66-90`) | not audited (`GRIM_CONFIG` trust model, `telemetry.md:296-316`) | rev. 2 read |
| TEL-GOV-05 deletion by id | n/a until a maintainer collector exists | n/a | TEL-GOV-02 |

Catalog rows touched: OBS-13 is revised (TEL-PRIV-12 for consent and payload, TEL-CRASH-01 for the build). OBS-22 is kept for local text and URL values. CS-OBS-20 is the model for TEL-PRIV-07. The three `ux-cli` pointers in MKT-MEAS-01 (`skills/marketing-measurement/SKILL.md:90`, `references/collection.md:124`, `references/reporting.md:58`) are repointed to TEL-USE. MKT-MEAS-02 keeps the dated-law duty.

## AI-agent failure modes

Ranked by judgement from the three dives' agent-angle tables and the measured exemplar spread. No frequency measurement exists.

1. **Majority copy of consent design.** Opt-out because most tools do, own "on" over `DO_NOT_TRACK`, arming on `OTEL_EXPORTER_OTLP_ENDPOINT`, an installer that pings unless opted out (dotnet). Check: `optout_matrix.py` control, `TOOL=1 DO_NOT_TRACK=1`, endpoint-only and installer rows, each 0 connects (TEL-USE-01, -03, -07, -12).
2. **"Hashing anonymises" and derived ids.** `sha256(email)`, `uuid.getnode()`, base64 "obfuscation", a sent salt. Check: TEL-PRIV-02, -06 greps and the unreadable-salt test.
3. **Free text into exported telemetry.** `record_exception(err)`, raw `url.full`, `sys.argv`, "all detectors", a regex redactor. Check: TEL-PRIV-11 canary harness, TEL-PRIV-07, -09, -10 greps.
4. **Crash text and stale SDK beliefs.** `str(exception)` or `panic_info.to_string()` as the crash reason; `sentry_sdk.init(dsn, send_default_pii=False)` believed private under 2026 `dataCollection` defaults; hostname as `server_name`; `cargo-features = ["trim-paths"]` on stable; no remap. Mechanism: training data predates the SDK default change and the remap measurement. Check: crash canary test (TEL-PRIV-12), the TEL-CRASH-02 block grep, `strings <bin>` count (TEL-CRASH-01).
5. **Narrow literal parsing.** `DO_NOT_TRACK == "1"`, ignoring `OTEL_SDK_DISABLED` or `OTEL_LOGS_EXPORTER=none` because "the SDK handles it". Check: matrix rows `true`, `TRUE`, `yes`, `on`, `garbage`, exporter `none` (TEL-USE-03 to -06).
6. **Eager or placeholder state.** Id file at first run or at arming before a destination exists, racy writes, `unwrap_or("unknown")`, cache dir. Check: unarmed and armed-without-endpoint fresh-`HOME` runs leave no file (TEL-PRIV-03, -04).
7. **Debug or notice paths that send.** Check: `log` row and pty first run, 0 connects (TEL-USE-02, -09).
8. **Population pollution.** CI counted as installations, run id next to installation id, raw `CI` values, `env_clear` drops `DO_NOT_TRACK`. Check: `CI=true` fresh-home test (TEL-PRIV-14, TEL-CORR-11), child `env` test (TEL-USE-11).
9. **Legal overconfidence.** Calls a UUID payload "anonymous" and says GDPR does not apply; treats ePrivacy as cookies-and-websites only; cites EDPB 2/2023 as "draft"; reads UK Schedule A1 as a licence for default-on; states the Omnibus as law; invents a `Sec-GPC` environment variable; writes an undated "legal basis" paragraph. Mechanism: training-era snapshots and confident prose. Check: Checks TEL-PRIV-16 and the three failure-mode-9 lines (draft near "2/2023", Omnibus without "proposal", `Sec-GPC` in code), each printing nothing; checklist item 17.
10. **Governance drift.** Adds a field without updating the page or bumping `schema_version`; ships "keys can change in any minor release"; lets a managed key arm a vendor endpoint; forgets the update check. Check: TEL-GOV-01 field-table CI test, TEL-GOV-03 hash test, TEL-GOV-04 matrix rows, TEL-USE-13 page grep.

## Open questions

### Needs an owner decision

The fleet's opt-in default is **not** listed: TEL-USE-01 prescribes it.

1. **ocx `host.name`**: drop it from the default resource (TEL-PRIV-09); [schema] also retires it from the join (TEL-ATTR-03).
2. **ocx `sh.ocx.package` purl**: send it only for the public default registry, otherwise omit or salt-hash it.
3. **grim repository attribution**: `GRIM_TELEMETRY_REPOSITORY=1` sends private repository URL, owner and name in clear. Restrict it to public hosts or salt-hash it.
4. **ocx `DO_NOT_TRACK` with an unrecognised value**: change it to off plus a warning (TEL-USE-05).
5. **The installation id**: record the question it answers (TEL-PRIV-01); in CI, drop it in both tools (TEL-PRIV-14; mandatory for ocx under TEL-CORR-11).
6. **ocx update check**: disclose it on the telemetry page (TEL-USE-13), and decide whether `DO_NOT_TRACK` also stops it.
7. **grim "anonymous" wording** (rev. 2): replace in `telemetry.md:3`, `configuration.md:1460` and `changelog.md:666` (TEL-PRIV-16).
8. **grim id file before a destination** (rev. 2): create it only once an endpoint is named (TEL-PRIV-03).
9. **Field change control** (rev. 2): adopt `schema_version` in both tools and retire grim's "keys can be added or renamed in any minor release" for telemetry keys (TEL-GOV-03).
10. **Default endpoint** (rev. 2): confirm neither tool will ship a maintainer-run default collector. If one is planned, TEL-GOV-02, TEL-GOV-05 and TEL-PRIV-15 become pre-ship gates, and the fleet's CI collector `otel.ocx.sh` (`fleet-inventory.md:40`) is not that collector.
11. **Crash reporting** (rev. 2): either keep "no crash reporting" stated on both pages, or adopt the local-file model (TEL-CRASH-03) before any upload; add `--remap-path-prefix` for the workspace and `$CARGO_HOME` to both release builds either way (TEL-CRASH-01; grim already does it for `grim-hook` in `build/embed.rs`).

Closed since revision 1: `OTEL_LOGS_EXPORTER=none` divergence (TEL-CFG-05 decided: honour it; grim must add it). Gateway question for `otel.ocx.sh` is narrowed: it carries CI traces only, not user usage data, so TEL-PRIV-15 does not apply to it.

Cross-file follow-up (rev. 3, not an owner decision): [run] is stale against this file. Its Verdict 11, TEL-CFG-05 row and owner question 8 still say `TEL-USE-03` lacks the `OTEL_<SIGNAL>_EXPORTER=none` rung; TEL-USE-03 has listed it since rev. 2, so question 8 is closed. Its owner question 3 says the grim fix "closes usage owner question 5"; the matching item here is the TEL-USE-03 fleet row (grim violated), and usage question 5 is the installation id. The next pass on [run] edits those lines; this pass writes only this file.

### Deserves another research round

- **crash-and-law, UK**: the ICO's storage-and-access guidance on Schedule A1 para. 5 and whether a CLI is an "information society service" (ICO returned 403 twice).
- **crash-and-law, EU Omnibus**: Council register text and the Parliament position (only secondary sources found on 2026-12-04).
- **crash-and-law, workplace and children**: GDPR Art. 88 employee-monitoring rules for operator-armed fleets (affects TEL-GOV-04), Art. 8 and Recital 38.
- **crash-and-law, SDKs and symbols**: Sentry Python 3.x `data_collection` key list beyond `stack_frame_variables`, Debuginfod and Symbolicator flows, GlitchTip SDK and minidump compatibility, Deno's crash flow (404).
- **update-check-disclosure**: which exemplars disclose their update checks and under which switch (still UNVERIFIED).
- **identity-and-payload**: default resource detectors of the Go, JS, .NET and Java SDKs; an ocx canary and off-source run against a build that contains `ocx_telemetry`.
- **consent-and-optout**: whether turborepo sends during its notice run.
- **desktop-and-agent (wave 2)**: the VS Code extension forwards `GRIM_TELEMETRY` to every `grim` it spawns and ignores `isTelemetryEnabled` ([fleet] §5); needs `TEL-DESK`.

## Sub-artifacts

- [telemetry-usage/consent-and-optout.md](telemetry-usage/consent-and-optout.md): consent default, the opt-out ladder, `DO_NOT_TRACK` parsing, notice, inspect mode, CI and agent tags, installers, and the zero-connection harness (grim, 16 rows).
- [telemetry-usage/identity-and-payload.md](telemetry-usage/identity-and-payload.md): id creation and hashing, the never-collected list, allow-list versus redactor, the canary harness, Collector redaction, crash reports, sampling, CI pollution.
- [telemetry-usage/crash-and-law.md](telemetry-usage/crash-and-law.md): crash-report contents and path remapping (measured), Sentry 2026 defaults, exemplar crash flows, EU, UK and California legal frame, governance, the TELEMETRY.md template and checklist; ends with an independent spot-check.
- [telemetry-usage/scratch/consent-and-optout/](telemetry-usage/scratch/consent-and-optout/): `harness.py` and the grim results.
- [telemetry-usage/scratch/identity-and-payload/](telemetry-usage/scratch/identity-and-payload/): canary harness, redaction configs and results, panic path-remap experiment, fetched exemplar sources (untrusted, never executed).
- [telemetry-usage/scratch/crash-and-law/](telemetry-usage/scratch/crash-and-law/): `panic-paths.sh` and `panic-paths.out` (remap and strip measurement).

## Key sources

1. https://www.legislation.gov.uk/eudr/2009/136/article/2: ePrivacy Art. 5(3) as amended (consent for terminal storage and access).
2. https://www.edpb.europa.eu/system/files/2024-10/edpb_guidelines_202302_technical_scope_art_53_eprivacydirective_v2_en_0.pdf: EDPB Guidelines 2/2023 v2.0, paras. 33, 36, 55, 56, 60.
3. https://eur-lex.europa.eu/case/EN/C_413_23_P: EDPS v SRB, pseudonymised data and notice at collection (text not re-read; paragraph numbers UNVERIFIED).
4. https://www.linuxfoundation.org/legal/telemetry-data-policy: LF policy default ("should not collect"; consent before collection).
5. https://research.swtch.com/telemetry-design: Go's id-less counters, public config, sampling cap, IP not recorded, opt-in date.
6. https://donottrack.sh/: the `DO_NOT_TRACK` convention.
7. https://github.com/cli/cli/blob/9171e63/internal/telemetry/telemetry.go: gh ranking, `log` mode, `<unknown>` fallback, run-id sampling.
8. https://github.com/Homebrew/brew/blob/9891bdc/Library/Homebrew/cmd/update-report.rb: notice before send, silent notice run.
9. https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry: CI and agent detection, installer event, crash telemetry, fields per version.
10. https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md: `OTEL_SDK_DISABLED` and exporter `none`.
11. https://opentelemetry.io/docs/security/handling-sensitive-data/: hashing small domains is reversible.
12. https://docs.sentry.io/platforms/javascript/configuration/options/: Sentry `dataCollection` defaults (2026).
13. https://doc.rust-lang.org/rustc/command-line-arguments.html#--remap-path-prefix-remap-source-names-in-output: the remap flag TEL-CRASH-01 rests on.
14. https://code.visualstudio.com/docs/enterprise/telemetry: separate crash level and the managed `TelemetryLevel` policy.
15. https://www.legislation.gov.uk/ukpga/2025/18/schedule/12: UK Schedule A1 statistics exception.

## Review log (2026-12-04)

Adversarial review, 29 findings. Each was re-checked: the Sentry JS and Python options pages, the LF policy, S.I. 2026/82 reg. 2 and the OTel Boolean section were re-fetched; every revised static check was run on ocx `e0cf652d` and grim `72d3fce1`. eur-lex returned empty bodies for C-413/23 P and OJ C/2025/6610, so those stay marked. Tally: 26 fixed, 2 downgraded, 1 rejected (out of write scope). Partial rejections are noted in the action. No rule was dropped, so no ID gaps.

| Rule | Finding | Action |
|---|---|---|
| TEL-USE-05 | "yes sends in two of three" is wrong; none of the three accepts `yes` | Fixed. Confirmed from spot-check rows 4-6: turborepo and gh accept `1` or `true`, dagger `1`. Now "sends in all three". |
| TEL-USE-01, -02, Verdicts 2, 3 | MUST default-off contradicts MUST opt-out licence; EDPB para. 56 leaves exemptions unanalysed, so the brew shape has no quoted basis | Downgraded. TEL-USE-01 opens "Unless TEL-USE-02 applies". TEL-USE-02 is SHOULD and covers only deployments serving no EU or UK user. Verdict 2 says opt-out has no quoted basis for EU or UK users; Verdict 3 says TEL-USE-01 covers the fleet default. |
| [run] vs this file (ladder rung) | runtime.md still says TEL-USE-03 lacks the exporter-`none` rung; question 8 open; "usage question 5" mispointed | Rejected for this pass: the task writes only this file. Confirmed stale at runtime.md lines 46, 82, 276, 281. Recorded as a cross-file follow-up under Open questions. |
| Verdict 8, TEL-CRASH-02 | Sentry JS defaults hold for v11 and for v10 with `dataCollection` set only; Python key may be stale | Fixed. Both quotes re-read. Verdict 8, TEL-CRASH-02 and the dated facts are version-qualified. TEL-CRASH-02 requires the explicit data-collection option with every category off, plus `send_default_pii` false on older SDKs. Python key is now `data_collection.stack_frame_variables=False` (docs: `include_local_variables` "Only available in SDK versions prior to 3.0"). |
| TEL-USE-01, Verdict 2 (LF policy) | LF says "should not collect"; not a MUST pillar | Fixed. Quote re-read. Cited as a policy default and support only; the MUST rests on Art. 5(3) and EDPB paras. 33 and 36. |
| Dated facts: Go | Default `local` cited to the design post | Fixed. Split into two rows: default mode to `dir.go#L124-L130` and go.dev; opt-in date to the design post. |
| Dated facts: dotnet | URL does not show `yes`; docs list only `1` or `true` | Fixed. Added the `EnvironmentProvider.cs#L112-L133` permalink and "docs list `1` or `true` only". |
| Dated facts, legal frame: DPF, PECR | Appeal marked secondary; PECR row lacks the commencement S.I. | Fixed. S.I. 2026/82 reg. 2(w) re-read: "section 112 (storing information in the terminal equipment ...)" commenced 2026-02-05. OJ link added; its body was empty on re-fetch, and the row says so. |
| TEL-PRIV-16, legal frame (SRB) | SRB text unread; commentary cuts toward recipient-relative test | Fixed. SRB paragraph numbers are UNVERIFIED everywhere (Verdict 6, legal frame, TEL-GOV-03, dated facts, key sources). The MUST now rests on Recital 30 and Breyer, with a clause that the id alone may not be personal data for a recipient without the IP. |
| TEL-GOV-01, TEL-PRIV-11, -02, TEL-USE-14 | MUST on internal or asserted sources | Downgraded. TEL-GOV-01 is split: MUST for items 1-6 and 14, SHOULD for 7-13. TEL-PRIV-11 and TEL-USE-14 are SHOULD. Partial reject: TEL-PRIV-02 stays MUST as a program decision, with its rationale reworded to "argued from reset and linkability, not from a regulator text". |
| TEL-USE-06 | Widening `true` may be copied into SDK code | Fixed. The spec quote was re-read: "An implementation MUST NOT extend this definition". The rule now limits widening to the tool's own gate, never an SDK wrapper or SDK config. |
| GLOBAL: `\|` in cells | Raw copy makes every alternation a literal pipe | Fixed. Every command now lives in the fenced Checks block with plain pipes and repeated `-e`. Partial reject: `\|` stays in the audit and dated-fact cells, where it quotes source values, not commands. |
| GLOBAL: submodules, binaries, cwd | Gitlink and binary noise; xargs exit 123; cwd unstated | Fixed. Every grep carries `-I -s`, and Checks says to run from the repo root. The ocx run produced no stderr. |
| TEL-PRIV-04 | Rendered regex matches every line; raw form is dead | Fixed. The reviewer's form is used (a bracketed pipe class for the literal double pipe) and scoped to telemetry paths. It prints nothing in either repo. |
| TEL-PRIV-16 | `anonymi?...` cannot match "anonymous" | Fixed. The new pattern prints 4 grim lines (3 known plus `catalog/.../registries.md:50`, added to the fleet row) and 0 ocx lines. |
| TEL-CRASH-01, fleet row | Misses build scripts and `.bazelrc`; fleet "0 hits" is false | Fixed. The widened locator also catches `strip =`. The fleet row is corrected: ocx has strip settings and one rustc-source remap; grim is partial, because `build/embed.rs:209` remaps all three prefixes for the nested `grim-hook` build only. The release check is `grep -acF` on the binary, with no pipe. |
| TEL-USE-01 | `grep -c sin_port` counts DNS; marker never created | Fixed. Uses `env -i` with a fresh HOME, creates the marker, and filters DNS and loopback connects. Not run: needs a built tool. |
| TEL-USE-02 | `telemetry` matches about 100 docs | Fixed. The locator searches for `never collected` (null-separated), then the decision lines. |
| TEL-USE-05 | Noisy; style grep cannot catch ocx's defect | Fixed. Now a code-only locator listing files (ocx 2, grim 1). The style grep was dropped; the matrix rows are the verification. |
| TEL-USE-10 | 168 hits incl. workflows and docs | Fixed. Code only, tests excluded, reviewer's names: ocx 26 lines, grim 39 lines, all to read for value copies. |
| TEL-USE-11 | 122 hits | Fixed. Code only with tests excluded; `display_env={}` false positives are cut by a word-boundary class: ocx 18 (13 outside comments), grim 1. Partial reject: `env_clear` stays as a locator, because a hermetic spawn can drop `DO_NOT_TRACK`. |
| TEL-USE-12 | Vacuous on ocx; fleet command dead | Fixed. The check runs in the installer repository, with lockfiles excluded. The fleet row is reworded; the strace row remains the proof. |
| TEL-PRIV-06 | Workflow and doc noise; missing spellings | Fixed. Docs and YAML excluded; `sha-?(1\|256\|512)`, `blake` added. Remaining hits are digest-string fixtures (ocx 3, grim 10). |
| TEL-PRIV-09 | Docs and agent noise; `host.id` matches `host.identity` | Fixed. Code only; a portable class replaces `\b`. It prints ocx `keys.rs:11` and the execution-record probes. |
| TEL-PRIV-02, -07, -08, -10, -12, TEL-CRASH-04, FM9 | No positive control; whole-tree scope | Fixed. Each is scoped to code. Checks opens with a control line. Per-check controls were added for TEL-PRIV-02 (`uuid`), -08 (`redaction`) and -10 (locator). The TEL-PRIV-12 guard read is manual, and the forced-panic test is the decisive check. |
| TEL-GOV-02 | Hits are test fixtures; misses constant-built endpoints | Fixed. The reviewer's pattern plus a reserved-host filter (`.example`, `.test`, `.invalid`, `.internal`, loopback) cuts ocx from 57 lines to `bep_to_otlp.py` only; grim prints 0. Partial reject: inline `#[cfg(test)]` modules still need reading. |
| TEL-GOV-01 | One total count passes all 14 items | Fixed. The per-item loop prints the items with 0 hits. It was run on both pages and the fleet row was updated: ocx lacks MUST items 4, 5 and 14; grim lacks 5 and 14. |
| AI failure mode 9 | Greps had no file operand | Fixed. The three checks in Checks name their files; all print nothing in both repos. |
| No-command rules | Prose or placeholder only | Fixed. Anchors added: TEL-PRIV-03 (widened to `noclobber`: the reviewer's `persist_noclobber` missed ocx's `persist_temp_file_noclobber`; grim 0, noted), TEL-PRIV-11, TEL-USE-14 (per-source loop), TEL-GOV-03 (`schema_version`). TEL-USE-03, -04, -07, -08, -09, TEL-PRIV-14, TEL-CRASH-03 and TEL-GOV-04, -05 are marked "runtime check only"; TEL-PRIV-01 and TEL-GOV-06 are marked manual. |
