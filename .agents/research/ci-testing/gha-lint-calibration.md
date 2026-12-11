---
title: "GitHub Actions lint calibration: what actionlint and zizmor catch, and the GHA-GATE decision"
topic: "GHA-GATE: tools, pinned versions, flags, config and the limits of a green run (as of 2026-12-11)"
agent: gha-lint-calibration (CI research program, group ci-testing, wave 1)
model: sonnet
date_researched: 2026-12-11
sources_count: 28
scope: |
  Covers actionlint 1.7.12 (and its `main`), zizmor 1.33.1, poutine 1.1.6, octoscan 0.1.7, shellcheck 0.12.0, CodeQL
  Actions queries and Scorecard 5.7.0 as lint or scan layers for workflows, composite actions and Dependabot config;
  one 59-pair fixture corpus (55 workflow pairs, 3 composite-action pairs, 1 Dependabot pair) run through all of them;
  noise on two exemplar clones and on this repository's own workflows; the `GHA-GATE` command lines and config.
  Not covered: runtime behaviour of workflows, GitLab, Windows runners, action authoring (see the sibling dives).
  CodeQL and Scorecard were read, not run. Fixtures, scripts and raw JSON: `scratch/gha-lint-calibration/`.
---

# GitHub Actions lint calibration

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [actionlint: release state and conflict 18](#1-actionlint-release-state-and-conflict-18)
   2. [The staleness battery and the silencing config](#2-the-staleness-battery-and-the-silencing-config)
   3. [Decision: pin, build from main, fork, or drop](#3-decision-pin-build-from-main-fork-or-drop)
   4. [actionlint blind spots and silent downgrades](#4-actionlint-blind-spots-and-silent-downgrades)
   5. [zizmor: version, personas, noise](#5-zizmor-version-personas-noise)
   6. [zizmor online audits, token, and where they run](#6-zizmor-online-audits-token-and-where-they-run)
   7. [The calibration matrix](#7-the-calibration-matrix)
   8. [poutine and octoscan](#8-poutine-and-octoscan)
   9. [CodeQL for Actions and Scorecard](#9-codeql-for-actions-and-scorecard)
   10. [Noise on real trees](#10-noise-on-real-trees)
   11. [What a green gate does not prove](#11-what-a-green-gate-does-not-prove)
   12. [Fleet note: skipped generated files and `--no-online-audits`](#12-fleet-note-skipped-generated-files-and---no-online-audits)
   13. [GHA-GATE: commands, config, report wording](#13-gha-gate-commands-config-report-wording)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Pin actionlint 1.7.12 (2026-03-30, still the latest release on 2026-12-11) and ship a `.github/actionlint.yaml` that silences exactly the keywords it predates; do not build from `main` (HEAD is 2026-04-19 and has none of them) and do not adopt a fork by default.
- actionlint 1.7.12 rejects four valid, documented GitHub features: `cache-mode`, `concurrency.queue`, `ubuntu-26.04`, and the `$/` self-repository `uses:`. Measured on a battery; it also rejects the permission scopes `code-quality`, `copilot-requests`, `vulnerability-alerts` and the step key `background`.
- Silence with `self-hosted-runner.labels` (labels) and `paths.<glob>.ignore` (message regexes). The ignores filter errors but the file is still fully linted (shellcheck and expression errors in the same file still print).
- actionlint disables shellcheck and pyflakes silently when the binary is missing. The gate must assert `shellcheck` is on `PATH` and say so in the report.
- actionlint cannot lint `action.yml` (it parses it as a workflow and emits `syntax-check` noise); pass `.github/workflows/*.yml` only. zizmor is the only layer that audits composite action metadata.
- Pin zizmor 1.33.1 (2026-11-22; latest) and run `--persona=pedantic` with three disabled style audits. Regular misses root `permissions: write-all` and `contents: write` on `push` workflows; pedantic catches both.
- Persona noise measured on 59 clean twins: regular 8 findings, pedantic 119, pedantic minus `anonymous-definition`, `undocumented-permissions`, `concurrency-limits` and `self-repository`: 6 offline, 9 online.
- zizmor silently degrades to offline when no token is set (one `WARN` line, exit code unchanged). Online audits (`impostor-commit`, `known-vulnerable-actions`, `ref-confusion`, `stale-action-refs`, plus tag resolution for `ref-version-mismatch`) are the ones that read pins against GitHub; the gate must fail when `GH_TOKEN` is empty.
- Run online audits twice: in PR CI (token `github.token`, `contents: read`, about 2.4 s on 59 files) and on a weekly schedule (advisories and force-pushed tags change without any diff).
- Never skip generated workflow files by a header marker; lint the rendered output. Never run `--no-online-audits` as a standing flag.
- On the 54 real defects in the corpus, the gate catches 42; 12 classes need a reading rule: conditions that always-run after a failed dependency (`if: always()`), bare block-scalar `if:`, string-versus-boolean input comparison, comparing mismatched types, missing `timeout-minutes`, `cancel-in-progress` on deploys, `fail-fast` on release matrices, float matrix versions, YAML 1.1 words such as `no`, composite step without `shell:`, `runs.using: node20`, workflow-level concurrency absence.
- poutine 1.1.6 and octoscan 0.1.7 added no defect class that actionlint plus zizmor missed in this corpus; octoscan produced 8 twin false positives and rejects YAML anchors that GitHub accepts. Keep both out of the gate.
- CodeQL `actions` queries (data-flow: artifact poisoning, untrusted-checkout TOCTOU, cache poisoning via code injection, always-true expressions) and Scorecard (`Token-Permissions`, `Dangerous-Workflow`, `Pinned-Dependencies`) are repo-level scanners, not lint; report them as `did not run` inside the gate.
- A silenced stale message is permanent debt: each ignore carries a deletion trigger and a grep can list them.

## Findings

All commands were run on 2026-12-11 on Linux x86_64. Tool versions: actionlint 1.7.12 (`~/.local/bin/actionlint`, sha256 of the installed binary `c872d6db...f4cd4`), zizmor 1.33.1, shellcheck 0.12.0 (`~/.cache/research-lang/ci-tools/shellcheck/`), poutine 1.1.6 (commit `8918c66d`), octoscan 0.1.7, kjanat/actionlint 1.17.1 (evidence only). Runner scripts: `scratch/gha-lint-calibration/{gen.py,run.sh,analyze.py,table.py,noise.sh}`; raw JSON in `.../out/` and `.../noise/`. Fixtures are copied to a throwaway git repo (`run.sh`) because actionlint resolves its config relative to the git root.

### 1. actionlint: release state and conflict 18

Conflict 18 ("actionlint is current") settled: **no**.

- Latest release is v1.7.12, 2026-03-30; the four before it are 2026-02-14, 2025-12-30, 2025-11-21, 2025-10-11 ([releases API](https://github.com/rhysd/actionlint/releases)). No release in the 8 months to 2026-12-11.
- `main` HEAD is `011a6d15e749bb3f2d771eed9c7aa0e7e3e10ee7`, 2026-04-19 (shallow clone `~/.cache/research-lang/exemplars/ci/actionlint`; hash in `scratch/.../actionlint-main-sha.txt`). The v1.7.12 changelog lists only `timezone` on `on.schedule`, `environment.deployment`, `macos-26-intel`, Go 1.26 support ([CHANGELOG.md](https://github.com/rhysd/actionlint/blob/main/CHANGELOG.md)).
- Probe of `main`: `grep -rn -E '26\.04|cache-mode'` over the tree finds nothing outside docs; `rule_runner_label.go` lists `ubuntu-slim`, `ubuntu-24.04`, `ubuntu-24.04-arm`, `ubuntu-22.04`, `ubuntu-22.04-arm` and no `ubuntu-26.04` ([source](https://github.com/rhysd/actionlint/blob/main/rule_runner_label.go)). `main` therefore accepts none of `ubuntu-26.04`, `cache-mode`, `$/`. `rule_action.go:502` accepts `runs.using` `node20` and `node24` only.
- The tracker confirms each gap is open: [#657](https://github.com/rhysd/actionlint/issues/657) `queue:` (2026-05-11), [#682](https://github.com/rhysd/actionlint/issues/682), [#723](https://github.com/rhysd/actionlint/issues/723), [#743](https://github.com/rhysd/actionlint/issues/743) `ubuntu-26.04`, [#711](https://github.com/rhysd/actionlint/issues/711), [#732](https://github.com/rhysd/actionlint/issues/732), [#780](https://github.com/rhysd/actionlint/issues/780) `$/` (2026-11-20), [#745](https://github.com/rhysd/actionlint/issues/745) and [#762](https://github.com/rhysd/actionlint/issues/762) `cache-mode`. Fetched with `gh api 'search/issues?q=repo:rhysd/actionlint+is:open+...'`.
- [#719](https://github.com/rhysd/actionlint/issues/719) (2026-08-06): "rhysd (the author) inactive. Any active forks?" A comment on 2026-11-14 asks for a status update. Maintenance risk is real, not hypothetical.

### 2. The staleness battery and the silencing config

Experiment `exp2/` (`scratch/gha-lint-calibration/exp2/.github/workflows/stale.yml`, result `exp2/result.txt`): one file using features documented by GitHub in 2026. Command: `actionlint -config-file /dev/null .github/workflows/stale.yml`.

```text
4:3: unknown permission scope "code-quality". all available permission scopes are "actions", "artifact-metadata", ...
5:3: unknown permission scope "copilot-requests". ...
6:3: unknown permission scope "vulnerability-alerts". ...
10:3: unexpected key "queue" for "concurrency" section. expected one of "cancel-in-progress", "group" [syntax-check]
17:9: unexpected key "background" for step to run shell command. expected one of "continue-on-error", "env", "id", "if", "name", "run", "shell", ... 
```

Accepted without complaint in the same file: `macos-26`, `windows-2025-vs2026`, `ubuntu-slim`, `ubuntu-24.04-arm`, job key `snapshot`, `case()`, permission `artifact-metadata`. Stale set for 1.7.12: `cache-mode` (workflow and job level), `concurrency.queue`, step `background` (and `wait`, `wait-all`, `cancel`, `parallel` per [gha-concurrency-cost](../ci-gha-workflow/gha-concurrency-cost.md)), `ubuntu-26.04`, `$/`, three permission scopes. The GitHub-side facts (GA dates, values) are quoted in [gha-cache-artifact-trust](../ci-gha-security/gha-cache-artifact-trust.md) and the concurrency dive, not re-derived here.

Config mechanics, from [docs/config.md](https://github.com/rhysd/actionlint/blob/main/docs/config.md): the file is `actionlint.yaml` or `actionlint.yml` in `.github/`; `self-hosted-runner.labels` takes glob patterns; `paths.<glob>.ignore` takes regexes matched against the error message; the glob is relative to the repository root.

Experiment `exp1/` (`result-with-config.txt`): a file with workflow-level `cache-mode`, `runs-on: ubuntu-26.04`, an unquoted `rm -rf $DIR/*`, `${{ matrix.nope }}` and `uses: $/.github/actions/x`, with the config below in a throwaway git repo.

```text
verbose: Filtered 2 error(s) due to "-ignore" command line option and "ignore" configuration
verbose: Found total 3 errors in 6 ms
10:9: shellcheck reported issue in this script: SC2086 ...
10:9: shellcheck reported issue in this script: SC2115 ...
11:23: property "nope" is not defined in object type {} [expression]
```

`cache-mode` and `$/` are filtered, the label list clears `ubuntu-26.04`, and the three real defects in the same file still print. Without the config all six print. Two pitfalls measured: (a) the config applies only when found at the git root; running in a nested directory inside another repository used that repository's config; (b) a `syntax-check` error does not stop the other rules for that file.

An exemplar already does this ([gh-setup-uv `.github/actionlint.yaml`](https://github.com/astral-sh/setup-uv), read from the local clone): `ignore: 'specifying action "\$/" in invalid format because ref is missing'` and `'reusable workflow call "\$/.+" at "uses" is not following the format'`. `actionlint -verbose` on that clone prints `Filtered 43 error(s) due to ... "ignore" configuration`. The 3 `$/` errors in the exemplar audit ([github-exemplars.md:110](../ci-audit/github-exemplars.md)) were that file being linted without its config.

This repository's own workflows fail today on the same gap: `actionlint .github/workflows/*.yml` returns four `unexpected key "cache-mode"` errors (`pages.yml:224,247`, `publish.yml:37`, `validate.yml:71`; `noise/lore.actionlint.json`).

### 3. Decision: pin, build from main, fork, or drop

| Option | Evidence | Verdict |
|---|---|---|
| Pin 1.7.12 plus ignore config | exp1: 3 of 3 stale classes silenced, other findings intact; 0 findings on 59 twins | **Choose** |
| Build from `main` | `main` has none of the keywords (section 1); needs a Go toolchain in CI for no gain | Reject |
| Fork `kjanat/actionlint` 1.17.1 (2026-11-09) | On the corpus it dropped exactly `cache-mode`, `runner-26-04`, `self-repo-dollar` and nothing else (17 vs 21 findings; 0 on twins; `out/bad/kjanat-actionlint.json`); accepted all battery keys except one unrelated shellcheck line. `sha256sum -c` OK. Single maintainer, 73 stars, license `NOASSERTION`, repository created 2026-08-07; `gh attestation verify` exited 0 but printed nothing here, so provenance is UNVERIFIED | Reject as default; re-evaluate when it passes a provenance and licence check |
| Drop the actionlint check | zizmor does not check expression types, `needs`, reusable-workflow inputs, shellcheck, deprecated commands (matrix, section 7) | Reject |

Deletion trigger for each ignore: the first actionlint release newer than 1.7.12 whose changelog names the keyword. Until then the config is the contract.

### 4. actionlint blind spots and silent downgrades

- **shellcheck and pyflakes disable themselves.** `actionlint -verbose` without the binaries prints `Rule "shellcheck" was disabled: exec: "shellcheck": executable file not found in $PATH` and `Rule "pyflakes" was disabled`, exit code unaffected (seen on the exemplar clone before shellcheck was installed). With shellcheck 0.12.0 on `PATH` the corpus gains `shell-unquoted` (SC2086, SC2115).
- **`action.yml` is not a workflow.** The three composite fixtures and the `.github/actions/x/action.yml` control all produced `syntax-check` errors on both bad and good twins (`out/*/actionlint-actions.json`). Pass workflows only.
- **Not checked at all (fixtures `cond-string-bool`, `cond-type-mismatch`, `matrix-float-version`, `if-always-deploy`, `timeout-missing`, `node20`):** comparing a boolean input to `false`, `github.run_number == 'abc'`, float-looking matrix versions, `if: always()` after `needs`, absent `timeout-minutes`, `runs.using: node20` (accepted as valid; see [docs/checks.md](https://github.com/rhysd/actionlint/blob/main/docs/checks.md) list of 28 checks).
- What it does catch that zizmor does not: unknown matrix keys, `needs` that name no job, reusable-workflow input presence and type (`n: not-a-number` for a `number` input), unknown or missing inputs, runner-label typos, unknown permission scopes and values, deprecated `::set-output`, shellcheck, always-true `if:` through block scalars, hard-coded container credentials, unknown step keys.

### 5. zizmor: version, personas, noise

- Latest release v1.33.1, 2026-11-22; v1.33.0 same day, v1.32.0 2026-11-02, v1.31.1 and v1.31.0 2026-10-15 ([releases](https://github.com/zizmorcore/zizmor/releases)). The fleet pins 1.30.1 ([fleet-github-posture.md:169](../ci-audit/fleet-github-posture.md)). `main` has an unreleased section only (cache removal, SHA-256 repos), so no reason to run unreleased code.
- Between 1.30.1 and 1.33.1 ([release-notes.md](https://docs.zizmor.sh/release-notes/)): 1.31.0 treats `issue_comment` as fundamentally dangerous in `dangerous-triggers` and is aware of `cache-mode` for `cache-poisoning`; 1.32.0 makes input collection root-aware (`zizmor .` no longer collects vendored workflows), adds experimental workflow-lockfile support, and fixes `template-injection` for `fromJSON(...)` and `case(...)` wrappers; 1.33.0 adds the `dangerous-checkout` audit and lockfile awareness in `impostor-commit` and `ref-confusion`. `self-repository` (the `$/` audit) arrived in 1.30.0. The pin moves from 1.30.1 to 1.33.1 at no cost; there is no known regression.
- Personas ([usage](https://docs.zizmor.sh/usage/)): regular "high-signal, low-noise, actionable security findings", pedantic adds "code smells", auditor "everything flagged by zizmor, including findings that are likely to be false positives". `--min-severity` and `--min-confidence` exist since 0.6.0; `unknown` values deprecated in 1.14.0.
- Measured on the 59 clean twins (`out/good/zizmor-offline-*.json`): regular 8, pedantic 119, auditor 122. The pedantic bulk is `anonymous-definition` 55, `concurrency-limits` 49, `undocumented-permissions` 4. On the 59 bad files: regular 34, pedantic 148.
- Regular misses, pedantic catches: `excessive-permissions` for root `permissions: write-all` (`perm-write-all`), root `contents: write` on `push` (`perm-root-write`), `unpinned-images` for a tag-pinned container, `stale-action-refs`, `superfluous-actions`. Evidence: matrix section 7 and `out/bad/zizmor-offline-regular.json` versus `-pedantic.json`.
- Config ([configuration](https://docs.zizmor.sh/configuration/)): discovery at the repository root `.github/zizmor.yml|yaml`, `zizmor.yml|yaml`; `--config` or `ZIZMOR_CONFIG` overrides; `rules.<id>.disable`, `.ignore: [file[:line[:col]]]`, `.config`, `.remap.severity` (1.25.0+). "Disabling audits is a measure of last resort"; composite-action findings cannot be ignored through `zizmor.yml`.
- With the 4-audit config (section 13) and pedantic: 6 findings on the twins offline, 9 online; the 9 are 2 `known-vulnerable-actions` (the twin pins pypi-publish v1.12.4, which has advisories: a real finding), `stale-action-refs`, `superfluous-actions`, `unpinned-images` (tag-only container, legitimate), `dangerous-triggers` on an `issue_comment` twin (inherent), `cache-poisoning` and `use-trusted-publishing` on a setup-node release twin, `template-injection` low on `matrix.os`. Two of these are fixture impurity, not tool error; I report them as such rather than tuning the twin.
- Silent skip of invalid files: `perm-bad-scope` (`contents: reed`) and `comp-no-shell` produce a `WARN ... failed to validate ... input does not match expected validation schema` on stderr and no finding. zizmor is not a schema validator; actionlint catches the first, nothing catches the second (matrix).

### 6. zizmor online audits, token, and where they run

- Works-offline column ([audits.md, local clone at fb30559 2026-12-09](https://docs.zizmor.sh/audits/)): offline-incapable are `impostor-commit`, `known-vulnerable-actions`, `ref-confusion`, `stale-action-refs`. Observed online-only additions on the corpus: `impostor-commit`, `known-vulnerable-actions` (x4), `ref-version-mismatch` (x2: SHA with the wrong `# vX` comment resolves only online), `stale-action-refs` (`out/bad/gate-on.json` versus `gate-off.json`: 45 versus 37 findings).
- Mode selection ([usage](https://docs.zizmor.sh/usage/)): "If `GH_TOKEN`, `GITHUB_TOKEN` or `ZIZMOR_GITHUB_TOKEN` is set, then zizmor runs in online mode"; `--offline` forces offline; `--no-online-audits` fetches but skips online audits.
- **No token degrades silently.** `env -u GH_TOKEN zizmor .github` prints one `WARN audit: zizmor: zizmor is running in offline mode by default; some audits and auto-fixes will not be available` and exits with the findings code as usual. A CI step that loses its `env: GH_TOKEN` reports green on pins. A bad token fails loudly: `'impostor-commit' audit failed ... couldn't list tags for actions/create-github-app-token`.
- Cost: 59 files online 2.4 s; one exemplar (6 workflows) 3.3 s; offline 0.2 s.
- Exit codes: 0 clean, 11/12/13/14 highest finding informational/low/medium/high, 1 error, 2 usage, 3 no inputs; SARIF and `--no-exit-codes` force 0 ([usage](https://docs.zizmor.sh/usage/)). Observed 14 on the bad corpus.
- The official integration page uses `GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}` for online mode, `permissions: {}` at workflow level, `contents: read` for annotations, `security-events: write` only for SARIF upload (public repos or GHAS), the `zizmorcore/zizmor-action@45d7276c9ca790aabd705e31ca99c6185c3e76dd # v0.8.1` pin, and warns that SARIF mode exits 0 "should not be confused with a lack of findings" ([integrations](https://docs.zizmor.sh/integrations/)). Use `--format=github` (10-annotation cap per step) or plain output for a blocking gate; SARIF is a dashboard, not a gate.
- **Where:** PR CI online (token is the job's `github.token`, read scope enough because the audits read public tag and advisory data; 2.4 s) and a weekly `schedule` run of the same command (new advisories and rewritten tags arrive with no diff, so a PR-only gate never sees them). Behaviour of `github.token` on a fork PR for private-repo reads: UNVERIFIED (not tested; GitHub documents the fork token as read-only).

### 7. The calibration matrix

Corpus: `scratch/gha-lint-calibration/fixtures/{bad,good}/` (generated by `gen.py`; 59 pairs). Each `bad` file plants one defect; each `good` twin is the same file with the defect fixed. Five rows are not defects but **valid-syntax probes** that a stale tool may reject: `cache-mode`, `runner-26-04`, `self-repo-dollar`, `perm-new-scope` (`artifact-metadata`), `yaml-anchor`. For probes, a finding in the actionlint or octoscan column is a false positive. `cond-block-bare` (a bare expression in a `|` block scalar) is a suspected defect whose runtime truthiness I did not verify (UNVERIFIED). actionlint ran with no config here (so its three stale-keyword hits show); zizmor ran pedantic with the section 13 config; poutine and octoscan ran with defaults. Online additions come from `GH_TOKEN` set.

Result: **54 real defects; the gate (actionlint plus zizmor pedantic, online) catches 42; 12 need a reading rule.** Twin false positives: actionlint 0 (1 on an earlier fixture bug I fixed), zizmor 6 offline and 9 online (all explained in section 5), poutine 1, octoscan 8.

| class | fixture | actionlint | zizmor pedantic+config, offline | zizmor, extra when online | poutine | octoscan | findings on the clean twin |
|---|---|---|---|---|---|---|---|
| injection-sink | `inj-title` | expression | template-injection | - | injection | expression-injection | - |
| injection-sink | `inj-head-ref` | expression | template-injection | - | injection | dangerous-checkout, expression-injection | OC:dangerous-checkout |
| injection-sink | `inj-script` | expression | dangerous-triggers, template-injection | - | injection | expression-injection | Z:dangerous-triggers |
| injection-sink | `inj-github-env` | - | template-injection | - | - | dangerous-write | OC:dangerous-write |
| privileged-trigger | `trig-prt-checkout` | - | dangerous-triggers | - | untrusted_checkout_exec | dangerous-checkout | - |
| privileged-trigger | `trig-workflow-run` | - | dangerous-triggers | - | - | - | - |
| privileged-trigger | `trig-issue-comment` | - | dangerous-triggers | - | - | - | - |
| permissions | `perm-missing` | - | excessive-permissions | - | - | - | - |
| permissions | `perm-write-all` | - | excessive-permissions | - | - | - | - |
| permissions | `perm-root-write` | - | excessive-permissions | - | - | - | - |
| permissions | `perm-bad-scope` | permissions | - | - | - | - | - |
| permissions | `perm-unknown-scope` | permissions | - | - | - | - | - |
| pinning | `archived-uses` | - | archived-uses | - | - | - | - |
| permissions | `perm-new-scope` | - | - | - | - | - | - |
| secrets | `secrets-inherit` | - | secrets-inherit | - | - | local-action | OC:local-action |
| secrets | `secrets-toJSON` | - | overprovisioned-secrets | - | job_all_secrets | - | - |
| artifact-trust | `artipacked` | - | artipacked | - | - | dangerous-artefact | - |
| cache-trust | `cache-poison-release` | - | cache-poisoning, use-trusted-publishing | - | - | - | Z:cache-poisoning, use-trusted-publishing |
| cache-trust | `cache-mode` | syntax-check | - | - | - | - | - |
| pinning | `pin-tag` | - | unpinned-uses | - | - | - | - |
| pinning | `pin-branch` | - | superfluous-actions, unpinned-uses | - | github_action_from_unverified_creator_used | - | Z:stale-action-refs, superfluous-actions; PO:github_action_from_unverified_creator_used |
| pinning | `pin-impostor-orphan` | - | superfluous-actions | impostor-commit, ref-version-mismatch, stale-action-refs | github_action_from_unverified_creator_used | - | - |
| pinning | `pin-comment-mismatch` | - | - | ref-version-mismatch | - | - | - |
| pinning | `pin-vulnerable` | - | unpinned-uses | known-vulnerable-actions | github_action_from_unverified_creator_used, known_vulnerability_in_build_component | known-vulnerability | - |
| pinning | `pin-container-latest` | - | unpinned-images | - | - | - | - |
| needs-if | `needs-missing` | job-needs | - | - | - | - | - |
| needs-if | `if-always-deploy` | - | - | - | - | - | - |
| unsound-condition | `cond-block-bare` | - | - | - | - | - | - |
| unsound-condition | `cond-unsound-block` | if-cond | unsound-condition | - | if_always_true | - | - |
| unsound-condition | `cond-contains` | - | unsound-contains | - | - | - | - |
| unsound-condition | `cond-ternary` | - | unsound-ternary | - | - | - | - |
| expression-coercion | `cond-string-bool` | - | - | - | - | - | - |
| expression-coercion | `cond-type-mismatch` | - | - | - | - | - | - |
| concurrency | `conc-none` | - | - | - | - | - | - |
| concurrency | `conc-cancel-deploy` | - | - | - | - | - | - |
| timeouts | `timeout-missing` | - | - | - | - | - | - |
| matrix | `matrix-undefined` | expression | template-injection | - | - | - | Z:template-injection |
| matrix | `matrix-failfast-release` | - | - | - | - | - | - |
| matrix | `matrix-float-version` | - | - | - | - | - | - |
| reusable-inputs | `reuse-missing-input` | workflow-call | - | - | - | local-action | OC:local-action |
| reusable-inputs | `reuse-type-mismatch` | expression | - | - | - | local-action | OC:local-action |
| reusable-inputs | `reuse-unknown-input` | workflow-call | - | - | - | local-action | OC:local-action |
| runner-label | `runner-26-04` | runner-label | - | - | - | runner-label | - |
| runner-label | `runner-typo` | runner-label | - | - | - | runner-label | - |
| self-repository | `self-repo-dollar` | action | - | - | - | repo-jacking | OC:local-action |
| yaml | `yaml-anchor` | - | - | - | - | syntax-check | - |
| yaml | `yaml-norway-bool` | - | - | - | - | - | - |
| run-shell | `shell-unquoted` | shellcheck | - | - | - | shellcheck | - |
| run-shell | `deprecated-set-output` | deprecated-commands | - | - | - | - | OC:dangerous-write |
| run-shell | `insecure-commands` | - | insecure-commands | - | - | unsecure-commands | - |
| privileged-trigger | `bot-actor` | - | bot-conditions, dangerous-triggers | - | - | bot-check | - |
| secrets | `publish-token` | - | use-trusted-publishing | known-vulnerable-actions | - | - | Z:known-vulnerable-actions |
| secrets | `app-token-broad` | - | github-app | - | - | - | - |
| structure | `unknown-key` | syntax-check | - | - | - | - | - |
| secrets | `hardcoded-cred` | credentials | hardcoded-container-credentials, unpinned-images | - | - | credentials | Z:unpinned-images |
| composite-metadata | `comp-no-shell` | - | - | - | - | - | - |
| composite-metadata | `node20` | - | - | - | - | - | - |
| injection-sink | `comp-input-inject` | - | template-injection | - | - | - | - |
| dependabot | `dependabot-cooldown` | - | dependabot-cooldown | - | - | - | - |

How to read the false-positive column: octoscan fires `local-action` on every `uses: ./` and `dangerous-write` on `$GITHUB_OUTPUT` writes; zizmor's twin hits are the explained ones in section 5.

### 8. poutine and octoscan

- poutine 1.1.6 (2026-05-22), `poutine analyze_local . -f json`. Rules in `opa/rego/rules/` ([repo](https://github.com/boostsecurityio/poutine)): `injection`, `untrusted_checkout_exec`, `job_all_secrets`, `if_always_true`, `known_vulnerability_in_build_component`, `github_action_from_unverified_creator_used`, `unpinnable_action`, `pr_runs_on_self_hosted`, `default_permissions_on_risky_events`, `debug_enabled`, `confused_deputy_auto_merge`, `unverified_script_exec`. Caught 9 of 59 bad files; every one also caught by zizmor or actionlint; `github_action_from_unverified_creator_used` fired on twin `pin-branch` (third-party owner), and on 13 `uses:` in the exemplar `gh-setup-uv` (informational noise). Config: `.poutine.yml` or `.github/poutine.yml`; `--fail-on-violation` exits 10.
- octoscan 0.1.7 (2026-03-30; releases 2024-11, 2024-12, 2025-04, 2025-10, 2026-03), `octoscan scan . --format json` ([repo](https://github.com/synacktiv/octoscan)). Rules: `dangerous-checkout`, `dangerous-action`, `dangerous-write`, `expression-injection`, `runner-label`, `repo-jacking`, `unsecure-commands`, `bot-check`, `known-vulnerability`, `dangerous-artefact`, `credentials`, `shellcheck`, `local-action`. Caught 19 of 59; unique catch: none (its `syntax-check` on `yaml-anchor` is a false positive: `"b" job is alias node but mapping node is expected`, while GitHub accepts anchors since 2025-09-18, see [gha-expressions-yaml](../ci-gha-workflow/gha-expressions-yaml.md)); its `runner-label` flags the valid `ubuntu-26.04` (a false positive; 3 more hits on the `gh-setup-uv` clone); 8 twin false positives; 43 `repo-jacking` hits on `gh-setup-uv`.
- Decision: neither joins the gate. The incremental value over actionlint plus zizmor on this corpus is zero detections and 9 false positives. Revisit poutine only for its multi-platform GitLab parser; that is out of scope here.

### 9. CodeQL for Actions and Scorecard

- CodeQL `actions` language queries live under [`actions/ql/src/Security`](https://github.com/github/codeql/tree/main/actions/ql/src/Security) (listing read with `gh api`): CWE-077 `EnvPathInjection{Critical,Medium}`, `EnvVarInjection{Critical,Medium}`; CWE-094 `CodeInjection{Critical,Medium}`; CWE-1395 `UseOfKnownVulnerableAction`; CWE-275 `MissingActionsPermissions`; CWE-285 `ImproperAccessControl`; CWE-312 `ExcessiveSecretsExposure`, `SecretsInArtifacts`, `UnmaskedSecretExposure`; CWE-349 `CachePoisoningVia{CodeInjection,DirectCache,PoisonableStep}`; CWE-367 `UntrustedCheckoutTOCTOU{Critical,High}`; CWE-571 `ExpressionIsAlwaysTrue{Critical,High}`; CWE-829 `ArtifactPoisoning{Critical,Medium}`, `UnpinnedActionsTag`, `UntrustedCheckout{Critical,High,Medium}`. `CodeInjectionCritical.ql` is `@precision very-high`, `@security-severity 9`; `UnpinnedActionsTag.ql` is `@precision medium`, severity 5.0 and treats tags of immutable actions as acceptable.
- What it adds that the lint stack lacks: cross-step and cross-job data flow (artifact poisoning, TOCTOU checkout, secrets in artifacts, env-file injection through multiple steps). The GitHub docs page on advanced setup names the identifier `actions` but says nothing Actions-specific about build mode, paths or suites ([docs](https://docs.github.com/en/code-security/code-scanning/creating-an-advanced-setup-for-code-scanning/customizing-your-advanced-setup-for-code-scanning)); I did not run CodeQL (no CLI installed): its detection quality on the corpus is UNVERIFIED.
- Scorecard 5.7.0 (2026-11-19) scores `Token-Permissions` (full marks for read-only at the top level with writes declared per job; one point off when only job-level blocks exist, [checks.md](https://github.com/ossf/scorecard/blob/main/docs/checks.md)), `Dangerous-Workflow` (`pull_request_target` or `workflow_run` with a PR checkout; script injection with untrusted context) and `Pinned-Dependencies` (a tag counts as pinned when backed by an immutable release). Not run; it informs policy (conflicts 4 and 7 belong to the pin and token dives) and is a post-merge dashboard, not lint. Whether `permissions: {}` scores as "read-only at the top level": UNVERIFIED (the page says read-only, not empty).

### 10. Noise on real trees

Commands in `noise.sh`; outputs `noise/*.json`. actionlint with shellcheck 0.12.0; zizmor `--no-config`, offline and online identical on these trees.

| Tree | actionlint | zizmor regular | zizmor pedantic | poutine | octoscan |
|---|---|---|---|---|---|
| exemplar `gh-checkout` (7 workflows) | 1 `expression` (`steps.diff` undefined; real-looking but unproved) | 79 (`unpinned-uses` 21, `self-repository` 21, `artipacked` 13, `excessive-permissions` 10, `template-injection` 7) | 106 | 2 `injection` | 25 (`local-action` 21) |
| exemplar `gh-setup-uv` (6 workflows) | 0 (its own config filters 43 `$/` and runner errors) | 0 | 74 (`anonymous-definition` 49, `template-injection` 10, `undocumented-permissions` 7) | 13 | 58 (`repo-jacking` 43) |
| this repository `.github/workflows` | 4 `cache-mode` (all stale) | 2 (`artipacked`, `dangerous-triggers`) | 11 | 10 | 6 |

Reading: on real trees the hard failures are stale keywords (actionlint) and `self-repository` (zizmor, 21 on `gh-checkout` because the action tests itself with `./`), not real defects; this is the 85 percent "staleness" share the scout reported. The two configs in section 13 remove both classes. A well-configured exemplar (`gh-setup-uv`) gets zero regular-persona findings from zizmor, so regular is a usable floor, and pedantic's remaining cost there is style audits we disable.

### 11. What a green gate does not prove

Defect classes with no detection in the corpus (reading rules, one per row; the other GHA dives own the rule text):

1. `needs` plus `if: always()` runs a deploy after a failed test (`if-always-deploy`). Correct: `!cancelled() && needs.test.result == 'success'`.
2. A bare expression in a block-scalar `if:` (`cond-block-bare`; the `${ }` form is caught by both tools, `cond-unsound-block`).
3. `github.event.inputs.dry == false` compares a string to a boolean; `github.run_number == 'abc'` compares unlike types (no tool; `cond-string-bool`, `cond-type-mismatch`).
4. Missing `timeout-minutes` (`timeout-missing`; zizmor has no audit, actionlint no check).
5. `cancel-in-progress: true` on a deploy group (`conc-cancel-deploy`) and a missing `concurrency` block (`conc-none`; only zizmor pedantic `concurrency-limits`, disabled in the gate).
6. `fail-fast` default on a release matrix (`matrix-failfast-release`).
7. Float-looking matrix versions: `[3.9, 3.10]` is `3.9, 3.1` (`matrix-float-version`).
8. YAML 1.1 words: `V: no` (`yaml-norway-bool`).
9. Composite action step without `shell:` (`comp-no-shell`: actionlint cannot lint it, zizmor skips it with a stderr warning).
10. `runs.using: node20` in an action's metadata (`node20`: actionlint 1.7.12 accepts node20 and node24).
11. `permissions` scope choice (`perm-new-scope`): tools check the name, not whether the job needs it.
12. YAML anchors (`yaml-anchor`): zizmor warns the support is beta ("YAML anchors ... currently in beta"), so findings in anchored files can be mis-spanned or missed ([usage](https://docs.zizmor.sh/usage/)).

Beyond the corpus, no static layer proves: the trust level of the trigger and of the data reaching a sink beyond the patterns above; that a pinned third-party action's code is benign; that a `GITHUB_TOKEN` scope list is minimal; that environment protection rules exist on the repository; that a generated workflow's template is correct; that tools are current for syntax added after their release (the silenced messages in section 13 are blind spots by construction).

### 12. Fleet note: skipped generated files and `--no-online-audits`

The reported lint task runs zizmor with `--no-online-audits`, pins 1.30.1, and skips every file whose first line marks it generated: 904 of 1390 workflow files (65 percent) ([fleet-github-posture.md:169,213](../ci-audit/fleet-github-posture.md)). What that misses, measured on this corpus:

- Online-only audits: `impostor-commit`, `known-vulnerable-actions`, `ref-version-mismatch` (comment/SHA mismatch), `stale-action-refs`, `ref-confusion`. In the corpus they account for 8 of 45 gate findings (`gate-on` 45 versus `gate-off` 37), and one of them (a pinned action with published advisories) also hit a clean twin. The audit reports 2 critical-advisory hits and 47 comment/SHA mismatches that CI cannot see.
- Generated files: the marker excludes them from actionlint's `needs`, input-type and shellcheck checks and from zizmor's `template-injection`, `excessive-permissions` and `unpinned-uses`, although the same defects are possible in output rendered from a template. A generated file is still a workflow file GitHub runs with secrets.
- Version: 1.30.1 predates `dangerous-checkout`, `issue_comment` in `dangerous-triggers`, root-aware collection and `cache-mode` awareness.

Rule: lint the rendered output; the generator's own test renders every template at least once and runs the gate on the result; to silence a message use `ignore`, never a skip marker (GHA-LINT-12).

### 13. GHA-GATE: commands, config, report wording

**Tools and pins (as of 2026-12-11).** actionlint 1.7.12 release tarball `actionlint_1.7.12_linux_amd64.tar.gz`, sha256 `8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8` (release API digest); zizmor 1.33.1 (`uvx "zizmor@1.33.1"` as the official page does, or the `zizmorcore/zizmor-action` at the SHA in section 6); shellcheck on `PATH` (v0.12.0 is latest, 2026; hosted images ship shellcheck, version UNVERIFIED, so the report prints it).

**Commands** (run from the repository root; both exit non-zero on findings):

```sh
# GHA-GATE
command -v shellcheck >/dev/null || { echo "FAIL: shellcheck missing, actionlint would skip run: bodies"; exit 1; }
test -n "$GH_TOKEN" || { echo "FAIL: GH_TOKEN empty, zizmor would silently run offline"; exit 1; }
find .github/workflows \( -name '*.yml' -o -name '*.yaml' \) -print0 | xargs -0 actionlint -shellcheck shellcheck   # config: .github/actionlint.yaml
zizmor --persona=pedantic --min-severity=low --format=plain .                       # config: .github/zizmor.yml, online via GH_TOKEN
```

Notes: `find` is used because an unmatched shell glob (`*.yaml`) reaches actionlint as a literal path. Offline variant for local runs: `zizmor --offline --persona=pedantic --min-severity=low .` (then the report says `did not run: zizmor online audits`). `--min-severity=low` drops `informational` findings (`use-trusted-publishing`, `superfluous-actions`); run `--min-severity=informational` locally to see them.

**`.github/actionlint.yaml`** (tested: `scratch/gha-lint-calibration/config/actionlint.yaml`):

```yaml
# actionlint 1.7.12 (2026-03-30) predates these GitHub features. Each entry is a staleness shim, not a style choice.
# Delete an entry when the pinned actionlint accepts the keyword.
self-hosted-runner:
  labels:            # GitHub-hosted labels added after 1.7.12; NOT self-hosted runners
    - ubuntu-26.04
    - ubuntu-26.04-arm
paths:
  .github/workflows/**/*.{yml,yaml}:
    ignore:
      - 'unexpected key "cache-mode" for "(workflow|job)" section'
      - 'unexpected key "queue" for "concurrency" section'
      - 'unknown permission scope "(code-quality|copilot-requests|vulnerability-alerts)"'
      - 'specifying action "\$/[^"]*" in invalid format because ref is missing'
      - 'reusable workflow call "\$/.+" at "uses" is not following the format'
```

The `background` step key is deliberately not ignored: a step `background:` in a composite action is a real error ([gha-concurrency-cost](../ci-gha-workflow/gha-concurrency-cost.md)); add an ignore only where a workflow (not composite) job uses it and a newer actionlint has not landed.

**`.github/zizmor.yml`** (tested: `config/zizmor.yml`):

```yaml
rules:
  self-repository:           # asks for `$/`; actionlint 1.7.12 rejects `$/`. Delete both together.
    disable: true
  anonymous-definition:      # pedantic style: 55 of 55 clean twins
    disable: true
  undocumented-permissions:  # pedantic style: comment demand on permission blocks
    disable: true
  concurrency-limits:        # pedantic: 49 of 55 twins; concurrency is a design decision owned by a reading rule
    disable: true
```

Never `disable` a security audit; use `ignore: [file.yml:line]` with a comment naming the reason and the deletion condition.

**PR CI job skeleton** (shape only; pins belong to the pin dive):

```yaml
permissions: {}
jobs:
  lint:
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    permissions:
      contents: read
    env:
      GH_TOKEN: ${{ github.token }}
    steps: [checkout with persist-credentials: false, install pinned tools, the GHA-GATE block]
```

Add `on: schedule: [{cron: "17 6 * * 1"}]` to the same workflow so advisories and moved tags surface without a diff. A path filter on the PR trigger must not make the check unreachable when it is a required check (owned by [gha-run-gates](../ci-gha-workflow/gha-run-gates.md)).

**Report wording** (every gate run ends with exactly these lines; a missing line is a failed run):

```text
ran: actionlint 1.7.12 + shellcheck 0.12.0 on 14 workflow files; config .github/actionlint.yaml (5 ignores)
ran: zizmor 1.33.1 persona=pedantic min-severity=low online=yes on 14 workflows, 3 actions, 1 dependabot; config .github/zizmor.yml (4 audits disabled)
did not run: pyflakes (python run: bodies unchecked), poutine, octoscan, CodeQL actions queries, Scorecard
green does not cover: if-after-failed-dependency, type-mismatched conditions, timeouts, deploy concurrency, release matrix fail-fast, float matrix versions, composite shell:/node runtime
```

The offline variant replaces the second `ran:` clause with `online=no` and adds `did not run: zizmor online audits (impostor-commit, known-vulnerable-actions, ref-confusion, stale-action-refs)`.

## Normative guidance candidates

Verifications use `git ls-files -z ... | xargs -0 -r grep -E ...` with portable options only.

1. **GHA-LINT-01. A GitHub Actions repository runs `GHA-GATE` (actionlint plus zizmor) on every PR touching `.github/**` and on a weekly schedule.** Rationale: the two tools cover largely disjoint classes (section 7: 45 of 59 bad files caught by the pair, most by only one of them). Verify: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -E -l 'actionlint|zizmor'` is non-empty and one match contains `schedule:`.
2. **GHA-LINT-02. Pin actionlint to a named release (1.7.12 as of 2026-12) and verify its archive digest; never `@latest`, never `main`.** Rationale: upstream is stalled (section 1) and an unpinned gate changes without a diff. Verify: `git ls-files -z '.github/*' | xargs -0 -r grep -E 'actionlint(@|_|-)?v?[0-9]+\.[0-9]+\.[0-9]+'` shows a version and a sha256 beside the install step.
3. **GHA-LINT-03. Pin zizmor to an exact release (1.33.1 as of 2026-12-11) in the gate; raise the pin when a release adds an audit relevant to a rule here.** Rationale: audits and personas change per release (1.30.1 to 1.33.1 added `dangerous-checkout`, `issue_comment`, lockfile awareness). Verify: `grep -E 'zizmor(@|==)?[0-9]+\.[0-9]+\.[0-9]+'` on the workflow or task file; reading heuristic: the version is not `latest`.
4. **GHA-LINT-04. Ship `.github/actionlint.yaml` whose every `ignore` and `labels` entry is a documented staleness shim with a deletion condition; no ignore for a rule that is not stale.** Rationale: an undated ignore is permanent blindness (section 11). Verify: `git ls-files -z .github/actionlint.yaml .github/actionlint.yml | xargs -0 -r grep -E -c '^\s+- '` and each entry in the file has a comment line above it naming the keyword; reading heuristic.
5. **GHA-LINT-05. Do not downgrade a valid workflow (`cache-mode`, `concurrency.queue`, `ubuntu-26.04`, `$/`) to satisfy the linter; fix the linter config.** Rationale: the keywords are documented GitHub features and have security value (section 2). Verify: if the linter flags a documented key, the diff touches `actionlint.yaml`, not the workflow.
6. **GHA-LINT-06. The gate fails when `shellcheck` is not on `PATH`.** Rationale: actionlint skips `run:` bodies silently without it (section 4). Verify: `git ls-files -z '.github/*' 'Taskfile*' '*.sh' | xargs -0 -r grep -E 'command -v shellcheck|shellcheck --version'`.
7. **GHA-LINT-07. Pass only workflow files to actionlint; audit composite `action.yml` with zizmor.** Rationale: actionlint parses `action.yml` as a workflow and emits `syntax-check` noise on both defect and fix (section 4). Verify: `grep -E 'actionlint .*action\.yml'` finds nothing in gate files.
8. **GHA-LINT-08. Run zizmor with `--persona=pedantic`; disable only `anonymous-definition`, `undocumented-permissions`, `concurrency-limits`, and `self-repository` (the last while actionlint rejects `$/`).** Rationale: regular misses root `write-all` and `contents: write` on `push` (section 5). Verify: `git ls-files -z .github/zizmor.yml .github/zizmor.yaml zizmor.yml | xargs -0 -r grep -E -A1 '^  [a-z-]+:'` lists only those four with `disable: true`; the gate command contains `--persona=pedantic`.
9. **GHA-LINT-09. Never use `--no-online-audits` or `--offline` in a standing gate; online runs require a non-empty `GH_TOKEN` and the gate asserts it.** Rationale: no token silently degrades to offline with a single WARN (section 6). Verify: `git ls-files -z | xargs -0 -r grep -E -n -e '--no-online-audits' -e 'zizmor.*--offline'` finds nothing outside a documented local-run task; `grep -E 'test -n "\$GH_TOKEN"|GH_TOKEN: \$\{\{ (github|secrets)\.(token|GITHUB_TOKEN)'` finds the assertion.
10. **GHA-LINT-10. Run the same online command on a weekly schedule, not only on PRs.** Rationale: advisories and rewritten tags land without a diff (section 6). Verify: the lint workflow has `schedule:` with a `cron`.
11. **GHA-LINT-11. The gate job has `permissions: {}` at workflow level, `contents: read` on the job, `persist-credentials: false` on checkout, and uses SARIF only as a dashboard; blocking uses exit codes.** Rationale: SARIF mode exits 0; annotations cap at 10 per step (section 6). Verify: `grep -E -A2 'zizmor-action|zizmor ' ` shows `--format` plain or github; no `upload-sarif` as the only consumer.
12. **GHA-LINT-12. Generated workflows are linted in their rendered form; a header marker never excludes a file from the gate.** Rationale: 65 percent of one fleet's workflow files skipped lint through a marker (section 12). Verify: `git ls-files -z '*.sh' '*Taskfile*' '*.yml' | xargs -0 -r grep -E -n 'Generated by|DO NOT EDIT'` in the lint task's file-selection loop finds nothing; reading heuristic: the loop passes every file under `.github/workflows`.
13. **GHA-LINT-13. A zizmor `ignore` names `file:line` and is preceded by a comment with the reason; `disable: true` is permitted only for the four audits in GHA-LINT-08.** Rationale: the docs call disabling "a measure of last resort" ([configuration](https://docs.zizmor.sh/configuration/)); composite findings cannot be ignored here at all. Verify: `grep -E -B1 '^\s+- [A-Za-z0-9_.-]+\.ya?ml(:[0-9]+)?'` in `zizmor.yml` shows a comment line above each entry.
14. **GHA-LINT-14. `ran:` / `did not run:` lines close every gate report with the exact wording of section 13; a run missing the lines counts as failed.** Rationale: a green gate with unnamed gaps reads as proof (section 11). Verify: the CI log contains `^ran: actionlint` and `^ran: zizmor` and `^did not run:`.
15. **GHA-LINT-15. poutine, octoscan, CodeQL and Scorecard are reported as `did not run` by the gate; CodeQL `actions` and Scorecard are enabled at repository level on their own schedule when the repository is public or has GHAS.** Rationale: zero incremental detections for the first two on this corpus (section 8); data-flow queries add classes lint cannot (section 9). Verify: `did not run:` line lists them; reading heuristic for the repo setting.
16. **GHA-LINT-16. The 12 classes in section 11 are checked by a reader, one named checklist line each, in every workflow review.** Rationale: no tool detects them. Verify: the review checklist (the quality rule) contains each class by name: `grep -E 'always\(\)|timeout-minutes|cancel-in-progress|fail-fast|shell:|node24'` on the rule file.
17. **GHA-LINT-17. Every workflow job sets `timeout-minutes`.** Rationale: neither tool checks it (`timeout-missing`). Verify: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -E -L 'timeout-minutes'` lists no workflow that has a job; per-job check by script.
18. **GHA-LINT-18. A job with `needs:` that must not run after a failed dependency does not use `if: always()`; use `!cancelled() && needs.<id>.result == 'success'`.** Rationale: `if-always-deploy` passes both tools. Verify: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -E -n 'if:\s*(\$\{\{\s*)?always\(\)'` each hit has a reason comment.
19. **GHA-LINT-19. Matrix version values are strings; release matrices set `fail-fast: false`.** Rationale: `[3.9, 3.10]` is `3.9, 3.1`. Verify: `grep -E -n '^\s+(python|node|go|java|dotnet)[-a-z]*:\s*\[[^]]*[0-9]\.[0-9]+[^'"'"'"]*\]'` finds unquoted versions.
20. **GHA-LINT-20. YAML scalars that YAML 1.1 reads as booleans or numbers (`no`, `off`, `yes`, `on`, `1.10`) are quoted.** Rationale: `yaml-norway-bool`, no tool. Verify: `grep -E -n ':\s+(yes|no|on|off|y|n)\s*$'` on workflows.
21. **GHA-LINT-21. In composite actions every `run:` step has `shell:` and `runs.using` is the current Node runtime (`node24` as of 2026-12) for JavaScript actions.** Rationale: zizmor skips schema-invalid files with a stderr warning and actionlint cannot read `action.yml`. Verify: `git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -E -n 'using:\s*node(12|16|20)'`; a `run:` without `shell:` found by a step script.
22. **GHA-LINT-22. When the pinned actionlint reports a message from the stale list as an error, treat it as a lint-config defect: stop and fix `actionlint.yaml`; never remove the keyword or add the file to a skip list.** Rationale: the exemplar and this repository both fail the gate without the config (section 2). Verify: `actionlint -verbose` prints `Filtered N error(s)`, N equal to the count of stale-keyword uses.
23. **GHA-LINT-23. The deletion trigger is checked at every actionlint or zizmor pin bump: remove each shim the new version accepts, delete `self-repository` from `disable` and migrate `./` to `$/` only when both tools accept it.** Rationale: the two tools currently demand opposite things for in-repo `uses:` (section 5: zizmor `self-repository` versus actionlint `$/` rejection). Verify: the bump diff touches the config files.

## AI-agent angle

| Characteristic mistake | Why it happens | Smallest mechanical check |
|---|---|---|
| Rewrites `cache-mode`, `queue`, `ubuntu-26.04` or `$/` out of a workflow when actionlint reports them | Treats the linter as ground truth; training data predates the keywords | `git diff` of a lint-fix commit must not delete those keys; grep the commit for `-\s+cache-mode` |
| Adds `# shellcheck disable=` or `ignore:` regexes broad enough to hide real findings (`'.*'`) | Fastest way to turn red green | `grep -E "ignore:" -A5` in `actionlint.yaml`: no regex without a literal keyword; zizmor `ignore` has `:line` |
| Runs `zizmor --no-online-audits` or `--offline` to "avoid the token" | Offline always works | GHA-LINT-09 grep |
| Invents flags: `zizmor --format sarif --exit-code`, `actionlint --strict`, `zizmor --severity high` | Neighbouring tools have them; zizmor uses `--min-severity` | `zizmor --help`, `actionlint -h` before use; grep for `--strict|--severity |--fail-on` |
| Runs actionlint on `action.yml` and "fixes" the resulting `syntax-check` errors | Globs `**/*.yml` | GHA-LINT-07 |
| Installs actionlint without shellcheck and reports green | actionlint exits 0 and prints nothing | GHA-LINT-06; the `ran:` line shows shellcheck version |
| Claims a green gate means the workflow is safe | Conflates absence of findings with proof | `did not run:` and `green does not cover:` lines present |
| Quotes zizmor's regular-persona result as full coverage | Default invocation | gate command contains `--persona=pedantic` |
| Uses `uses: ./action` and `uses: $/action` interchangeably | `$/` is new (2026-07-30) and absent from training data | check which linters the repository runs; GHA-LINT-23 |
| Pins zizmor to `1.30.1` or `1.2x` from memory | Stale pin copied from an old file | version grep against section 13 |
| Treats `permissions: write-all` as fine because regular zizmor was silent | Persona confusion | run pedantic |
| Writes a `matrix: python: [3.9, 3.10]` | Looks right | GHA-LINT-19 grep |

## Contested / evolving

- **actionlint's future (trending: fork or fork-by-necessity, as of 2026-12-11).** Upstream last released 2026-03-30; maintainers of forks (`kjanat/actionlint` 1.17.1, `jdx/jactionlint` 2.7.1 that adds security checks and positions itself as a zizmor replacement, a minimal unmaintained `katbyte/actionlint` with three fixes) appear in [#719](https://github.com/rhysd/actionlint/issues/719). Most downstream users still pin 1.7.12. Re-decide when upstream cuts a release or one fork shows provenance, a licence and a second maintainer. Treat the fork result in section 3 as evidence of how small the gap is (3 classes), not as an endorsement.
- **`$/` versus `./` (as of 2026-12).** zizmor 1.30.0+ flags `./` and offers an unsafe auto-fix; actionlint 1.7.12 rejects `$/`; open PRs/issues on both sides ([#732](https://github.com/rhysd/actionlint/issues/732), [#780](https://github.com/rhysd/actionlint/issues/780)). The gate keeps `./` and disables the zizmor audit. Direction: `$/` wins once actionlint ships (zizmor's argument: it counts as pinned and cannot load a runtime-cloned action, [audits.md](https://docs.zizmor.sh/audits/)); the reading rule for in-repo `uses:` is owned by the action-authoring dive.
- **zizmor persona as gate (trending: pedantic plus disables).** The docs call regular the default for "low-noise" findings; this corpus shows root `write-all` slipping past it. Teams with many legacy workflows may start regular and move to pedantic per directory; not recommended for a new repository.
- **Online audits in PR CI.** zizmor's own example does it; cost is seconds; rate limits are per token. The one open question is private repositories and fork PR tokens (UNVERIFIED here).
- **zizmor workflow lockfiles (experimental since 1.32.0).** `impostor-commit` and `ref-confusion` become lockfile-aware in 1.33.0; the shape is not stable. Do not build the gate on it; the pin dive owns the policy.
- **Scorecard top-level `{}` versus `contents: read`.** Scorecard text says read-only at top level; whether empty counts is unverified (conflict 7 belongs to the token dive).
- **Rule-based reading versus tools.** The 12 uncaught classes may get zizmor audits later (`unsound-ternary` appeared in 1.26.0 and `unsound-contains` in 1.7.0 for the same reason); recheck the audit list at each pin bump.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://github.com/rhysd/actionlint/releases | actionlint release list (v1.7.12 latest) | 2026-03-30 | Primary: conflict 18 evidence |
| https://github.com/rhysd/actionlint/blob/main/CHANGELOG.md | actionlint changelog, local clone at `011a6d15` | 2026-04-19 | Primary: what 1.7.12 added |
| https://github.com/rhysd/actionlint/blob/main/rule_runner_label.go | runner-label list on `main` | 2026-04-19 | Primary: no `ubuntu-26.04` |
| https://github.com/rhysd/actionlint/blob/main/docs/config.md | config schema: labels, paths, ignore | main, 2026 | Primary: the silencing mechanism |
| https://github.com/rhysd/actionlint/blob/main/docs/checks.md | the 28 checks | main, 2026 | Primary: what actionlint covers |
| https://github.com/rhysd/actionlint/issues/719 | "author inactive, any active forks?" | 2026-08-06 to 2026-11-14 | Primary: maintenance state and forks |
| https://github.com/rhysd/actionlint/issues/745 | open `cache-mode` support request | 2026-09-30 | Primary: gap confirmation (also #762, #657, #682, #723, #743, #711, #732, #780) |
| https://github.com/kjanat/actionlint/releases | fork release v1.17.1 | 2026-11-09 | Evidence for the fork option |
| https://github.com/zizmorcore/zizmor/releases | zizmor releases (1.33.1 latest) | 2026-11-22 | Primary: pin decision |
| https://docs.zizmor.sh/usage/ | personas, exit codes, online modes, `--min-severity` | 1.33.x, 2026 | Primary: gate flags |
| https://docs.zizmor.sh/configuration/ | `zizmor.yml` schema, discovery | 1.33.x | Primary: config contents |
| https://docs.zizmor.sh/audits/ | audit catalogue (also local `docs/audits.md` at `fb30559`, 2026-12-09) | 1.33.x | Primary: which audits are online-only, `self-repository`, `cache-poisoning` |
| https://docs.zizmor.sh/release-notes/ | release notes 1.30.1 to 1.33.1 | 2026-10 to 2026-11 | Primary: what the pin bump buys |
| https://docs.zizmor.sh/integrations/ | official CI recipes, SARIF caveats | 2026 | Primary: token, permissions, annotation cap |
| https://github.com/boostsecurityio/poutine | poutine README, rules, v1.1.6 | 2026-05-22 | Primary: alternative scanner |
| https://github.com/synacktiv/octoscan | octoscan README and rules, v0.1.7 | 2026-03-30 | Primary: alternative scanner |
| https://github.com/koalaman/shellcheck/releases | shellcheck v0.12.0 | 2026 | Primary: `run:` body checker |
| https://github.com/github/codeql/tree/main/actions/ql/src/Security | CodeQL Actions security queries | main, 2026-12 | Primary: data-flow coverage list |
| https://docs.github.com/en/code-security/code-scanning/creating-an-advanced-setup-for-code-scanning/customizing-your-advanced-setup-for-code-scanning | CodeQL advanced setup, `actions` identifier, suites | 2026 | Primary: what the docs do not say for Actions |
| https://github.com/ossf/scorecard/blob/main/docs/checks.md | Scorecard checks, release 5.7.0 (2026-11-19) | 2026 | Primary: Token-Permissions, Dangerous-Workflow, Pinned-Dependencies |
| https://github.com/astral-sh/setup-uv | exemplar `.github/actionlint.yaml` with `$/` ignores (local clone) | 2026-12-05 | Real-world config for the same shim |
| `ci-audit/fleet-github-posture.md` lines 28, 169, 213 | fleet lint task and zizmor results | 2026-12 | Fleet note evidence |
| `ci-audit/github-exemplars.md` lines 110, 123, 178 | exemplar actionlint and zizmor results | 2026-12 | Staleness share |
| `ci-gha-security/gha-cache-artifact-trust.md` | `cache-mode` GA and semantics (conflict 1) | 2026-12 | GitHub-side facts for the shim |
| `ci-gha-workflow/gha-concurrency-cost.md` | `queue`, step keywords, `ubuntu-26.04` | 2026-12 | GitHub-side facts for the shim |
| `ci-gha-workflow/gha-expressions-yaml.md` | anchors accepted since 2025-09-18; merge keys not | 2026-12 | Octoscan anchor false positive |
| `ci-topic-map.md` line 270 | conflict 18 statement | 2026-12 | Commission |
| `scratch/gha-lint-calibration/` | fixtures, scripts, raw JSON, matrix | 2026-12-11 | Re-runnable evidence |
