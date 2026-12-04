---
title: "POSIX shell, Bash and PowerShell: spans and context from scripts and CI steps"
topic: lang-shell-powershell (telemetry-languages)
agent: deep-dive researcher, telemetry program wave 1
model: claude-sonnet-5-5 (Sonnet 5.5)
date_researched: 2026-12-04
sources_count: 23 fetched sources (15 primary) plus 4 fleet files read locally
scope: >-
  Covers emitting one span per CI step and one long span across several commands from POSIX sh (dash, BusyBox ash), bash and PowerShell
  (pwsh 7, Windows PowerShell 5.1), reading and writing TRACEPARENT, portable id generation, the GitHub Actions step recipe, the tool survey
  (otel-cli and its successor, Thoth, krzko, otel-bash, a raw curl emitter, potel, OtelCollector, ActivitySource, .NET auto-instrumentation), and measured smoke tests.
  Does not cover the env-carrier spec status (dive env-carrier), the CI run-id scheme (dive ci-run-identity), SDK shutdown semantics in compiled languages, or metrics and logs from shell.
  NOT executed: Windows PowerShell 5.1, macOS bash 3.2 and BSD userland, Git Bash, pwsh 7.6, a real GitHub-hosted runner (see Unverified in section 11).
---

# POSIX shell, Bash and PowerShell: spans and context from scripts and CI steps

## Contents

- Summary
- Findings: 2.1 Decision table; 2.2 otel-cli staleness settled; 2.3 Shell tool survey; 2.4 Raw curl emitter; 2.5 Ids, timestamps, flags; 2.6 Reading and writing TRACEPARENT; 2.7 One span per step, long span across commands; 2.8 GitHub Actions recipe and the credential; 2.9 Loss points; 2.10 PowerShell survey; 2.11 PowerShell recipe; 2.12 Smoke-test results
- Normative guidance candidates
- AI-agent angle
- Contested / evolving (ends with the Unverified list)
- Sources

## Summary

- Sanctioned shell path: a sourced POSIX-sh library that mints ids, parses and writes `TRACEPARENT`, and POSTs OTLP/HTTP JSON with `curl --max-time`; it ran identically on dash 0.5.12-2, bash 5.2.15 and BusyBox ash 1.37.0 (22 of 22 continuity assertions each).
- The otel-cli staleness question is settled: `equinix-labs/otel-cli` is dormant (last release v0.4.5 on 2024-04-01, last main commit 2025-04-21); `tobert/otel-cli` is the live line (v0.6.1 on 2026-11-09, signed and attested releases). Pin the tobert binary by checksum when a wrapper binary is wanted.
- Do not put Thoth (`plengauer/Thoth`, v5.68.0) on the hot path of short CI steps: a one-line script took 3.25 s warm and 4.14 s cold against 5 ms uninstrumented, and a refused collector prints retry noise.
- `krzko/opentelemetry-shell` (last commit 2023-11-11, logs "yet to be implemented") and `serkan-ozal/otel-bash` (last commit 2023-09-19, depends on a different `otel-cli` v1) are abandoned; never adopt them.
- Trace and span ids: `od -An -N16 -tx1 /dev/urandom | tr -d ' \n'` works on dash, BusyBox and GNU; verify length 32 or 16, alphabet `[0-9a-f]`, and not all zero. Fallbacks `hexdump`, `xxd`, `openssl rand -hex` all passed 2000 of 2000.
- BusyBox `date +%s%N` prints seconds only (10 digits, no error, all digits): test the length (at least 19), never only the alphabet, then fall back to `date +%s` plus `000000000`.
- Write `00-<32hex>-<16hex>-03` for a root trace (sampled bit plus W3C Level 2 random-trace-id bit) and mint a fresh span id for every child; reject uppercase, all-zero, version `ff` and malformed input and start a new root.
- Honour the sampled bit: with flags `00` the emitter adopted the parent and exported nothing.
- A long span across commands is one OTLP span emitted at the end: reserve the span id at the start, export it as `TRACEPARENT`, keep the start time in a carrier (a mode-0600 file or a non-secret `GITHUB_ENV` line), emit when done. A killed job emits nothing.
- Emission must be soft and bounded: always return 0, `--max-time 2 --connect-timeout 1`. Measured added cost: 0 ms with no endpoint, 31 ms refused, 2036 ms against a stalled collector (1031 ms at `--max-time 1`).
- Export `TRACEPARENT` to later GitHub steps through `GITHUB_ENV`; never write the endpoint headers or any credential there. Put the credential in the `env:` of each emitting step (or a composite-action input) as `ocx/.github/actions/test-telemetry/action.yml` does, and feed curl through `-K -` so it never reaches argv (0 argv hits against 1 for a naive `curl -H`).
- PowerShell 7 and 5.1: one emitter written in 5.1-compatible syntax (`Invoke-RestMethod -TimeoutSec`, byte[] body, `-cmatch`, `New-OtelId` from `RandomNumberGenerator`); it passed 22 of 22 under pwsh 7.4.2 and 7.5.0. The 5.1 run itself is UNVERIFIED (no Windows host reachable).
- `potel` 0.3.2.12629 (2024-12-24) needs PowerShell 7.4, ships Windows and Linux x64 DLLs, works, and ignores `TRACEPARENT`; `OtelCollector` 1.0.0 (2026-02-19) claims 5.1, ignores `TRACEPARENT`, throws on a down collector and blocks for more than 15 s against a stalled one.
- `System.Diagnostics.ActivitySource` from pwsh 7 works and adopts a W3C parent id passed as the third argument of `StartActivity`, but the listener must be disposed before exporting through `Invoke-RestMethod`, or the export fails with `TypeInitializationException`.
- .NET auto-instrumentation supports Windows PowerShell 5.1 only ("PowerShell Core (v6.0+) not supported"); it instruments .NET applications, not scripts, and is not a pwsh path.
- On Windows PowerShell 5.1 write `GITHUB_ENV` with `[IO.File]::AppendAllText(..., (New-Object System.Text.UTF8Encoding $false))` (PS-ENC-10); the writer produced exactly `41 3d 78 0a ... 63 61 66 c3 a9 0a` (no BOM, UTF-8) on pwsh 7.4 and 7.5.
- PowerShell `-match` is case-insensitive: validating a traceparent with it accepts uppercase ids. Use `-cmatch`.

## Findings

### 2.1 Decision table

| Context | Sanctioned path | Alternative | Rejected |
|---|---|---|---|
| sh/bash step, one span per step | sourced `otel-span.sh` (raw curl OTLP/JSON, scratch copy tested) | `tobert/otel-cli` v0.6.1 `exec`, pinned and checksum-verified | Thoth for short steps; krzko; otel-bash; `equinix-labs/otel-cli` |
| Long span across steps | `TRACEPARENT` plus start time in `GITHUB_ENV`, root emitted by an `if: always()` step | `otel-cli span background` inside one step (socket, dies with the process) | any design that needs the span to be "open" in the backend |
| pwsh 7 | `otel-span.ps1` emitter (same API shape) | `ActivitySource` with a listener, disposed before export | `potel` (no parent), `OtelCollector` (no timeout, no parent) |
| Windows PowerShell 5.1 | same `otel-span.ps1` (5.1 syntax; UNVERIFIED on 5.1) | none | .NET auto-instrumentation (instruments .NET apps, not scripts) |
| credential | per-step `env:` or composite input, read inside the process | `-K -` stdin to curl | `GITHUB_ENV`, `-H "Authorization: $T"` |

### 2.2 otel-cli: the staleness conflict settled

Conflict 17 (languages scout: last release v0.4.5 on 2024-04-01; exemplars audit: last commit 2025-04-21). Both dates are correct and both describe the dormant line. Fetched facts:

- `equinix-labs/otel-cli`: releases `v0.4.5` (2024-04-01), `v0.4.4`, `v0.4.3` ([API](https://api.github.com/repos/equinix-labs/otel-cli/releases)); the last two main commits on 2025-04-21 are "fork otel-cli from github.com/equinix-labs to github.com/tobert" and its revert; `pushed_at` reads 2026-12-03 only because renovate branches exist (`main` is stale). Its README says "Releases are managed by goreleaser. Currently this is limited to @tobert" and names no successor ([README](https://github.com/equinix-labs/otel-cli)). The CHANGELOG lists a 0.4.6 entry (2024-05-13) that has no GitHub release.
- `tobert/otel-cli` (not a GitHub fork, `fork: false`): releases `v0.5.0` (2025-04-21), `v0.6.0` (2026-11-07), `v0.6.1` (2026-11-09); README line 3: "a fork of the original otel-cli project, actively maintained by Amy & the bots", agent-assisted development starting with v0.6.0 ([repo](https://github.com/tobert/otel-cli), [CHANGELOG](https://github.com/tobert/otel-cli/blob/main/CHANGELOG.md)). v0.6.0 notes: "`TRACEPARENT` is read and written with the OpenTelemetry env-carriers propagator; uppercase hex is accepted and written as lowercase (#36)", `exec` exits with the child code when export fails (#26), exits 127 when the command does not start (#16), exits 128+signal when killed (#50), `--tp-ignore-env` no longer sets an all-zero parent span id (#25). Release artifacts carry cosign keyless signatures, SLSA provenance and an SPDX SBOM.
- Verdict: the tool name to pin is `tobert/otel-cli` v0.6.1 (`go install github.com/tobert/otel-cli@v0.6.1`, or the release tarball verified with `sha256sum -c --ignore-missing checksums.txt`, which returned OK for the linux_amd64 tarball in this run). Remaining risk: single maintainer, an "experimental" badge, and an agent-assisted release process (UNVERIFIED how it fares over 12 months).
- Measured (tobert 0.6.1 and equinix 0.4.5, host linux amd64, `otelcli-test.sh`, output `scratch/lang-shell-powershell/out/otelcli.txt`): both adopt `TRACEPARENT` (parent `b7ad6b71...` kept, new span id in the child's environment), both accepted an uppercase `TRACEPARENT` and wrote lowercase (so v0.4.5 already did), both pass the child exit code (7), both returned rc 0 in about 25 ms mean against a refused port, both took about 1028 ms (default `--timeout 1s`) against a stalled collector, `--fail` turned a refused export into rc 1, and `--tp-carrier FILE` chained two invocations (second span's parent = first span). Only 0.6.1 supports `--version`; 0.4.5 has neither it nor a `version` subcommand.
- `span background` (0.6.1, `out/otelcli-bg.txt`): `span event` and `span end` over `--sockdir` exported one span on normal end; `kill -9` of the background process (rc 137) exported nothing. This is the long-span loss point in a tool.
- Both binaries speak OTLP/gRPC or HTTP protobuf, not JSON; the local Collector accepted the HTTP form on `http://127.0.0.1:14318`.

### 2.3 The shell tool survey

| Tool | State as of 2026-12 | Fit |
|---|---|---|
| `plengauer/Thoth` (aliases `opentelemetry-bash`, `opentelemetry-shell`, `opentelemetry-github`) | v5.68.0 on 2026-12-03, commits the same day ([releases](https://api.github.com/repos/plengauer/opentelemetry-bash/releases)); `.deb`/`.rpm`/`.apk`, 38 MiB for `_all.deb`; sh, ash, dash, bash, busybox; Debian, rpm, Alpine, WSL; macOS unsupported ([README](https://github.com/plengauer/Thoth)) | Whole-pipeline auto-instrumentation. Adopts `TRACEPARENT` (root span's parent was `b7ad...`), rewrites it per span so children see the innermost span, passes `TRACESTATE` and `BAGGAGE` through. Cost measured below. |
| `krzko/opentelemetry-shell` | last commit 2023-11-11, last release v0.0.9 2022-10-13; needs bash plus curl, date, hostname, jq, uname; "Logs: Yet to be implemented" ([README](https://github.com/krzko/opentelemetry-shell)) | abandoned |
| `serkan-ozal/otel-bash` | last commit 2023-09-19, v0.0.2; needs bash 3.2+ and `otel-cli` v1 from `serkan-ozal/otel-cli` ([README](https://github.com/serkan-ozal/otel-bash)) | abandoned |
| raw `curl` OTLP/JSON | no upstream; scratch implementation `otel-span.sh` (228 lines) | sanctioned |

Thoth measurement (`thoth-test.sh`, debian:12-slim, `.deb` installed with `apt-get install`): `. otel.sh` plus one `sh -c` child took 4.136 s cold and 3.251 s warm real time; the same script uninstrumented took 0.005 s; with the collector refused it still took 3.247 s and printed `Transient error HTTPConnectionPool(host='127.0.0.1', port=1): Max retries exceeded ... retrying in 1.05s.` (the wording suggests a Python HTTP exporter; the backend language is an inference, UNVERIFIED). Its README states the constant per-command overhead and a cache that is rebuilt when the script or installed executables change. Its GitHub-Actions mode lists `OTEL_EXPORTER_OTLP_HEADERS: '${{ secrets.OTEL_EXPORTER_OTLP_HEADERS }}'` in step or job env, which matches the credential rule here, and warns that secrets can leak into captured attributes unless listed in `secrets_to_redact`.

### 2.4 The raw curl emitter (sanctioned path)

Why raw curl is the default: no install step, one process spawn per span (31 ms), same code on dash, bash and BusyBox, the credential never touches argv, and the JSON shape is a spec-defined stable surface ([OTLP 1.11.1](https://opentelemetry.io/docs/specs/otlp/): ids are hex "not base64", enums are integers, int64 are decimal strings, default path `/v1/traces`, `Content-Type: application/json`, retry only 429/502/503/504, never retry a partial success).

The emitter body, exactly as tested (dependencies: `curl`, `od` or one of its fallbacks, `tr`, `sed`, `mktemp`, `date`):

```sh
otel_emit() { # NAME TRACE SPAN PARENT START_NS END_NS STATUS [KEY=VALUE ...]; always returns 0
    [ -n "${OTEL_EXPORTER_OTLP_TRACES_ENDPOINT:-}${OTEL_EXPORTER_OTLP_ENDPOINT:-}" ] || return 0
    command -v curl >/dev/null 2>&1 || { printf 'otel: curl not found, span dropped\n' >&2; return 0; }
    otel_url=${OTEL_EXPORTER_OTLP_TRACES_ENDPOINT:-${OTEL_EXPORTER_OTLP_ENDPOINT%/}/v1/traces}
    ...build body, write it to a mktemp -d file...
    otel_rc=0
    otel_code=$(otel_curl_headers | curl -s -o /dev/null -w '%{http_code}' -X POST \
        --max-time "${OTEL_SHELL_MAX_TIME:-2}" --connect-timeout "${OTEL_SHELL_CONNECT_TIME:-1}" \
        -K - -H 'Content-Type: application/json' --data-binary @"$otel_dir/body.json" "$otel_url" 2>/dev/null) || otel_rc=$?
    ...
}
```

The full file is `.agents/research/telemetry-languages/scratch/lang-shell-powershell/otel-span.sh` (ShellCheck 0.11.0 `-s sh` clean, `shfmt 3.13.1 -i 4 -ln posix -d` clean). Contract: kind LIB, no options set, no `exit`, every fallible assignment guarded with `|| var=...` because a bare `x=$(failing)` aborts under `set -e`; this was a real defect found by the smoke test (`set -eu` subshell died with rc 7 until fixed) and the fix is covered by `edge.sh`.

Limits (documented in the file header): string attributes only; header values may not contain `"` or `\`; header values are not percent-decoded; control characters are dropped from strings; JSON only (a backend that insists on protobuf needs otel-cli); no retries (a span lost to a 503 is lost, which is the soft-failure choice; a bounded single retry on 429/502/503/504 is permitted by the spec and not implemented here).

Local Collector used for every test: `otel/opentelemetry-collector-contrib:0.166.0`, OTLP/HTTP receiver on 127.0.0.1:14318 (4318 was taken by another container), file exporter to `out/traces.jsonl` (`collector.yaml`).

### 2.5 Portable id, timestamp and flag generation

```sh
# otel_rand_hex BYTES: lowercase hex, no newline (od first, then hexdump, xxd, openssl)
od -An -N "$1" -tx1 /dev/urandom | tr -d ' \n'
hexdump -v -n "$1" -e '1/1 "%02x"' /dev/urandom
xxd -l "$1" -p /dev/urandom | tr -d '\n'
openssl rand -hex "$1" | tr -d '\n'

otel_new_id() { # 16 = trace id, 8 = span id; never all zero, length checked, retried 5 times
    otel_n=0
    while [ "$otel_n" -lt 5 ]; do
        otel_id=$(otel_rand_hex "$1")
        case $otel_id in
        '' | *[!0-9a-f]*) ;;
        *[1-9a-f]*)
            if [ "${#otel_id}" -eq $(($1 * 2)) ]; then printf '%s\n' "$otel_id"; return 0; fi ;;
        esac
        otel_n=$((otel_n + 1))
    done
    return 1
}

otel_now_ns() { # busybox and BSD date print nothing for %N: a short result means seconds only
    otel_t=$(date +%s%N 2>/dev/null) || otel_t=''
    case $otel_t in '' | *[!0-9]*) otel_t='' ;; esac
    if [ "${#otel_t}" -lt 19 ]; then otel_t=$(date +%s)000000000; fi
    printf '%s\n' "$otel_t"
}
```

Measured (`idgen-test.sh`, `out/idgen.txt`, N=2000 per backend): debian:12-slim (dash 0.5.12-2 and bash 5.2.15): `od`, `hexdump` (bsdextrautils), `xxd`, `openssl` each `bad=0 unique=2000`; alpine 3.22 (BusyBox 1.37.0): `od`, `hexdump`, `xxd` each `bad=0 unique=2000`, `openssl` absent. `date +%s%N` on BusyBox printed `1796345433` (10 digits, exit 0): it is the failure mode that passes a digits-only test. `date +%s%3N` is no better there. The `od -An -N16 -tx1` form is POSIX-specified; macOS bash 3.2 with BSD `od`, and Git Bash, are UNVERIFIED here (this host has neither). GNU `date +%N` is already outside the catalog's userland floor (SH-USER-01 table, `date +%N`), so second resolution on BusyBox and macOS is the accepted floor; a step span measured to the second is still correct for ordering.

Flags. W3C Trace Context Level 2: "The second least significant bit of the trace-flags field denotes the `random-trace-id` flag" and a trace started with it set must have "at least the right-most 7 bytes of the `trace-id`" random; ids must be lowercase and all-zero is invalid; vendors "MUST ignore the `traceparent`" with non-lowercase hex ([W3C](https://www.w3.org/TR/trace-context-2/); page fetched 2026-12-04 reads "Candidate Recommendation Draft 28 March 2024", so treat as Level 2 draft, UNVERIFIED whether a later publication exists). OpenTelemetry follows Level 2 and the SDK "SHOULD set the `Random` flag" when it generates random trace ids ([SDK spec](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/trace/sdk.md), spec release v1.63.0 on 2026-11-23). Hence `03` (sampled + random) for a root minted from `/dev/urandom`; a propagated parent keeps its own flags. The OTLP `Span.flags` field (bits 0-7 trace flags, bit 8 "has is_remote", bit 9 "is_remote", [trace.proto](https://raw.githubusercontent.com/open-telemetry/opentelemetry-proto/main/opentelemetry/proto/trace/v1/trace.proto)) is not populated by the emitter; the Collector and file exporter accepted spans without it. Populating it is a refinement, not a requirement (UNVERIFIED whether a backend uses it for sampling decisions).

PowerShell equivalents (tested, 2000 ids, 0 bad, 2000 unique on pwsh 7.4.2 and 7.5.0): `[System.Security.Cryptography.RandomNumberGenerator]::Create()` then `GetBytes`, `[BitConverter]::ToString($b).Replace('-','').ToLowerInvariant()`. `Create()` rather than the static `GetBytes` because the static form is .NET Core 3.0+ only (UNVERIFIED on 5.1 itself). Do not use `Get-Random` (not a CSPRNG) and be aware that `[guid]::NewGuid().ToString('N')`, as `OtelCollector` does, fixes the version nibble `4` at hex index 12, so a span id cut from the first 16 characters carries 60 random bits (source: `OtelCollector.psm1` `New-OtelSpanId`).

### 2.6 Reading and writing TRACEPARENT in shell

Parse: accept only `00-<32>-<16>-<2>`, lowercase hex, non-zero trace id and span id, exactly four fields. `otel_tp_parse` returns 1 on anything else and `otel_begin` then starts a new root. Tested inputs (`edge.sh`, 9 assertions on each of dash, bash, BusyBox): unsampled flags `00` (adopted, export skipped, `TRACEPARENT` restored); uppercase trace id; all-zero trace id; all-zero span id; version `ff`; five fields; one-digit flags; garbage; and a valid sampled parent (child keeps trace id and flags, mints its own span id): all PASS (`out/edge-*.txt`).

Write: `TRACEPARENT="00-$OTEL_TRACE-$OTEL_SPAN_ID-$OTEL_FLAGS"; export TRACEPARENT`. `otel_end` restores the caller's value verbatim (or unsets it if it was unset, `${TRACEPARENT+set}` distinguishes set-but-empty from unset), so sequential spans in one shell are siblings, not a chain. The env-carrier spec says implementations "MUST NOT spawn child processes as part of environment variable context propagation" and treats carrier keys by uppercasing (`^[A-Z_][A-Z0-9_]*$`) ([env-carriers.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md), Status: Stable on the raw page read 2026-12-04; status disputes belong to dive env-carrier). A shell emitter spawns `curl` to export, not to propagate; that is outside the sentence.

What a child process sees: only variables exported. Measured: `sh -c` and a second `pwsh` both read the parent's `TRACEPARENT` and parented to it (grandchild assertions in `check.py`).

### 2.7 One span per step, one long span across commands

OTLP has no "open span": a span exists in the backend only when a complete record (start and end) is exported. Therefore:

- One span per step: `otel_run NAME cmd...` wraps a command (begin, run, end with status 1 on exit 0, status 2 and `process.exit.code` on non-zero, returns the command's status). `otel_run` under `set -e` kept the status (`rc=1`) and the script continued, covered in `edge.sh`.
- Long span across several commands in one shell: `otel_begin` once, any number of `otel_run` children (each parented to the long span because `TRACEPARENT` carries its id), then `otel_end NAME 1` at the end.
- Long span across processes or steps: `otel_state_write FILE` (mode 0600, no credential) or non-secret `GITHUB_ENV` lines (`TRACEPARENT`, `OTEL_ROOT_START_NS`); the finishing step parses `TRACEPARENT`, reuses its trace and span ids and emits with the saved start time. Verified in the three-step runner emulation: build and test spans and a grandchild all parented to the root, the root has no parent, status 2 recorded for the failing step.
- Background span in a tool: `otel-cli span background` (see 2.2). Normal end exports; SIGKILL exports nothing.

### 2.8 GitHub Actions recipe and where the credential goes

Recipe (shell steps; `shell: sh` or `bash`; each emitting step names the credential, nothing else does):

```yaml
env:
  OTEL_EXPORTER_OTLP_ENDPOINT: https://otel.example.invalid   # not a secret: job level is fine
  OTEL_SERVICE_NAME: ci
steps:
  - name: otel root
    shell: sh
    run: |
      . ./scripts/otel-span.sh
      otel_begin
      printf 'TRACEPARENT=%s\nOTEL_ROOT_START_NS=%s\n' "$TRACEPARENT" "$OTEL_START_NS" >>"$GITHUB_ENV"
  - name: build
    shell: sh
    env:
      OTEL_OTLP_AUTH: ${{ secrets.OTEL_OTLP_AUTH }}     # whole header value, only on steps that emit
    run: |
      . ./scripts/otel-span.sh
      if [ -n "${OTEL_OTLP_AUTH:-}" ]; then OTEL_EXPORTER_OTLP_HEADERS="Authorization=${OTEL_OTLP_AUTH}"; export OTEL_EXPORTER_OTLP_HEADERS; else unset OTEL_EXPORTER_OTLP_ENDPOINT; fi
      otel_run build make build
  - name: otel finish
    if: always()
    shell: sh
    env:
      OTEL_OTLP_AUTH: ${{ secrets.OTEL_OTLP_AUTH }}
    run: |
      . ./scripts/otel-span.sh
      if [ -n "${OTEL_OTLP_AUTH:-}" ]; then OTEL_EXPORTER_OTLP_HEADERS="Authorization=${OTEL_OTLP_AUTH}"; export OTEL_EXPORTER_OTLP_HEADERS; else unset OTEL_EXPORTER_OTLP_ENDPOINT; fi
      otel_tp_parse "$TRACEPARENT" && otel_emit job-root "$OTEL_TP_TRACE" "$OTEL_TP_SPAN" '' "$OTEL_ROOT_START_NS" "$(otel_now_ns)" 0
```

Facts behind it:

- `GITHUB_ENV` makes a variable "available to any subsequent steps in a workflow job"; "The step that creates or updates the environment variable does not have access to the new value"; it cannot overwrite `GITHUB_*` or `RUNNER_*` or set `NODE_OPTIONS`; a multiline value needs a delimiter that "won't occur on a line of its own within the value" ([GitHub docs](https://docs.github.com/en/actions/reference/workflow-commands-for-github-actions), fetched 2026-12-04; catalog SH-CI-10). `TRACEPARENT` is one line of hex, safe as `NAME=value`.
- Why the credential stays out of `GITHUB_ENV`: every later step, including any step that runs checked-out or third-party code, inherits it. The fleet does exactly this: `ocx-sh/conventions/.github/actions/setup/action.yml:140-153` writes `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_HEADERS=Authorization=$OTEL_AUTH` to `GITHUB_ENV` (after `::add-mask::`, which hides the log line but not the variable) for 7 repos per the audit. The better fleet pattern is `ocx-sh/ocx/.github/actions/test-telemetry/action.yml:21-64`: the credential is an action input "never as a job `env:`", the step reads it from its own env, an empty value is a quiet no-op (fork PRs get no secrets), and the header is exported only inside that step (line 64). `warn()` there prints `::warning title=Test telemetry::...` and exits 0, which is the soft-failure contract. Use that shape; add `::add-mask::` only as a belt for values derived from a secret.
- Values in `run:` bodies come from `env:` (SH-CI-07, SH-CI-08): the recipe reads `"${OTEL_OTLP_AUTH}"` from the environment and never writes `${{ secrets.* }}` in the body.
- Credential on the command line is banned (SH-SEC-02). Measured (`argv-leak.sh`, `out/argv-leak.txt`): while `otel_emit` waited on a stalled endpoint, scanning `/proc/*/cmdline` found 0 hits for the secret, the curl argv read `curl -s -o /dev/null -w %{http_code} -X POST --max-time 3 --connect-timeout 1 -K - -H Content-Type: application/json --data-binary @/tmp/otel.XXXXXX/body.json http://...`, and the server received `Authorization: Basic ...` plus a second header `x-extra: 1` (`out/hdr-check.txt`, after the final-line `read` bug was fixed); the naive `curl -H "Authorization: $SECRET"` showed 1 hit.
- `GITHUB_ENV` is per job. A trace spanning jobs needs `TRACEPARENT` as a job output (`GITHUB_OUTPUT`, read through `needs.JOB.outputs.NAME` into `env:`, SH-CI-23); a `workflow_dispatch` or `repository_dispatch` hop needs it as an input. The scheme that decides what the trace id is (run id, attempt, links) belongs to dive ci-run-identity: this recipe consumes whatever string that scheme puts in `TRACEPARENT` (step 1 would then parse it instead of minting a root). Resource attributes such as `ci.run.id` and `ci.run.attempt` ride in `OTEL_RESOURCE_ATTRIBUTES` (non-secret, may sit in `GITHUB_ENV` or job `env:`); the emitter wrote them to the resource of every span (checked in `check.py`, assertion `resource attr ci.run.id on every span`).
- Shell dialect and defaults: declare `shell:` explicitly (SH-CI-02), pipefail only where the step has a pipeline (SH-CI-01), and `shell: sh` steps stay POSIX (SH-CI-03).

### 2.9 Known loss points

| Loss | Evidence | Mitigation |
|---|---|---|
| Job cancelled or runner killed before the finishing step | OTLP has no open span; `kill -9` of `otel-cli span background` exported nothing (`out/otelcli-bg.txt`) | `if: always()` finisher; accept loss on cancel; children keep their own spans and show an orphan parent id |
| Env stripped between processes | `sudo` default, `env -i`, `ocx exec --clean` and the update-check spawn drop `OTEL_*` and `TRACEPARENT` ([invocation-chains audit](../telemetry-audit/invocation-chains.md) item 8); `docker run` needs `-e TRACEPARENT` | pass `TRACEPARENT` explicitly; never `sudo -E` (SH-SEC) |
| `GITHUB_ENV` not visible in the writing step | GitHub docs quote above | export in the same step as well |
| New job, matrix leg, reusable workflow, dispatch hop | `GITHUB_ENV` is per job | job output or workflow input |
| BusyBox/BSD `date` has no nanoseconds | measured `1796345433` | pad seconds; ordering is still right |
| Stalled collector | measured 2036 ms per span at `--max-time 2` | bound it; `OTEL_SHELL_MAX_TIME=1` gave 1031 ms; do not emit in a tight loop |
| `curl` absent | `otel: curl not found, span dropped`, rc 0 | probe (SH-USER-06); minimal containers lack it |
| Fork PR without secrets | fleet comment in `test-telemetry/action.yml` | unset the endpoint when the credential is empty (recipe) |
| Uppercase or malformed upstream `TRACEPARENT` | .NET `Activity` rejected an uppercase parent id and started a new trace (below); the shell emitter does the same | upstream must write lowercase; otel-cli 0.6.x already lowercases |
| PowerShell 5.1 `>>` to `GITHUB_ENV` | UTF-16LE with BOM (SH-CI-11, PS-ENC-10) | use the two sanctioned writers |

### 2.10 PowerShell survey

| Item | Version, date, floor | Behaviour measured here (pwsh 7.5.0 unless noted) |
|---|---|---|
| `potel` | 0.3.2.12629, 2024-12-24; `PowerShellVersion = '7.4'`, `CompatiblePSEditions = 'Core'`; Apache-2.0; 11 stars; last commit 2024-12-24 ([Gallery](https://www.powershellgallery.com/packages/potel), [repo](https://github.com/cdhunt/potel)); `lib/win-x64` and `lib/linux-x64` DLLs wrapping the .NET OpenTelemetry SDK | imports in 194 ms; tracer builds in 138 ms; `Stop-Tracer` flush 62 ms; the span exported with resource attribute from `Add-ResourceConfiguration -Attribute` (mandatory parameter: a call without it failed to bind); `Start-Activity` has no parent parameter and ignored `TRACEPARENT` (parent span id all zero). |
| `OtelCollector` | 1.0.0, 2026-02-19; `PowerShellVersion = '5.1'`; MIT; author Baldator; `github.com/Baldator/OtelCollector` returns 404 now ([Gallery](https://www.powershellgallery.com/packages/OtelCollector)); source is one 608-line `.psm1` using `Invoke-RestMethod` OTLP/HTTP JSON | works against a live collector (explicit `-TraceId`, `-SpanId`, `-ParentSpanId`); no `TRACEPARENT` anywhere in the module; ids from `Guid.NewGuid()`; throws on a refused collector; `Invoke-RestMethod` has no `-TimeoutSec`, and against a stalled collector the call was still blocked at 15 s (`ps-oc-stall.ps1`, exit 124). Not suitable for a soft-fail step. |
| `ActivitySource` direct | `System.Diagnostics.DiagnosticSource` in-box on pwsh 7 (9.0.0.0 on 7.5.0 / .NET 9.0.1); `StartActivity(string name, ActivityKind kind, string parentId, ...)` exists for net5.0 through net11 and `netstandard2.0` ([docs](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.activitysource.startactivity?view=net-9.0)); returns null with no listener | no listener: null; plain scriptblocks work for `ShouldListenTo`, `Sample` and `ActivityStopped`; `StartActivity('n','Internal',$tp)` produced `TraceId` and `ParentSpanId` from the parent and a new `SpanId`; uppercase parent id: new trace, parent zero; `DefaultIdFormat` is `W3C`. Export through `Invoke-RestMethod` while the listener was still registered failed on every call with `TypeInitializationException` (HttpClient is itself an ActivitySource and re-enters the scriptblock); `$listener.Dispose()` first fixed it (3 of 3 exported). `ps-activity.ps1`, `ps-activity-nodispose.ps1`. |
| .NET auto-instrumentation | OpenTelemetry .NET v1.20.0 docs; "Windows requires PowerShell Desktop (v5.1)"; "PowerShell Core (v6.0+) are not supported"; .NET Framework 4.6.2 minimum; commands `Import-Module "OpenTelemetry.DotNet.Auto.psm1"`, `Install-OpenTelemetryCore`, `Register-OpenTelemetryForCurrentSession` ([docs](https://opentelemetry.io/docs/zero-code/dotnet/)) | Not run (Windows only). It hooks .NET applications started from the session, it does not trace PowerShell script statements. |
| Support lifecycle | pwsh 7.6 LTS released 2026-03-18, supported to 2028-11-14 (current 7.6.6); 7.5 and 7.4 end 2026-11-10; Windows PowerShell 5.1 follows Windows ([lifecycle](https://learn.microsoft.com/en-us/powershell/scripting/install/powershell-support-lifecycle?view=powershell-7.5)) | The container images reachable here stop at 7.4.2 and 7.5.0 (both past support); no 7.6 tag could be pulled, so 7.6 is UNVERIFIED. |

`Invoke-RestMethod -TimeoutSec`: in PowerShell 7.4 and later it is an alias of `-ConnectionTimeoutSeconds`, whose default 0 means indefinite; `-OperationTimeoutSeconds` covers stalls between reads; "Beginning in PowerShell 7.4, character encoding for requests defaults to UTF-8 instead of ASCII" ([docs](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/invoke-restmethod?view=powershell-7.5)). Measured: `-TimeoutSec 2` bounded a stalled collector at 2010 ms on 7.4.2 and 7.5.0 (`TaskCanceledException`), so a finite value is mandatory and effective. A `[byte[]]` body from `UTF8.GetBytes` removes the encoding question on every version.

### 2.11 PowerShell recipe for 5.1 and 7

Written in 5.1-compatible syntax (no `?.`, `??`, ternary, `&&`, `-SkipHttpErrorCheck`, `[Convert]::ToHexString`; `ConvertTo-Json -Compress -Depth 12`; int64 as strings). Core of `scratch/lang-shell-powershell/otel-span.ps1` (121 lines):

```powershell
function Read-OtelTraceparent {
    param([string]$Value)
    if ($Value -cmatch '^00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})$') {   # -cmatch: -match ignores case
        $t = $Matches[1]; $s = $Matches[2]; $f = $Matches[3]
        if ($t -cmatch '[1-9a-f]' -and $s -cmatch '[1-9a-f]') { return @{ Trace = $t; Span = $s; Flags = $f } }
    }
    return $null
}
# Send-OtelSpan: ... $null = Invoke-RestMethod -Uri $ep -Method Post -Headers $headers -ContentType 'application/json' `
#     -Body ([System.Text.Encoding]::UTF8.GetBytes($json)) -TimeoutSec $max -ErrorAction Stop
#   catch { [Console]::Error.WriteLine("otel: export failed ($($_.Exception.GetType().Name)), span dropped") }
function Add-OtelGithubEnv {   # PS-ENC-10 writer, 5.1 and 7
    param([string]$Name, [string]$Value)
    [IO.File]::AppendAllText($env:GITHUB_ENV, "$Name=$Value" + [Environment]::NewLine, (New-Object System.Text.UTF8Encoding $false))
}
```

Workflow step shape: `shell: pwsh` for 7, `shell: powershell` for 5.1, `. "$env:GITHUB_WORKSPACE/scripts/otel-span.ps1"`, `Invoke-OtelStep -Name build -Script { ... }`; the credential is in the step `env:`, read as `$env:OTEL_OTLP_AUTH`, set as `$env:OTEL_EXPORTER_OTLP_HEADERS = "Authorization=$env:OTEL_OTLP_AUTH"` inside the step. The credential never appears in argv because the HTTP call is in-process. SH-CI-12 applies (test `$LASTEXITCODE` after each native call).

Measured: `ps-edge.ps1` (7.4.2 and 7.5.0): `-match` accepts an uppercase 32-hex id (`True`) where `-cmatch` rejects it; 6 malformed `traceparent` inputs rejected; 2000 ids with 0 bad; `TRACEPARENT` restored after a span (`inside: 00-0af7...-1879963c40f83df9-01 ; after: 00-0af7...-b7ad6b7169203331-01`); `GITHUB_ENV` bytes `41 3d 78 0a 42 3d 63 61 66 c3 a9 0a`; latency 1 to 2 ms with no endpoint, 28 to 33 ms refused, 2008 to 2010 ms stalled at 2 s. Three-step continuity (`run-steps-ps.sh`, `steps-ps/`): 22 of 22 assertions PASS on 7.4.2 and on 7.5.0, including a child `pwsh` process parenting to its caller.

Windows PowerShell 5.1 differences that the recipe is written around and that remain to be run: default string-body encoding of `Invoke-RestMethod` (avoided by the byte[] body), `>>` writes UTF-16LE (avoided by the writer), no `-SkipHttpErrorCheck` (try/catch used), DiagnosticSource is not in-box on .NET Framework (so the `ActivitySource` path is pwsh 7 only unless a DLL is loaded; UNVERIFIED), TLS defaults on older .NET Framework (UNVERIFIED).

### 2.12 Smoke-test results

All artefacts under `.agents/research/telemetry-languages/scratch/lang-shell-powershell/`; reproduce with `bash run-all.sh` (needs docker and the two images from `img/`), `bash bench.sh`, `bash otelcli-test.sh`.

| Test | Result |
|---|---|
| Three-step parent continuity, sh library, `run-all.sh` | debian dash 0.5.12-2: 22 PASS; debian bash 5.2.15: 22 PASS; alpine BusyBox 1.37.0 `sh`: 22 PASS (trace id shared, ids lowercase non-zero 32/16, build and test parented to root, grandchild parented to build, distinct span ids, error status 2 on the failing step, resource `ci.run.id` on every span) |
| Edge cases (9 inputs, flags, set -eu, otel_run under set -e) | PASS on all three shells |
| Same continuity, pwsh | 7.4.2: 22 PASS; 7.5.0: 22 PASS |
| Id backends (od, hexdump, xxd, openssl) | 2000/2000 valid, 2000 unique each, on Debian and Alpine (openssl absent on Alpine) |
| Collector absent / down / stalled, sh emitter (dash, curl 7.88.1) | unset: 20 emits in 1 ms; refused: mean 31 ms; stalled: 2036 ms mean at `--max-time 2`, 1031 ms at 1; curl absent: message, rc 0 |
| Collector down, otel-cli 0.6.1 / 0.4.5 | 25 ms mean each; stalled 1028 / 1025 ms; no endpoint 47 / 36 ms |
| Collector down, Thoth 5.68.0 | 3.247 s (plus retry noise) |
| Collector down, pwsh emitter | 28 to 33 ms refused, 2010 ms stalled at 2 s |
| Credential in argv | 0 hits (library), 1 hit (naive `curl -H`) |
| ShellCheck 0.11.0 `-s sh` and shfmt 3.13.1 on `otel-span.sh` | exit 0 and no diff |

## Normative guidance candidates

1. Rule: A shell step emits at most one span per step through a sourced emitter that returns 0 on every failure and bounds the export (`--max-time` at most 2 and `--connect-timeout` at most 1). Rationale: telemetry must never decide a job; a stalled collector cost 2036 ms per span. Verify: `git ls-files -z '*.sh' '*.yml' | xargs -0 -r grep -n -E 'curl[^|]*(4318|/v1/traces|OTEL_EXPORTER)'` and read each hit for `--max-time` and `|| true`-free soft failure; a reviewer runs the script with `OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:1` and requires exit 0.
2. Rule: Export `TRACEPARENT` to later GitHub steps through `GITHUB_ENV`; never write any `OTEL_EXPORTER_OTLP_*HEADERS`, `Authorization`, token or password to `GITHUB_ENV`, `GITHUB_OUTPUT` or `GITHUB_PATH`. Rationale: every later step and third-party action inherits it; `::add-mask::` hides the log line only. Verify: `git ls-files -z '*.yml' '*.yaml' '*.sh' '*.ps1' | xargs -0 -r grep -n -E 'OTEL_EXPORTER_OTLP[A-Z_]*HEADERS|Authorization' | grep -E 'GITHUB_(ENV|OUTPUT)'` must print nothing, and a hit within five lines of `>> "$GITHUB_ENV"` is a violation (fleet site: `ocx-sh/conventions/.github/actions/setup/action.yml:152`).
3. Rule: Give the credential to the emitting step only, through its own `env:` or a composite-action input, and treat an empty value as "no export", not as an error. Rationale: fork PRs get no secrets; a job-level `env:` exposes it to every step (`test-telemetry/action.yml` comment, lines 21-24). Verify: grep the workflow for `secrets.OTEL` under a job-level `env:` key (a reader checks indentation), and run the step with the secret empty: exit 0 and no network call.
4. Rule: Never pass a credential in curl argv: use `curl -K -` fed by `printf` (a builtin) or a mode-0600 file. Rationale: SH-SEC-02; measured 0 argv hits against 1. Verify: `git ls-files -z '*.sh' '*.yml' | xargs -0 -r grep -n -E 'curl[^#]*(-H|--header)[^#]*(Authorization|Bearer|\$\{?[A-Za-z_]*(TOKEN|AUTH|KEY))'` prints nothing, plus `scripts/secret-argv.sh` of the shell-quality gate.
5. Rule: Generate trace ids with 16 and span ids with 8 CSPRNG bytes rendered as lowercase hex, check length and alphabet, reject all-zero, and mint a fresh span id for every child. Rationale: W3C: lowercase only, all-zero invalid; reusing the parent span id as a child id breaks the tree. Verify: `git ls-files -z '*.sh' | xargs -0 -r grep -n -E 'RANDOM|\$\$|date \+%s%N?[^|]*\| *(md5|sha)|uuidgen'` hits next to `trace` or `span` are findings; the library check is `otel_new_id 16` returning 32 chars of `[0-9a-f]` (idgen-test.sh).
6. Rule: Use `od -An -N BYTES -tx1 /dev/urandom | tr -d ' \n'` first, then `hexdump -v -n`, `xxd -l ... -p`, `openssl rand -hex`; never `$RANDOM`, `$$`, `date` or `uuidgen` as the source. Rationale: only the first four were measured valid on dash, BusyBox and GNU; `$RANDOM` is not POSIX and 15 bits. Verify: same grep as 5.
7. Rule: Take a nanosecond timestamp from `date +%s%N` only after checking the result is at least 19 digits; otherwise pad `date +%s` with `000000000`. Rationale: BusyBox prints 10 digits with exit 0, which passes a digits-only test. Verify: `git ls-files -z '*.sh' | xargs -0 -r grep -n -F '%s%N'` and read for a `${#var}` length test; the catalog tell for `date +%N` (SH-USER-01) still applies elsewhere.
8. Rule: Parse an incoming `TRACEPARENT` strictly (version `00`, four fields, lowercase hex, non-zero ids, two-digit flags) and start a new root on any failure; restore the caller's original value after the span. Rationale: W3C says to ignore a malformed header; measured on three shells. Verify: run `edge.sh`-style inputs (uppercase, zeros, `ff`, five fields, garbage) and require a new trace id each time.
9. Rule: A root trace written by the script sets flags `03`; a propagated parent's flags are kept; a parent with the sampled bit clear exports nothing. Rationale: W3C Level 2 random-trace-id and OTel SDK "SHOULD set the Random flag". Verify: `grep -n -E 'TRACEPARENT=.*-0[01]"' ` over authored scripts for hard-coded `-01` or `-00` roots, and the unsampled case in the edge run.
10. Rule: Model a long span as one span emitted at the end with a reserved span id and a saved start time; do not design for an open span in the backend, and always run the closing step with `if: always()`. Rationale: OTLP has no open spans; SIGKILL loses `otel-cli span background`. Verify: workflow grep for the root begin step and a matching `if: always()` finisher: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -E 'otel_begin|OTEL_ROOT_START_NS'` and read for the finisher.
11. Rule: Pin `tobert/otel-cli` (v0.6.1 or newer) by version and checksum when a binary is used; never reference `equinix-labs/otel-cli`, `krzko/opentelemetry-shell` or `serkan-ozal/otel-bash`. Rationale: staleness dates in 2.2 and 2.3. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'equinix-labs/otel-cli|krzko/opentelemetry-shell|serkan-ozal/(otel-bash|otel-cli)'` prints nothing.
12. Rule: Do not enable whole-script auto-instrumentation (Thoth `. otel.sh`) in a step shorter than a few seconds. Rationale: 3.2 to 4.1 s fixed cost measured against 5 ms. Verify: `git ls-files -z '*.sh' '*.yml' | xargs -0 -r grep -n -E '\. +otel\.sh|plengauer/(Thoth|opentelemetry-(bash|shell|github))'` and a reviewer compares the step's expected duration with the cost.
13. Rule: Emitter libraries are POSIX sh LIB files: no shebang, `# shellcheck shell=sh` on line 1 (or the catalog header), no options set, no `exit`, every `x=$(...)` that may fail guarded with `|| x=...`. Rationale: a bare failing assignment aborted a `set -eu` caller (rc 7) before the fix. Verify: run `set -eu; . lib; fn` with a refused endpoint and require rc 0; ShellCheck 0.11.0 `-s sh` and `shfmt -d` clean.
14. Rule: Test an emitter on dash 0.5.12-2, BusyBox ash 1.37.0 and bash with the continuity script and paste the three results with the versions (SH-CORE-03, SH-DIAL-04). Rationale: shells that share a name differ; the BusyBox `date` trap only shows there. Verify: the receipt shows `22 PASS` (or the successor count) per shell.
15. Rule: In PowerShell, validate id and traceparent text with `-cmatch` or `[regex]::Match` with no `IgnoreCase`; never `-match` for a lowercase-only grammar. Rationale: `-match` accepted an uppercase id (`True`). Verify: `git ls-files -z '*.ps1' '*.psm1' | xargs -0 -r grep -n -E "(-match|-notmatch) +'[^']*\[0-9a-f\]"` prints nothing.
16. Rule: Every `Invoke-RestMethod` or `Invoke-WebRequest` used for export passes a finite `-TimeoutSec`, a `[byte[]]` UTF-8 body, and sits in a try/catch that writes one line to `[Console]::Error` and returns nothing. Rationale: default is indefinite on 7.4+; `OtelCollector` blocked past 15 s; PS-ERR-08. Verify: `git ls-files -z '*.ps1' '*.psm1' | xargs -0 -r grep -n -E 'Invoke-(RestMethod|WebRequest)'` and read for `-TimeoutSec`; run against a listener that never answers and require return within the bound.
17. Rule: On Windows PowerShell 5.1 write `GITHUB_ENV` only with `[IO.File]::AppendAllText(..., (New-Object System.Text.UTF8Encoding $false))` or `Out-File -Encoding utf8 -Append`; never `>>`, `Add-Content`. Rationale: PS-ENC-10, SH-CI-11; bytes measured. Verify: `git ls-files -z '*.ps1' '*.psm1' '*.yml' | xargs -0 -r grep -n -E '>>? *\$(env:)?GITHUB_ENV|Add-Content.*GITHUB_ENV'` prints nothing.
18. Rule: When a .NET `ActivityListener` is used from a script, dispose it before any in-process HTTP export. Rationale: measured `TypeInitializationException` on all three exports until `Dispose()`. Verify: grep `AddActivityListener` and read for `.Dispose()` before `Invoke-RestMethod` in the same file.
19. Rule: Do not choose `potel` or `OtelCollector` for step context: neither reads `TRACEPARENT`; `potel` needs pwsh 7.4 or newer and `OtelCollector` has no timeout. Rationale: measured. Verify: `git ls-files -z '*.ps1' '*.psd1' | xargs -0 -r grep -n -E 'Import-Module +(potel|OtelCollector)|Install-(Module|PSResource).*(potel|OtelCollector)'` prints nothing, or each hit carries a recorded decision.
20. Rule: State the tested PowerShell versions with the result and never claim 5.1 coverage from a pwsh run (SH-CORE-03 analogue). Rationale: 5.1 differs in encoding, `-match` of `>>`, DiagnosticSource availability. Verify: the receipt names `powershell.exe` 5.1.x or says UNVERIFIED on 5.1.
21. Rule: A step recipe passes the trace parent to a container with `-e TRACEPARENT` (name only, no value) and to `sudo` with a named variable list; never `sudo -E` (SH-SEC). Rationale: both strip env by default. Verify: `git ls-files -z '*.sh' '*.yml' | xargs -0 -r grep -n -E 'docker run|sudo ' ` and read for `TRACEPARENT`.

## AI-agent angle

| What an agent gets wrong | Smallest mechanical check |
|---|---|
| Writes `echo "Authorization=$TOKEN" >> "$GITHUB_ENV"` or `echo "OTEL_EXPORTER_OTLP_HEADERS=..." >> "$GITHUB_ENV"` because the fleet's setup action does (an agent copies the in-repo precedent) | rule 2 grep |
| Passes the token as `curl -H "Authorization: $TOKEN"` (looks correct, leaks via `/proc/PID/cmdline` and `ps`) | rule 4 grep; `ps`-style argv scan during a stalled call |
| `date +%s%N` accepted because it "worked" on GNU; BusyBox returns 10 digits and exit 0, so spans land in 1970-ish units (start and end of equal magnitude but wrong scale) | assert `${#ns} -ge 19` after the call; run on `alpine` |
| Uses `$RANDOM`, `$$`, `uuidgen | tr -d -` or `date | md5sum` for ids, or `tr 'a-f' 'A-F'` leaving uppercase | rule 5 grep; `case $id in *[!0-9a-f]*)` |
| Uses `[[ ... =~ ... ]]`, `local`, `$'..'` or `echo -n` in a `#!/bin/sh` emitter (the SH-DIAL tells), then it dies on dash | `shellcheck -s sh`; run on dash |
| Forgets `|| var=...` after `var=$(cmd)` in a library called under `set -e` | `set -eu` call with a refused endpoint, require rc 0 |
| Treats a "long span" as startable-then-endable in the backend, emits a start event and an end event, or two spans with the same id | rule 10; count spans per span id in the Collector file |
| Hard-codes flags `01` on a root, or ignores a parent whose flags are `00` | rule 9 grep; the unsampled edge case |
| Reuses the parent span id for the child or uses one id per step for several children | assert all span ids distinct (`check.py`) |
| Writes `Invoke-RestMethod ... -Body $json` with no `-TimeoutSec`, or `-TimeoutSec 0` | rule 16 grep |
| Uses `-match` for lowercase validation in PowerShell | rule 15 grep |
| Writes `"X=Y" >> $env:GITHUB_ENV` in a `shell: powershell` step (UTF-16LE on 5.1) | rule 17 grep; SH-CI-11 cell |
| Suggests the .NET auto-instrumentation module for pwsh 7 or for tracing a script | docs state "PowerShell Core (v6.0+) are not supported"; grep `Register-OpenTelemetryForCurrentSession` under a `shell: pwsh` step |
| Recommends `krzko/opentelemetry-shell`, `serkan-ozal/otel-bash` or `equinix-labs/otel-cli` from training data | rule 11 grep |
| Registers `ActivityListener` and exports in the same process without disposing it | rule 18 |
| Believes `otel-cli exec` fails the step when export fails (it returns the child's exit code by default; `--fail` is opt-in) | read `otel-cli exec --help`; test with a refused endpoint |
| Writes `TRACEPARENT` in `GITHUB_ENV` and reads it in the same step | grep for a read of `$TRACEPARENT` in the step that wrote it |

## Contested / evolving

- otel-cli lineage: the original upstream is dormant and a differently owned repository carries releases; whether `tobert/otel-cli` stays maintained at the v0.6.x cadence over 2027 is UNVERIFIED (trend: active, agent-assisted, signed releases as of 2026-11-09).
- W3C Level 2: the fetched page is a Candidate Recommendation Draft dated 2024-03-28, while OpenTelemetry's SDK spec already says it "follows W3C Trace Context Level 2". Treat the `03` root flag as the direction of travel; older parsers accept any flags value (UNVERIFIED for every backend).
- OTLP/HTTP JSON versus protobuf: the OTLP spec's exporter default is `http/protobuf`; the raw emitter uses JSON, which the Collector's OTLP/HTTP receiver accepted. Some backends accept only protobuf (UNVERIFIED which of the fleet's targets); otel-cli covers that case.
- Env-carrier status (Stable on the raw page today, Release Candidate in other sources) is owned by dive env-carrier; this chapter only reads and writes `TRACEPARENT` and does not depend on the status.
- PowerShell floor: pwsh 7.4 and 7.5 left support on 2026-11-10; the effective pwsh floor for new code is 7.6 LTS, while `potel`'s manifest still says 7.4. 5.1 stays alive through Windows lifecycle only.
- Auto-instrumentation versus explicit spans: Thoth's whole-script model produces much richer spans (per-command HTTP attributes) at a fixed multi-second cost; the program default favours explicit step spans for CI and leaves Thoth for long, human-observed scripts.

### Unverified (not run or not reachable)

- Windows PowerShell 5.1 (no `/mnt/c` on this Linux host, so `powershell.exe` was unreachable): the whole 5.1 column of 2.11, including the `Invoke-RestMethod` default encoding, `RandomNumberGenerator.Create` behaviour, `-cmatch`, TLS defaults and DiagnosticSource availability.
- pwsh 7.6 (no 7.6 image tag could be pulled; tested 7.4.2 and 7.5.0).
- macOS bash 3.2.57 with BSD `od` and `date`, and Git Bash: the id snippet is POSIX-specified but not run there.
- A real GitHub-hosted runner: the runner emulation implements `NAME=value` lines only; the multi-line delimiter form and masking were not exercised.
- Whether backends use OTLP `Span.flags` (is_remote bits) or the Level 2 random bit; whether any backend rejects JSON.
- Thoth's internal backend language (inferred from an error message).
- Collector-side behaviour for duplicate span ids (not recommended, not tested).

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://github.com/tobert/otel-cli | active otel-cli line, README (flags, env table, background span) | v0.6.1, 2026-11-09 | the pinned tool; carries the maintenance statement |
| https://github.com/tobert/otel-cli/blob/main/CHANGELOG.md | changelog 0.4.5 to 0.6.1 | 2026-11-09 | env-carrier propagator, exit-code and signal fixes |
| https://api.github.com/repos/tobert/otel-cli/releases | release list with assets, signatures | 2026-12-04 | settles staleness; checksum verification |
| https://github.com/equinix-labs/otel-cli | original otel-cli, README | v0.4.5, 2024-04-01 | the dormant side of conflict 17 |
| https://api.github.com/repos/equinix-labs/otel-cli/releases | release list | 2026-12-04 | last release date |
| https://github.com/plengauer/Thoth | Thoth README (alias opentelemetry-bash) | v5.68.0, 2026-12-03 | shells, `TRACEPARENT` handling, config flags, limits |
| https://api.github.com/repos/plengauer/opentelemetry-bash/releases | Thoth releases and assets | 2026-12-03 | version and package sizes |
| https://github.com/krzko/opentelemetry-shell | bash OTLP functions | last commit 2023-11-11 | abandonment evidence |
| https://github.com/serkan-ozal/otel-bash | bash auto-tracer on otel-cli v1 | last commit 2023-09-19 | abandonment evidence |
| https://www.powershellgallery.com/packages/potel | potel Gallery page and v2 API (FindPackagesById) | 0.3.2.12629, 2024-12-24 | version, minimum PowerShell 7.4 |
| https://github.com/cdhunt/potel | potel source | last commit 2024-12-24 | module layout, cmdlets |
| https://www.powershellgallery.com/packages/OtelCollector | OtelCollector Gallery page and package (nupkg read) | 1.0.0, 2026-02-19 | manifest 5.1, source behaviour |
| https://www.w3.org/TR/trace-context-2/ | W3C Trace Context Level 2 | CR Draft 2024-03-28 | lowercase, all-zero, random flag |
| https://opentelemetry.io/docs/specs/otlp/ | OTLP specification 1.11.1 | 2026 | JSON hex ids, retry set, partial success |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/protocol/exporter.md | OTLP exporter env vars | spec v1.63.0 era, Stable | endpoint path rule, headers format, 10 s default timeout, protocol default |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md | env-var context carrier spec | Status Stable on the raw page, 2026-12-04 | no child spawn for propagation, key normalisation |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/trace/sdk.md | SDK spec, random trace flag section | v1.63.0, 2026-11-23 | "SHOULD set the Random flag" |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-proto/main/opentelemetry/proto/trace/v1/trace.proto | OTLP trace proto, `flags` | 2026 | is_remote bits |
| https://opentelemetry.io/docs/zero-code/dotnet/ | .NET zero-code docs | v1.20.0 era | 5.1-only PowerShell statement |
| https://docs.github.com/en/actions/reference/workflow-commands-for-github-actions | GITHUB_ENV, add-mask, PowerShell encodings | 2026-12-04 | the exact GITHUB_ENV semantics |
| https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.activitysource.startactivity?view=net-9.0 | ActivitySource.StartActivity overloads | updated 2026-09-02 | parentId overload, null without listener |
| https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/invoke-restmethod?view=powershell-7.5 | Invoke-RestMethod reference | 7.5 docs | timeout aliases and defaults, UTF-8 default from 7.4 |
| https://learn.microsoft.com/en-us/powershell/scripting/install/powershell-support-lifecycle?view=powershell-7.5 | PowerShell support lifecycle | updated 2026-09-09 | 7.6 LTS to 2028-11-14, 7.4 and 7.5 ended 2026-11-10 |

Fleet files read (local, read-only): `/home/mherwig/dev/ocx-sh/conventions/.github/actions/setup/action.yml:140-153`, `/home/mherwig/dev/ocx-sh/ocx/.github/actions/test-telemetry/action.yml:17-64`, `/home/mherwig/dev/ocx-sh/www-setup/src/install.sh` and `install.ps1` (no telemetry, no `otel`/`traceparent` hits in any `.sh`/`.ps1`), and the catalog rows SH-ERR-20, SH-SEC-02, SH-CI-01 to 12, SH-CI-23, SH-USER-01, SH-USER-06, SH-DIAL-04, PS-ERR-08, PS-ENC-10; audit files `telemetry-audit/{fleet-inventory,invocation-chains,exemplars,catalog-inventory}.md`.
