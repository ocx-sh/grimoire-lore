---
title: Telemetry exemplar audit - how real developer tools implement usage telemetry and CI/build observability
agent: telemetry exemplar auditor (worker)
model: claude-sonnet-5-5
scope: 20 shallow clones (19 telemetry-bearing, 1 negative control) of widely used developer tools; usage telemetry (10) and observability tooling (9); all HEAD of default branch as of 2026-12-03 unless a date is given
method: |
  Clones: `git clone --depth 1 https://github.com/<org>/<repo> ~/.cache/research-lang/exemplars/telemetry/<name>` (disk-backed, left in place; no clone code run, built or installed).
  Evidence: `grep -rn`, `sed -n`, `ls`, `git log -1 --format=%cs` inside each clone. All paths below are relative to
  `~/.cache/research-lang/exemplars/telemetry/<name>/`; upstream URL = `https://github.com/<org>/<repo>/blob/HEAD/<path>#L<line>`.
  Counts (section 5) come from: `grep -rIl DO_NOT_TRACK <clone>` (per clone), `grep -rn "TRACEPARENT" <clone>` (per clone), reading each consent function.
  Not done: live telemetry web pages were NOT fetched (code vs in-repo docs only); no network traffic was captured; Gradle build scans, Pulumi, Ansible callback, docker/buildx were not sampled (time-boxed; substitutes below).
---

# Telemetry exemplar audit

Headline (2026-12-03, from the clones):

- Usage telemetry: **7 of 10 are opt-out, 3 are opt-in** (nx, angular, go upload). The program brief's "opt-in usage telemetry" is the minority design, not the norm.
- `DO_NOT_TRACK` is honoured by **3 of 10** usage tools (turborepo, dagger, gh) and **0 of 9** observability tools. Every other tool has a private env var (`NEXT_TELEMETRY_DISABLED`, `DOTNET_CLI_TELEMETRY_OPTOUT`, `HOMEBREW_NO_ANALYTICS`, `NG_CLI_ANALYTICS`, `TURBO_TELEMETRY_DISABLED`, `GH_TELEMETRY`).
- Only **1 of 10** usage tools ships an identifier that is neither random nor salted-hash-by-design (dotnet MAC hash); **1** reverses by design (dagger git remote is base64, not hashed).
- `TRACEPARENT` is read from env by **5 of 19** tools (dotnet, otel-cli, buildkit, maven extension, pytest-otel); injected into children by **3** (otel-cli exec, buildkit, jenkins). Deterministic trace ids from pipeline ids exist in **2** (collector githubreceiver, gitlabreceiver); buildevents takes a caller-chosen trace id argument.
- Spool/defer to disk: **dotnet, next.js, go** (3); **bazel** defers across invocations (`--bes_upload_mode`). Detached child sender: **next.js, go, gh, brew(curl)** (4).
- Negative control: **uv has no telemetry** (`grep -rIli telemetry uv --include=*.md --include=*.rs --include=*.toml` matches 5 files, all lock-file snapshots of third-party projects, e.g. `crates/uv/tests/it/snapshots/it__ecosystem__sentry-lock-file.snap`).

Substitutions: uv has no telemetry (kept as control); rustup has no usage telemetry, only a build-time `otel` tracing feature (kept as observability exemplar); gatsby, hashicorp checkpoint, Gradle build scan, Pulumi, Ansible callback not sampled.

---

## 1. Usage telemetry exemplars

### 1.1 Homebrew/brew (Ruby/Bash) - opt-out, notice-before-send
Upstream: https://github.com/Homebrew/brew ; clone `brew/` (HEAD 2026-12-03). Docs: https://docs.brew.sh/Analytics (in-repo `docs/Analytics.md`).
1. Collected: events `:command_run`, `:formula_install`, `:cask_install`, `:build_error`, `:test_bot_test` (`Library/Homebrew/utils/analytics.rb:29-60,100,187-224`). Tags (low cardinality): `ci`, `prefix` (only default prefix, else literal `custom-prefix`), `default_prefix`, `developer`, `devcmdrun`, `arch`, `os` (`analytics.rb:441-460`). Fields: `options` with values stripped (`option.sub(/=.*/m, "=")`, `--with-*` dropped, `analytics.rb:~196-211`), package, tap_name (public taps only, `should_report_analytics?`). Env-config sampling: one random `HOMEBREW_*` var name plus `default|non_default|unset`, never the value (`analytics.rb:~213-223`; `docs/Analytics.md:37-39`). NOT collected (docs): user id, IP field, build logs, exception details (`docs/Analytics.md:~44-48`).
2. Consent: opt-out, but **nothing is sent until a notice has been shown**. `update-report.rb:471-497`: text "Homebrew collects anonymous analytics. Read the analytics documentation (and how to opt-out) here: https://docs.brew.sh/Analytics  No analytics have been recorded yet (nor will be during this `brew` run)." Rings the terminal bell, sets `HOMEBREW_NO_ANALYTICS_THIS_RUN=1` for that run, marks messages seen only `if $stdout.tty?` (`update-report.rb:497-498`). Shell gate: `utils/analytics.sh:19-30` (`HOMEBREW_NO_ANALYTICS` set -> return; message not seen or `analyticsdisabled=true` -> `HOMEBREW_NO_ANALYTICS_THIS_RUN=1`). Disable: env `HOMEBREW_NO_ANALYTICS` (`env_config.rb:533-537`), `brew analytics off` -> git-config `homebrew.analyticsdisabled=true` (`analytics.rb:297-301`), `HOMEBREW_NO_ANALYTICS_THIS_RUN`, `HOMEBREW_NO_ANALYTICS_MESSAGE_OUTPUT` (installer use, `analytics.rb:277-281`). Precedence in `disabled?` (`analytics.rb:265-270`): env first, then stored setting. `DO_NOT_TRACK`: not read (0 hits in `Library/` and `docs/`). CI: **tagged** (`ci: ENV["CI"].present?`, `analytics.rb:205,448`), not disabled.
3. Identity: none. Legacy `homebrew.analyticsuuid` and `~/.homebrew_analytics_user_uuid` are actively **deleted** (`analytics.sh:8-17`, `analytics.rb:303-306`; `enable!`/`disable!` also delete). Timestamp trick: each event gets its own second so InfluxDB does not merge points (`analytics.rb:67-70`).
4. Transport: InfluxDB line protocol over HTTPS POST to `https://analytics.brew.sh/api/v2/write?bucket=analytics&precision=s` (`analytics.rb:13-16,90`). `curl --max-time 3`, batches capped at 64KiB (`analytics.rb:19,74-78`). Sent by `spawn curl ... ; Process.detach(pid)` with stdout/stderr to `File::NULL` (`analytics.rb:112-114`) so it never blocks exit; failures swallowed (`:116-117`). Offline: dropped silently. Debug: `HOMEBREW_ANALYTICS_DEBUG=1` sends synchronously and prints (`:99-110`).
5. Correlation: none by design.
6. Shutdown: no flush; fire-and-forget detached curl.
7. Docs vs code: match on notice-before-send, no id, 3s timeout, low-cardinality tags, `custom-prefix`. Docs say code is authoritative on conflict (`docs/Analytics.md:~50-51`). Retention 365 days (docs only, unverifiable).

### 1.2 vercel/next.js (TypeScript) - opt-out, per-install random id + salted hashes
Upstream: https://github.com/vercel/next.js ; clone `next.js/` (2026-12-03). Docs URL printed by code: https://nextjs.org/telemetry (`packages/next/src/telemetry/storage.ts:130`).
1. Collected: events `NEXT_CLI_SESSION_STARTED/STOPPED`, `NEXT_BUILD_COMPLETED`, `NEXT_BUILD_FAILED`, `NEXT_BUILD_OPTIMIZED`, `NEXT_BUILD_FEATURE_USAGE`, `NEXT_TYPE_CHECK_COMPLETED`, `NEXT_LINT_CHECK_COMPLETED`, `NEXT_ANALYZE_COMPLETED`, `NEXT_PACKAGE_DETECTED`, `NEXT_SWC_LOAD_FAILURE`, `NEXT_SWC_PLUGIN_DETECTED`, `NEXT_MCP_TOOL_USAGE` (`telemetry/events/*.ts`). Meta on every payload (`anonymous-meta.ts:10-23,34-52`): `systemPlatform`, `systemRelease`, `systemArchitecture`, `cpuCount`, `cpuModel`, `cpuSpeed`, `memoryInMb`, `isDocker`, `isNowDev`, `isWsl`, `isCI`, `ciName`, `nextVersion`, **`agentName`** (AI coding agent detection via `@vercel/detect-agent`, `agent-name.ts:1,19`). Note cpuModel and exact memory are fingerprinting-grade.
2. Consent: opt-out. First-run text (`storage.ts:119-130`): "Attention: Next.js now collects completely anonymous telemetry regarding usage. This information is used to shape Next.js' roadmap and prioritize features. You can learn more, including how to opt-out ... https://nextjs.org/telemetry". Notice stamped as `telemetry.notifiedAt` (`:19,117`) but **events are not held back** during the notice run (unlike brew). Disable: env `NEXT_TELEMETRY_DISABLED` (any truthy string, read in constructor so `.env` loads first, `:78-81,157`), `next telemetry disable` -> conf key `telemetry.enabled=false` (`:15,167-174`). Precedence: env wins, then preferences conf (`isDisabled`, `:156-165`). `DO_NOT_TRACK`: 0 hits. CI: **tagged** (`isCI`, `ciName`), not disabled; in CI/Docker the conf is stored in `<distDir>/cache` instead of the user dir (`:40-48`), so the anonymous id is per build cache.
3. Identity: `telemetry.anonymousId = randomBytes(32).toString('hex')` (`:134-141`), `telemetry.salt = randomBytes(16)` never sent (`:145-153`), per-process `sessionId = randomBytes(32)` (`:97`). Stored via the `conf` package (OS user config dir, project name `nextjs`, `:53`). Project id = sha256(salt + `git config --local --get remote.origin.url` | `REPOSITORY_URL` | cwd) (`:180-196`, `project-id.ts:14-47`, git call timeout 1000 ms). No rotation.
4. Transport: POST JSON `https://telemetry.nextjs.org/api/v1/record` (`post-telemetry-payload.ts:42`), `AbortSignal.timeout(5000)` (`:37`), `async-retry` with `retries: 1, minTimeout: 500` (`:56`); body `{context:{anonymousId,projectId,sessionId}, meta, events:[{eventName,fields}]}` (`storage.ts:370-382`). Hard 5 s abort also on `record` (`:385-388`). Failures swallowed (`:58-60`). **Detached spool pattern**: `flushDetached` writes `_events_<pid>_<rand8hex>.json` to `<distDir>/cache` and `spawn(process.execPath, ['detached-flush', ...], {detached:true, windowsHide:true})` (`:254-327`); child self-terminates after 10 minutes (`detached-flush.ts:9`), deletes the file on success (`:45`). Debug: `NEXT_TELEMETRY_DEBUG` prints `[telemetry] {json}` to stderr instead of sending (`:344-362`).
5. Correlation: `sessionId` only; no W3C context.
6. Shutdown: `flush()` awaits the in-flight queue (`:247-249`) bounded by the 5 s abort; long-running dev server uses the detached path instead.
7. Docs vs code: in-repo docs only mention telemetry in passing (`docs/.../agentFeedback.mdx:85`: disabling telemetry also removes the agent-feedback block outside CI). Live page unverified.

### 1.3 dotnet/sdk (C#) - opt-out, OTel inside the CLI itself
Upstream: https://github.com/dotnet/sdk ; clone `dotnet-sdk/` (2026-12-03). Docs: https://aka.ms/dotnet-cli-telemetry ; in-repo `documentation/project-docs/telemetry.md`.
1. Collected: OTel spans/metrics via `Activities.Source`, `PerformanceSource`, service name `dotnet-cli` (`src/Cli/dotnet/Telemetry/TelemetryClient.cs:109-125`). Common properties (`TelemetryCommonProperties.cs:36-59,61-85`): `OS Version`, `OS Platform`, `OS Architecture`, `Output Redirected`, `Runtime Id`, `Product Version`, `Telemetry Profile` (env `DOTNET_CLI_TELEMETRY_PROFILE`), `Docker Container`, `Continuous Integration`, **`llm`** (AI agent detector, `LLMEnvironmentDetectorForTelemetry.cs:31-50`: claude, cursor, gemini, copilot-cli, codex, ...), `Current Path Hash` (unsalted sha256 of cwd, `:73`), `Machine ID`, `Machine ID Old`, `devdeviceid`, `Kernel Version`, `Libc Release/Version`, `SessionId`, `CopilotAgentSessionId` (hashed unless a canonical UUID, `:96-105`). Allow-lists decide which command args/first options are sent (`AllowListToSendFirstArgument.cs`, `AllowListToSendFirstAppliedOptions.cs`, `TelemetryFilter.cs`).
2. Consent: opt-out. First-run text (`src/Cli/Microsoft.DotNet.Configurer/LocalizableStrings.resx:131-135`): "Telemetry --------- The .NET tools collect usage data in order to help us improve your experience. It is collected by Microsoft and shared with the community. You can opt-out of telemetry by setting the DOTNET_CLI_TELEMETRY_OPTOUT environment variable to '1' or 'true' using your favorite shell. Read more ... https://aka.ms/dotnet-cli-telemetry". Sentinel file via `FirstTimeUseNoticeSentinel` (`dotnet/FirstRunExperience.cs:74`). Disable: env `DOTNET_CLI_TELEMETRY_OPTOUT` (`Common/EnvironmentVariableNames.cs:18`; `TelemetryClient.cs:180-187`); **default compiled in**: `CompileOptions.TelemetryOptOutDefault` - telemetry only on in official CI-built binaries, so source builds and tests send nothing (`:181-183`). `DO_NOT_TRACK`: 0 hits. CI: **tagged** and behaviour changes: CI detection list `TF_BUILD, GITHUB_ACTIONS, APPVEYOR, CI, TRAVIS, CIRCLECI`, all-present pairs `CODEBUILD_BUILD_ID+AWS_REGION`, `BUILD_ID+BUILD_URL`, `BUILD_ID+PROJECT_ID`, plus `TEAMCITY_VERSION`, `JB_SPACE_API_URL` (`Cli/Microsoft.DotNet.Cli.Definitions/Telemetry/CIEnvironmentDetectorForTelemetry.cs:12-39`); in CI the persist-on-shutdown storage is disabled and flush is synchronous (`TelemetryClient.cs:140-142,267-277`).
3. Identity: `devdeviceid` = random GUID cached in registry `HKCU\SOFTWARE\Microsoft\DeveloperTools` (Windows) or `~/.cache/deviceid` (Linux) or `~/Library/Application Support/Microsoft/DeveloperTools` (macOS) (`DevDeviceIDGetter.cs:10-35,44,60,71`); if caching fails the id is `""` (never sends a non-stored id, `:27-31`). `Machine ID` = sha256 of the **MAC address** (unsalted) or random GUID if unavailable (`TelemetryCommonProperties.cs:112-122`), cached at `<dotnet profile>/MachineId.v1...` (`:77`). Session id: caller-supplied, else env `DOTNET_CLI_TELEMETRY_SESSIONID`, else new GUID (`TelemetryClient.cs:204-208`).
4. Transport: Azure Monitor exporter (only in Microsoft-built binaries, `#if MICROSOFT_ENABLE_TELEMETRY_AZURE_MONITOR`, `:37-157`) with **on-disk persistent retry storage** `<profile>/TelemetryStorageService` or env `DOTNET_CLI_TELEMETRY_STORAGE_PATH` (`:39-42,152`); `Retry.NetworkTimeout = shutdown timeout` (`:153`); `ShutdownDrainBudgetMilliseconds=0` "background upload will occur next time" (`:141`). OTLP export is **opt-in via standard env**: enabled if `DOTNET_CLI_TELEMETRY_ENABLE_EXPORTER` or any standard `OTEL_EXPORTER_OTLP_*` var is set and `OTEL_SDK_DISABLED` is not (`:54-56,67`). Local audit log: `DOTNET_CLI_TELEMETRY_LOG_PATH` (`:44,132-135`). `DOTNET_CLI_TELEMETRY_DISABLE_TRACE_EXPORT` (`:45`).
5. Correlation: parent context from AppContext runtime properties first (AOT bridge), then env `TRACEPARENT` / `TRACESTATE` (`:217-257`); composite propagator `TraceContextPropagator + BaggagePropagator` (`:251`); `ActivityKind.Server` when parent is remote (`:259-260`); session id env `DOTNET_CLI_TELEMETRY_SESSIONID`.
6. Shutdown (`:262-316`): CI or OTLP -> `Shutdown(5000 ms)` default, tunable `DOTNET_CLI_TELEMETRY_SHUTDOWN_TIMEOUT_MS` (`:59-82,267-277`); non-zero exit -> 300 ms traces / 10 ms metrics (`:278-297`); success locally -> **100 ms** only to persist to disk (`LocalTracePersistenceTimeoutMilliseconds=100`, comment: 10 ms interrupted the atomic write, `:23,298-304`); registered on `ProcessExit` and in `Program.Shutdown` (`dotnet/Program.cs:222-237`).
7. Docs vs code: in-repo doc exists and lists env controls; code adds undocumented-in-this-audit variables (STORAGE_PATH, SHUTDOWN_TIMEOUT_MS). Live page unverified.

### 1.4 golang/telemetry (Go) - local counters by default, upload opt-in
Upstream: https://github.com/golang/telemetry ; clone `golang-telemetry/` (2026-12-02). Docs: https://go.dev/doc/telemetry (referenced in `internal/chartconfig/chartconfig.go`; not fetched).
1. Collected: only **counters** and stack counters named in an allow-list "chart config" (`internal/chartconfig`, `internal/configstore`); API `counter.Inc(name)` (`counter/counter.go:22`), `NewStack(name, depth)` (`:77`). Reports: weekly, per program, counters only.
2. Consent: three modes `on | local | off` (`mode.go:9-27`); **default `local`** = collect to local files, never upload (`internal/telemetry/dir.go:128-131`). `off` stops everything including crash monitoring (`start.go:~152-157`). Stored in `<os.UserConfigDir()>/go/telemetry/mode` as `"<mode> <YYYY-MM-DD>"`; `SetMode` records the date so enabling `on` resets the upload clock (`dir.go:51-55,78-113`). No env var in this repo disables it (0 hits for `DO_NOT_TRACK`; no `GOTELEMETRY*` read in the library). CI: no special handling here.
3. Identity: **no persistent id**. Each report carries `X`, a fresh cryptographically random float in [0,1] used for server-side sampling (`internal/upload/reports.go:318-342`); reports with `X > SampleRate` are not uploadable (`:147-148`).
4. Transport: upload to `https://telemetry.go.dev/upload` (`internal/upload/run.go:81`, override `Config.UploadURL`, `start.go:60`). Upload is done by a **re-exec'd telemetry child**: `exec.Command(exe, "** telemetry **")` with `GO_TELEMETRY_CHILD_UPLOAD=1`, `cmd.Dir = LocalDir`, logging to a file not inherited stderr (`start.go:140-200`); parent acquires an upload token at most once per 24 h (`start.go:~318 const period = 24 * time.Hour`). Counters are mmap-ed files rotated weekly (`internal/counter/file.go:138-215`) - this is the **disk spool**; offline means they simply accumulate; stale files older than `distantPast = 21 * 24 * time.Hour` are handled (`internal/upload/date.go:19`).
5. Correlation: none (by design).
6. Shutdown: nothing to flush; counters are memory-mapped.
7. Docs vs code: not verifiable offline; in-repo `doc.go`/`mode.go` consistent with the three-mode model.

### 1.5 vercel/turborepo (Rust) - opt-out, honours DO_NOT_TRACK, per-event CI gate
Upstream: https://github.com/vercel/turborepo ; clone `turborepo/` (2026-12-03). Docs: https://turborepo.dev/docs/telemetry (`crates/turborepo-telemetry/src/config.rs:178`).
1. Collected: generic key/value events (`events/generic.rs`, `repo.rs`, `task.rs`, `command.rs`): e.g. keys `package_manager`, `repo_type`, `workspace_count`, `framework`, `env_mode`, `file_hash_method`, `error`, `execution`, `platform`, `cpu_count`, `turbo_version` (`events/repo.rs:85-175`, `events/generic.rs:102-154`). Each event is `Sensitive` (value passed through salted sha256, task and package names) or `NonSensitive` (`events/generic.rs:~55-65`).
2. Consent: opt-out; config `telemetry_enabled: true` default (`config.rs:49`). Alert (`config.rs:141-190`): "Attention: Turborepo now collects completely anonymous telemetry regarding usage. ... https://turborepo.dev/docs/telemetry"; shown once, timestamp `telemetry_alerted`. Disable: env `DO_NOT_TRACK` or `TURBO_TELEMETRY_DISABLED`, values `1|true` only (`config.rs:23-25,265-269`); `turbo telemetry disable`; notice suppress `TURBO_TELEMETRY_MESSAGE_DISABLED` (`:24,201-206`); debug `TURBO_TELEMETRY_DEBUG` (`:22`). Precedence: env (either) disables regardless of file (`config.rs:197-198` `!is_disabled_by_env() && telemetry_enabled`). Child `turbo` processes spawned by the shim are forced `DO_NOT_TRACK=1` and `TURBO_TELEMETRY_DISABLED=1` so telemetry is not double-counted (`crates/turborepo-shim/src/managed_run.rs:299-300`). CI: **tagged `is_ci`** and per-event `send_in_ci` flag: events not marked are dropped in CI (`events/task.rs:54`, `events/repo.rs:76`).
3. Identity: `telemetry_id = sha256(salt + uuid4)`; `telemetry_salt = uuid4` never leaves the machine (`config.rs:44-52,28-35,~236-250`); stored at `<config_dir>/turborepo/telemetry.json` (`config.rs:246`). If the salt cannot be read, a fresh temporary salt is used per call so hashed values become unlinkable (`config.rs:~125-135`). No rotation.
4. Transport: HTTPS POST to Vercel API path `/api/turborepo/v1/events` (`crates/turborepo-api-client/src/telemetry.rs:8`). Batching: flush at 10 events (`BUFFER_THRESHOLD`) or 1000 ms after first event (`EVENT_TIMEOUT`), request timeout 10 s (`turborepo-telemetry/src/lib.rs:30-34,223-245`). Offline: dropped (no spool).
5. Correlation: `id`/`parent_id` per event builder (`events/generic.rs:~24-45`) for in-process tree only.
6. Shutdown: `close_with_timeout` = **1000 ms** (`lib.rs:194-205`).
7. Docs vs code: live page unverified; Node port must mirror config (`config.rs:6-9`).

### 1.6 nrwl/nx (TypeScript + Rust) - opt-in per workspace, GA4 Measurement Protocol
Upstream: https://github.com/nrwl/nx ; clone `nx/` (2026-12-03). Privacy URL shown in prompt: https://cloud.nx.app/privacy.
1. Collected: GA4 events/page-views with custom dimensions (`packages/nx/src/native/telemetry/constants.rs:1-40`), common args: workspace id, user id, nx version, package manager name/version, node version, arch, platform, os release, `isCI`, `isNxCloud` (`packages/nx/src/analytics/analytics.ts:100-112`). Perf spans sampled at `PERF_SPAN_SAMPLE_RATE = 0.1` per session (`:60`; `service.rs:363-381`). GA limits enforced: names 40, values 100, 25 events/batch (`constants.rs:9-14`).
2. Consent: **opt-in**. `isAnalyticsEnabled = nxJson?.analytics === true`; unset means no event (`utils/analytics-enabled.ts:3-12`). Prompt (`utils/analytics-prompt.ts:50-66`): "Help improve Nx by sharing usage data / Nx collects usage analytics to help improve the developer experience. / No project-specific information is collected. / Learn more: https://cloud.nx.app/privacy" then confirm "Share usage data with the Nx team?"; cancel = decline; not prompted in CI/non-interactive (`analytics-prompt.ts:12-14`). Disable: `"analytics": false` in `nx.json`. No env var found; `DO_NOT_TRACK`: 0 hits. CI: **tagged and de-identified**: in CI `userId` is undefined because baked-in `/etc/machine-id` would collapse fleets into one GA user (`analytics.ts:89-92`).
3. Identity: workspace id from `generateWorkspaceId` (git-derived digest; if Nx Cloud id/token is used it is re-hashed sha256 since it is a credential, `analytics.ts:78-88`); not a git repo -> no telemetry (`:79-82`); user id = sha256(`machineId|workspaceId`) (`:308-313`) - per workspace, not global.
4. Transport: `https://www.google-analytics.com/g/collect`, GA tracking id `G-BGPKPJK4PY` (`constants.rs:1-2`); **background sender thread** with 50 ms batch interval (`constants.rs:3`, `service.rs:149-154,423-500`); session id rolls after 30 min idle (`constants.rs:6`, `service.rs:568-590`).
5. Correlation: `NX_ANALYTICS_SESSION_ID` env var set on the parent and read by plugin workers/children so all processes share one GA session (`analytics.ts:114-128`) - a custom carrier, not W3C.
6. Shutdown: `process.on('exit', flushAnalytics)` (`analytics.ts:134-136`); native flush uses a rendezvous channel, blocking until the sender replies (`service.rs:285-300`); errors swallowed.
7. Docs vs code: prompt claims "No project-specific information"; workspace id is a one-way digest of git data (code). Live page unverified.

### 1.7 angular/angular-cli (TypeScript) - opt-in prompt, GA, no request timeout
Upstream: https://github.com/angular/angular-cli ; clone `angular-cli/` (2026-12-03). Docs: https://angular.dev/cli/analytics (in prompt); design doc `docs/design/analytics.md`.
1. Collected: GA4 parameters from `analytics-parameters.ts` (command name, option usage dimensions, Node/OS, Angular versions); package names pass an allow-list (`packages/angular/cli/src/analytics/analytics.ts:21-38`).
2. Consent: **opt-in via TTY prompt, default No**. Text (`analytics.ts:79-83`): "Would you like to share pseudonymous usage data about this project with the Angular Team at Google under Google's Privacy Policy at https://policies.google.com/privacy. For more details and how to change this setting, see https://angular.dev/cli/analytics." (`askConfirmation(..., false)`). Prompt only when `isTTY()` (`:75`), so CI/non-TTY stay **unset = no events** (`:163-180`). Disable: env `NG_CLI_ANALYTICS=0|false` (`utilities/environment-options.ts:47`), `ng analytics disable [--global]`, config `cli.analytics=false`. Precedence (`analytics.ts:150-182`): env > **global disabled beats everything** > local; ids: local overrides global when both set. `DO_NOT_TRACK`: 0 hits. CI: `isCI` exists (`environment-options.ts:50`) but consent is simply never collected non-interactively.
3. Identity: `randomUUID()` stored in the workspace/global angular config `cli.analytics` (`analytics.ts:57`); per-project when set locally; session id `randomUUID()` per process (`analytics-collector.ts:49`).
4. Transport: HTTPS POST `www.google-analytics.com/g/collect`, spoofed Chrome user-agent "needed for tech details" (`analytics-collector.ts:177-190`); events joined with `\n` in one body (`:~205`). **No request timeout is set** in `https.request` (0 `timeout` hits in `analytics-collector.ts`); a comment notes the response must be drained "otherwise ... the CLI not to terminate" (`:~192`). Offline: error swallowed (`:164-170`).
5. Correlation: none.
6. Shutdown: caller awaits `flush()` (`:136-150`); with no timeout an unreachable GA can stall CLI exit until OS TCP timeout (inferred, not run).
7. Docs vs code: design doc in-repo; live page unverified.

### 1.8 microsoft/vscode (TypeScript) - opt-out ladder, OSS build logs only
Upstream: https://github.com/microsoft/vscode ; clone `vscode/` (2026-12-03). Docs: https://code.visualstudio.com/docs/configure/telemetry (not fetched).
1. Collected: events with GDPR annotations per call site (`gdprTypings.ts`); common properties `common.machineId` (MAC hash), `common.sqmId`, `common.devDeviceId`, `sessionID = uuid + Date.now()`, `commitHash` (`src/vs/platform/telemetry/common/commonProperties.ts:34-43`).
2. Consent: setting `telemetry.telemetryLevel` = `all|error|crash|off` mapped to `USAGE=3, ERROR=2, CRASH=1, NONE=0` (`telemetry.ts:110-119`; `telemetryService.ts:337-344`). **Default (undefined) = on/usage** (`telemetryUtils.ts:149`). Deprecated `telemetry.enableTelemetry=false` or `telemetry.enableCrashReporter=false` force NONE (`:143-146`). CLI `--disable-telemetry` and product.json `enableTelemetry` gate everything (`:96-102`). **Open-source builds only log**: not built, or no ARIA key -> "logging only" (`:111-125`). `DO_NOT_TRACK`: 0 hits. CI: not special-cased.
3. Identity: machineId/sqmId/devDeviceId pseudonymous ids classified `EndUserPseudonymizedInformation` (`commonProperties.ts:34-38`).
4. Transport: 1DS (`@microsoft/1ds-post-js`) channel with `flush()` (`common/1dsAppender.ts:44-46,153`); offline queueing is the 1DS SDK's behaviour (not read here).
5. Correlation: `sessionID` per window.
6. Shutdown: `flush()` on appender (`1dsAppender.ts:153`); timeout not measured.
7. Docs vs code: the setting description embeds a table of data per level (`telemetryService.ts:293-313`) - docs live in the product.

### 1.9 cli/cli (Go) - opt-out, detached child sender, `log` mode
Upstream: https://github.com/cli/cli ; clone `cli-cli/` (2026-12-03). Docs: https://cli.github.com/telemetry (`pkg/cmd/root/help_topic.go:136-142`).
1. Collected: common dimensions `device_id`, `invocation_id`, `os`, `architecture` (+ caller additions) (`internal/telemetry/telemetry.go:~232-248`); command-specific events recorded via the `ghtelemetry.Service`. Payload type `SendTelemetryPayload`.
2. Consent: **opt-out**, config key `telemetry` default `"enabled"`, allowed `enabled|disabled|log` (`internal/config/config.go:1019-1026`). Precedence **documented in code** (`internal/telemetry/telemetry.go:104-148`): `GH_TELEMETRY` (falsey `"", 0, false, no, disabled, off` -> disabled; `log` -> print; anything else -> enabled) > `DO_NOT_TRACK` (`1|true`) > config value. Help text: "`GH_TELEMETRY`: set to `log` to print telemetry data to standard error instead of sending it ... Takes precedence over `DO_NOT_TRACK`" (`help_topic.go:125-129`). CI: no special-casing found (`grep -rn "IsCI\|\"CI\"" internal/telemetry`: 0 hits). Sampling: `WithSampleRate(0-100)` decided by `uuid.NewSHA1(Nil, invocationID)` bucket so a whole invocation is in or out (`telemetry.go:~211-240`); auth/skills/copilot commands force `SAMPLE_ALL` (`pkg/cmd/auth/login/login.go:137`).
3. Identity: `device_id` = random UUID in `<state dir>/device-id`, created atomically (temp file + `os.Link`, loser reads winner) (`telemetry.go:30-85`); falls back to the literal `"<unknown>"` on error (`:~231`). `invocation_id = uuid.NewString()` per run. No rotation.
4. Transport: protobuf (Twirp) client to `https://cafe.github.com`, override `GH_TELEMETRY_ENDPOINT_URL` (`pkg/cmd/send-telemetry/send_telemetry.go:21,54,85`), `http.Client{Timeout: 2s}` (`:77-78`). **Sender is a detached child**: `exec.Command(executable, "send-telemetry")`, payload on stdin, stdout `io.Discard`, `Setpgid:true` so terminal SIGINT/SIGHUP do not reach it (`telemetry.go:~432-460`, `detach_unix.go`; Windows variant `detach_windows.go`). Empty payloads spawn nothing (`GitHubFlusher`, `:201-208`).
5. Correlation: `invocation_id` only.
6. Shutdown: parent spawns and exits; no flush wait.
7. Docs vs code: precedence in code matches the help topic; live telemetry page unverified.

### 1.10 dagger/dagger (Go) - opt-out, DO_NOT_TRACK == "1" only, reversible git remote
Upstream: https://github.com/dagger/dagger ; clone `dagger/` (2026-12-03). Docs: FAQ `docs/versioned_docs/version-0.21/introduction/faq.mdx:36-38` ("Dagger implements the Console Do Not Track (DNT) standard ... `DO_NOT_TRACK=1`").
1. Collected (`analytics/analytics.go:28-45`): event `type`, `properties`, `device_id`, `session_id`, `client_version/os/arch`, `ci`, `ci_vendor`, **`git_remote_encoded`**, **`git_author_hashed`**.
2. Consent: opt-out, no notice in this file. Disable: only `os.Getenv("DO_NOT_TRACK") == "1"` (`:74-77`) - `true` is **not** honoured. CI: tagged (`ci`, `ci_vendor`).
3. Identity: `device_id` = `machineid.ProtectedID("dagger")` (HMAC of the OS machine id with app name; `engine/telemetry/labels.go:138-141`); git author email -> unsalted `sha256` (`analytics.go:151-153`); git remote -> `fmt.Sprintf("%x", base64.StdEncoding.EncodeToString(remote))` (`:148-150`), i.e. **hex of base64, trivially reversible, not a hash**.
4. Transport: `POST https://api.dagger.cloud/analytics` (`:25`), flush interval 1 s (`:23`), **first event uploaded immediately while the command runs** so short CLIs do not pay a round trip at exit (`:164-177`), `closeTimeout = 1s` (`:24`), noop tracker when DNT (`:109-112`).
5. Correlation: `TRACEPARENT` const `OTelTraceParentEnv` (`engine/consts.go:63`); nested sessions inherit the parent trace (`engine/archive/manager.go:272-277`). OTLP export is separate: standard `OTEL_EXPORTER_OTLP_*`, `OTEL_BLRP_*` read for log batching (`engine/telemetry/logbatch.go:40-53`, `workload_export.go:90-115`).
6. Shutdown: `Close()` drains within 1 s.
7. Docs vs code: FAQ says `DO_NOT_TRACK=1`; code accepts exactly `1`. Consistent but narrower than turborepo/gh.

---

## 2. Observability exemplars (CLIs, pipelines, build tools)

These are not consent-gated: "enabled" means the operator configured an endpoint or flag. Consent rows are therefore "operator opt-in".

### 2.1 equinix-labs/otel-cli (Go) - the reference CLI for correlation
Upstream: https://github.com/equinix-labs/otel-cli ; clone `otel-cli/` (**last commit 2025-04-21, stale vs 2026-12**).
1. Emits: one span per invocation (`otel-cli exec|span|span background|status`), user attributes `--attrs` / `OTEL_CLI_ATTRIBUTES` (`otelcli/config.go:94`).
2. Consent: inert unless `OTEL_EXPORTER_OTLP_ENDPOINT` or `..._TRACES_ENDPOINT` set; otherwise runs "inert" (`config.go:246-256`). Config precedence: defaults (`:28-60`) < JSON file `OTEL_CLI_CONFIG_FILE` < env (`LoadEnv`, `:150`) < flags; signal-specific endpoint beats generic per spec (`:310`).
3. Identity: forced ids available: `OTEL_CLI_FORCE_TRACE_ID`, `OTEL_CLI_FORCE_SPAN_ID`, `OTEL_CLI_FORCE_PARENT_SPAN_ID` (`config.go:97-99`) - the hook for deterministic ids from CI run ids.
4. Transport: OTLP gRPC/HTTP, default timeout **1s** (`config.go:33`), `OTEL_EXPORTER_OTLP_TIMEOUT`; blocking option `OTEL_EXPORTER_OTLP_BLOCKING` (`:78-82`). **Soft-fail**: errors log and `os.Exit(0)` unless `--fail`/`OTEL_CLI_FAIL` (`:378-386`) so telemetry never fails the pipeline.
5. Correlation (the sharpest exemplar): `TRACEPARENT` read from env unless `--tp-ignore-env`/`OTEL_CLI_IGNORE_ENV`; then `--tp-carrier <file>` / `OTEL_CLI_CARRIER_FILE` (read AND written, file wins over env) (`otelcli/config_span.go:94-108`, `root.go:137-141`); `--tp-required` fails if none (`config_span.go:107`); `--tp-print` / `--tp-export` print `export TRACEPARENT=...` (`root.go:140-141`); `exec` injects `TRACEPARENT=` into the child env and strips any inherited one first (`exec.go:76-89,119-121`); the loader accepts bare strings, `export TRACEPARENT=` and `TRACEPARENT=` lines (`w3c/traceparent/traceparent.go:78-111`); `span background` exposes a Unix socket (`--sockdir`) so later shell steps add events to one long span (`otelcli/span_background.go:17-35`).
6. Shutdown: each invocation is one process, flush bounded by the 1 s timeout.
7. Docs: README.

### 2.2 honeycombio/buildevents (Go) - caller-chosen trace id
Upstream: https://github.com/honeycombio/buildevents ; clone `buildevents/` (2026-10-20).
1. Emits Honeycomb events (`libhoney`), fields `trace.trace_id`, `trace.span_id`, `meta.version/os/arch`, `ci_provider`, plus per-provider env-to-field maps (`common.go:21-40,48-130`): CircleCI, Travis, Buildkite, GitLab, Jenkins, Google Cloud Build, Azure Pipelines, GitHub Actions (`GITHUB_REF, GITHUB_RUN_ID->build_num, GITHUB_WORKFLOW, GITHUB_HEAD_REF, GITHUB_ACTOR, GITHUB_REPOSITORY`, `:125-130`).
2. Consent: no `BUILDEVENT_APIKEY` -> `transmission.WriterSender` (events printed locally, nothing sent) (`common.go:26-28`).
3. Identity: **trace id is a CLI argument**; the README tells users to pick a unique one per build, e.g. `TRAVIS_BUILD_ID`, `BUILDKITE_BUILD_ID`, `BUILD_ID` (`README.md:19,104-110`; `cmd_cmd.go:45`: `buildevents cmd $TRAVIS_BUILD_ID $STAGE_SPAN_ID go-test -- go test`). No W3C `TRACEPARENT`; 0 hits.
4. Transport: Honeycomb API `https://api.honeycomb.io` (`cmd_root.go:71`), env `BUILDEVENT_APIKEY, _DATASET, _APIHOST, _SERVICE_NAME, _FILE, _CIPROVIDER` (`cmd_root.go:55-82`).
5. Correlation: trace id + step span id passed by the pipeline; `buildevents watch` waits for a CI build to finish, default `BUILDEVENT_TIMEOUT` 10 min (`cmd_watch.go:96-97`).
6. Shutdown: `defer libhoney.Close()` and explicit close before exit (`main.go:28,47`).

### 2.3 open-telemetry/opentelemetry-collector-contrib - githubreceiver and gitlabreceiver
Upstream: https://github.com/open-telemetry/opentelemetry-collector-contrib ; clone `collector-contrib/` (2026-12-03).
- **Deterministic trace id from run id and attempt (GitHub)**: `newTraceID(runID, attempt)` = first 32 hex chars of `sha256(fmt.Sprintf("%d%dt", runID, attempt))`; root span id = chars 16-32 of `sha256("%d%ds")`; `t`/`s` suffix separates the two namespaces (`receiver/githubreceiver/trace_event_handling.go:88-124`). A retry (`run_attempt > 1`) gets a **new trace with a span link to attempt N-1's trace id** (`:185-196`). Job span ids from check-run id `"%d-j"` behind a feature gate, or `sha256(runID attempt jobName)` (`:219-235,283-285`).
- **GitLab**: `newTraceID(pipelineID, finishedAt)` includes `finishedAt` so a pipeline retry changes the id (`receiver/gitlabreceiver/traces_event_handling.go:49,150-160`); stage span ids from `(pipelineID, name, startedAt)` (`model.go:148`).
- Attributes: `vcs.repository.name`, `vcs.ref.head.*`, `cicd.pipeline.run.url.full`, `cicd.pipeline.run.status` (`success|failure|cancellation|skip`), `cicd.pipeline.run.task.status`, `cicd.pipeline.run.sender.login` (`githubreceiver/model.go:25-60`); GitLab `gitlab.pipeline.source.pipeline.id` (`gitlabreceiver/model.go:45`).
- Ingress: webhook server with `health_path` default `/health`, `secret` (HMAC validation), `required_headers`, `include_span_events` default false (`githubreceiver/README.md:213-226`); README warns to secure the endpoint.
- Consequence: this is a **collector-side** design; the CI job itself never needs to carry context - ids are reproducible from `GITHUB_RUN_ID` + `GITHUB_RUN_ATTEMPT` and any step can compute the same trace id.

### 2.4 jenkinsci/opentelemetry-plugin (Java) - env + baggage injection into steps
Upstream: https://github.com/jenkinsci/opentelemetry-plugin ; clone `jenkins-otel/` (2026-11-22).
- Injects into every shell step env: `TRACE_ID`, `SPAN_ID`, W3C `TRACEPARENT`(/TRACESTATE) via `W3CTraceContextPropagator` with an uppercase setter, and **W3C baggage** carrying `ci.pipeline.id = job full name` and `ci.pipeline.run.number` (`src/main/java/io/jenkins/plugins/opentelemetry/job/OtelEnvironmentContributorService.java:29-30,~52-68`).
- Also exports OTLP config to steps as env: `OTEL_EXPORTER_OTLP_{CERTIFICATE,ENDPOINT,HEADERS,INSECURE,PROTOCOL,TIMEOUT}`, `OTEL_{METRIC_EXPORT_INTERVAL,LOGS_EXPORTER,METRICS_EXPORTER,TRACES_EXPORTER}` (`:34-45`), default on (`...EXPORT_OTEL_CONFIG_AS_ENV_VARS, true`, `:~78`); the plugin itself warns this exposes credentials in `OTEL_EXPORTER_OTLP_HEADERS` (`JenkinsOpenTelemetryPluginConfiguration.java:798-806`).
- Metrics: `cicd.pipeline.run.duration`, `cicd.pipeline.run.active`, `cicd.pipeline.run.errors` (`semconv/CicdMetrics.java:29,47,71`); `CICD_PIPELINE_RUN_ID` attribute (`job/MonitoringRunListener.java:334`).

### 2.5 open-telemetry/opentelemetry-java-contrib maven-extension
Upstream: https://github.com/open-telemetry/opentelemetry-java-contrib ; clone `java-contrib/maven-extension/`.
- **Safe default**: if no exporter and no OTLP endpoint is configured, forces `otel.{traces,metrics,logs}.exporter=none` so the SDK's default localhost:4317 export never happens (`OpenTelemetrySdkService.java:90-120`).
- Parent context: `propagator.extract(Context.current(), System.getenv(), ToUpperCaseTextMapGetter)` at `sessionStarted` - the getter upper-cases keys so `traceparent` -> `TRACEPARENT` (`OtelExecutionListener.java:99-105`, `ToUpperCaseTextMapGetter.java`).
- Toggles: `otel.instrumentation.maven.mojo.enabled` default true, `otel.instrumentation.maven.transfer.enabled` default false (`OpenTelemetrySdkService.java:80-82`) - per-artifact transfer spans off by default (cardinality/volume).
- Shutdown: `openTelemetrySdk.shutdown().join(10, TimeUnit.SECONDS)` in `close()` called from the lifecycle participant (`OpenTelemetrySdkService.java:127-138`, `OtelLifecycleParticipant.java:123`).

### 2.6 bazelbuild/bazel (Java) - BEP/BES and invocation identity
Upstream: https://github.com/bazelbuild/bazel ; clone `bazel/` (2026-12-03).
- Opt-in transports: `--bes_backend` default empty = BES disabled (`src/main/java/com/google/devtools/build/lib/buildeventservice/BuildEventServiceOptions.java:35-45`); `--build_event_json_file`, `--build_event_binary_file` (`buildeventstream/transports/BuildEventStreamOptions.java:49,62`); `--profile` JSON trace (`runtime/CommonCommandOptions.java:409`).
- **Flush strategy as a first-class option** `--bes_upload_mode` (`BuildEventServiceOptions.java:184-200`): `wait_for_upload_complete` (default; blocks at end), `nowait_for_upload_complete` (blocks at the **start of the next invocation**), `fully_async` (events may be lost, no finish lifecycle events guaranteed); `--bes_timeout` default `0s` = unbounded wait (`:51-58`).
- Identity: `--invocation_id` UUID (caller must ensure uniqueness; printed to stderr, BEP, remote-exec protocol, `CommonCommandOptions.java:288-297`); `--build_request_id` groups invocations of one logical build (sent as `StreamId.build_id` and `RequestMetadata.correlated_invocations_id`, `:300-312`); `--build_metadata=K=V` free-form pairs (`:315-322`); `--tool_tag` (`:568`).
- Correlation: **0 hits for `TRACEPARENT`/`traceparent` in `src/main/java`**; Bazel correlates by its own ids, not W3C.

### 2.7 moby/buildkit (Go) - env propagation to child processes
Upstream: https://github.com/moby/buildkit ; clone `buildkit/` (2026-12-03).
- `util/tracing/childprocess/traceenv.go:15-26`: at start, reads `TRACEPARENT` and `TRACESTATE` from env and extracts into the app context; `traceexec.go:10-24` `Environ(ctx)` injects both into child processes. Comment cites open-telemetry/opentelemetry-specification#740 (env propagation).
- Exporter selection by env: OTLP enabled if `OTEL_TRACES_EXPORTER=otlp` or any `OTEL_EXPORTER_OTLP_*ENDPOINT` set, protocol from `..._TRACES_PROTOCOL` then `..._PROTOCOL` (`util/tracing/detect/otlp.go:27-34,56-63`); `OTEL_IGNORE_ERROR` (`detect.go:48`). README: `buildctl` forwards spans to `buildkitd`, only the daemon needs the exporter, and not all SDK env vars are supported (`README.md:868-901`).
- Shutdown: `telemetryShutdownTimeout = 5 * time.Second` for provider closers (`cmd/buildkitd/main.go:102,350-356,478`).

### 2.8 chrisguidry/pytest-opentelemetry (Python)
Upstream: https://github.com/chrisguidry/pytest-opentelemetry ; clone `pytest-otel/` (2026-12-01).
- Opt-in: `--export-traces` (default off; endpoint default localhost:4317, `plugin.py:7-15`).
- Parent: `--trace-parent` option, else env `TRACEPARENT` (`instrumentation.py:69-75`). xdist: workers get the parent via `propagate.inject(node.workerinput)` and `propagate.extract(workerinput)` (`:255-262,288-290`).
- Flush: `try_force_flush()` at session end and after each xdist node collection (`:80-88,107,295`); `BatchSpanProcessor` (`provider.py:48`); exporters per `OTEL_TRACES_EXPORTER` (default `otlp_proto_grpc`, `:67`); resource detectors last so `OTEL_SERVICE_NAME`/`OTEL_RESOURCE_ATTRIBUTES` win (`provider.py:33-34`); run name `PYTEST_RUN_NAME` (`instrumentation.py:204`).

### 2.9 rust-lang/rustup (Rust) - build-time otel feature
Upstream: https://github.com/rust-lang/rustup ; clone `rustup/` (2026-12-03). No usage telemetry (0 hits outside tracing).
- Tracing via `tracing` + optional Cargo feature `otel`; the shipped binary has none (`doc/dev-guide/src/tracing.md:61-79`, `src/cli/log.rs:4-5,135-160`). OTLP/gRPC exporter, **3 s** timeout, `Sampler::AlwaysOn`, service name `rustup`, batch exporter (`log.rs:135-159`). Propagator `TraceContextPropagator` set globally (`:162-166`). Shutdown relies on `Drop` of a guard replacing the global provider with a Noop (`:168-185`; comment says "block until all spans are exported" - unverified that Drop flushes).
- `RUSTUP_LOG` env filter (`log.rs:42-49`).

### 2.10 astral-sh/uv (Rust) - negative control
`grep -rIli telemetry uv --include=*.md --include=*.rs --include=*.toml` -> 5 files, all test snapshots of other projects' lock files. No telemetry, no consent code to audit.

---

## 3. Cross-exemplar comparison

Legend: consent = default state; DNT = `DO_NOT_TRACK` honoured; spool = persists unsent data to disk; carrier = how a parent context reaches the process.

| Exemplar | Lang | Consent default | Disable env / key | DNT | Id scheme | CI handling | Transport | Flush strategy | Correlation carrier |
|---|---|---|---|---|---|---|---|---|---|
| brew | Ruby | opt-out, notice before first send | `HOMEBREW_NO_ANALYTICS`, `brew analytics off` | no | none (uuid deleted) | tag `ci` | curl POST InfluxDB, `--max-time 3` | detached curl, fire-and-forget | none |
| next.js | TS | opt-out | `NEXT_TELEMETRY_DISABLED`, `next telemetry disable` | no | random 32B hex + salt, project = sha256(salt+git remote) | tag `isCI/ciName`; conf in `distDir/cache` | HTTPS JSON, 5 s abort, 1 retry | `flush()` queue + **detached spool process** (10 min cap) | session id only |
| dotnet sdk | C# | opt-out (compiled default) | `DOTNET_CLI_TELEMETRY_OPTOUT` | no | GUID device id (registry/`~/.cache/deviceid`), sha256(MAC) | tag + sync 5 s flush, no persist | Azure Monitor w/ **disk storage**; OTLP if `OTEL_EXPORTER_OTLP_*` set | 100 ms (success local) / 300 ms (error) / 5 s (CI, OTLP) | `TRACEPARENT`/`TRACESTATE` env, `DOTNET_CLI_TELEMETRY_SESSIONID` |
| golang/telemetry | Go | **local only; upload opt-in** (`on`) | mode file (`go telemetry off`) | no | none; random `X` per report | none | HTTPS upload via re-exec'd child, 24 h token | counters mmap-ed files (**spool**), weekly | none |
| turborepo | Rust | opt-out | `TURBO_TELEMETRY_DISABLED`, `DO_NOT_TRACK`, `turbo telemetry disable` | **yes** (`1`/`true`) | uuid + salt, sha256 | per-event `send_in_ci` | HTTPS batch 10 / 1 s, 10 s req | `close_with_timeout` 1000 ms | none (event parent ids in-process) |
| nx | TS+Rust | **opt-in** (prompt, `nx.json`) | `"analytics": false` | no | workspace digest, sha256(machine+workspace); **no uid in CI** | no prompt, uid dropped | GA4 MP, bg thread 50 ms batch | exit hook + rendezvous flush | `NX_ANALYTICS_SESSION_ID` env |
| angular-cli | TS | **opt-in** (TTY prompt, default No) | `NG_CLI_ANALYTICS=0`, `ng analytics disable` | no | uuid in ng config | never prompted non-TTY | GA4, **no timeout** | awaited `flush()` | none |
| vscode | TS | opt-out ladder (all/error/crash/off); OSS = log only | `telemetry.telemetryLevel`, `--disable-telemetry` | no | machineId (MAC hash), sqmId, devDeviceId | none | 1DS | `flush()` | session id |
| gh (cli/cli) | Go | opt-out (`enabled`), `log` mode | `GH_TELEMETRY`, `DO_NOT_TRACK`, config `telemetry` | **yes** (`1`/`true`) | uuid device-id file + per-run invocation id | none found | protobuf/Twirp, 2 s | **detached `gh send-telemetry` child** (stdin payload) | invocation_id |
| dagger | Go | opt-out | `DO_NOT_TRACK=1` | **yes** (`1` only) | machineid.ProtectedID; author sha256; **remote base64** | tag `ci/ci_vendor` | HTTPS batch 1 s | first event sent early; close 1 s | `TRACEPARENT` (engine), OTLP env |
| otel-cli | Go | operator opt-in (endpoint) | unset endpoint | no | forced ids via env | n/a | OTLP, 1 s default timeout | one span / process, soft-fail exit 0 | **`TRACEPARENT` env + `--tp-carrier` file + exec inject** |
| buildevents | Go | operator opt-in (API key) | omit key | no | **caller-chosen trace id arg** | per-provider env maps | Honeycomb API | `libhoney.Close()` | trace id + step id CLI args |
| collector githubreceiver | Go | operator | n/a | no | **sha256(runID attempt "t")[:16B]**, link to prev attempt | n/a (server side) | webhook in, OTLP out | n/a | derivable from run id |
| collector gitlabreceiver | Go | operator | n/a | no | sha256(pipelineID, finishedAt) | n/a | webhook in | n/a | derivable |
| jenkins plugin | Java | operator | plugin config | no | span ids from SDK | n/a | OTLP | SDK | **env `TRACEPARENT` + baggage `ci.pipeline.id`, run number** |
| maven extension | Java | operator (exporter forced `none` w/o endpoint) | do not set endpoint | no | SDK | n/a | OTLP | `shutdown().join(10 s)` | **`TRACEPARENT` env** (upper-case getter) |
| bazel | Java | operator (`--bes_backend`) | omit flag | no | `--invocation_id` UUID, `--build_request_id` | `--build_metadata` | BES gRPC / BEP files | `--bes_upload_mode`, `--bes_timeout` | own ids, **no TRACEPARENT** |
| buildkit | Go | operator | unset OTLP vars | no | SDK | n/a | OTLP gRPC | 5 s shutdown | **`TRACEPARENT`/`TRACESTATE` env in and out** |
| pytest-otel | Python | operator (`--export-traces`) | omit flag | no | SDK | n/a | OTLP | `force_flush` at end | **`--trace-parent` / `TRACEPARENT`; xdist inject** |
| rustup | Rust | build-time feature | not compiled in | no | SDK | n/a | OTLP gRPC 3 s | Drop guard | propagator only |
| uv | Rust | none | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

## 4. Docs vs code (what could be checked offline)

| Tool | In-repo doc checked | Result |
|---|---|---|
| brew | `docs/Analytics.md` | matches (notice-before-send, 3 s, no id, custom-prefix) |
| dagger | `docs/.../faq.mdx:36-38` | matches `DO_NOT_TRACK=1`; docs do not mention `true` is ignored |
| gh | `help_topic.go:125-129` | matches precedence in `telemetry.go:104-148` |
| dotnet | `documentation/project-docs/telemetry.md` | exists; code has extra knobs |
| next.js | `docs/` only mentions telemetry in `agentFeedback.mdx:85` | public page not in repo |
| turborepo, nx, angular, go, vscode | public pages not in clone | **unverified** (live pages not fetched) |

## 5. Counts (19 telemetry-bearing exemplars; uv excluded)

| Question | Count | Which |
|---|---|---|
| Usage-telemetry tools (n=10): opt-out | **7** | brew, next.js, dotnet, turborepo, vscode, gh, dagger |
| Usage-telemetry tools: opt-in | **3** | nx, angular-cli, go (upload; collection is local by default) |
| Observability tools (n=9): operator opt-in (endpoint/flag) | **9** | otel-cli, buildevents, collector receivers, jenkins, maven ext, bazel, buildkit, pytest-otel, rustup (build feature) |
| Honour `DO_NOT_TRACK` | **3 of 19** (3/10 usage, 0/9 obs) | turborepo (`1\|true`), gh (`1\|true`), dagger (`1`) |
| Tool-specific disable env var | 6 | `HOMEBREW_NO_ANALYTICS`, `NEXT_TELEMETRY_DISABLED`, `DOTNET_CLI_TELEMETRY_OPTOUT`, `NG_CLI_ANALYTICS`, `TURBO_TELEMETRY_DISABLED`, `GH_TELEMETRY` |
| Spool unsent data to disk | **3** (+1 partial) | dotnet (Azure Monitor storage), next.js (`_events_*.json`), go (counter files); bazel defers upload to next invocation |
| Detached/child sender so exit never waits | **4** | next.js (detached node), go (re-exec child), gh (`send-telemetry`), brew (detached curl) |
| Read `TRACEPARENT` from env | **5** | dotnet, otel-cli, buildkit, maven ext, pytest-otel (dagger defines the const, `engine/consts.go:63`) |
| Inject `TRACEPARENT` into children | **3** | otel-cli exec, buildkit `Environ`, jenkins steps (+baggage) |
| Custom (non-W3C) cross-process carrier | 3 | nx `NX_ANALYTICS_SESSION_ID`, dotnet `DOTNET_CLI_TELEMETRY_SESSIONID`, bazel `--invocation_id/--build_request_id` |
| Deterministic trace id from pipeline ids | **2** | githubreceiver, gitlabreceiver (buildevents: caller-chosen id) |
| Tag CI in payload | 6 | brew, next.js, dotnet, turborepo, nx, dagger |
| Change behaviour in CI (beyond tagging) | 4 | dotnet (sync flush, no persist), turborepo (`send_in_ci`), nx (drop uid), next.js (conf in distDir) |
| Show a first-run notice | 4 + prompt 2 | notice: brew, next.js, dotnet, turborepo; prompt: nx, angular |
| Debug/"log instead of send" mode | 6 | brew `HOMEBREW_ANALYTICS_DEBUG`, next `NEXT_TELEMETRY_DEBUG`, turbo `TURBO_TELEMETRY_DEBUG`, dotnet `DOTNET_CLI_TELEMETRY_LOG_PATH`, gh `GH_TELEMETRY=log`, nx `NX_VERBOSE_LOGGING` |
| Flush/exit timeouts seen | 100 ms-10 s | dotnet 100/300/5000 ms; dagger 1 s; turbo 1 s; gh 2 s; brew 3 s; rustup 3 s; next 5 s; buildkit 5 s; maven 10 s; otel-cli 1 s |
| Detect AI agents in payload | 2 | next.js `agentName` (`anonymous-meta.ts:22,51`), dotnet `llm` + `CopilotAgentSessionId` (`TelemetryCommonProperties.cs:54,56,72,96-105`) |

Hypotheses from the brief, checked:
- "Usage telemetry should be opt-in": contradicted as an observed norm (7 opt-out vs 3 opt-in). Opt-in exists where the tool lives in a repo (nx `nx.json`, angular workspace config).
- "DO_NOT_TRACK is the common switch": contradicted (3 of 19; none of the observability tools; only 1 of 3 accepts `true`).
- "CI is disabled": contradicted; CI is mostly **tagged**, and only 4 tools change behaviour.
- "Trace ids derive deterministically from pipeline ids": true only in the two collector receivers; CLIs use `TRACEPARENT` or caller-passed ids.

## Smells (ranked)

1. **Dagger "encodes" the git remote instead of hashing** (`analytics/analytics.go:148-150`, hex of base64): reversible, and the author email hash is unsalted sha256 (`:151-153`), so guessable.
2. **Unsalted hashes of low-entropy identifiers**: dotnet `Machine ID` = sha256(MAC) and `Current Path Hash` = sha256(cwd) (`TelemetryCommonProperties.cs:73,116`); next.js/turborepo do it right with a never-sent salt (`storage.ts:25-29`, `config.rs:33-35`).
3. **Angular GA POST has no timeout** (`analytics-collector.ts:177-205`) and is awaited at exit; every other sender in the set bounds itself (100 ms-10 s).
4. **`DO_NOT_TRACK` parsing is inconsistent** (`1` only in dagger `analytics.go:76`; `1|true` in gh and turborepo) and the standard is absent from 16 of 19 tools.
5. **Fingerprint-grade meta in "anonymous" payloads**: next.js `cpuModel`, `cpuSpeed`, exact `memoryInMb`, `systemRelease` (`anonymous-meta.ts:34-52`).
6. **Next.js does not hold events during the notice run** (notice at `storage.ts:119-130`, send path unconditional) whereas brew explicitly sends nothing until the notice is displayed (`update-report.rb:482-491`).
7. **Jenkins exports OTLP headers (credentials) into every step env by default** (`OtelEnvironmentContributorService.java:34-45,~78`; plugin's own warning `JenkinsOpenTelemetryPluginConfiguration.java:803`).
8. **Stale exemplar**: otel-cli last commit 2025-04-21; its env/flag names should be re-verified before encoding as current.
9. **Silent failure to persist id**: dotnet returns `""` when caching the device id fails (good: never sends an unstored id) but gh falls back to the literal `"<unknown>"` (`telemetry.go:~231`), polluting a single bucket.
10. **rustup shutdown relies on Drop** with a comment that does not match the code (`log.rs:168-185`); unverified that spans flush.

## Patterns worth encoding

1. **Consent ladder with a documented, tested precedence**: gh's order `GH_TELEMETRY` > `DO_NOT_TRACK` > config (`telemetry.go:104-148`), turborepo's "either env var disables regardless of file" (`config.rs:197-198`), angular's "global disabled beats local" (`analytics.ts:150-182`). Encode: env beats file; any "off" source wins; write the order in `--help`.
2. **Notice before first send, and send nothing during the notice run** (brew `update-report.rb:471-498`; mark seen only on a TTY).
3. **Random id + never-sent salt; hash every project/path/package name with the salt** (next.js `storage.ts:134-196`, turborepo `config.rs:44-52,236-290`); degrade to a fresh per-call salt (unlinkable) if the salt cannot be read (`config.rs:~125-135`); never send an id you failed to store (dotnet `DevDeviceIDGetter.cs:27-31`).
4. **CI is a different population**: tag it, drop user-level ids (nx `analytics.ts:89-92`), gate events per `send_in_ci` (turborepo `events/task.rs:54`), flush synchronously because no later run will drain (dotnet `TelemetryClient.cs:267-277`).
5. **Tiered flush budget for short-lived processes**: 100 ms persist-to-disk on success, 300 ms on error, 5 s in CI/OTLP, override env `..._SHUTDOWN_TIMEOUT_MS` (dotnet `:59-82,262-316`); hard abort at 5 s even when callers await (next.js `storage.ts:385-388`).
6. **Detached sender with bounded lifetime and own process group**: gh `Setpgid` + stdin payload (`detach_unix.go`), next.js 10-minute self-exit (`detached-flush.ts:9`), go re-exec child logging to a file, never inheriting pipes (`start.go:~200-215`).
7. **Send the first event early** so exit pays no round trip (dagger `analytics.go:164-177`); **sample by invocation id** so an invocation is whole or absent (gh `telemetry.go:~232-240`).
8. **`log`/debug mode that prints the exact payload to stderr instead of sending** (gh `GH_TELEMETRY=log`, next `NEXT_TELEMETRY_DEBUG`, turbo `TURBO_TELEMETRY_DEBUG`, brew debug) - makes the privacy claim auditable.
9. **Env as the cross-process carrier**: read `TRACEPARENT`/`TRACESTATE` at start, inject both into every child (buildkit `traceenv.go`, `traceexec.go`; otel-cli `exec.go:76-89,119-121`); a **file carrier** (`--tp-carrier`) for steps that do not share an environment (otel-cli `config_span.go:94-108`); baggage for pipeline id and run number (jenkins `OtelEnvironmentContributorService.java:59-68`); parsers tolerate `export TRACEPARENT=` lines (otel-cli `traceparent.go:78-111`).
10. **Deterministic ids from CI ids**: `sha256(run_id + attempt + "t")[:16 bytes]` for trace id, distinct suffix for span ids, new trace per attempt with a **link** to the previous attempt (githubreceiver `trace_event_handling.go:88-124,185-196`); GitLab mixes `finishedAt` so retries do not collide (`traces_event_handling.go:150-160`).
11. **Inert unless explicitly configured**: otel-cli runs inert without endpoint (`config.go:246-256`); maven forces exporter `none` without endpoint so no surprise localhost export (`OpenTelemetrySdkService.java:90-120`); soft-fail exit 0 so telemetry never fails the pipeline (`otel-cli config.go:378-386`).
12. **Make upload mode an explicit option**: wait / next-invocation / fire-and-forget (bazel `--bes_upload_mode`, `--bes_timeout`) - the same trade-off dotnet makes implicitly.
13. **Local-first, upload-later**: go's counters-only, allow-listed, weekly, `local` default; and a negative control (uv) shows "no telemetry at all" is a viable, documented position.
