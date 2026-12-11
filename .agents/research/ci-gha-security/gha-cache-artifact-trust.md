---
title: "GitHub Actions caches, artifacts and persisted credentials: scope, keys, trust (as of 2026-12)"
topic: gha-cache-artifact-trust
agent: gha-cache-artifact-trust (deep-dive, group ci-gha-security, wave 1)
model: sonnet
date_researched: 2026-12-11
sources_count: 27
scope: |
  Covers the `cache-mode` keyword, cache scope/keys/eviction, whether release jobs may restore a cache,
  `actions/checkout` credential persistence, artifact naming/retention/upload hygiene, which setup actions
  cache by default, and scout conflicts 1, 8, 15, 17. Planted fixtures run through actionlint 1.7.12 and zizmor 1.33.1.
  Not covered: pin policy (gha-pin-or-lock), actionlint pin decision (gha-lint-calibration), token scopes (gha-token-secrets-oidc),
  Bazel/Gradle remote caches, self-hosted runner cache servers.
---

# GitHub Actions caches, artifacts and persisted credentials (as of 2026-12)

## Table of contents
1. Summary
2. Findings (1 cache-mode; 2 scopes/keys; 3 release jobs; 4 default-caching setup actions; 5 checkout credentials; 6 artifacts; 7 cache-key rule; 8 experiment)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary
- `cache-mode` is GA on github.com for all plans since 2026-09-10; values `read`, `write`, `write-only`, `none`; set at workflow top level or `jobs.<id>.cache-mode`; the job value wins.
- Defaults: low-trust events (the page names `pull_request_target`) default to `read`; trusted events (the page names `push`) default to `write`. The per-trigger list is not published beyond those two names.
- Declaring `write` or `write-only` on a low-trust trigger overrides the safe default and emits a warning annotation. Never declare it there.
- A called reusable workflow cannot get more cache access than its caller granted; a calling job may set `cache-mode` on a `uses:` job to cap the callee.
- A cache-mode denial does not fail the job: a blocked restore is a miss, a blocked save is skipped. Do not use `fail-on-cache-miss` in a job whose mode may be `none` or `write-only`.
- Runner 2.336.0 (2026-07-20) exports `ACTIONS_CACHE_MODE` to JavaScript and container actions; use it only for diagnostics, never as a gate.
- actionlint 1.7.12 and its `main` (last commit 2026-04-19) reject `cache-mode` as "unexpected key"; issues rhysd/actionlint#745 and #762 are open. zizmor 1.33.1 understands it.
- Release, publish and deploy jobs set `cache-mode: none`. A cache restore is a blind tar extraction; the Cline 2026-02 incident stole publish tokens through a poisoned `node_modules` cache.
- Default-branch builds are the only seeders (`write`); PR test jobs use `read`; `pull_request_target` uses `none` when any PR content is touched, never `write`.
- `actions/checkout` v6+ stores the credential in a file under `$RUNNER_TEMP`, not `.git/config`, but it is still readable by every later step; `persist-credentials: false` stays MUST unless the job runs `git push`.
- `upload-artifact` v4+ artifacts are immutable, names must be unique per run (matrix needs a suffix), hidden files are skipped by default, 500 artifacts per job cap, default retention 90 days, `retention-days` 1 to 90.
- 2026-10-01 retention change did not change the artifact default; it extended the same retention setting to checks, workflow runs and statuses.
- Never upload `${{ github.workspace }}`, `.` or a repo root; upload a named output directory.
- Cache-key rule: run-scoped scratch keys carry `run_id-run_attempt`; content-addressed build caches never carry a per-run value, only OS, toolchain and lockfile hash.
- `actions/cache` v1 and v2 broke with the legacy service shutdown; current is v6 (v5 needs runner 2.327.1). Node, uv, Gradle and Rust setup actions cache by default in some configurations, so a release job caches without `actions/cache` unless disabled.

## Findings

### 1. `cache-mode` (conflict 1 settled)
**GA and values.** The changelog dated 2026-09-10 says "This capability is now generally available on all plans" with values `read` ("allows cache restores but prevents cache saves"), `write` (restores and saves), `write-only` (saves, no restores), `none` ("prevents all cache access") ([changelog](https://blog.github.com/changelog/2026-09-10-control-github-actions-cache-access-with-cache-mode/)).

**Defaults.** "This is the default for low-trust events such as `pull_request_target`" (read) and "the default for trusted events such as `push`" (write). Other triggers are not listed ([changelog](https://blog.github.com/changelog/2026-09-10-control-github-actions-cache-access-with-cache-mode/)). The workflow-syntax page says only: "If you omit `cache-mode`, a `read` or `write` default is used based on the trigger type" and defers to the caching reference ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). The caching reference states "Low-trust triggers default to `read`" ([dependency-caching](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)). Which triggers beyond `pull_request_target` are low-trust (for example fork `pull_request`, `workflow_run`, `issue_comment`): UNVERIFIED.

**Levels.** Top-level `cache-mode` applies to every job unless `jobs.<job_id>.cache-mode` overrides it ("Job-level settings override workflow-level settings"). The job-level section says a calling job can set it "to limit the cache access granted to the called workflow" ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)).

**Inheritance.** "A called workflow cannot receive more cache access than its caller granted" ([changelog](https://blog.github.com/changelog/2026-09-10-control-github-actions-cache-access-with-cache-mode/)). Whether a callee that declares its own looser value is clamped silently or annotated: UNVERIFIED.

**Overriding the safe default.** An explicit `write` or `write-only` on a low-trust trigger "can bypass" the read-only default and reintroduces poisoning risk; Actions adds a warning annotation ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), [changelog](https://blog.github.com/changelog/2026-09-10-control-github-actions-cache-access-with-cache-mode/)).

**Enforcement.** "Access is enforced with scoped cache tokens"; a denied operation logs an informational message and the job continues; a skipped restore counts as a miss, a skipped save is not performed ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). Consequence: `fail-on-cache-miss: true` is the only way a `none` job fails, so avoid it unless intended.

**`ACTIONS_CACHE_MODE`.** Runner v2.336.0 (released 2026-07-20) lists "feat: expose effective cache-mode to steps via ACTIONS_CACHE_MODE" ([release](https://github.com/actions/runner/releases), PR [actions/runner#4538](https://github.com/actions/runner/pull/4538), merged 2026-07-09). Per the PR the value is `none|read|write|write-only`, exported in `NodeScriptActionHandler` and `ContainerActionHandler`, and logged at job start; absent when no cache-mode is set. Whether `run:` steps see it: UNVERIFIED (PR names only those two handlers). Latest runner as of 2026-12-11 is v2.339.0 (2026-12-10).

**actionlint.** actionlint 1.7.12 (2026-03-30, still latest release), and its `main` (last commit 2026-04-19, shellcheck fix) have no `cache-mode`. Open issues: [#745 "Support cache-mode"](https://github.com/rhysd/actionlint/issues/745) (2026-09-30) and [#762](https://github.com/rhysd/actionlint/issues/762) (2026-10-23). Planted-fixture output (experiment, section 8):
```
c2-release-none.yml:9:5: unexpected key "cache-mode" for "job" section. expected one of "concurrency", "container", ... "uses", "with" [syntax-check]
c-prt-cachemode-write.yml:5:1: unexpected key "cache-mode" for "workflow" section. expected one of "concurrency", "defaults", "env", "jobs", "name", "on", "permissions", "run-name" [syntax-check]
```
A gate that keeps actionlint 1.7.12 must therefore either ignore this exact message (`paths:`/`ignore:` regex in `actionlint.yaml`, owned by gha-lint-calibration) or not use `cache-mode`. This is the open hand-off: using the keyword on a release job (the recommended hardening) fails an unpatched actionlint gate.

**zizmor.** Since 1.31.0 `cache-poisoning` knows `cache-mode`: it flags `write`/`write-only` on privileged triggers and "will fully suppress any cache poisoning findings when `cache-mode: none` is effective" ([zizmor audits](https://docs.zizmor.sh/audits/)). Confirmed in the experiment: `c2-release-none.yml` produced no cache-poisoning finding; `a-release-restore.yml` did.

### 2. Scopes, keys, eviction (conflict-free facts, quoted)
- Runs restore caches from the current branch or the default branch; a PR cache is created for `refs/pull/.../merge` and "cannot be restored by the base branch or other pull requests"; sibling branches and different tags cannot read each other ([dependency-caching](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)).
- `restore-keys` are searched "in sequential order"; with several partial matches "the most recently created cache" wins ([same](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)). Poisoning angle: a partial prefix hit takes the newest entry in scope, so an attacker's entry wins ([Khan 2024](https://adnanthekhan.com/2024/05/06/the-monsters-in-your-build-cache-github-actions-cache-poisoning/)).
- Key max 512 characters, longer keys fail the action; `cache-hit` is true only on an exact `key` match, so a `restore-keys` hit reports `false` ([dependency-caching](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching), [actions/cache README](https://github.com/actions/cache)).
- Eviction: unused for 7 days, or oldest-last-access first when over the 10 GB per-repository default ([dependency-caching](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)).
- Branches are the boundary; keys and versions are chosen client-side; "cache blasting" (fill 10 GB, force LRU eviction, then write poisoned entries) is the practical attack; since January 2025 a cache cannot be written after the job finishes, so poisoning happens in-job ([Khan 2024](https://adnanthekhan.com/2024/05/06/the-monsters-in-your-build-cache-github-actions-cache-poisoning/)).
- `actions/cache` restore on a read-only run (fork PR) can restore but the save step warns and the job succeeds ([actions/cache](https://github.com/actions/cache)).

### 3. Release jobs and caches (Clinejection)
Cline (2025-12-21 to 2026-02-17): a low-privilege issue-triage workflow and a high-privilege nightly release workflow shared a cache scope; prompt injection gave code execution in triage, which flooded the cache past 10 GB, wrote a poisoned `node_modules` under the nightly key; the nightly restored it and exposed `VSCE_PAT`, `OVSX_PAT`, `NPM_RELEASE_TOKEN`. Cline's fix removed `actions/cache` from publish workflows; the author recommends "Don't consume caches in workflows that hold production publish secrets" ([Khan, Clinejection](https://adnanthekhan.com/posts/clinejection)). The 2024 post concludes release builds using Actions caching cannot meet SLSA L3's "MUST NOT be possible for one build to inject false entries into a build cache used by another build" ([Khan 2024](https://adnanthekhan.com/2024/05/06/the-monsters-in-your-build-cache-github-actions-cache-poisoning/)). zizmor's `cache-poisoning` encodes the same: reads in release workflows and writes via privileged triggers; first remedy is `cache-mode: none` ([zizmor audits](https://docs.zizmor.sh/audits/)).

Decision: a release/publish/deploy job restores nothing and saves nothing (`cache-mode: none` and cache inputs off). Build in a separate job without credentials only if you accept that job's cache; the credential-holding job consumes the build output as an artifact with a digest check, never a cache. Fleet evidence: 7 hand-written jobs plus all mirror `push` jobs hold write permissions and restore a cache by default; `vscode/release.yml` `setup-node cache: npm` is a zizmor High; surface "latent, not live" ([fleet-github-posture.md:159](../ci-audit/fleet-github-posture.md)); the fleet's `pull_request_target` gates already disable cache (`validate.yml:68-71`, same file).

### 4. Setup actions that cache without `actions/cache` (fetched 2026-12-11)
| Action | Default | Switch off |
|---|---|---|
| `actions/setup-node` v7 | npm cached automatically when `package.json` sets `packageManager`/`devEngines.packageManager`; yarn and pnpm off unless `cache:`; input `package-manager-cache` default `true` | `package-manager-cache: false` ([README](https://github.com/actions/setup-node)) |
| `actions/setup-python` v7 | off unless `cache: pip\|pipenv\|poetry`; `package-manager-cache` not documented on the page | omit `cache:` ([README](https://github.com/actions/setup-python)) |
| `astral-sh/setup-uv` (v10 line) | `enable-cache: auto`: on for GitHub-hosted runners "except for release, tag push, pull_request_target, and workflow_run events", off on self-hosted | `enable-cache: false` ([README](https://github.com/astral-sh/setup-uv)) |
| `Swatinem/rust-cache` v2 | caches on use; `save-if`, `lookup-only` exist | do not call in release; `lookup-only: true` per zizmor ([README](https://github.com/Swatinem/rust-cache)) |
| `gradle/actions/setup-gradle` v6 | read/write enabled; saves only from the default branch by default | `cache-disabled: true` ([docs](https://github.com/gradle/actions/blob/main/docs/setup-gradle.md)) |
| `ocx-sh/setup-ocx` (fleet) | `cache: "true"` default | `cache: false` ([fleet-github-posture.md:159](../ci-audit/fleet-github-posture.md)) |
A planted `setup-node ... cache: npm` and `setup-uv enable-cache: true` in a tag/release job are both flagged by zizmor `cache-poisoning` (experiment). `setup-uv` is the only one that self-disables on release events; do not rely on it for the other four.

**`actions/cache` majors.** README: v6 is latest (ESM); v5 needs runner 2.327.1; the legacy service was sunset 2025-02-01 and "all workflow runs using any of the deprecated actions/cache will fail" ([README](https://github.com/actions/cache)). Which majors are deprecated beyond v1/v2: UNVERIFIED on an official page (the README says upgrade to v4 or v3 pinned versions v4.2.0/v3.4.0; a third-party summary names v1 and v2 and runner < 2.320.1). Rule: v4.2.0+ is the floor, prefer v5+/v6 on hosted runners.

### 5. Checkout credentials (conflict 8 settled)
- `persist-credentials` default `true`; v6.0.0 (2025-11-20) "Persist creds to a separate file" ([release](https://github.com/actions/checkout/releases/tag/v6.0.0)); README: credentials are stored "in a separate file under `$RUNNER_TEMP` instead of directly in `.git/config`"; Docker container actions need runner 2.329.0+ for authenticated git ([README](https://github.com/actions/checkout)). v6.0.1 added worktree support for the `includeIf` mechanism (release list, PR #2327).
- zizmor: "Versions below v6.0.0 store the credential directly in the checked-out repo's `.git/config`"; since zizmor 1.17.0 `artipacked` is "lower-severity" when v6.0.0+ is used; remediation unchanged: `persist-credentials: false` unless git operations need it, and then say `true` explicitly ([zizmor audits](https://docs.zizmor.sh/audits/)). So both camps are right: v6 moved the token out of the workspace tree (an `upload-artifact` of `${{ github.workspace }}` no longer sweeps it up), but it is still on disk for the whole job.
- Why upload reaches it historically: Unit 42 (2024-08-13) found tokens in artifacts because "the default behavior of actions/checkout is to persist credentials" into `.git`; v4 artifacts download during a run, creating a race on `GITHUB_TOKEN`, and `ACTIONS_RUNTIME_TOKEN` lives about 6 hours; most leaked tokens had `contents: write` ([Unit 42](https://unit42.paloaltonetworks.com/github-repo-artifacts-leak-tokens/)).
- Verdict. Does v6+ leave a usable token where an upload can reach it? Not under the workspace path. An upload whose `path:` covers `$RUNNER_TEMP`, `~`, or `/home/runner/work/_temp` would still reach it (inference from the README; not run, no hosted runner here). Every later step, including third-party and cache actions, can read it. `persist-credentials: false` remains MUST except in a job that pushes.
- Experiment: with checkout pinned to v6-labelled and v5-labelled SHAs, zizmor (offline) reports `artipacked` on both with identical text and confidence High (`d-upload-workspace`, `d2-upload-v5-checkout`). Offline mode could not resolve SHAs to versions (my SHAs are placeholders, so version-dependent severity is untested): UNVERIFIED that online runs lower the severity.
- v7.0.0 (2026-06-18) refuses fork PR checkout on `pull_request_target`/`workflow_run` unless `allow-unsafe-pr-checkout: true`: out of scope here, owned by gha-checkout-v7-guard.

### 6. Artifacts (conflict 15 settled)
- v4+: "immutable"; names "must be unique"; "limit of 500 artifacts" per job; hidden files ignored by default (`include-hidden-files` default false); retention "90 days by default", "between 1 and 90 inclusive"; `overwrite` default false (an overwrite deletes and recreates, new ID); zipped uploads drop permissions (dirs 755, files 644; tar plus `archive: false` to keep) ([upload-artifact README](https://github.com/actions/upload-artifact)). Latest majors: upload v7 (v7.0.0 2026-02-26 adds `archive: false`, single file only), download v8 in examples ([upload releases](https://github.com/actions/upload-artifact/releases), [download README](https://github.com/actions/download-artifact)).
- Matrix: v4 forbids two jobs writing one name; fix: `name: out-${{ matrix.os }}` and download with `pattern: out-*` and `merge-multiple: true` (last writer wins on same filenames) ([MIGRATION.md](https://github.com/actions/upload-artifact/blob/main/docs/MIGRATION.md)). The matrix fixture `e` in the experiment has no unique name; neither tool flags it (a runtime failure on the second job).
- Downloads from another run need `github-token` and `run-id` ("required when downloading artifacts from a different repository or from a different workflow run"); default scope is the current run; `digest-mismatch` default `error` ([download README](https://github.com/actions/download-artifact)).
- Up/down major matching: v3 stopped working 2025-01-30 and v3 artifacts are mutable, v4+ not ([deprecation notice](https://blog.github.com/changelog/2024-04-16-deprecation-notice-v3-of-the-artifact-actions/), [MIGRATION.md](https://github.com/actions/upload-artifact/blob/main/docs/MIGRATION.md)); mid-run download is stated only by Unit 42, no README sentence; whether v4 to v8 cross-major pairs interoperate: UNVERIFIED (the `archive: false` direct download is documented as v7-upload-only). Practical rule: pair the same major, and bump both in one commit.
- Retention 2026-10-01: checks, workflow runs and statuses now follow the same setting ("Check, workflow run, status, artifact and log retention"), public repositories cap at 90 days, not retroactive; the post states no default ([changelog](https://blog.github.com/changelog/2026-10-01-actions-retention-now-covers-checks-runs-and-statuses/)). The org docs (via search summary only, not fetched): default 90, private 1 to 400, public 1 to 90: UNVERIFIED by direct fetch. The claim "retention changes landed 2026-10-01" (side A) is true of scope; "default 90" (side B) is also true. No change to the `upload-artifact` default.
- Leaking: artifacts are public in public repos; uploading `${{ github.workspace }}`, `.`, or log files leaks tokens ([Unit 42](https://unit42.paloaltonetworks.com/github-repo-artifacts-leak-tokens/)).

### 7. One cache-key rule (conflict 17 settled)
TEL-CI-10 wants `run_id-run_attempt` in "every run-scoped scratch file, cache key, artifact name"; TEL-BUILD-01 forbids per-run values in "an input the build tool hashes into a cache key" ([ci-identity.md:71](../../../skills/telemetry-quality-reference/ci-identity.md), [build-tools.md:84](../../../skills/telemetry-quality-reference/build-tools.md)). They answer different questions. Rule, to be stated once as `GHA-CACHE` and referenced by both rows:
1. A key that exists only to hand data between jobs/attempts of one run is scratch. Do not use `actions/cache` for it; use an artifact named `<role>-<matrix>-${{ github.run_id }}-${{ github.run_attempt }}`. If a cache key is truly run-scoped, it carries `run_id` and `run_attempt` (a key without the attempt makes attempt 2 read attempt 1's leftovers). A run-scoped key never hits across runs, so it is not a performance cache.
2. A content-addressed build cache (dependencies, toolchain, compiler or remote cache) uses `key: <role>-${{ runner.os }}-${{ runner.arch }}-<toolchain version>-${{ hashFiles('<lockfiles>') }}`. It must not contain `run_id`, `run_attempt`, `github.sha`, OTEL or TRACEPARENT values; `restore-keys` may drop only the lockfile hash, never the OS/toolchain segment.
3. The trace/run identity goes into telemetry attributes, never into any key a build tool hashes.
Verification: grep `key:` lines for `run_id|run_attempt|github.sha` and classify each hit as scratch (artifact or explicit `scratch-` prefix, passes) or build cache (violation). TEL-CI-10 stays as written for scratch files and artifact names; TEL-BUILD-01 stays as written for build tool inputs; neither row is edited beyond a pointer.

### 8. Experiment (required)
Scratch: `scratch/gha-cache-artifact-trust/` (fixtures in `.github/workflows/`, outputs `actionlint.out`, `zizmor.out`). Tools: actionlint 1.7.12 (go1.26.1), zizmor 1.33.1 `--offline --no-progress`. Action SHAs are placeholders (offline, unresolvable), so version-dependent results are caveated.

| Fixture | What it plants | actionlint 1.7.12 | zizmor 1.33.1 |
|---|---|---|---|
| a-release-restore | tag push, `id-token: write`, `setup-node cache: npm` | clean | `cache-poisoning` error, confidence Low, "omitting `package-manager-cache` enables caching" |
| b-prt-save | `pull_request_target`, `actions/cache` save, no cache-mode | clean | only `dangerous-triggers`; NO `cache-poisoning` (miss) |
| c-prt-cachemode-write | `pull_request_target`, top-level `cache-mode: write` | `unexpected key "cache-mode" for "workflow" section` | `cache-poisoning` at the `cache-mode` line (catch) plus dangerous-triggers |
| c2-release-none | job-level `cache-mode: none` on the release job | `unexpected key "cache-mode" for "job" section` | no cache-poisoning finding (suppressed, as documented) |
| c3-reusable-call | `cache-mode: read` on a `uses:` job | same error as c2, plus a path error from my relative `./` callee | `self-repository` hint only |
| d-upload-workspace | default checkout then upload `${{ github.workspace }}` | clean | `artipacked` error, High |
| d2-upload-v5-checkout | same, v5-labelled | clean | `artipacked` error, High (identical) |
| e-matrix-upload | matrix, fixed artifact name | clean | clean, also under `--persona pedantic` (miss) |
| f-setup-uv-release | `enable-cache: true` on a release event | clean | `cache-poisoning` error |
Misses to remember: a cache save in a `pull_request_target` job with default mode, and colliding matrix artifact names, are caught by neither tool; both need a review heuristic.

## Normative guidance candidates

Decision table (the `cache-mode` per job class):
| Job class | `cache-mode` | Restore a cache? |
|---|---|---|
| `pull_request` test, lint | `read` (restores caches seeded on the default branch; the PR-scoped write helps only re-pushes to the same PR) | yes, read-only |
| default-branch build/test (`push` to main, `schedule`) with no credential | `write` | yes, the sole seeder |
| release, publish, attest, tag build holding `id-token`, a registry token or `contents: write` | `none` | no |
| deploy (pages, environment with secrets) | `none` | no |
| `pull_request_target`, `workflow_run`, `issue_comment`, `issues` | `none` when any PR/issue content, `npm`, or a build runs; never `write`/`write-only` | no (the platform default is `read`) |

1. **Release, publish, deploy and attest jobs set `cache-mode: none` and enable no cache input.** Rationale: a restore is blind extraction into a credential-holding job (Cline, 2026-02). Verify: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E 'id-token: *write|contents: *write|packages: *write'` then confirm each hit's job contains `cache-mode: none`, and no `actions/cache`, `cache:`, `enable-cache`, `rust-cache` there; zizmor `cache-poisoning` zero.
2. **Never write `cache-mode: write` or `write-only` on a low-trust trigger.** Rationale: bypasses the platform default; zizmor 1.31.0+ flags it. Verify: `grep -n -E 'cache-mode: *(write|write-only)'` on files with `pull_request_target|workflow_run|issue_comment|issues:`; zero hits.
3. **Only default-branch jobs without credentials seed caches.** Rationale: PR caches are merge-ref scoped and cannot poison the base, but a default-branch writer is read by every branch. Verify: every `cache-mode: write` job triggers on `push` to the default branch or `schedule` and has no `id-token`, no secrets.
4. **Set `cache-mode` explicitly at the workflow top for any workflow that touches a cache and has more than one trust class; put per-job overrides on the credentialed jobs.** Rationale: the job value wins and the default is trigger-derived. Verify: review heuristic.
5. **Do not rely on `ACTIONS_CACHE_MODE` as a gate; set the keyword.** Rationale: only JS and container action handlers are documented to receive it. Verify: grep `ACTIONS_CACHE_MODE` in `if:` conditions; zero.
6. **A reusable workflow that caches takes its cap from the caller:** the calling job sets `cache-mode`; the callee never assumes `write`. Rationale: "cannot receive more cache access than its caller granted". Verify: `uses:` job to a callee containing `cache` has a `cache-mode` line.
7. **Do not use `fail-on-cache-miss: true` in a job whose mode may be `none`, `write-only` or low-trust.** Rationale: a denied restore is a miss. Verify: grep `fail-on-cache-miss`; each hit's job has `cache-mode` `read` or `write` and a trusted trigger.
8. **Disable implicit caches on credentialed jobs per action:** `package-manager-cache: false` (setup-node), `enable-cache: false` (setup-uv), `cache-disabled: true` (setup-gradle), omit `cache:` (setup-python), `cache: false` (setup-ocx), no `Swatinem/rust-cache`. Rationale: `cache-mode: none` covers it today; the inputs survive a copy to a runner or fork without the keyword. Verify: zizmor `cache-poisoning` clean; grep `cache: *(npm|pip|yarn|pnpm)` in release workflows.
9. **Cache keys follow GHA-CACHE** (section 7): build cache keys are `<role>-${{ runner.os }}-${{ runner.arch }}-<toolchain>-${{ hashFiles(...) }}`, 512-char limit, `restore-keys` drop only the hash. Rationale: ends the TEL-CI-10 / TEL-BUILD-01 conflict. Verify: `git ls-files -z '.github/workflows/*' '*/action.yml' | xargs -0 -r grep -n -E 'key:.*(run_id|run_attempt|github\.sha)'`; each hit is scratch (artifact-like, not `actions/cache`) or a violation.
10. **Run-scoped scratch and artifact names end in `${{ github.run_id }}-${{ github.run_attempt }}`** and do not go through `actions/cache`. Rationale: TEL-CI-10. Verify: grep `upload-artifact` `name:` lines for a suffix.
11. **Every `upload-artifact` in a matrix job has a unique `name:` containing a `${{ matrix.* }}` value; downloads use `pattern:` plus `merge-multiple: true`.** Rationale: v4+ immutability fails the second job. Verify: grep `name:` after `upload-artifact` in jobs that have `strategy:`/`matrix`; neither tool catches it.
12. **Upload a named output directory, never `${{ github.workspace }}`, `.`, `~`, `$RUNNER_TEMP` or a repo root; never set `include-hidden-files: true` without an exclusion list.** Rationale: Unit 42 token leaks. Verify: `grep -n -E 'path: *(\.|\$\{\{ *github\.workspace|~|\$\{?RUNNER_TEMP)'` near `upload-artifact`; zero.
13. **Every `actions/checkout` sets `persist-credentials: false`, except a job that runs `git push`, which sets `true` explicitly with a comment and cannot upload or cache.** Rationale: v6 moved the token to `$RUNNER_TEMP` but every later step can read it. Verify: zizmor `artipacked` zero; or `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -c 'persist-credentials: false'` against the count of `actions/checkout`.
14. **Set `retention-days` on every upload: 1 to 7 for PR/test artifacts, at most 30 for build handoff, up to 90 only for release evidence.** Rationale: default 90 days; public cap is 90; shorter limits storage and exposure of anything leaked. Verify: grep `upload-artifact` steps for `retention-days`; values 1..90; absent only for release evidence.
15. **A credential-holding job consumes build output as an artifact from the same run (`run-id` omitted), not a cache, and checks a digest.** Rationale: artifacts are immutable per name and scoped to the run; `digest-mismatch` defaults to `error`. Verify: no `download-artifact` with `run-id` in release jobs without a `github-token` and an explicit comment.
16. **Pair `upload-artifact` and `download-artifact` majors and bump both together; floor v4; `actions/cache` floor v4.2.0, prefer the current major (v6).** Rationale: v3 and v1/v2 fail since 2025-01-30 and 2025-02-01. Verify: grep `upload-artifact@|download-artifact@|actions/cache@` and compare majors.
17. **Until actionlint supports `cache-mode`, the gate carries one named ignore for exactly `unexpected key "cache-mode"`**, owned by gha-lint-calibration (open: rhysd/actionlint#745, #762). Rationale: the hardening keyword fails the unpatched gate. Verify: `actionlint.yaml` ignore pattern exact; remove when the pinned actionlint passes the planted fixture `c2-release-none.yml`.

## AI-agent angle
- Writes `actions/cache@v2` or `v3` from training data; v1/v2 fail since the legacy shutdown. Check: grep `actions/cache@v[123]`.
- Adds `cache: npm` or `enable-cache: true` to a release job because "it is faster". Check: zizmor `cache-poisoning`; rule 1 grep.
- Omits `cache-mode` entirely because it did not exist when it was trained; or believes it is not real because actionlint rejects it. Check: grep `cache-mode` presence on release jobs; treat the actionlint error as lint lag.
- Uses a run-scoped cache key (`${{ github.run_id }}`) for a dependency cache, so it never hits. Check: rule 9 grep.
- Uploads `path: .` or `${{ github.workspace }}` and omits `persist-credentials: false`; assumes v6 fixed it. Check: zizmor `artipacked`; rule 12 grep.
- Reuses one artifact name in a matrix, or pairs `upload-artifact@v4` with `download-artifact@v3`. Check: rule 11/16 greps.
- Sets `cache-mode: write` on `pull_request_target` to "make the cache work". Check: rule 2 grep.
- Assumes `retention-days` max is 400 on public repositories. Check: values at most 90.

## Contested / evolving
- Whether v6 checkout makes `persist-credentials: false` optional: zizmor lowered severity, did not remove the rule; trend: keep MUST (2026-12).
- Whether cache-mode will replace "no cache in release" as policy, or merely expresses it: trend toward the keyword; the 2024 SLSA argument says caching in builds cannot reach L3 regardless.
- actionlint support for `cache-mode` is pending (no commits since 2026-04-19); do not wait; hand-off to gha-lint-calibration.
- Defaults for `pull_request`, `workflow_run`, `issue_comment`, `schedule` are unpublished; re-fetch the caching reference before trusting them.
- Cross-major artifact interoperability, `ACTIONS_CACHE_MODE` in `run:` steps, callee-declared looser mode behaviour: all UNVERIFIED, no hosted runner here.

## Sources
| URL | What | Date/era | Why |
|---|---|---|---|
| https://blog.github.com/changelog/2026-09-10-control-github-actions-cache-access-with-cache-mode/ | cache-mode GA changelog (primary) | 2026-09-10 | values, defaults, inheritance |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | `cache-mode` and `jobs.<id>.cache-mode` (primary) | 2026-12 | levels, enforcement |
| https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching | cache scopes, keys, limits (primary) | 2026-12 | scope and eviction facts |
| https://github.com/actions/runner/pull/4538 | runner PR exposing ACTIONS_CACHE_MODE (primary) | merged 2026-07-09 | exact values |
| https://github.com/actions/runner/releases | runner releases (primary) | v2.336.0 2026-07-20; v2.339.0 2026-12-10 | version of the env var |
| https://github.com/rhysd/actionlint/issues/745 | actionlint feature request (primary) | 2026-09-30 | lint status |
| https://github.com/rhysd/actionlint/issues/762 | actionlint false-positive report (primary) | 2026-10-23 | exact error |
| https://github.com/actions/checkout | README, v6/v7 notes (primary) | 2026-12 | credential location |
| https://github.com/actions/checkout/releases/tag/v6.0.0 | v6.0.0 release notes (primary) | 2025-11-20 | "Persist creds to a separate file" |
| https://github.com/actions/upload-artifact | README (primary) | v7 era | immutability, retention |
| https://github.com/actions/upload-artifact/releases | release list (primary) | v7.0.0 2026-02-26 | `archive: false` |
| https://github.com/actions/upload-artifact/blob/main/docs/MIGRATION.md | v3 to v4 migration (primary) | 2024 | unique names, pattern, merge-multiple |
| https://github.com/actions/download-artifact | README (primary) | v8 era | cross-run download, digest |
| https://blog.github.com/changelog/2024-04-16-deprecation-notice-v3-of-the-artifact-actions/ | v3 deprecation (primary) | 2024-04-16; effective 2025-01-30 | floor major |
| https://blog.github.com/changelog/2026-10-01-actions-retention-now-covers-checks-runs-and-statuses/ | retention scope change (primary) | 2026-10-01 | conflict 15 |
| https://github.com/actions/cache | README (primary) | v6 era | legacy shutdown, hit semantics |
| https://github.com/actions/setup-node | README | v7 era | auto npm cache |
| https://github.com/actions/setup-python | README | v7 era | cache off by default |
| https://github.com/astral-sh/setup-uv | README | v10 line | `enable-cache: auto` |
| https://github.com/Swatinem/rust-cache | README | v2 | save-if, lookup-only |
| https://github.com/gradle/actions/blob/main/docs/setup-gradle.md | setup-gradle docs | v6 | default-branch-only save |
| https://docs.zizmor.sh/audits/ | zizmor `artipacked`, `cache-poisoning` (primary) | 1.33.x | cache-mode awareness |
| https://adnanthekhan.com/2024/05/06/the-monsters-in-your-build-cache-github-actions-cache-poisoning/ | cache poisoning research | 2024-05-06 | scope, LRU, SLSA |
| https://adnanthekhan.com/posts/clinejection | Clinejection write-up | 2026-02-09 | release-job cache attack |
| https://unit42.paloaltonetworks.com/github-repo-artifacts-leak-tokens/ | artifact token leaks | 2024-08-13 | upload hygiene |
| ../ci-audit/fleet-github-posture.md | fleet evidence (local) | 2026-12 | cache in privileged jobs, line 159 |
| ../../../skills/telemetry-quality-reference/ci-identity.md and build-tools.md | TEL-CI-10, TEL-BUILD-01 (local) | 2026-12 | conflict 17 |
