---
title: "Usage telemetry consent: default, opt-out ladder, first-run notice"
topic: telemetry-usage / consent-and-optout
agent: deep-dive researcher (telemetry program, wave 1)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 26
scope: |
  Covers the default (opt-in, opt-out, local-only), the switch precedence ladder, DO_NOT_TRACK and boolean parsing, notice-before-send, inspect mode, CI and AI-agent tagging, install-time collection, update checks, silencing third-party children, and the legal frame (GDPR recital 30, ePrivacy 5(3), Digital Omnibus, GPC), each dated 2026-12.
  Not covered: site and docs analytics (route to MKT-MEAS-02 and MKT-MEAS-03 in the marketing-measurement skill), OTLP export mechanics, what fields to collect, crash-report payloads.
  Exemplar clones under ~/.cache/research-lang/exemplars/telemetry/ did not exist on this machine; exemplar source was read at HEAD from GitHub on 2026-12-03/04 instead.
---

# Usage telemetry consent: default, opt-out ladder, first-run notice

## Contents

1. [Summary](#summary)
2. [Findings](#findings)
   - 2.1 The default: what each choice costs
   - 2.2 Exemplar precedence, read at HEAD (and the gh conflict)
   - 2.3 DO_NOT_TRACK and boolean parsing
   - 2.4 Notice before first send
   - 2.5 Inspect and log mode
   - 2.6 CI and AI-agent tagging
   - 2.7 Install-time collection and update checks
   - 2.8 Silencing third-party phone-home in children
   - 2.9 Law, dated
   - 2.10 Local experiment: zero outbound under every off source
   - 2.11 Fleet state and the dangling `ux-cli` pointer
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Default is OFF (opt-in, or local-only with opt-in upload) for the published rule. Every exemplar that is opt-out is a vendor with a legal team; the Linux Foundation policy says projects "should not collect" telemetry by default.
- Owner decision needed: the fleet (ocx, grim) is opt-in; 7 of 10 exemplars are opt-out. Recommendation: stay opt-in. Cost: a 1 to 10 percent participation rate. Go's analysis says that is enough for a population of millions, not for a small one (2.1).
- Any off source beats any on source. Ladder: never-send set, DO_NOT_TRACK, OTEL_SDK_DISABLED, tool variable off or invalid, offline, system lock, tool variable on, config on, default off.
- An invalid or unrecognised value of any telemetry variable fails toward OFF, with one stderr warning naming the variable.
- Parse DO_NOT_TRACK as off when the trimmed, lowercased value is `1`, `true`, `yes` or `on`; `0`, `false`, `no`, `off` and empty carry no opinion; anything else is off plus a warning. The spec defines only `1`; dagger checks `== "1"` only.
- OTEL_SDK_DISABLED: the OTel spec says only case-insensitive `true` counts. A tool may be stricter toward off (grim treats `1` as off, observed), never looser.
- gh ranks its own `GH_TELEMETRY` above `DO_NOT_TRACK`; the docs page does not say so, `help_topic.go` and `telemetry.go` do. Do not copy that ranking for an opt-in tool: a specific "on" must not override a global "off".
- Print the notice to stderr, once, before the first send; the run that prints it sends nothing (brew). Record the marker only after the notice was written to a TTY.
- For an opt-in tool the notice belongs at the arming step (`telemetry enable`, first run of an arming config), not on every run; an unarmed tool prints nothing.
- Ship an inspect mode that prints the exact payload to stderr and sends nothing, and that cannot be mistaken for arming (gh `GH_TELEMETRY=log`, Next `NEXT_TELEMETRY_DEBUG=1`). Brew's debug mode still sends: do not copy it.
- In CI: tag, do not prompt, do not arm by default. Report a boolean or low-cardinality enum from `CI`, `GITHUB_ACTIONS` and similar variables; never the variable values.
- AI-agent detection by env var exists in .NET 10 (`CLAUDECODE`, `GITHUB_COPILOT_CLI_MODE`, `CURSOR_EDITOR`, `GEMINI_CLI`); tag as an enum, never change consent behaviour on it.
- An installer that sends an event must read the same off sources before the first byte; .NET reads `DOTNET_CLI_TELEMETRY_OPTOUT` at install time.
- An update check is a network call that discloses IP and version; list it in the disclosure and gate it by offline mode and its own switch.
- Do not scrub `DO_NOT_TRACK` from the environment of children. Do not set other tools' variables silently; turbo's shim forces its own children off, which is the only exemplar precedent.
- Law (dated 2026-12): GDPR recital 30 treats online identifiers as personal-data material; ePrivacy 5(3) requires consent for storing or reading device information unless strictly necessary; the Digital Omnibus is still in the legislative process, so no change applies yet.
- Replace the dangling `ux-cli` pointer in `marketing-measurement` with this telemetry consent rule; `ux-cli` has zero telemetry rows (2.11).
- Verify with a harness, not by reading: one row per off source, a local listener plus `strace -f -e trace=connect`, plus a positive control that must send (2.10).

## Findings

### 2.1 The default: what each choice costs

Three real positions exist, all fetched:

| Position | Who | Evidence |
|---|---|---|
| Opt-out (default on) | gh, .NET SDK, brew, turborepo, Next.js, dagger, VS Code, Astro | [GitHub changelog 2026-04-22](https://blog.github.com/changelog/2026-04-22-github-cli-opt-out-usage-telemetry/) ("sends pseudonymous usage telemetry", on unless opted out); [.NET docs](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry) ("enabled by default for Microsoft distributions"); turbo `config.rs`: `telemetry_enabled` defaults to `true` ([source](https://raw.githubusercontent.com/vercel/turborepo/main/crates/turborepo-telemetry/src/config.rs)) |
| Local-only default, opt-in upload | Go toolchain | [go.dev/doc/telemetry](https://go.dev/doc/telemetry): "The possible values for `mode` are `local` (the default), `on`, or `off`"; local mode "never uploaded" |
| Opt-in | Nx (prompt, declined by default in CI), Angular CLI | [Nx docs](https://nx.dev/docs/reference/telemetry): "Telemetry only runs in CI if `analytics` is explicitly set to `true`"; Angular per the grounding audit `exemplars.md:91-99` (TTY prompt, default No) |

The grounding audit counted 7 of 10 exemplars opt-out, 3 opt-in (`.agents/research/telemetry-audit/exemplars.md:18`). The fleet is opt-in: ocx arms only on `OCX_TELEMETRY` truthy or `enabled = true` and otherwise returns row 12 "off" (`ocx_telemetry/src/gate.rs`, `precheck`); grim "arms" only on `GRIM_TELEMETRY` truthy or a config file and sets no `OTEL_*`-only arming (grim `docs/src/content/docs/telemetry.md:41-70`).

What each costs:

- Sample size under opt-in. Russ Cox's own numbers ([research.swtch.com/telemetry-opt-in](https://research.swtch.com/telemetry-opt-in)): about 16,000 reports per week give 1 percent accuracy at 99 percent confidence; about 3 million installations with a 1 percent opt-in rate (about 30,000 systems) "should still yield fairly accurate data" if opt-in is not correlated with what is measured. He would be "happy with 10%". Caveat he states: correlation between opting in and the measured behaviour breaks this. Consequence for a small tool: with an install base under about 20,000 an opt-in rate of 1 to 10 percent yields a few hundred reporters; per-feature percentages are then anecdote, not statistics. UNVERIFIED for the fleet: no install counts were read.
- Trust under opt-out. Cox revised the Go design from opt-out to opt-in "mainly because many readers said they would opt in but would turn off a default-on system" (same post). GitLab's 2019 plan to add usage tracking was rolled back within two weeks: announcement 2019-10-10, email 10-23, rollback 10-24, commitment 10-29 not to send usage data to a third-party analytics service ([GitLab blog](https://about.gitlab.com/blog/update-free-software-and-telemetry/), [The Register 2019-10-30](https://www.theregister.com/2019/10/30/gitlab_backtracks_on_plan_to_add_usage_telemetry_after_user_protests/)). Staff, not only customers, demanded opt-in. Historical evidence, still the strongest recorded reversal.
- Institutional norms. The Linux Foundation policy: "By default, projects of the Linux Foundation should not collect Telemetry Data" and users must "consent prior to any Telemetry Data collection being initiated" ([LF telemetry data policy](https://www.linuxfoundation.org/legal/telemetry-data-policy)). Mozilla allows default-on only for Category 1 (technical) and 2 (interaction) data; Category 3 (stored content) and 4 (identifiable) are default off ([Mozilla Data Collection](https://wiki.mozilla.org/Data_Collection)). The DO_NOT_TRACK spec page itself says "Consider making telemetry opt-in rather than opt-out" ([donottrack.sh](https://donottrack.sh/)).
- Local-only (Go's middle path). Counters are collected and stored locally, uploaded only after `go telemetry on`; the user can inspect them ([go.dev/doc/telemetry](https://go.dev/doc/telemetry)). Cost: a toolchain-sized implementation; benefit: the local data is useful for a `status`-style self-report without any network call.

Decision recommended: opt-in with an explicit arming step for any published tool the owner does not control end to end; local-only is optional. Opt-out is defensible only when all three hold: the data is Mozilla Category 1 or 2, the notice precedes the first send (2.4), and DO_NOT_TRACK plus a tool variable are honoured (2.2, 2.3). That is a legal and business decision the owner makes; the rule should state it once, as a setting of the rule, not per tool.

### 2.2 Exemplar precedence, read at HEAD

Source read from GitHub at HEAD on 2026-12-03/04 (cli/cli `9171e63`, vercel/turborepo `66c6d8a`, Homebrew/brew `9891bdc`, dagger/dagger `619f6bd`).

| Tool | Order of checks (first match wins) | Source |
|---|---|---|
| gh | 1 `GH_TELEMETRY` (falsey `""`, `0`, `false`, `no`, `disabled`, `off` = off; `log` = log; any other value = on); 2 `DO_NOT_TRACK` (`1` or `true` = off, other values ignored); 3 config `telemetry` (empty = off) | [`internal/telemetry/telemetry.go`](https://raw.githubusercontent.com/cli/cli/trunk/internal/telemetry/telemetry.go), `ParseTelemetryState`, doc comment line 104 |
| turborepo | `!is_disabled_by_env() && config.telemetry_enabled`: either `DO_NOT_TRACK` or `TURBO_TELEMETRY_DISABLED` exactly `1` or `true` (case-sensitive) turns it off over the file | [`config.rs`](https://raw.githubusercontent.com/vercel/turborepo/main/crates/turborepo-telemetry/src/config.rs) lines 23-25, 197-199, 265-269 |
| dagger | `os.Getenv("DO_NOT_TRACK") == "1"` and nothing else (comment cites consoledonottrack.com, now unrelated) | [`analytics/analytics.go`](https://github.com/dagger/dagger/blob/main/analytics/analytics.go) line 74-77 (path changed from `engine/analytics`) |
| brew | env `HOMEBREW_NO_ANALYTICS`, then stored setting (`brew analytics off`); `DO_NOT_TRACK` not mentioned on the docs page | [docs.brew.sh/Analytics](https://docs.brew.sh/Analytics); precedence lines from the grounding audit `exemplars.md:34` |
| Next.js | env `NEXT_TELEMETRY_DISABLED=1`, then `next telemetry disable` stored preference; docs do not mention `DO_NOT_TRACK` | [nextjs.org/telemetry](https://nextjs.org/telemetry) |
| .NET | `DOTNET_CLI_TELEMETRY_OPTOUT` `1` or `true`; the docs page lists no `DO_NOT_TRACK` | [Microsoft Learn](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry), page dated 2026-10-01 |
| Astro | `astro telemetry disable` (machine-wide) or `ASTRO_TELEMETRY_DISABLED=1`; no `DO_NOT_TRACK` on the page | [astro.build/telemetry](https://astro.build/telemetry/) |
| Go | single `mode` value; the page states no env precedence | [go.dev/doc/telemetry](https://go.dev/doc/telemetry) |

Settled scout conflict (gh). The practitioner scout said the `GH_TELEMETRY` versus `DO_NOT_TRACK` ranking is undocumented; the exemplar audit read it as documented in `help_topic.go`. Both are right about different surfaces, fetched 2026-12-04:

- The live docs page ([docs.github.com GitHub CLI telemetry](https://docs.github.com/en/github-cli/github-cli/github-cli-telemetry)) and the changelog say only "Environment variables take precedence over the config value"; they do not rank the two variables.
- `pkg/cmd/root/help_topic.go` (`gh help environment`) does: "`GH_TELEMETRY` ... Takes precedence over `DO_NOT_TRACK`" and "`DO_NOT_TRACK` ... Ignored when `GH_TELEMETRY` is set, which takes precedence" ([source](https://raw.githubusercontent.com/cli/cli/trunk/pkg/cmd/root/help_topic.go)). `telemetry.go:104` repeats it.
- Net: documented in the in-binary help and code, undocumented on the web page. So `GH_TELEMETRY=enabled DO_NOT_TRACK=1 gh ...` sends. That is the one exemplar ranking where a global opt-out can lose to a specific opt-in; for an opt-out tool the author trades user-intent specificity for it.

Pattern across rows: every exemplar lets the environment beat the file, and env opt-out beats a stored enable. Only gh lets one env variable beat another.

### 2.3 DO_NOT_TRACK and boolean parsing

Spec: [donottrack.sh](https://donottrack.sh/) defines one value, `1`: "If DO_NOT_TRACK is set to 1, disable all tracking"; "Respect the variable alongside your existing opt-out mechanisms"; the page states no version or date. The domain consoledonottrack.com named in older tool comments now serves unrelated content (per the commission); it is not cited.

Observed parsers (all fetched at HEAD):

| Tool | Accepts as off | Case | Unrecognised value |
|---|---|---|---|
| dagger | exactly `1` | n/a | ignored (stays on) |
| turborepo | `1`, `true` | case-sensitive | ignored |
| gh | `1`, `true` after trim and lowercase | insensitive | ignored |
| ocx (fleet) | `1`, `y`, `yes`, `on`, `true` | insensitive | "not an opt-out" (reference doc `telemetry.md`, below the Arming table) |
| grim (fleet) | truthy: `1`, `true`, `yes`, `on` | insensitive | observed: `DO_NOT_TRACK=yes` and `TRUE` disarm; `0` and empty do not (2.10) |

Boolean semantics for OTEL_SDK_DISABLED differ and must not be unified by guess. The OTel spec (fetched from `sdk-environment-variables.md` at `main`, 2026-12): Boolean "MUST be set to true only by the case-insensitive string `true`"; anything else, "including unset and empty", is false; for `OTEL_SDK_DISABLED` "Any other value or absence of the variable will have no effect"; a warning for other invalid values is only SHOULD ([spec source](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md)). So `OTEL_SDK_DISABLED=1` leaves a conformant SDK enabled, while grim and ocx treat it as off (grim observed). Direction is safe: stricter toward off cannot leak; looser would.

Incorrect (an opt-in tool reading DNT as the spec's single value, or case-sensitive):

```rust
// wrong: DO_NOT_TRACK=true, TRUE or yes leaves a user who typed it sending
if std::env::var("DO_NOT_TRACK").as_deref() == Ok("1") { return Off; }
```

Correct (fail toward off, unknown value warns once):

```rust
match std::env::var("DO_NOT_TRACK").ok().map(|v| v.trim().to_ascii_lowercase()).as_deref() {
    None | Some("" | "0" | "false" | "no" | "off") => {}            // no opinion
    Some("1" | "true" | "yes" | "on") => return Off(DoNotTrack),
    Some(_) => { warn!("DO_NOT_TRACK has an unrecognised value; telemetry is off"); return Off(DoNotTrack) }
}
```

An opt-out tool that ignores unrecognised values (gh, turbo, dagger, ocx) sends for `DO_NOT_TRACK=on`; for an opt-in tool the same ignoring is harmless only while arming is also required, but ocx's row where `OCX_TELEMETRY=1` and `DO_NOT_TRACK=garbage` arms (Arming table rows 2 versus 10) is the only gap in an otherwise off-wins ladder.

### 2.4 Notice before first send

- Brew is the reference for "notice, then silent run". `analytics_message` in `update-report.rb` (`Library/Homebrew/cmd/update-report.rb` lines 471-498, [source via GitHub API, HEAD 9891bdc](https://github.com/Homebrew/brew/blob/master/Library/Homebrew/cmd/update-report.rb)): when analytics are enabled and the message was not shown it sets `HOMEBREW_NO_ANALYTICS_THIS_RUN=1`, rings the bell, and prints "Homebrew collects anonymous analytics ... No analytics have been recorded yet (nor will be during this `brew` run)", then marks the messages displayed only `if $stdout.tty?` ("Consider the messages possibly missed if not a TTY"). So a non-interactive first run does not burn the notice and sends nothing until a human saw it. The docs page agrees: Homebrew "displays a notice before analytics are enabled so a user can opt out before sending an event" ([docs.brew.sh/Analytics](https://docs.brew.sh/Analytics)).
- Turborepo prints once and stamps a timestamp (`telemetry_alerted`), suppressed by `TURBO_TELEMETRY_MESSAGE_DISABLED` `1|true` or on Vercel CI (`show_alert`, `config.rs:141-206`); whether the same run sends is not shown in the fetched part (UNVERIFIED). Next.js stamps `telemetry.notifiedAt` but does not hold events back during the notice run (audit `exemplars.md:44`). .NET prints its first-run text and does not delay the send of that run (docs: the text is shown "when you first run" a CLI command; no silent-run statement; the telemetry reports "Elapsed time to display first time use notice on first run").
- gh has no notice in `telemetry.go` (only a silent device UUID on first call); the changelog describes no in-CLI notice. That is the weakest consent practice among the exemplars, offset only by the changelog post and the `log` mode.
- Nx and Angular ask an interactive question and treat non-interactive as unset = off ([Nx docs](https://nx.dev/docs/reference/telemetry); audit `exemplars.md:91`).

Rule shape: notice precedes send; the notice run sends nothing; the marker is recorded only when the notice reached a human; a user-only suppress variable exists for installers (brew `HOMEBREW_NO_ANALYTICS_MESSAGE_OUTPUT`, turbo `TURBO_TELEMETRY_MESSAGE_DISABLED`), and suppressing the message must never enable sending.

### 2.5 Inspect and log mode

| Tool | Mechanism | Sends? |
|---|---|---|
| gh | `GH_TELEMETRY=log` or `gh config set telemetry log`; JSON to stderr ([changelog](https://blog.github.com/changelog/2026-04-22-github-cli-opt-out-usage-telemetry/)); empty run prints "Telemetry payload: none" | no |
| Next.js | `NEXT_TELEMETRY_DEBUG=1`: "data will not be sent to us", printed to stderr prefixed `[telemetry]` ([nextjs.org/telemetry](https://nextjs.org/telemetry)) | no |
| Astro | `DEBUG="astro:telemetry"`: "events are only logged to the console" ([astro.build/telemetry](https://astro.build/telemetry/)) | no |
| VS Code | `code --telemetry` writes a JSON report of possible events; **Developer: Show Telemetry** opens the Telemetry channel; events also go to `telemetry.log` ([VS Code docs](https://code.visualstudio.com/docs/configure/telemetry)) | not stated; level change "may have been collected and sent up until the point when you disable" |
| brew | `HOMEBREW_ANALYTICS_DEBUG=1` prints the request and sends it synchronously; "Debug mode is not an opt-out mechanism" ([docs.brew.sh/Analytics](https://docs.brew.sh/Analytics)) | YES |
| Go | `gotelemetry view` shows local counters; local mode never uploads ([go.dev/doc/telemetry](https://go.dev/doc/telemetry)) | no |

Incorrect: a debug flag that also sends (brew). Correct: inspect mode is a third state of the same switch (`off | log | on`) that prints the exact serialised payload and never opens a socket; DO_NOT_TRACK still wins over it only in the sense that nothing prints when off. The gh doc caveat applies: log output reflects the command and context where it ran, so another command can differ.

### 2.6 CI and AI-agent tagging

- .NET reads CI from fixed variables and reports a boolean; it "doesn't collect the value of any environment variable" ([Microsoft Learn, CI detection table](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry)): `TF_BUILD`, `GITHUB_ACTIONS`, `APPVEYOR`, `CI`, `TRAVIS`, `CIRCLECI` (boolean parse), pairs `CODEBUILD_BUILD_ID`+`AWS_REGION`, `BUILD_ID`+`BUILD_URL`, `BUILD_ID`+`PROJECT_ID`, and `TEAMCITY_VERSION`, `JB_SPACE_API_URL`.
- .NET 10 SDK and later also detects LLM agents: `GITHUB_COPILOT_CLI_MODE` ("copilot"), `CLAUDECODE` ("claude"), `CURSOR_EDITOR` ("cursor"), `GEMINI_CLI` ("gemini"); several detected are joined with a comma; values are used only to pick the name ([same page, LLM detection](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry)).
- Nx: no prompt in CI, runs there only with explicit `analytics: true` ([Nx docs](https://nx.dev/docs/reference/telemetry)). Brew tags CI, does not disable it. Turborepo has a per-event `send_in_ci` (audit `exemplars.md:74`). gh does no CI or agent special-casing in `telemetry.go` (fetched 2026-12-04).
- Fleet: ocx reports `sh.ocx.ci.provider` (`github`, `gitlab`, `other`) and run identity keys (reference `telemetry.md`, Resource table); grim's `ci()` looks at `CI`, `GITHUB_ACTIONS`, `GITLAB_CI` only (`grimoire/src/env.rs`).

Rule shape: CI and agent are enum tags for segmentation and for excluding bot traffic from "users"; they never change consent. In an opt-in design a CI run with no explicit arming sends nothing; a CI run armed by `TOOL_TELEMETRY=1` sends. Never put the CI variable's value, or `CLAUDECODE`'s value, into an attribute.

### 2.7 Install-time collection and update checks

- .NET: "The .NET SDK installer sends a single telemetry entry when a successful installation happens. To opt out, set the `DOTNET_CLI_TELEMETRY_OPTOUT` environment variable before you install" ([Microsoft Learn](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry)). Opting out after launching the installer means closing it and rerunning it with the variable set; the installer has no earlier notice.
- Brew's notice is printed from `brew update`, i.e. by the first command a new install runs, before any event (2.4). Brew also retains events in InfluxDB for 365 days and states there is no user identifier or IP address field in the payload ([docs.brew.sh/Analytics](https://docs.brew.sh/Analytics)).
- Update checks: no exemplar page fetched for this commission lists the update check as a telemetry-disclosure item. UNVERIFIED which of the ten exemplars treat it as such. Judgement from the mechanism: a version check reveals IP, version and time to the update server, which is the same disclosure class as a usage ping; so the rule lists it in the disclosure, gates it with offline mode, and gives it its own switch (brew's `HOMEBREW_NO_AUTO_UPDATE`-style) rather than tying it to the telemetry switch.
- Linux Foundation reviewers ask "whether automated installs can skip the consent step" ([LF policy](https://www.linuxfoundation.org/legal/telemetry-data-policy)); an installer that sends before consent fails that question.

### 2.8 Silencing third-party phone-home in children

- Documented per-tool switches (fetched 2026-12-04): `NEXT_TELEMETRY_DISABLED=1`, `ASTRO_TELEMETRY_DISABLED=1`, `DOTNET_CLI_TELEMETRY_OPTOUT=1`, `HOMEBREW_NO_ANALYTICS=1`, `TURBO_TELEMETRY_DISABLED=1`, `GH_TELEMETRY=false`. Honouring `DO_NOT_TRACK`: gh, turborepo, dagger yes; Next.js, Astro, brew, .NET, Nx: the fetched pages do not mention it (audit `exemplars.md:19`: 3 of 10).
- Only one exemplar sets variables for children: turborepo's shim forces `DO_NOT_TRACK=1` and `TURBO_TELEMETRY_DISABLED=1` in spawned `turbo` processes to avoid double counting (audit `exemplars.md:74`, `turborepo-shim/src/managed_run.rs:299-300`).
- Fleet: ocx marks `DO_NOT_TRACK` as `Foreign, propagation = UserInput` (`crates/ocx_env/src/vars.rs:655`), meaning it is passed through to children untouched.

Rule shape: never strip `DO_NOT_TRACK` or the tool's own off variable from a child environment; when the user is opted out, a wrapper that launches known third-party tools may add their documented off variable only through a documented, opt-in forwarding option, and says so in the telemetry page. Silent forging of another tool's variable surprises users in the other direction (it can mask a deliberately enabled child).

### 2.9 Law, dated 2026-12

Facts as each source states them; this is not legal advice.

- GDPR recital 30: "Natural persons may be associated with online identifiers provided by their devices, applications, tools and protocols, such as internet protocol addresses, cookie identifiers or other identifiers such as radio frequency identification tags. This may leave traces which, in particular when combined with unique identifiers and other information received by the servers, may be used to create profiles of the natural persons and identify them." ([privacy-regulation.eu recital 30](https://www.privacy-regulation.eu/en/recital-30-GDPR.htm)). Consequence for CLIs: a per-install UUID, a hashed MAC or an IP seen by the collector is personal-data material; "anonymous" is a claim to be earned, not a label.
- ePrivacy Directive 2002/58/EC Article 5(3): the fetched EUR-Lex page (2002 original text; the consolidated 2009-amended text was not retrievable, so the amended wording is UNVERIFIED here) conditions storing or accessing information in "a subscriber's or user's terminal equipment" on clear and comprehensive information and an offered way to refuse, with exceptions for transmission and for what is "strictly necessary in order to provide an information society service explicitly requested" ([EUR-Lex 32002L0058](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32002L0058)). The 2009 amendment replaced the refuse-right with prior consent (the Omnibus coverage below quotes the current rule as "only allowed when that person has given his or her consent"). A CLI writing an installation-id file is storing information on the terminal; a CLI sending a version string is not necessarily accessing it. Whether a developer tool is an "information society service" is contested; this is the reason to default off.
- Digital Omnibus (Commission proposal late 2025; status as of the newest fetched source, dated 2026-10-25): Council agreed its negotiating mandate on 2026-10-21 (179-page text, document 14756/26 circulated 2026-10-22); cookie and device-access consent stays in the ePrivacy Directive (the Commission's move into GDPR Article 88a and the browser-signal Article 88b are removed in the Council text); six purposes are exempt when "solely related to and strictly necessary for" them, including first-party audience measurement and technical security; a refusal blocks a new request for at least four months; Parliament has not adopted a position, so no trilogue has begun; transposition "[24 months after the adoption of this Regulation]" ([ppc.land summary, 2026-10-25](https://ppc.land/eu-council-agrees-4-month-cookie-re-ask-wait-for-digital-omnibus-talks/)). The Parliament legislative-train page returned empty on fetch; the Council mandate and Parliament status are from a secondary source and a search listing: UNVERIFIED against Council or Parliament primary pages. Rule consequence: no rule may say the Omnibus has changed anything; state "proposal, not law, as of 2026-10-25".
- Global Privacy Control: "a proposed specification" adopted in November 2024 as an official work item of the W3C Privacy Working Group; described as required under state laws such as CCPA ([globalprivacycontrol.org](https://globalprivacycontrol.org/)). GPC is an HTTP signal from browsers (`Sec-GPC`), the page names no header; a CLI has no browser, so DO_NOT_TRACK in the environment is the CLI analogue. Where a CLI renders a web page that carries analytics, route to MKT-MEAS-02 and MKT-MEAS-03.

### 2.10 Local experiment: zero outbound under every off source

Harness: `.agents/research/telemetry-usage/scratch/consent-and-optout/harness.py`. For each input row it starts a local `http.server` listener on `127.0.0.1:<random>`, points `OTEL_EXPORTER_OTLP_ENDPOINT` at it, arms the tool, runs the CLI under `strace -f -qq -e trace=connect`, and asserts (a) listener hits equal expectation and (b) no `connect()` to the listener port on off rows. HOME, XDG and `GRIM_HOME` are temp dirs; the installed binary is used read-only. Command:

```sh
python3 -I harness.py grim > out-grim.txt     # results also in result-grim.json
```

Observed on `grim 0.16.0` (installed at `.ocx/toolchain/links/default/cli/content/bin/grim`), `grim status`, 16 rows, 16 PASS (`out-grim.txt`):

```
control: armed, no off source            hits=1 connects=1 PASS   (positive control must send)
DO_NOT_TRACK=1 | true | TRUE | yes       hits=0 connects=0 PASS
DO_NOT_TRACK=0 | (empty)                 hits=1 connects=1 PASS   (no opinion, as designed)
OTEL_SDK_DISABLED=true | TRUE | 1        hits=0 connects=0 PASS
OTEL_LOGS_EXPORTER=none                  hits=1 connects=1        (grim does not honour it; expected_send=True recorded)
GRIM_TELEMETRY=0 | garbage | unset       hits=0 connects=0 PASS
GRIM_OFFLINE=1                           hits=0 connects=0 PASS
```

Findings: (1) every documented off source produced zero `connect()` calls, not only zero listener hits; (2) `OTEL_SDK_DISABLED=1` disarms grim although the OTel spec says it has no effect: stricter toward off, acceptable; (3) `DO_NOT_TRACK=yes` disarms (wider than the spec's `1`); (4) `OTEL_LOGS_EXPORTER=none` still sends: grim does not read it while ocx documents it as arming-row 4; an inconsistency across the fleet to decide, not a leak, because it is neither documented as a grim off source nor required by the spec for a non-OTel-SDK exporter. First draft of the harness expected the opposite for rows 9-10 and failed 2 of 16; expectations were corrected to the documented behaviour, the code was not changed.

ocx: installed `ocx 0.6.8` contains no telemetry code (`strings | grep -c OCX_TELEMETRY` = 0, `DO_NOT_TRACK` = 0; `ocx-null-result.txt`), so the matrix cannot be run on it; running it against a source build of ocx at HEAD was not done (no build performed). UNVERIFIED: ocx behaviour is read from `gate.rs:162-250` and the reference doc only.

Reviewer-runnable variant without the harness, one row:

```sh
strace -f -qq -e trace=connect -o /tmp/c.txt env GRIM_TELEMETRY=1 DO_NOT_TRACK=1 OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318 grim status; grep -c 'sin_port' /tmp/c.txt   # expect 0
```

### 2.11 Fleet state and the dangling `ux-cli` pointer

- ocx `gate.rs` (`crates/ocx_telemetry/src/gate.rs`, `opt_out`, `precheck`) is a 12-row first-match-wins ladder: never-send set; `DO_NOT_TRACK`; `OTEL_SDK_DISABLED`; `OTEL_LOGS_EXPORTER=none`; offline; `OCX_TELEMETRY` falsy; unrecognised `OCX_TELEMETRY` (off plus one warning); unusable `[telemetry]` section (off, warns only when the run asked for export); system lock; `OCX_TELEMETRY` truthy arms; config `enabled = true` arms; otherwise off. Same table at `website/src/content/docs/reference/telemetry.md` "Arming". It already satisfies "any off beats any on" and "invalid fails toward off"; the one gap is `DO_NOT_TRACK` unrecognised value (2.3).
- grim `src/env.rs:21-136`: `GRIM_TELEMETRY` tri-state (`Unset`, `On`, `Off` for any other non-blank value, including non-Unicode, with the comment that unset there "would let a GRIM_CONFIG file arm telemetry over an explicit off"); `OTEL_SDK_DISABLED` and `DO_NOT_TRACK` truthy win over `GRIM_TELEMETRY` and a file (docs `telemetry.md:41-70`).
- Dangling pointer: `skills/marketing-measurement/SKILL.md:90` says "`ux-cli`: CLI telemetry consent flows", repeated at `references/collection.md:124` and `references/reporting.md:58` (audit `catalog-inventory.md:23,198`). `skills/ux-cli/` exists but has zero telemetry rows (grep: 0 hits). Replacement: point those three lines to the new rule that carries the Normative guidance below (suggested id family `TEL-CONSENT-*`), and leave `ux-cli` with one cross-reference for the interface half (notice text, prompt behaviour in non-TTY). Rust `OBS-13` ("explicit runtime consent" for remote crash reporting, `catalog-inventory.md:198`) should also point to it.

## Normative guidance candidates

1. **Default off.** A published tool sends no usage telemetry until a user, operator, or committed config explicitly arms it. Rationale: LF policy, Go opt-in decision, GitLab reversal, and the ePrivacy consent frame. Verify: with every `*_TELEMETRY`, `DO_NOT_TRACK` and `OTEL_*` variable unset and no config, `strace -f -qq -e trace=connect -o c.txt <tool> <cmd>; grep -c sin_port c.txt` shows no connect to any telemetry endpoint. An opt-out default requires an owner-signed exception recorded in the tool's telemetry page, and only for Mozilla Category 1 or 2 data.
2. **Off wins.** Any single off source disables sending regardless of any on source; the ladder order is never-send set, `DO_NOT_TRACK`, `OTEL_SDK_DISABLED`, tool variable off or invalid, offline, system lock, tool variable on, config on, default off. Rationale: gh's tool-var-over-`DO_NOT_TRACK` ranking can send after a global opt-out. Verify: a two-variable matrix row `TOOL_TELEMETRY=1 DO_NOT_TRACK=1` produces zero connects (2.10 harness).
3. **Invalid fails off, once.** An unrecognised or non-UTF-8 value of any telemetry variable turns telemetry off and prints one stderr warning that names the variable. Rationale: consent must not default on a typo. Verify: harness rows `TOOL_TELEMETRY=garbage` and `DO_NOT_TRACK=garbage` send nothing and stderr contains the variable name once.
4. **DO_NOT_TRACK parsing.** Off when the trimmed lowercase value is `1`, `true`, `yes` or `on`; no opinion for unset, empty, `0`, `false`, `no`, `off`; anything else off plus warning. Rationale: spec defines `1`, tools diverge, silent ignoring leaks. Verify: reading `grep -nE 'DO_NOT_TRACK' <src>` shows a parser with these classes; harness rows for `1`, `true`, `TRUE`, `yes`, `0`, empty.
5. **OTEL_SDK_DISABLED is read by the tool itself.** The tool treats case-insensitive `true` as off, may additionally treat `1`, `yes`, `on` as off, and never treats any value as arming. Rationale: the OTel spec only fixes `true`; stricter-off is safe. Verify: harness rows `true`, `TRUE`, `1`; `grep -n 'OTEL_SDK_DISABLED' <src>` finds a read outside the SDK crate.
6. **Arming is a tool-specific variable or a config key, never `OTEL_*` alone.** Setting `OTEL_EXPORTER_OTLP_ENDPOINT` must not start sending. Rationale: OTel variables are inherited from parents and CI and say "where", not "whether". Verify: harness row with endpoint set, no tool variable: zero connects.
7. **Notice precedes the first send; the notice run sends nothing.** Print to stderr, name what is collected, name the off switch and the docs URL; set the sent-after marker only when stderr or stdout was a TTY. Rationale: brew's pattern, "No analytics have been recorded yet (nor will be during this run)". Verify: fresh HOME, run once under a pty then once without: first run zero connects and the notice text present on stderr; second run (after marker) may send.
8. **Opt-in tools print the disclosure at the arming step.** `telemetry enable`, or the first run that sees an arming config, prints the same disclosure; an unarmed run prints nothing about telemetry. Rationale: no nagging for users who never asked. Verify: an unarmed run's stderr has no "telemetry" text (`grep -ci telemetry stderr.txt` returns 0).
9. **Inspect mode is a state of the switch.** Provide `off | log | on` (or equivalent) where `log` prints the exact serialised payload to stderr, opens no socket, and a debug flag never sends. Rationale: Next, gh, Astro versus brew debug mode. Verify: harness with `TOOL_TELEMETRY=log` shows zero connects and a JSON payload on stderr.
10. **CI and agent are tags, not consent switches.** Report an enum or boolean derived from a fixed variable list (`CI`, `GITHUB_ACTIONS`, `GITLAB_CI`, `TF_BUILD` ...; agents `CLAUDECODE`, `GITHUB_COPILOT_CLI_MODE`, `CURSOR_EDITOR`, `GEMINI_CLI`); never the variable value; CI never prompts and never arms. Rationale: .NET and Nx exemplars; value leakage. Verify: `grep -nE 'CLAUDECODE|GITHUB_ACTIONS' <src>` shows the variable used as a boolean test only; payload fixture contains no raw value.
11. **Installers read the same ladder before the first byte.** An install-time event honours `DO_NOT_TRACK` and the tool variable from the installer's own environment, and never sends before the notice. Rationale: .NET asks users to set the variable before install; LF review question. Verify: run the installer with `DO_NOT_TRACK=1` under strace: zero connects to the telemetry host.
12. **Update checks are disclosed separately.** List the update check in the telemetry page with what it reveals (IP, version, time), give it its own off switch, and gate it by offline mode. Rationale: same disclosure class as a usage ping. Verify: telemetry page contains an "update check" row; `--offline` run has zero connects.
13. **Children keep the environment.** Do not remove `DO_NOT_TRACK` or the tool's own off variable from the child env; forward another tool's off variable only through a documented opt-in option. Rationale: turbo's shim is the only exemplar that forces variables, and only for its own binary. Verify: a child printing `env` shows `DO_NOT_TRACK` unchanged; `grep -nE 'env_remove|env_clear' <src>` hits are reviewed for telemetry variables.
14. **Identity is earned.** A per-install id lives in a deletable file, is created only after arming, and the docs say how to reset it; collection never starts a file write before arming. Rationale: GDPR recital 30 (online identifiers) and ePrivacy 5(3) (storing on the terminal). Verify: unarmed run in a fresh HOME leaves no new file (`find $HOME -newer marker -type f`).
15. **Law statements carry a date and a status.** Any sentence about GDPR, ePrivacy, the Digital Omnibus or GPC carries a source URL and "as of YYYY-MM-DD"; the Omnibus is described as a proposal until Parliament and Council adopt it. Rationale: it was still in negotiation on 2026-10-25. Verify: `git ls-files -z -- skills rules | xargs -0 -r grep -nE 'Omnibus'` hits each carry a date within 90 days.
16. **One verification row per off source.** A tool's test suite contains a table-driven test with one row for each documented off source, each asserting zero outbound connections, plus a positive control that must send to a local listener. Rationale: a ladder that is not exercised drifts (2.10 found the fleet inconsistency on `OTEL_LOGS_EXPORTER`). Verify: the test file has at least as many rows as the Arming table; `grep -c` of rows against doc rows.
17. **Owner decisions are recorded, not inferred.** The rule states the default (opt-in), lists "opt-out exception" as an owner-only decision, and records who decided and when. Rationale: 7 of 10 exemplars chose opt-out and an AI agent will copy the majority. Verify: reviewer greps the tool's telemetry page for the decision line.

## AI-agent angle

| Typical mistake | Why it compiles and is wrong | Smallest check |
|---|---|---|
| Implements opt-out by default because most exemplars do | Majority copy; compiles; contradicts LF policy and the fleet | Harness control row: unset everything, assert zero connects |
| Reads `DO_NOT_TRACK` as `== "1"` only (dagger) | Matches the spec letter; `true`, `yes` still send | Rows `DO_NOT_TRACK=true`, `TRUE`, `yes` |
| Copies gh's `GH_TELEMETRY` over `DO_NOT_TRACK` | Looks like "specific beats general"; sends after a global opt-out | Row `TOOL_TELEMETRY=1 DO_NOT_TRACK=1` expects 0 connects |
| Arms telemetry when `OTEL_EXPORTER_OTLP_ENDPOINT` is set | OTel SDK defaults auto-configure exporters; CI sets it for other tools | Row with endpoint only, no tool var: 0 connects |
| Treats `OTEL_SDK_DISABLED=1` or `=yes` as spec behaviour, or ignores it entirely because the SDK "handles it" | Spec says only `true`; the Rust OTLP crate does not read it (per the grim comment at `env.rs`, "the OTLP crate ignores it") | Row `OTEL_SDK_DISABLED=true` and `1` |
| Debug flag that logs and sends (brew's `HOMEBREW_ANALYTICS_DEBUG`) | "Debug" sounds read-only | Inspect row: 0 connects, JSON on stderr |
| Prints the notice and sends in the same run | Next.js and .NET do; looks fine | Fresh-HOME pty run: 0 connects on the first run |
| Hard-codes `consoledonottrack.com` as the spec link | Older tool comments (dagger) do; the domain now serves unrelated content | `grep -rn consoledonottrack` finds nothing in new text; use `donottrack.sh` |
| States the Digital Omnibus "removes the cookie banner" or "is law" | Press summaries of the 2025 proposal; Council mandate is dated 2026-10-21, Parliament has no position | Every law claim carries a date and "proposal" |
| Puts the raw `CLAUDECODE` or `CI` value in an attribute | The .NET table lists the variable, reads like "report it" | Payload fixture assertion: tag is one of an enum |
| Strips the child environment (`env_clear`) and loses `DO_NOT_TRACK` | Good for secrets, breaks opt-out inheritance | Child `env` test shows `DO_NOT_TRACK` survives |
| Writes the installation id file before arming | Generic "create id on first run" pattern (gh does it silently) | Unarmed run in fresh HOME: no new files |

## Contested / evolving

- Opt-in versus opt-out: practice is split 7 to 3 among the audited tools, and the vendor-with-legal-team exemplars are opt-out; the institutional sources (LF, Mozilla Category 3 and 4, donottrack.sh's own advice, Go's 2023 revision) trend toward opt-in or local-first. Trending slowly toward more opt-out disclosure, not more opt-in: gh announced opt-out usage telemetry on 2026-04-22 (v2.91.0), the newest data point, and it cuts against the trend.
- Specific variable versus `DO_NOT_TRACK`: gh ranks its own variable first; fleet and turborepo let the global opt-out win. No standard exists. DO_NOT_TRACK has no versioned spec and only one defined value.
- OTEL_SDK_DISABLED strictness: the spec says only `true`; fleet tools accept more. The spec statement was read from `main` on 2026-12-04; a future release could widen it (UNVERIFIED trend).
- Agent detection: .NET 10 reads four agent variables; no standard variable exists, and each tool uses its own name (`CLAUDECODE`, `CURSOR_EDITOR`). Expect the list to grow; treat it as data, dated.
- Law: the Digital Omnibus is in negotiation (Council mandate 2026-10-21, Parliament undecided as of the newest source); moving device-access rules between GDPR and ePrivacy is still open. Refresh before any rule cites it; the marketing-measurement skill's 90-day refresh cadence for dated facts applies (`SKILL.md`, "Dated facts").
- Per-event CI gating (turbo) versus global CI handling: only turbo drops events by CI flag; the rest tag. Insufficient data to choose.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://donottrack.sh/ | DO_NOT_TRACK spec page (primary) | undated, fetched 2026-12-04 | Single defined value `1`; opt-in advice |
| https://go.dev/doc/telemetry | Go telemetry doc (primary) | Go 1.23+ era | `local` default, `on`, `off` |
| https://research.swtch.com/telemetry-opt-in | Russ Cox on opt-in, with numbers | 2023 | Sample-size arithmetic |
| https://blog.github.com/changelog/2026-04-22-github-cli-opt-out-usage-telemetry/ | gh telemetry changelog (primary) | 2026-04-22, gh v2.91.0 | Default, `GH_TELEMETRY=log` |
| https://docs.github.com/en/github-cli/github-cli/github-cli-telemetry | gh telemetry docs (primary) | live 2026-12-04 | Env over config; no variable ranking |
| https://raw.githubusercontent.com/cli/cli/trunk/pkg/cmd/root/help_topic.go | gh `help environment` source (primary) | HEAD 9171e63 | The documented ranking that settles the conflict |
| https://raw.githubusercontent.com/cli/cli/trunk/internal/telemetry/telemetry.go | gh state parsing (primary) | HEAD 9171e63 | Order and value parsing |
| https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry | .NET SDK telemetry doc (primary) | ms.date 2026-10-01 | Notice text, CI list, LLM detection, install-time event |
| https://docs.brew.sh/Analytics | Homebrew analytics doc (primary) | live 2026-12-04 | Notice before send, debug mode, retention |
| https://github.com/Homebrew/brew/blob/master/Library/Homebrew/cmd/update-report.rb | brew notice code (primary) | HEAD 9891bdc | `analytics_message` lines 471-498 |
| https://nextjs.org/telemetry | Next.js telemetry doc (primary) | live 2026-12-04 | `NEXT_TELEMETRY_DEBUG` never sends |
| https://nx.dev/docs/reference/telemetry | Nx telemetry doc (primary) | live 2026-12-04 | CI only with explicit true |
| https://code.visualstudio.com/docs/configure/telemetry | VS Code telemetry doc (primary) | live 2026-12-04 | `telemetryLevel`, `--telemetry`, Show Telemetry |
| https://astro.build/telemetry/ | Astro telemetry page (primary) | live 2026-12-04 | `ASTRO_TELEMETRY_DISABLED`, debug |
| https://docs.astro.build/en/reference/cli-reference/ | Astro CLI reference (primary) | live 2026-12-04 | CI disable advice |
| https://raw.githubusercontent.com/vercel/turborepo/main/crates/turborepo-telemetry/src/config.rs | turborepo consent code (primary) | HEAD 66c6d8a | Env over file, `1|true`, notice stamp |
| https://github.com/dagger/dagger/blob/main/analytics/analytics.go | dagger `DoNotTrack` (primary) | HEAD 619f6bd | `== "1"` only |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md | OTel SDK env spec (primary) | main, 2026-12-04 | Boolean parsing, `OTEL_SDK_DISABLED` |
| https://www.linuxfoundation.org/legal/telemetry-data-policy | LF telemetry policy (primary) | live 2026-12-04 | "should not collect" by default |
| https://wiki.mozilla.org/Data_Collection | Mozilla data categories (primary) | live 2026-12-04 | Category-to-default mapping |
| https://about.gitlab.com/blog/update-free-software-and-telemetry/ | GitLab reversal post (primary) | 2019-10-10, updates to 10-29 | Dated reversal and commitments |
| https://www.theregister.com/2019/10/30/gitlab_backtracks_on_plan_to_add_usage_telemetry_after_user_protests/ | Press account of the reversal | 2019-10-30 | Staff demanded opt-in |
| https://www.privacy-regulation.eu/en/recital-30-GDPR.htm | GDPR recital 30 text | GDPR 2016/679 | Online identifiers |
| https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32002L0058 | ePrivacy Directive (2002 original) | 2002; 2009 amendment not retrieved | Article 5(3) structure |
| https://ppc.land/eu-council-agrees-4-month-cookie-re-ask-wait-for-digital-omnibus-talks/ | Secondary summary of the Council mandate | 2026-10-25 | Omnibus status, dates |
| https://globalprivacycontrol.org/ | GPC site | W3C work item 2024-11 | Browser signal, CLI analogue |
| .agents/research/telemetry-audit/exemplars.md, catalog-inventory.md | Grounding audits (local) | 2026-12-04 | Exemplar file:line, dangling pointer |
