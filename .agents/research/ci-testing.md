---
title: "CI testing: the GitHub and GitLab lint gates and the limits of a local run (consolidated)"
topic: ci-testing
model: claude-opus-5-5
date: 2026-12-11
rule_prefixes: [GHA-GATE, GL-GATE]
consolidates:
  - .agents/research/ci-testing/gha-lint-calibration.md
  - .agents/research/ci-testing/gl-lint-calibration.md
  - .agents/research/ci-testing/ci-local-execution.md
grounding:
  - .agents/research/ci-audit/fleet-github-posture.md
  - .agents/research/ci-audit/github-exemplars.md
  - .agents/research/ci-audit/gitlab-exemplars.md
  - .agents/research/ci-audit/catalog-inventory.md
cross-checked_against:
  - .agents/research/ci-gha-supply-chain.md (GHA-PIN-09)
  - .agents/research/ci-gha-reuse.md (GHA-UNIT-09, GHA-UNIT-17)
  - .agents/research/ci-gha-workflow.md (GHA-FLOW-27 and the residual owners)
  - .agents/research/ci-gha-security.md (GHA-GATE handoff)
  - .agents/research/ci-gitlab-pipelines.md (GL-FLOW-19, Checkov)
  - .agents/research/ci-cross-platform.md (GHA-GATE handoff)
  - skills/shell-quality-reference/ci.md (SH-CI-21, SH-CI-31)
---

# CI testing: lint gates and local runs

## Verdict

1. **GitHub gate = actionlint 1.7.12 + shellcheck + zizmor 1.33.1 `--persona=pedantic`, online, as of 2026-12.** On 54 planted defects the pair catches 42. Neither tool alone is enough: actionlint owns `needs`, reusable-workflow inputs, runner labels, scope names and shellcheck. zizmor owns injection into env files, permissions, pins and triggers ([gha-lint-calibration §7](ci-testing/gha-lint-calibration.md#7-the-calibration-matrix)).
2. **actionlint is stale and stays pinned (scout conflict 18).** Its last release, 1.7.12, is from 2026-03-30. `main` HEAD is from 2026-04-19 and has none of the new keywords. The fork `kjanat/actionlint` claims attested binaries, but `gh attestation verify` printed nothing, it has one maintainer, and GitHub reports its licence as `NOASSERTION`. Pin the release and ship a dated staleness shim in `.github/actionlint.yaml`. Never build from `main`, never adopt the fork by default, and never drop the tool. Unconfigured, 85 % of exemplar findings are staleness ([github-exemplars.md:114](ci-audit/github-exemplars.md)).
3. **Pedantic, not regular, and not auditor as the blocking persona.** Regular misses root `write-all` and `contents: write` on `push`. Pedantic with three style audits disabled leaves 6 offline and 9 online findings on 59 clean twins. The catalog's SH-CI-21 (regular, `--min-severity medium`) is superseded. Auditor runs as an advisory review pass only, because zizmor defines it as including likely false positives.
4. **A degraded gate must fail closed.** Without a token zizmor silently drops to offline mode. actionlint silently skips `run:` bodies when `shellcheck` is missing. zizmor silently drops a schema-invalid `action.yml`. Each of these turns a red result into a green one, so the gate checks all three.
5. **GitLab gate = an offline layer plus a token-gated server layer.** The offline layer is yamllint + check-jsonschema (pipeline files only) + gitlab-ci-local 4.78.0. It caught 24 of 45 planted defects with 0 hard false positives. A skipped layer exits 3 and prints `SKIP`. A missing server layer prints `NOT RUN`. Neither is reported as a pass ([gl-lint-calibration §12](ci-testing/gl-lint-calibration.md#12-the-gl-gate-decision)).
6. **Checkov and KICS are not GitLab gates.** CKV_GITLABCI_3 cannot fail. KICS has no GitLab queries, and its tags were overwritten in April 2026. poutine and octoscan add zero detections over the GitHub pair, and octoscan adds 8 twin false positives.
7. **A local run proves wiring and logic, never platform policy.** act and gitlab-ci-local ignore or fake permissions, tokens, OIDC, concurrency, timeouts, `workflow:rules`, `resource_group` and runner tooling. A claim about those, or a fix for a symptom that only shows on the platform, needs a hosted run on the same SHA.
8. **The gate report names its gaps.** Every run ends with `ran:`, `did not run:` and `green does not cover:` lines (GitLab: `SKIP` and `NOT RUN`). The GitHub residual list is 12 classes and the GitLab list is 21. Each class is routed to the rule that owns it, not restated here.

## The ruleset

Scope: the gate's tools, versions, configuration, invocation and report, and the evidence value of local runs. The defect classes the gate misses are owned elsewhere (GHA-FLOW, GHA-UNIT, GL-FLOW, GL-INPUT, GL-SEC, GL-FUNC). This set only names and routes them. The rule that zizmor runs online on every PR and weekly, and fails closed on its exit codes, is **GHA-PIN-09** ([ci-gha-supply-chain.md](ci-gha-supply-chain.md)). GHA-GATE adds only the checks PIN-09 does not make. Never deleting a keyword to please a linter is **GHA-FLOW-27**. GHA-GATE-03 owns the config side of that rule.

`WF` below means `':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml'` (SH-CI-31 form: top level only, quiet when the directory is missing).

### GHA-GATE: GitHub Actions gate

**GHA-GATE-01 (MUST).** Run actionlint and zizmor together as one gate on every pull request that touches `.github/**` or an `action.y(a)ml`. Never treat one of the two tools as the gate on its own.
- Rationale: their coverage barely overlaps. actionlint alone catches `needs` typos, reusable-workflow input types, runner labels and unknown scopes. zizmor alone catches permissions, pins, triggers and env-file injection. Either tool alone misses about half the corpus ([gha-lint-calibration §4, §7](ci-testing/gha-lint-calibration.md#4-actionlint-blind-spots-and-silent-downgrades)).
- Verify: `git ls-files -z -- '.github/*' '*askfile*.y*ml' 'Makefile' '*.sh' | xargs -0 -r grep -l --null -E 'actionlint' | xargs -0 -r grep -l -E 'zizmor'` is non-empty (empty when the two tools sit in separate files, a hit when one file runs both; re-run 2026-12-11). Reading heuristic: the workflow that calls the gate runs on `pull_request`. If it is a required check, it obeys GHA-FLOW-04 (no path filter).

**GHA-GATE-02 (MUST).** Pin actionlint to a named release and verify the archive's sha256. Pin zizmor to an exact version. As of 2026-12 the versions are actionlint 1.7.12 and zizmor 1.33.1. Never use `latest`, `main` or a fork. Raise the zizmor pin when a release adds an audit that a GHA rule relies on.
- Rationale: actionlint upstream is stalled (no release in the 8 months to 2026-12-11; [#719](https://github.com/rhysd/actionlint/issues/719)). From 1.30.1 to 1.33.1, zizmor added `dangerous-checkout`, `issue_comment` in `dangerous-triggers`, `cache-mode` awareness and root-aware collection ([release notes](https://docs.zizmor.sh/release-notes/)). An unpinned gate changes without a diff.
- Verify: both of these print nothing:
  - `git ls-files -z | xargs -0 -r grep -n -E '(actionlint|zizmor)[^[:space:]]*(@|==|:)(latest|main)|actionlint/main/'` (catches `@latest`, `:latest` and the download script fetched from `main`);
  - `git ls-files -z | xargs -0 -r grep -n -E '(pip3? install|pipx install|uv tool install|uvx|cargo install)[^|;]*zizmor([^=@[:alnum:]-]|$)' | grep -v -E -- '--version|==|@[0-9]'` (catches `pip install zizmor`, `uvx zizmor .`, `cargo install zizmor` without a version).

  Re-run 2026-12-11: 6 of 6 planted unpinned forms hit; the pinned twins (`zizmor==1.33.1`, `uvx zizmor@1.33.1`, `cargo install zizmor --version 1.33.1`, the script from the `v1.7.12` tag) are quiet. Reading heuristic: the actionlint download carries a sha256.

**GHA-GATE-03 (MUST).** Ship `.github/actionlint.yaml` as a staleness shim, located at the git root:
- add GitHub-hosted labels newer than the pinned release under `self-hosted-runner.labels`;
- add one `paths.<glob>.ignore` regex per keyword the pinned release rejects;
- in each regex, quote the rejected keyword literally;
- above each entry, write a comment that names the keyword and its deletion trigger.

At every actionlint pin bump, delete each entry the new release accepts. Never write a catch-all regex. Never add a shim for a message that is not staleness.
- Rationale: the ignores filter only the named messages. In the same file, shellcheck and expression errors still print (exp1: 2 filtered, 3 real defects kept). Without a shim, this repository fails on 4 `cache-mode` errors, and actionlint rejects `ubuntu-26.04` 154 times across the exemplars ([gha-lint-calibration §2](ci-testing/gha-lint-calibration.md#2-the-staleness-battery-and-the-silencing-config); [github-exemplars.md:109](ci-audit/github-exemplars.md)). The tested shim as of 2026-12 covers `ubuntu-26.04` and `ubuntu-26.04-arm`, plus ignores for: `cache-mode`, `concurrency.queue`, the scopes `code-quality`, `copilot-requests` and `vulnerability-alerts`, and two `$/` messages. For `$/`, the two dive regexes anchored on `$/` win over GHA-UNIT-09's unanchored ones, because they are more specific. Do not ignore the step key `background`: inside a composite action it is a real error.
- Verify: `actionlint -verbose` prints `Filtered N error(s)`, and N equals the number of shimmed keyword uses. `git ls-files -z '.github/actionlint.yaml' '.github/actionlint.yml' | xargs -0 -r grep -n -E "^[[:space:]]+- +['\"]?\.[*+]['\"]?[[:space:]]*$"` prints nothing. Reading heuristic: a comment line sits above every `ignore` and `labels` entry.

**GHA-GATE-04 (MUST).** Make the gate fail when `shellcheck` is not on `PATH`, and print the shellcheck version in the report.
- Rationale: without the binary, actionlint prints `Rule "shellcheck" was disabled` only under `-verbose`, and its exit code does not change. Every `run:` body then goes unchecked ([gha-lint-calibration §4](ci-testing/gha-lint-calibration.md#4-actionlint-blind-spots-and-silent-downgrades)).
- Verify: `git ls-files -z -- '.github/*' '*askfile*.y*ml' 'Makefile' '*.sh' | xargs -0 -r grep -n -E 'command -v shellcheck|shellcheck --version'` is non-empty.

**GHA-GATE-05 (MUST).** Run actionlint from the repository root, only on the top-level workflow files that git tracks (`git ls-files -z WF | xargs -0 -r actionlint`). Never pass it an `action.yml`. Never feed it a recursive `find` or `grep -r` over `.github/workflows`. Audit `action.y(a)ml` with zizmor and GHA-GATE-10.
- Rationale: actionlint parses `action.yml` as a workflow and emits `syntax-check` errors on both defect and fix. Its config resolves at the git root, so a run from a nested directory picked up another repository's config. A wrong working directory produced 17 phantom findings ([ci-gha-reuse.md](ci-gha-reuse.md), [fleet-github-shape.md:172](ci-audit/fleet-github-shape.md)). The dive's gate script used `find .github/workflows`. SH-CI-31 measured 6 syntax errors from data YAML under that tree, so the SH-CI-31 form replaces `find`.
- Verify: `git ls-files -z | xargs -0 -r grep -n -E 'actionlint[^|;]*action\.ya?ml|(find|grep +-[a-zA-Z]*[rR][a-zA-Z]*)[^|;]*\.github/workflows'` prints nothing. Read any hit that has `-maxdepth 1`. Re-run 2026-12-11: it hits `actionlint …/action.yml`, `grep -nr`, `grep -ir` and `grep -R` over `.github/workflows`, and is quiet on the `git ls-files` form and on a non-recursive `grep -n`. It does not catch a shell glob such as `actionlint $(ls .github/workflows/*/*.yml)`; read for that.

**GHA-GATE-06 (MUST).** Run zizmor as `zizmor --persona=pedantic --min-severity=low --format=plain .`. In `.github/zizmor.yml`, `disable: true` is allowed only for `anonymous-definition`, `undocumented-permissions` and `concurrency-limits`. GHA-GATE-07 adds `self-repository` under its exceptions. Suppress any other finding with `ignore: [file.yml:line]`, with a comment above it naming the reason and the removal condition. Run `--persona=auditor` and `--min-severity=informational` only as non-blocking review passes.
- Rationale: the regular persona missed root `permissions: write-all` and `contents: write` on `push`. On 59 clean twins pedantic reports 119 findings. With the three disables it reports 6 offline and 9 online, and every remaining one is explained ([gha-lint-calibration §5](ci-testing/gha-lint-calibration.md#5-zizmor-version-persona-noise)). The docs call disabling "a measure of last resort", and a finding in a composite action cannot be ignored per line ([configuration](https://docs.zizmor.sh/configuration/)). Auditor stays advisory because its own definition includes "likely false positives". It is still the only persona that reports `secrets-outside-env`, which feeds a GHA-TOK SHOULD rule ([ci-gha-security.md](ci-gha-security.md)).
- Verify: `git ls-files -z | xargs -0 -r grep -n -E 'zizmor' | grep -v -E -- '--persona[= ]pedantic'` lists only the advisory and install lines (reading heuristic). `git ls-files -z '.github/zizmor.yml' '.github/zizmor.yaml' 'zizmor.yml' 'zizmor.yaml' | xargs -0 -r grep -n -E '^  [a-z-]+:|disable:'` shows `disable` only under the allowed names.

**GHA-GATE-07 (SHOULD).** Keep zizmor's `self-repository` audit enabled. Disable it only in a repository that meets a GHA-UNIT-09 exception: GHES; runners older than 2.336.0 (workflows) or 2.338.0 (action manifests); or same-repo test callers while actionlint is 1.7.12. The disable carries a comment naming the exception. Remove that disable and the `$/` shims of GHA-GATE-03 in the same change once actionlint accepts `$/`.
- Rationale: the dive disabled the audit everywhere, because the two tools disagreed on `./` versus `$/`. The GHA-GATE-03 shim already removes that disagreement on the actionlint side. A global disable would hide every GHA-UNIT-09 violation. SHOULD, because GHA-UNIT-09 is SHOULD. The runner floors come from the [changelog](https://blog.github.com/changelog/2026-07-30-reference-same-repository-actions-with-self-repository-syntax/) (2.336.0) and [runner v2.338.0](https://github.com/actions/runner/releases/tag/v2.338.0) (action manifests), as [ci-gha-reuse.md](ci-gha-reuse.md) records.
- Verify: `git ls-files -z '.github/zizmor.yml' '.github/zizmor.yaml' 'zizmor.yml' 'zizmor.yaml' | xargs -0 -r grep -n -E '^[[:space:]]+self-repository:'`. Every hit has a comment naming one of the three exceptions (reading heuristic).

**GHA-GATE-08 (MUST).** Make the gate fail closed on zizmor's silent degradations:
- the gate asserts `test -n "$GH_TOKEN"` before zizmor runs;
- it fails when zizmor's stderr contains `failed to validate`;
- it fails when zizmor's stderr contains `running in offline mode`.

GHA-PIN-09 owns the online requirement, the weekly run and the exit codes.
- Rationale: with no token, zizmor prints one `WARN` line and exits with the normal findings code, so a step that lost `env: GH_TOKEN` reports green on pins. An `action.yml` that fails schema validation (a composite `run:` without `shell:`) is dropped with a stderr `WARN` and gets 0 findings ([gha-lint-calibration §5, §6](ci-testing/gha-lint-calibration.md#6-zizmor-online-audits-token-and-where-they-run); handoffs in [ci-cross-platform.md](ci-cross-platform.md) and [ci-gha-reuse.md](ci-gha-reuse.md)).
- Verify: `git ls-files -z -- '.github/*' '*askfile*.y*ml' '*.sh' | xargs -0 -r grep -l --null zizmor | xargs -0 -r grep -n -E -- '-n "?\$\{?GH_TOKEN|GH_TOKEN:\?|failed to validate|offline mode'` shows all three checks. It accepts `test -n`, `[ -n ]`, `[[ -n ]]` and `: "${GH_TOKEN:?}"`. Re-run 2026-12-11: a gate without the token check shows only two lines. The two stderr strings are measured: `zizmor is running in offline mode by default` and `WARN ... failed to validate ...` ([gha-lint-calibration §5](ci-testing/gha-lint-calibration.md#5-zizmor-version-persona-noise)).

**GHA-GATE-09 (MUST).** Lint generated workflow files in their rendered, committed form. Never exclude a file from the gate by a header marker, a filename list or a file-level `ignore`. A generator's own test renders every template and runs the gate on the output. To silence one finding, use a line-scoped ignore.
- Rationale: GitHub runs a generated file with its secrets just like a hand-written one. A marker skip removed 65 % of one adopter's workflow files from both tools ([gha-lint-calibration §12](ci-testing/gha-lint-calibration.md#12-fleet-note-skipped-generated-files-and---no-online-audits)). Upstream-controlled strings in generated `run:` text were then never audited ([fleet-github-posture.md:217](ci-audit/fleet-github-posture.md)).
- Verify: reading heuristic, seeded by a grep. `git ls-files -z -- '.github/*' '*askfile*.y*ml' '*.sh' '*.toml' 'Makefile' | xargs -0 -r grep -n -i -E 'generated|do not edit|(zizmor|actionlint)_ignore'` lists the candidate lines. Read each hit in the gate's file selection. A hit that tests a marker and then skips, removes or excludes the file (`continue`, `rm`, `grep -L`, an exclude list) is a violation. Re-run 2026-12-11: the grep lists `head -1 | grep -q 'Code generated'; continue`, `grep -l 'DO NOT EDIT' | xargs rm`, `grep -L 'DO NOT EDIT'` and `zizmor_ignore=1`. The grep alone cannot tell a skip from an unrelated mention, so no grep result is a pass by itself.

**GHA-GATE-10 (MUST).** Add a grep layer over `action.y(a)ml` for what neither tool reads:
- `::set-output` and `::save-state`;
- `runs.using` set to `node12`, `node16` or `node20`;
- a composite `run:` step without `shell:`, found with the SH-CI-06 cell.
- Rationale: actionlint cannot lint action metadata, and actionlint 1.7.12 accepts `node20`. zizmor skips a shell-less composite. Cold agent drafts carried 7 `::set-output` in `action.yml` ([ci-cross-platform.md](ci-cross-platform.md)). GHA-UNIT-10 and SH-CI-06 own the defects. This rule owns their detection.
- Verify: `git ls-files -z 'action.yml' 'action.yaml' ':(glob)**/action.yml' ':(glob)**/action.yaml' | xargs -0 -r grep -n -E "::(set-output|save-state)|using:[[:space:]]*['\"]?node(12|16|20)"` prints nothing, and the SH-CI-06 cell is clean. Re-run 2026-12-11: hits `node20` and `node16` in root and nested `action.yml`, quiet on `node24` and on a workflow named `z-action.yml`.

**GHA-GATE-11 (MUST).** End every gate run with these lines:
- `ran:` with the tool versions, file counts, config, persona and `online=yes|no`;
- `did not run:` with the absent layers;
- `green does not cover:` with the residual classes.

A run whose log lacks these lines counts as failed. The residual classes and their owners: `if: always()` after a failed `needs` (GHA-FLOW-06); missing `timeout-minutes` (GHA-FLOW-12/28); deploy `cancel-in-progress` (GHA-FLOW-09); release-matrix `fail-fast` (GHA-FLOW-14); float versions and folded `run: >` (GHA-FLOW-24); type-mismatched conditions and YAML 1.1 words (GHA-FLOW-26 and reading); composite `shell:` and Node runtime (GHA-GATE-10); permission choice versus need (GHA-TOK).
- Rationale: in the calibration, 12 of 54 defect classes passed both tools. A green gate with unnamed gaps reads as proof ([gha-lint-calibration §11](ci-testing/gha-lint-calibration.md#11-what-a-green-gate-does-not-prove)).
- Verify: the CI log contains `^ran: actionlint`, `^ran: zizmor`, `^did not run:` and `^green does not cover:`.

**GHA-GATE-12 (CONSIDER).** Enable CodeQL with the `actions` language and Scorecard at repository level, on their own schedule (public repositories or GHAS). List them, poutine and octoscan under `did not run:` in the gate. Never add poutine or octoscan to the blocking gate.
- Rationale: CodeQL adds cross-step data flow (artifact poisoning, TOCTOU checkout, secrets in artifacts) that lint cannot see. Its detection quality on the corpus is UNVERIFIED (not run), so CONSIDER. poutine caught 9 of 59 and octoscan 19 of 59, with no class that the pair missed. octoscan added 8 twin false positives and rejects valid YAML anchors ([gha-lint-calibration §8, §9](ci-testing/gha-lint-calibration.md#8-poutine-and-octoscan)).
- Verify: `gh api repos/OWNER/REPO/code-scanning/default-setup --jq .languages` contains `actions`, or a workflow passes `languages: actions` to `github/codeql-action/init`.

**GHA-GATE-13 (MUST).** Never claim that `act` verified any of these: `permissions`, `GITHUB_TOKEN` scope, OIDC, `concurrency`, `timeout-minutes`, `continue-on-error`, `environment` secrets, runner-image tooling, OS coverage. A claim about any of them, and the fix for any symptom that shows only on the hosted runner, cites a hosted run on the same SHA. The order to reproduce is: static lint, then `act`, then a hosted debug re-run, then a hosted scratch branch (never the default branch).
- Rationale: the act maintainers list these features as ignored ([not_supported](https://nektosact.com/not_supported.html)). Measured: a job with `timeout-minutes: 1` slept 75 s and passed, and the act image lacks `gh`, `aws`, `az`, `pwsh`, `dotnet`, `java`, `go` and `cargo` ([ci-local-execution §3, §7, §8](ci-testing/ci-local-execution.md#7-what-a-local-run-may-and-may-not-claim-decision-table)). GHA-UNIT-17 is the reusable-unit case of this rule. It is SHOULD there. This rule is MUST, because the source is primary and the false claim is measured.
- Verify: reading heuristic. Every "tested with act" note lists only logic classes (expressions, `needs` outputs, matrix, composite or reusable plumbing, `if:` on a supplied payload). Every hosted-only claim links a run id.

**GHA-GATE-14 (MUST).** Invoke `act` with four controls:
- a controlled token: `GH_CONFIG_DIR` pointing at an empty directory, or an explicit dummy `GITHUB_TOKEN` secret;
- `-e <event.json>` containing every `github.event.*` path the workflow reads;
- an explicit `-P <label>=<image>`;
- a result read from the count of `Job succeeded` lines, never from the exit code alone.

After a failed run, remove the leftover `act-*` containers and volumes.
- Rationale: when no token is given, act 0.2.99 injects the developer's `gh` token (`len=40` measured; [root.go:434-437](https://github.com/nektos/act/blob/9ae6f10002ba61c3af7112d2a2df1458e22d872a/cmd/root.go#L434-L437)). With no payload, `head.repo.fork == false` evaluates true and a PR-only job runs. `--matrix v:z` ran zero jobs and exited 0. Measured on act 0.2.99 with no `-P` and no `.actrc`: the first run printed `Start image=node:16-buster-slim`, the micro mapping in [cmd/platforms.go:9](https://github.com/nektos/act/blob/9ae6f10002ba61c3af7112d2a2df1458e22d872a/cmd/platforms.go#L9). The interactive first-run survey defaults to Medium (`catthehacker/ubuntu:act-latest`), so the image depends on how act was first set up; `-P` removes that dependency ([ci-local-execution §4](ci-testing/ci-local-execution.md#4-act-the-three-traps-that-look-like-success)). Only the `GH_CONFIG_DIR` form was measured. The dummy-secret form follows from the source.
- Verify: each `act` command line in scripts and skills contains `GH_CONFIG_DIR=` or `GITHUB_TOKEN=`, plus `-e ` and `-P `. The assertion step greps `Job succeeded` and compares the count. `docker ps -a --format '{{.Names}}' | grep '^act-'` is empty at the end of the session.

### GL-GATE: GitLab gate

**GL-GATE-01 (MUST).** On every merge request that touches CI YAML, run the offline layer and fail on exit 1. The layer has three tools:
- `yamllint -s` with exactly `key-duplicates`, both octal forbids and `truthy` (`check-keys: false`);
- `check-jsonschema --builtin-schema vendor.gitlab-ci --data-transform gitlab-ci --regex-variant nonunicode` on single-document pipeline files;
- `gitlab-ci-local --preview`.
- Rationale: together the three caught 24 of 45 planted defects in about 2 s, with 0 hard false positives on the clean twins. yamllint is needed because gitlab-ci-local parses YAML 1.2 and only warns on duplicate keys, and the schema misses YAML 1.1 octal and `yes` ([gl-lint-calibration §4, §6, §7](ci-testing/gl-lint-calibration.md#4-the-matrix)).
- Verify: `for t in yamllint check-jsonschema gitlab-ci-local; do git ls-files -z '.gitlab-ci.yml' '.gitlab-ci.yaml' ':(glob).gitlab/ci/**/*.yml' '*.sh' | xargs -0 -r grep -l -e "$t" | grep -q . || echo "missing $t"; done` prints nothing. Re-run 2026-12-11: a pipeline with only `yamllint` prints `missing check-jsonschema` and `missing gitlab-ci-local`; with all three it is quiet.

**GL-GATE-02 (MUST).** Pin yamllint, check-jsonschema and gitlab-ci-local to exact versions. As of 2026-12 these are 1.38.0, 0.40.0 and 4.78.0. Raise a pin only after re-running a planted corpus with clean twins.
- Rationale: check-jsonschema re-vendors the GitLab schema every 1 to 2 months. gitlab-ci-local changed its verdicts in 4.75.0 (rejects a non-string `rules:if`) and 4.77.0 (RE2 regex) ([gl-lint-calibration §2, §6](ci-testing/gl-lint-calibration.md#2-tool-inventory-and-pinned-versions)).
- Verify: `git ls-files -z '*.yml' '*.yaml' '*.sh' | xargs -0 -r grep -n -E '(pip3? install|pipx install|uv tool install|uvx|npm (i|install)|npx)[^|;]*(yamllint|check-jsonschema|gitlab-ci-local)([^=@[:alnum:]-]|$)'` prints nothing. It matches each tool name on an install line that is not followed by `==` or `@`, so one pinned tool cannot hide an unpinned one on the same line. Re-run 2026-12-11: quiet on `pip install yamllint==1.38.0 check-jsonschema==0.40.0`, `npm i -g gitlab-ci-local@4.78.0` and the plain invocations; hits `check-jsonschema` unpinned after a pinned `yamllint`, `npm i -g gitlab-ci-local`, `pip install 'yamllint>=1.30'` and `npx gitlab-ci-local`.

**GL-GATE-03 (MUST).** Never run check-jsonschema on a component template body, or on any file that starts with a `spec:` header followed by `---`. Validate components with gitlab-ci-local through a consumer pipeline that includes them (GL-CAT-01).
- Rationale: 17 of 33 exemplar template files fail the schema only because `$[[ inputs.x ]]` stands where a boolean, array or enum is expected. A two-document file aborts with `expected a single document in the stream`. The null `spec:` fix for an empty input section is itself flagged ([gl-lint-calibration §5](ci-testing/gl-lint-calibration.md#5-check-jsonschema-and-the-gitlab-schema)).
- Verify: the gate's check-jsonschema file list holds only `.gitlab-ci.y(a)ml` and `.gitlab/ci/` files. The files that `git ls-files -z '*.yml' | xargs -0 -r grep -l -E '^---[[:space:]]*$'` lists either print a `SKIP` line or are absent from that list.

**GL-GATE-04 (MUST).** Run `timeout -s KILL 30 gitlab-ci-local --validate-dependency-chain </dev/null` as its own invocation. Never combine it with `--list`.
- Rationale: combined with `--list`, it silently passes a `needs` on a job that `rules` removed. On a `needs` cycle it never returns (killed after 15 s, rc 137) ([gl-lint-calibration §6](ci-testing/gl-lint-calibration.md#6-gitlab-ci-local)).
- Verify: `git ls-files -z | xargs -0 -r grep -n -E 'validate-dependency-chain'` shows `timeout -s KILL` and `</dev/null` on the same line, and no `--list`.

**GL-GATE-05 (MUST).** The offline layer exits 0 when clean, 1 on failure, and 3 when clean but a layer was skipped. Each skipped layer prints `SKIP <tool>: <reason>`. Without a token, the gate prints `NOT RUN (needs a GitLab token): <classes>`. A job may tolerate exit 3 only through `allow_failure: exit_codes: 3`, never through `allow_failure: true`.
- Rationale: 21 of 45 classes have no offline detector (17 silent, 4 skipped). A silent skip weakens the gate invisibly ([gl-lint-calibration §12, §13](ci-testing/gl-lint-calibration.md#13-defect-classes-only-a-reading-rule-catches)).
- Verify: in the gate script, every `skip=1` follows an `echo "SKIP`. With no token, `grep -c 'NOT RUN' gate.log` is 1. `git ls-files -z '.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r grep -n -E 'allow_failure:[[:space:]]*true'` shows no gate job.

**GL-GATE-06 (MUST).** In a pipeline with a `run:` job, skip gitlab-ci-local and print a `SKIP` line. Review that job against GL-FUNC. Never add `script:` to a `run:` job to satisfy `job must have script specified`.
- Rationale: gitlab-ci-local 4.78.0 fails every valid `run:` job. The schema accepts the deprecated `step:` as readily as `func:`. Adding `script:` to "fix" the error violates GL-FUNC-04 ([gl-lint-calibration §6](ci-testing/gl-lint-calibration.md#6-gitlab-ci-local)).
- Verify: if `git ls-files -z '.gitlab-ci.yml' '.gitlab-ci.yaml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r grep -l -E '^  run:'` lists files, the gate log has `SKIP gitlab-ci-local`, and no job holds both `run:` and `script:` (reading heuristic). The scope and the job-level indent keep GitHub step `run:` keys out. Re-run 2026-12-11: quiet on a repository with a GitHub `run:` step and a GitLab `script:` job; hits a GitLab job with `run:`. A pipeline indented with 4 spaces needs `^    run:`.

**GL-GATE-07 (MUST).** Use `gitlab-ci-local --skip-input-validation` only in the guarded branch that runs after a printed `SKIP` for array-index or function interpolation.
- Rationale: that flag removes the only local check of input type, `options` and `regex`, which caught 9 of the 13 component cases ([gl-lint-calibration §11](ci-testing/gl-lint-calibration.md#11-does-any-local-tool-validate-specinputs)).
- Verify: `git ls-files -z | xargs -0 -r grep -n -e '--skip-input-validation'` hits only that branch.

**GL-GATE-08 (MUST).** Never gate a GitLab pipeline on Checkov or KICS. A Checkov finding is advisory, and the reviewer checks it against GL-FLOW-03. Do not run KICS on GitLab CI files.
- Rationale: in Checkov 3.4.14, CKV_GITLABCI_3 returns PASSED unconditionally, CKV_GITLABCI_1 flags the documented `JOB-TOKEN` curl call, and the three checks together gave 1 real catch and 3 false positives. KICS has no GitLab queries. Its GitHub Action was compromised on 2026-03-23 ([Wiz](https://wiz.io/blog/teampcp-attack-kics-github-action)), and its Docker tags were overwritten on 2026-04-22 ([Docker](https://www.docker.com/blog/trivy-kics-and-the-shape-of-supply-chain-attacks-so-far-in-2026/); [gl-lint-calibration §8, §9](ci-testing/gl-lint-calibration.md#8-checkov)).
- Verify: `git ls-files -z '.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r grep -n -i -E 'checkov|kics'` shows no blocking job.

**GL-GATE-09 (SHOULD).** When a token with `api` scope is available, run the server layer:
- run `glab ci lint --dry-run --include-jobs --ref <ref>` (glab 1.138.0 as of 2026-12), or `POST /projects/:id/ci/lint` with `dry_run=true`;
- fail the job on a non-zero result;
- prove merge-request, tag and schedule selection with the GL-FLOW-19 context matrix, because the dry run simulates only a push to the given ref.

Do not plan on `CI_JOB_TOKEN`: the docs say the project lint endpoint answers it with 401 when `ci_lint_api_require_authentication` is on. That was stated for the GET endpoint; the POST endpoint was not tested.
- Rationale: some defects show only on the server: `needs` and `rules` simulation, `only` mixed with `rules`, `trigger` with `script`, and unknown consumer inputs. The docs say the simulation "runs as a Git `push` event on the default branch". SHOULD, because the layer was not run end to end (no token, UNVERIFIED) ([gl-lint-calibration §1](ci-testing/gl-lint-calibration.md#1-the-server-layer-ci-lint-simulation-lint-api-glab); [CI Lint](https://docs.gitlab.com/ci/yaml/lint/); [lint API](https://docs.gitlab.com/api/lint/)).
- Verify: `git ls-files -z '.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r grep -n -E 'glab ci lint .*--dry-run|/ci/lint'`.

**GL-GATE-10 (SHOULD).** When a change touches `include`, `extends`, `default:` or an array key (`script`, `rules`, `needs`), read the `gitlab-ci-local --preview` output for each affected job.
- Rationale: it is the only local view of the merged result. It shows an overriding job's `script` replacing the included array, a global `default: image` leaking into a component job, and an array input turned into the literal string `["a","b"]` (p04, c06, c13 passed every tool) ([gl-lint-calibration §6](ci-testing/gl-lint-calibration.md#6-gitlab-ci-local)).
- Verify: reading heuristic. The review cites the merged job for every job defined across more than one file.

**GL-GATE-11 (MUST).** Never claim that gitlab-ci-local verified any of these: `workflow:rules` suppression, `resource_group`, `timeout`, `id_tokens`, `CI_JOB_TOKEN` scope, protected-ref behaviour, masking, or rejection of an undeclared input. A claim about any of them, and the fix for a symptom that shows only on the platform, cites a hosted pipeline id. The order to reproduce is: CI Lint, then gitlab-ci-local, then a retry with debug tracing (GL-SEC-09 limits it to private logs), then a scratch project or MR.
- Rationale: gitlab-ci-local applies only `workflow:rules:variables` ([parser.ts:136-150](https://github.com/firecow/gitlab-ci-local/blob/ee59143a698245ac96614579ddafd8c96da9c618/src/parser.ts#L136-L150)). It hard-codes `CI_COMMIT_REF_PROTECTED=false`, leaves `CI_JOB_TOKEN` empty, and let `timeout: 1m` pass a 75 s sleep. On a branch that no workflow rule admits, it still listed 15 jobs ([ci-local-execution §5, §7](ci-testing/ci-local-execution.md#5-gitlab-ci-local-measured-fidelity-table)).
- Verify: reading heuristic. Every such claim cites a pipeline id for the matching branch or source.

**GL-GATE-12 (MUST).** Prepare every gitlab-ci-local run in four ways:
- test `rules:` with an unnamed `--list` plus `--variable`; never by naming the job (`--ignore-predefined-vars` only silences the warning for an overridden predefined variable, it changes no result);
- `git add` every fixture and template before the run;
- for a component self-test, set `origin` to the component's project path and include `@$CI_COMMIT_SHA`;
- pass `--fetch-includes` when a remote include may have changed.
- Rationale: naming a job runs it despite `when: never` (measured with `mr_only`). Untracked files are not synced into isolated jobs. The local component resolves only when the remote path matches ([parser-includes.ts:276-283](https://github.com/firecow/gitlab-ci-local/blob/ee59143a698245ac96614579ddafd8c96da9c618/src/parser-includes.ts#L276-L283)). Remote includes are cached after the first fetch ([README](https://github.com/firecow/gitlab-ci-local/blob/master/README.md)).
- Verify: every gitlab-ci-local command line used for a rule test contains `--list`. `git status --porcelain | grep '^??'` is empty for template and include paths. `git remote get-url origin` ends in the component path.

### Dated facts

| fact | value | URL | source date |
|---|---|---|---|
| actionlint latest release | 1.7.12; no release in the 8 months to 2026-12-11; `main` HEAD `011a6d15` dated 2026-04-19 | https://github.com/rhysd/actionlint/releases | 2026-03-30 |
| actionlint 1.7.12 rejects valid keys | `cache-mode`, `concurrency.queue`, step `background`, `ubuntu-26.04(-arm)`, `$/`, scopes `code-quality`, `copilot-requests`, `vulnerability-alerts`; accepts `runs.using: node20` | https://github.com/rhysd/actionlint/blob/main/rule_runner_label.go | 2026-04-19 |
| actionlint 1.7.12 linux_amd64 tarball sha256 | `8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8` | https://github.com/rhysd/actionlint/releases/tag/v1.7.12 | 2026-03-30 |
| actionlint maintenance | "author inactive, any active forks?" open; fork `kjanat/actionlint` 1.17.1 (the issue quotes 1.17.0) claims attested binaries, but `gh attestation verify` printed nothing, it has one maintainer and a `NOASSERTION` licence; second fork `jdx/jactionlint` 2.7.1 | https://github.com/rhysd/actionlint/issues/719, https://github.com/kjanat/actionlint/releases | 2026-08-06 to 2026-11-14; fork release 2026-11-09 |
| zizmor latest release | 1.33.1 (1.33.0 the same day) | https://github.com/zizmorcore/zizmor/releases | 2026-11-22 |
| zizmor additions after 1.30.1 | 1.31.0 `issue_comment` dangerous, `cache-mode` aware; 1.32.0 root-aware collection, experimental lockfile; 1.33.0 `dangerous-checkout` | https://docs.zizmor.sh/release-notes/ | 2026-10 to 2026-11 |
| zizmor online-only audits | `impostor-commit`, `known-vulnerable-actions`, `ref-confusion`, `stale-action-refs`. `ref-version-mismatch` works offline per the docs, but in the 1.33.1 corpus run its comment/SHA hits appeared only online (tag resolution) | https://docs.zizmor.sh/audits/ | 2026-12-09 |
| zizmor exit codes | 0 clean; 11 to 14 by highest severity; 1 error; 2 usage; 3 no inputs; SARIF forces 0 | https://docs.zizmor.sh/usage/ | 2026-12 |
| shellcheck latest | 0.12.0 | https://github.com/koalaman/shellcheck/releases | 2026 |
| poutine, octoscan | 1.1.6, 0.1.7 | https://github.com/boostsecurityio/poutine, https://github.com/synacktiv/octoscan | 2026-05-22, 2026-03-30 |
| Scorecard | 5.7.0; immutable-release tag counts as pinned | https://github.com/ossf/scorecard/blob/main/docs/checks.md | 2026-11-19 |
| `$/` self-repository syntax | available on github.com; runner 2.336.0 (workflows), 2.338.0 (action manifests) | https://blog.github.com/changelog/2026-07-30-reference-same-repository-actions-with-self-repository-syntax/, https://github.com/actions/runner/releases/tag/v2.338.0 | 2026-07-30, 2026-10-06 |
| act latest | 0.2.99; with no `-P` and no `.actrc` a measured run used `node:16-buster-slim` (micro mapping, `cmd/platforms.go:9`; the interactive survey defaults to Medium); `catthehacker/ubuntu:act-latest` is 2.35 GB, Ubuntu 26.04.1 | https://api.github.com/repos/nektos/act/releases/latest | 2026-11-28 |
| gitlab-ci-local latest | 4.78.0; no `run:`, `workflow:rules` suppression, `resource_group` or `timeout`; no array-index or function interpolation | https://github.com/firecow/gitlab-ci-local/releases | 2026-12-08 |
| check-jsonschema | 0.40.0; vendored GitLab schema refreshed 2026-11-27 | https://github.com/python-jsonschema/check-jsonschema/blob/main/CHANGELOG.rst | 2026-11-27 |
| yamllint | 1.38.0 | https://pypi.org/project/yamllint/ | 2026-12-11 (pip index) |
| glab | 1.138.0; `ci lint` POSTs and needs a token | https://gitlab.com/api/v4/projects/gitlab-org%2Fcli/releases | 2026-12-09 |
| GitLab lint API auth setting | `ci_lint_api_require_authentication` introduced in 19.6; `CI_JOB_TOKEN` returns 401 on the GET project lint endpoint (POST not tested) | https://docs.gitlab.com/api/lint/ | 2026-12-11 |
| Input array-index notation | GA in GitLab 18.11 (unsupported in gitlab-ci-local 4.78.0) | https://docs.gitlab.com/ci/inputs/ | 2026-12-11 |
| Checkov GitLab checks | 3 checks in 3.4.14; CKV_GITLABCI_3 always passes | https://www.checkov.io/5.Policy%20Index/gitlab_ci.html | 2026-12-11 |
| KICS incidents | GitHub Action compromised 2026-03-23 (35 tags hijacked); Docker tags overwritten 2026-04-22 | https://wiz.io/blog/teampcp-attack-kics-github-action (Action), https://www.docker.com/blog/trivy-kics-and-the-shape-of-supply-chain-attacks-so-far-in-2026/ (Docker) | 2026-03, 2026-04 |

## Applied to the fleet

The fleet uses GitHub only. Its shared lint task is `ocx-sh/conventions` `workflows:lint` (`src/taskfiles/baseline.taskfile.yml:111-124`). The fleet is read-only, so the violations below are findings for the owner.

| Rule | Status | Evidence |
|---|---|---|
| GHA-GATE-01 | satisfied (PR side) | `workflows:lint` runs actionlint and zizmor (`baseline.taskfile.yml:117-118`). The weekly online run is missing, which is a GHA-PIN-09 violation ([ci-gha-supply-chain.md](ci-gha-supply-chain.md)) |
| GHA-GATE-02 | actionlint satisfied, zizmor **violated** | `conventions/ocx.toml:7` pins `actionlint:1.7.12`. zizmor is pinned at `ZIZMOR_VERSION: "1.30.1"` (`baseline.taskfile.yml:11`, also `www-setup/taskfile.yml:85`): three releases behind, without `dangerous-checkout`, `issue_comment` in `dangerous-triggers` or `cache-mode` awareness |
| GHA-GATE-03 | **violated** | `ocx-sh/ocx/.github/actionlint.yaml:1-2` holds only comments. grimoire-lore has no config, and actionlint reports 4 `cache-mode` errors on its generated workflows (`pages.yml:224,247`, `publish.yml:37`, `validate.yml:71`; [catalog-inventory.md:20](ci-audit/catalog-inventory.md)) |
| GHA-GATE-04 | **violated** | The lint tool group has no shellcheck (`conventions/ocx.toml:4-9`) and the task does not check for it, so a local `task workflows:lint` silently skips every `run:` body |
| GHA-GATE-05 | satisfied, with one smell | Bare `actionlint` uses its own discovery (`:117`). The generated-file branch selects files with recursive `grep -rL` (`:121`), the walk SH-CI-31 warns against |
| GHA-GATE-06 | **violated** | No `--persona` flag, so zizmor runs as regular (`:118`, `:124`). `www-setup/zizmor.yml:3` states "regular persona, medium floor (SH-CI-21)" |
| GHA-GATE-07 | **violated** (SHOULD) | `conventions/.github/zizmor.yml:11-14` disables `self-repository` globally. Its reason is a local deploy contract, not a GHA-UNIT-09 exception. The fleet has 109 `./` references and 0 `$/` ([ci-gha-reuse.md](ci-gha-reuse.md)) |
| GHA-GATE-08 | **violated** | The task runs `--no-online-audits` (`:118`, `:124`), with no token assertion and no `failed to validate` check. An online run found 2 critical-advisory hits and 47 comment/SHA mismatches that CI cannot see ([fleet-github-posture.md:28](ci-audit/fleet-github-posture.md)) |
| GHA-GATE-09 | **violated** | The `# Generated by ocx-mirror` marker skips 904 of 1,390 workflow files (65 %) (`:115`, `:121`; [fleet-github-posture.md:169,213](ci-audit/fleet-github-posture.md)). `conventions/fleet.toml:217` excludes `release.yml` from zizmor by file (`zizmor_ignore`). The drift guard (`verify-generated.yml`) proves that a file matches its template, not that the template is safe |
| GHA-GATE-10, -11 | new commitment | There is no `action.yml` grep layer and no `ran:` or `did not run:` lines. 16 of 17 fleet actions are composite ([fleet-github-shape.md](ci-audit/fleet-github-shape.md)) |
| GHA-GATE-12 | not measured | The audits did not check whether CodeQL `actions` or Scorecard are enabled |
| GHA-GATE-13, -14 | new commitment | No fleet act usage is recorded. Act cannot confirm the two features the fleet sets most: `concurrency` (122 of 201 core workflows) and `timeout-minutes` (absent on 409 of 522 core jobs) ([ci-local-execution §3](ci-testing/ci-local-execution.md#3-act-measured-fidelity-table)) |
| GL-GATE-01..12 | not applicable to the fleet | The fleet has no GitLab surface. On the exemplars, the final GL-GATE exits 0 on markdownlint, ruby, secret-detection and tbc-python, and exits 3 with 3 `SKIP` lines on opentofu (two-document pipelines, array-index inputs) ([gl-lint-calibration §10](ci-testing/gl-lint-calibration.md#10-exemplar-noise)) |
| Catalog SH-CI-21 | **contradicts** GHA-GATE-06/08 | `skills/shell-quality-reference/ci.md:115` prescribes the regular persona at `--min-severity medium` and `--offline` when no token is set. The map already proposes its supersession ([ci-topic-map.md:414](ci-topic-map.md)) |

## AI-agent failure modes

Ranked by how often they bite, grouped by mechanism.

1. **The stale linter treated as the authority on syntax.** Seen as: deleting `cache-mode`, `queue`, `ubuntu-26.04` or `$/` after an actionlint error; "fixing" `syntax-check` noise in an `action.yml`; adding `script:` to a `run:` job; reading check-jsonschema errors on a template as real. It bites most: 85 % of unconfigured exemplar findings are staleness. **Check:** the diff of a lint-fix commit removes no documented key (GHA-FLOW-27). Run actionlint only on workflows (GHA-GATE-05). Never run check-jsonschema on templates (GL-GATE-03). Skip `run:` jobs (GL-GATE-06).
2. **Silencing the gate instead of fixing it.** Seen as: a catch-all `ignore: '.*'`; `--no-online-audits` or `--offline` "to avoid the token"; disabling a security audit; a generated-file marker skip; `--skip-input-validation`; `allow_failure: true`. **Check:** the GHA-PIN-09 evasion grep, plus the GHA-GATE-03, -06, -09 and GL-GATE-05, -07 greps.
3. **Treating a green result as proof.** Seen as: quoting regular zizmor as full coverage; a green actionlint with no shellcheck installed; act exiting 0 after running zero jobs; a clean Checkov run read as "safe"; `gitlab-ci-local --list` exit 0 read as "needs are valid". **Check:** the `ran:`, `did not run:` and `green does not cover:` lines (GHA-GATE-11), `SKIP` and `NOT RUN` (GL-GATE-05), a count of the job lines (GHA-GATE-14), and the separate dependency-chain run (GL-GATE-04).
4. **Overclaiming from a local run.** Seen as: "verified timeouts, concurrency or permissions with act"; testing a GitLab rule by naming the job; a PR-only `if:` reported as passing under `act push` with no payload; `workflow:rules` "blocked" or "allowed" in a local list. **Check:** GHA-GATE-13 and GL-GATE-11 (a hosted run id), GHA-GATE-14 (`-e` payload) and GL-GATE-12 (`--list` plus `--variable`).
5. **Invented or remembered flags and versions.** Seen as: `actionlint --strict`, `zizmor --severity high`, `zizmor --format sarif --exit-code`, `glab ci lint --file`, `act --env-file`; zizmor pinned at 1.30.1 or `1.2x` from memory; `regex: /^v\d+$/`. **Check:** run `--help` before using a flag. Compare pins against the dated facts table. The GL-INPUT-05 grep catches slash-wrapped regexes.
6. **Credential exposure through local tooling.** Seen as: act running with the developer's `gh` token; `CI_DEBUG_TRACE` or `ACTIONS_STEP_DEBUG` committed to config. **Check:** a token-length probe under act (GHA-GATE-14). `git ls-files -z | xargs -0 -r grep -n -E 'CI_DEBUG_TRACE: *.?true|ACTIONS_STEP_DEBUG: *.?true'` prints nothing (GL-SEC-09).

## Open questions

### Needs an owner decision

- **SH-CI-21 supersession.** The catalog row prescribes the regular persona, `--min-severity medium` and an `--offline` fallback. Replace it with a pointer to GHA-GATE-06/08? This edits the shell-quality set.
- **GHA-UNIT-17 severity.** Raise it from SHOULD to MUST to match GHA-GATE-13, or leave the unit row at SHOULD as the softer local instance?
- **Fleet gate changes** (fleet is read-only here):
  - bump zizmor 1.30.1 to 1.33.1 and switch to pedantic;
  - drop `--no-online-audits`;
  - lint generated files;
  - add shellcheck to the lint group;
  - add the actionlint shim to grimoire-lore and ocx;
  - either justify the global `self-repository` disable in conventions as a GHA-UNIT-09 exception, or remove it.
- **actionlint exit plan.** If upstream stays silent, which trigger moves the gate to a fork? Candidates: 12 months without a release, or a fork that passes a provenance, licence and second-maintainer check. Forks to assess: `kjanat/actionlint` (drop-in) and `jdx/jactionlint` (adds security checks).
- **GitLab server layer.** Should adopters be told to give the MR lint job an `api`-scope token? It would sit in a merge-request pipeline. The alternative is to accept `NOT RUN` as the norm.

### Deserves another research round

- **gl-lint server layer:** run CI Lint and simulation with a token on the 45-case corpus. Do `only` plus `rules`, `trigger` plus `script`, an undeclared component input, an invalid `expire_in`, octal values and `yes` fail on the server? What does `glab ci lint` return as its exit code?
- **gha-lint-stack, CodeQL:** run the `actions` query suites on the 59-pair corpus. Does the data flow catch artifact poisoning and TOCTOU, at what false-positive rate?
- **gha-lint-stack, online audits:** zizmor online with a fork-PR `github.token` and on private repositories. Rate limits, and whether the token can read private action repos.
- **gha-lint-stack, auditor noise:** auditor plus the GHA-GATE-06 config on the twins. Is it cheap enough to fold `secrets-outside-env` into the blocking gate?
- **gha-generated-workflows** (deferred "next" in the map): what generator test renders every template and gates the output, and how does it coexist with a drift guard?
- **ci-local-execution, act residuals:** whether a dummy `-s GITHUB_TOKEN` suppresses injection (source-inferred, not measured); cache scoping by branch; service hostnames for a job running in `container:`; the hosted side of composite `required: true` (scout conflict 14).
- **gl-component schema:** can a component-body schema that tolerates `$[[ ]]` turn the 17-of-33 noise into signal?

## Sub-artifacts

- [ci-testing/gha-lint-calibration.md](ci-testing/gha-lint-calibration.md): actionlint and zizmor (plus poutine, octoscan, CodeQL, Scorecard) on a 59-pair planted corpus, exemplar noise, the staleness shim, persona and online decisions, and the gate commands and report wording.
- [ci-testing/gl-lint-calibration.md](ci-testing/gl-lint-calibration.md): yamllint, check-jsonschema, gitlab-ci-local, Checkov, KICS and the token-gated server layer on a 46-case corpus and 5 exemplars, plus the GL-GATE script and the 21 reading-only classes.
- [ci-testing/ci-local-execution.md](ci-testing/ci-local-execution.md): the measured fidelity of act 0.2.99 and gitlab-ci-local 4.78.0 against 35 features, the traps that look like success, the local-versus-hosted claim table, and the `ci-diagnose` reproduction ladder.
- [ci-testing/scratch/](ci-testing/scratch/): fixtures, generators, raw tool output, the matrices, `gl-gate.sh`, and the act and gitlab-ci-local run scripts.

## Key sources

1. https://github.com/rhysd/actionlint/releases: actionlint release state (1.7.12, 2026-03-30).
2. https://github.com/rhysd/actionlint/blob/main/docs/config.md: `self-hosted-runner.labels` and `paths.<glob>.ignore`.
3. https://github.com/rhysd/actionlint/issues/719: the maintenance question and the forks.
4. https://docs.zizmor.sh/usage/: personas, online mode, exit codes, `--min-severity`.
5. https://docs.zizmor.sh/audits/: the audit catalogue, online-only audits, `self-repository`.
6. https://docs.zizmor.sh/configuration/: `disable` versus `ignore`, discovery.
7. https://docs.zizmor.sh/release-notes/: what moved between 1.30.1 and 1.33.1.
8. https://github.com/github/codeql/tree/main/actions/ql/src/Security: the CodeQL Actions query set.
9. https://docs.gitlab.com/ci/yaml/lint/: CI Lint and its simulation semantics.
10. https://docs.gitlab.com/api/lint/: lint API endpoints and authentication.
11. https://github.com/firecow/gitlab-ci-local/blob/master/README.md: quirks (tracked files, include cache, input validation).
12. https://github.com/firecow/gitlab-ci-local/blob/ee59143a698245ac96614579ddafd8c96da9c618/src/parser.ts: `workflow:rules` reduced to variables.
13. https://nektosact.com/not_supported.html: act's ignored-features list.
14. https://github.com/nektos/act/blob/9ae6f10002ba61c3af7112d2a2df1458e22d872a/cmd/root.go: `GITHUB_TOKEN` taken from `gh`.
15. https://www.checkov.io/5.Policy%20Index/gitlab_ci.html: the three Checkov GitLab checks.

## Revision log

2026-12-11. Revision after two refutation passes ([refute-facts.md](ci-testing/refute-facts.md), [refute-checks.md](ci-testing/refute-checks.md)). No rule was deleted, renumbered or changed in severity; no ID is retired. Every replaced Verify was re-run on planted wrong and right fixtures (GNU grep 3.11, git 2.43) and observed to go red on the wrong form and quiet on the right one.

### FACT lens

- **R1 (KICS Action source): accepted.** The Docker blog covers only the 2026-04-22 tag overwrite. Added the Wiz URL for the 2026-03-23 Action compromise to GL-GATE-08 and the dated-facts row.
- **R2 (runner 2.338.0, "GA"): accepted.** The 2.338.0 floor traces to [runner v2.338.0](https://github.com/actions/runner/releases/tag/v2.338.0), already cited in ci-gha-reuse.md. Added that URL to GHA-GATE-07 and the `$/` row. Changed "GA" to "available on github.com".
- **R3 (fork provenance, 1.17.1): accepted in part.** Reworded verdict 2 and the maintenance row: the fork claims attested binaries, but `gh attestation verify` printed nothing, so provenance stays unverified. Named `jdx/jactionlint` in the exit-plan question. Rejected the request to drop "1.17.1": gha-lint-calibration ran fork 1.17.1 (release 2026-11-09, `sha256sum -c` OK). The issue quotes an older 1.17.0. The kjanat releases URL is now cited.
- **R4 (`ref-version-mismatch` online-only): accepted.** The docs mark it offline-capable. The row now says so, and keeps the measured fact that its comment/SHA hits appeared only online in the corpus run.
- **R5 (act default image): accepted in part.** The claim is measured, not a source default: a first run with no `-P` printed `Start image=node:16-buster-slim` (ci-local-execution §1). GHA-GATE-14 and the act row now say "measured with no `-P` and no `.actrc`", cite `cmd/platforms.go:9`, and note the interactive survey defaults to Medium. The rule is unchanged, because `-P` removes the dependency either way.
- **R6 (`CI_JOB_TOKEN` and the lint API): accepted.** GL-GATE-09 and the dated-facts row are narrowed to the GET project endpoint; POST is marked untested. The rule was already SHOULD.
- **Could-not-verify, zizmor stderr strings: settled.** gha-lint-calibration §5 records both strings from runs: `zizmor is running in offline mode by default` and `WARN ... failed to validate ...`. refute-checks saw the offline text again. GHA-GATE-08 stays MUST and now quotes them.

### CHECK lens

- **GHA-GATE-02 Verify misses common unpinned installs: accepted.** Added `actionlint/main/` and a second grep for `pip|pipx|uv tool|uvx|cargo` installs of zizmor with no version. 6 of 6 planted unpinned forms hit, and the pinned twins are quiet. The refuter's proposed grep also hit `cargo install zizmor --version 1.33.1`, so a `--version|==|@[0-9]` filter was added.
- **GHA-GATE-05 recursive-grep spellings: accepted.** The regex is now `grep +-[a-zA-Z]*[rR]`, and it hits `-nr`, `-ir` and `-R`. The `-maxdepth 1` hit is kept: the rule already says to read it. The `$(ls …)` glob is not machine-caught and is now named as a reading item.
- **GHA-GATE-09 marker-skip forms: accepted.** The Verify is now a reading heuristic seeded by a case-insensitive marker grep. It lists all four planted skip forms. The rule stays MUST: its evidence (a 65 % skip on an adopter) is measured, and only the detection is a heuristic.
- **GL-GATE-01 "all three" not checkable: accepted.** Replaced with a per-tool loop that prints `missing <tool>`. It is red with only yamllint and quiet with all three tools.
- **GL-GATE-02 red on a pinned repo: accepted.** Restricted to install verbs, and matches each tool name not followed by `==` or `@`. The refuter's line-level `grep -v` was not used, because a pinned tool on the same line would hide an unpinned one (`pip install yamllint==1.38.0 check-jsonschema`). Quiet on the pinned file. Hits 4 of 4 unpinned forms, including `>=`.
- **GL-GATE-06 trigger matches GitHub steps: accepted.** Scoped to GitLab paths at job indent `^  run:`. It is quiet with a GitHub `run:` step and hits a GitLab `run:` job. The limit for 4-space pipelines is stated.
- **GHA-GATE-08 only literal `test -n`: accepted.** The alternation is now `-n "?\$\{?GH_TOKEN|GH_TOKEN:\?`. `[ -n ]` and `${GH_TOKEN:?}` match, and a gate without the token check shows 2 lines.
- **GHA-GATE-01/08 `grep -lZ` GNU-only: accepted.** Replaced with `grep -l --null`, which both GNU and BSD grep accept. Re-run on GNU.
- **GHA-GATE-10 pathspec over-match: accepted.** Now `'action.yml' 'action.yaml' ':(glob)**/action.yml' ':(glob)**/action.yaml'`. `z-action.yml` is quiet, and root and nested `action.yml` hit.
- **GL-GATE-12 `--ignore-predefined-vars` scope: accepted.** It is now worded as silencing a warning only.
- **Exemplar MUST test not run (directory missing): noted, not actionable here.** Fleet rows rest on the grounding audits' file:line evidence.
