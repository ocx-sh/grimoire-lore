---
title: "CI testing: the GitHub and GitLab lint gates and the limits of a local run (consolidated)"
topic: ci-testing
model: claude-opus-5-5
date: 2026-12-11
revised: 2026-12-11 (wave 2)
rule_prefixes: [GHA-GATE, GL-GATE]
consolidates:
  - .agents/research/ci-testing/gha-lint-calibration.md
  - .agents/research/ci-testing/gl-lint-calibration.md
  - .agents/research/ci-testing/ci-local-execution.md
  - .agents/research/ci-testing/gl-lint-live.md (wave 2, live GitLab CE 19.6.3)
  - .agents/research/ci-testing/gha-lint-extend.md (wave 2, CodeQL, auditor, action schema)
grounding:
  - .agents/research/ci-audit/fleet-github-posture.md
  - .agents/research/ci-audit/github-exemplars.md
  - .agents/research/ci-audit/gitlab-exemplars.md
  - .agents/research/ci-audit/catalog-inventory.md
cross-checked_against:
  - .agents/research/ci-gha-supply-chain.md (GHA-PIN-09)
  - .agents/research/ci-gha-reuse.md (GHA-UNIT-09, GHA-UNIT-17)
  - .agents/research/ci-gha-workflow.md (GHA-FLOW-27 and the residual owners)
  - .agents/research/ci-gha-security.md (GHA-GATE handoff; GHA-SEC-05..07, GHA-CACHE-02, GHA-TOK-04)
  - .agents/research/ci-gha-supply-chain.md (GHA-PIN-04, docker images)
  - .agents/research/ci-gitlab-pipelines.md (GL-FLOW-15, GL-FLOW-18, GL-FLOW-19, Checkov)
  - .agents/research/ci-gitlab-components.md (GL-INPUT-05..07)
  - .agents/research/ci-gitlab-functions.md (GL-FUNC-04)
  - .agents/research/ci-cross-platform.md (GHA-GATE handoff)
  - skills/shell-quality-reference/ci.md (SH-CI-21, SH-CI-31)
---

# CI testing: lint gates and local runs

## Verdict

1. **GitHub gate = actionlint 1.7.12 + shellcheck + zizmor 1.33.1 `--persona=pedantic`, online, as of 2026-12.** On 54 planted defects the pair catches 42. Neither tool alone is enough: actionlint owns `needs`, reusable-workflow inputs, runner labels, scope names and shellcheck. zizmor owns injection into env files, permissions, pins and triggers ([gha-lint-calibration §7](ci-testing/gha-lint-calibration.md#7-the-calibration-matrix)).
2. **actionlint is stale and stays pinned (scout conflict 18).** Its last release, 1.7.12, is from 2026-03-30. `main` HEAD is from 2026-04-19 and has none of the new keywords. The fork `kjanat/actionlint` claims attested binaries, but `gh attestation verify` printed nothing, it has one maintainer, and GitHub reports its licence as `NOASSERTION`. Pin the release and ship a dated staleness shim in `.github/actionlint.yaml`. Never build from `main`, never adopt the fork by default, and never drop the tool. Unconfigured, 85 % of exemplar findings are staleness ([github-exemplars.md:114](ci-audit/github-exemplars.md)).
3. **Pedantic, not regular, and not auditor as the blocking persona.** Regular misses root `write-all` and `contents: write` on `push`. Pedantic with three style audits disabled leaves 6 offline and 9 online findings on 59 clean twins. The catalog's SH-CI-21 (regular, `--min-severity medium`) is superseded. Auditor runs as an advisory review pass only, because zizmor defines it as including likely false positives.
4. **A degraded gate must fail closed.** Without a token zizmor silently drops to offline mode. actionlint silently skips `run:` bodies when `shellcheck` is missing. zizmor silently drops a schema-invalid `action.yml`. Each of these turns a red result into a green one, so the gate checks all three.
5. **`action.yml` gets its own schema layer (wave 2).** check-jsonschema 0.40.0 against a vendored SchemaStore `github-action.json` caught 4 metadata classes that both linters miss, with 0 twin false positives in 0.3 s. It replaces the shell-less-composite grep. The schema still accepts `node12/16/20` and `::set-output`, so those greps stay ([gha-lint-extend §5](ci-testing/gha-lint-extend.md#5-schema-check-against-github-actionjson)).
6. **GitLab gate = an offline layer plus a token-gated server layer, both measured.** The offline layer is yamllint + check-jsonschema (pipeline files only) + gitlab-ci-local 4.78.0: 24 of 45 planted defects, 0 hard false positives ([gl-lint-calibration §12](ci-testing/gl-lint-calibration.md#12-the-gl-gate-decision)). The server layer, measured on a live CE 19.6.3 in wave 2, is two `GET /projects/:id/ci/lint` calls. The static call catches 24 with 0 false positives. The dry run adds `needs` on a rule-removed job. Together the layers catch 29 of 45. The token is a Developer project access token with `read_api`. `CI_JOB_TOKEN` never works: the server treats it as anonymous ([gl-lint-live §3, §7](ci-testing/gl-lint-live.md#7-the-server-column-of-the-calibration-matrix)). A skipped layer exits 3 and prints `SKIP`. Neither layer's absence is a pass.
7. **Checkov, KICS and local CodeQL are not gates.** CKV_GITLABCI_3 cannot fail. KICS has no GitLab queries, and its tags were overwritten in April 2026. poutine and octoscan add zero detections over the GitHub pair, and octoscan adds 8 twin false positives. CodeQL `actions` 0.6.41 caught 9 of 59, all already caught by the pair, at 20 to 25 s and about 770 MB. Its one unique catch is artifact poisoning. That earns a hosted SHOULD only where a `workflow_run` workflow downloads an artifact ([gha-lint-extend §2, §3](ci-testing/gha-lint-extend.md#2-codeql-on-the-59-pair-corpus)).
8. **A local run proves wiring and logic, never platform policy.** act and gitlab-ci-local ignore or fake permissions, tokens, OIDC, concurrency, timeouts, `workflow:rules`, `resource_group` and runner tooling. A claim about those, or a fix for a symptom that only shows on the platform, needs a hosted run on the same SHA. CI Lint is no exception: it simulates a push or tag creation chain, nothing at runtime.
9. **The gate report names its gaps.** Every run ends with `ran:`, `did not run:` and `green does not cover:` lines (GitLab: `SKIP` and `NOT RUN`). The GitHub residual list is 14 classes. The GitLab list is 21 classes offline-only and 14 with the server layer. Each class is routed to the rule that owns it, not restated here.
10. **Documented gaps (wave 2: no tool closes them).** Lint cannot simulate merge-request pipeline selection: the API refuses a merge-request ref. No layer catches a `default: before_script` inherited into a `run:` job. CodeQL's TOCTOU queries fired on 0 of 4 planted shapes, so TOCTOU and cache poisoning after a PR-target checkout stay reading rules. Every server verdict is as of CE 19.6.3. gitlab.com's `ci_lint_api_require_authentication` value is not measured.

## The ruleset

Scope: the gate's tools, versions, configuration, invocation and report, and the evidence value of local runs. The defect classes the gate misses are owned elsewhere (GHA-FLOW, GHA-UNIT, GL-FLOW, GL-INPUT, GL-SEC, GL-FUNC). This set only names and routes them. The rule that zizmor runs online on every PR and weekly, and fails closed on its exit codes, is **GHA-PIN-09** ([ci-gha-supply-chain.md](ci-gha-supply-chain.md)). GHA-GATE adds only the checks PIN-09 does not make. Never deleting a keyword to please a linter is **GHA-FLOW-27**. GHA-GATE-03 owns the config side of that rule. The defects that the wave-2 detectors find stay with their owners. `action.yml` shape belongs to GHA-UNIT-05, -10 and -11, and image digests to GHA-PIN-04. Artifact poisoning and PR-head checkout belong to GHA-SEC-05..07. On GitLab, YAML 1.1 values belong to GL-FLOW-18, `needs` on a removable job to GL-FLOW-15, and input syntax to GL-INPUT-05..07. `run:` key mixing belongs to GL-FUNC-04. GHA-GATE-15/16 and GL-GATE-13..17 own only detection and the gate's credential.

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
- Rationale: the regular persona missed root `permissions: write-all` and `contents: write` on `push`. On 59 clean twins pedantic reports 119 findings. With the three disables it reports 6 offline and 9 online, and every remaining one is explained ([gha-lint-calibration §5](ci-testing/gha-lint-calibration.md#5-zizmor-version-persona-noise)). The docs call disabling "a measure of last resort", and a finding in a composite action cannot be ignored per line ([configuration](https://docs.zizmor.sh/configuration/)). Auditor stays advisory because its own definition includes "likely false positives". It is still the only persona that reports `secrets-outside-env`, which feeds GHA-TOK-04 ([ci-gha-security.md](ci-gha-security.md)). Wave 2 measured it. Auditor over pedantic adds exactly that one audit. It fired on 3 of 4 clean twins that use a repository secret without an `environment:`. Across 17 of 21 fleet repositories it fired 136 times. A composite finding cannot be ignored per line, so the audit cannot block ([gha-lint-extend §4](ci-testing/gha-lint-extend.md#4-zizmor-auditor-on-the-gha-gate-06-config)). Pedantic is also the only persona that flags a tag-pinned `runs.image: docker://alpine:3.20`. Regular flags only `:latest`, and a `Dockerfile` path is never read ([gha-lint-extend §6](ci-testing/gha-lint-extend.md#6-zizmor-unpinned-images-scope); GHA-PIN-04 owns the digest rule).
- Verify: `git ls-files -z | xargs -0 -r grep -n -E 'zizmor' | grep -v -E -- '--persona[= ]pedantic'` lists only the advisory and install lines (reading heuristic). `git ls-files -z | xargs -0 -r grep -n -E 'persona[= ]auditor'` hits only steps with `continue-on-error: true` or a job outside the required gate (reading heuristic). `git ls-files -z '.github/zizmor.yml' '.github/zizmor.yaml' 'zizmor.yml' 'zizmor.yaml' | xargs -0 -r grep -n -E '^  [a-z-]+:|disable:'` shows `disable` only under the allowed names.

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

**GHA-GATE-10 (MUST).** Add a grep layer over `action.y(a)ml` for what neither tool nor the GHA-GATE-15 schema reads:
- `::set-output` and `::save-state`;
- `runs.using` set to `node12`, `node16` or `node20`.

A composite `run:` step without `shell:` is caught by GHA-GATE-15. Where that layer is absent, the SH-CI-06 cell stands in for it.
- Rationale: actionlint cannot lint action metadata, and actionlint 1.7.12 accepts `node20`. zizmor skips a shell-less composite. Cold agent drafts carried 7 `::set-output` in `action.yml` ([ci-cross-platform.md](ci-cross-platform.md)). The SchemaStore schema enum still lists `node12`, `node16` and `node20`, and the schema accepts `::set-output` inside `run:` text, so it cannot replace these greps ([gha-lint-extend §5](ci-testing/gha-lint-extend.md#5-schema-check-against-github-actionjson)). GHA-UNIT-10 and SH-CI-06 own the defects. This rule owns their detection.
- Verify: `git ls-files -z 'action.yml' 'action.yaml' ':(glob)**/action.yml' ':(glob)**/action.yaml' | xargs -0 -r grep -n -E "::(set-output|save-state)|using:[[:space:]]*['\"]?node(12|16|20)"` prints nothing. Re-run 2026-12-11: hits `node20` and `node16` in root and nested `action.yml`, quiet on `node24` and on a workflow named `z-action.yml`.

**GHA-GATE-11 (MUST).** End every gate run with these lines:
- `ran:` with the tool versions, file counts, config, persona and `online=yes|no`;
- `did not run:` with the absent layers;
- `green does not cover:` with the residual classes.

A run whose log lacks these lines counts as failed. The residual classes and their owners: `if: always()` after a failed `needs` (GHA-FLOW-06); missing `timeout-minutes` (GHA-FLOW-12/28); deploy `cancel-in-progress` (GHA-FLOW-09); release-matrix `fail-fast` (GHA-FLOW-14); float versions and folded `run: >` (GHA-FLOW-24); type-mismatched conditions and YAML 1.1 words (GHA-FLOW-26 and reading); composite `shell:` and Node runtime (GHA-GATE-10, -15); permission choice versus need (GHA-TOK); TOCTOU checkout after an approval gate and cache poisoning after a PR-target checkout (GHA-SEC-05..06, GHA-CACHE-02; never credited to CodeQL); the `FROM` line of a `Dockerfile` named by `runs.image` (reading; GHA-PIN-04 covers only `docker://` images).
- Rationale: in the calibration, 12 of 54 defect classes passed both tools. A green gate with unnamed gaps reads as proof ([gha-lint-calibration §11](ci-testing/gha-lint-calibration.md#11-what-a-green-gate-does-not-prove)). Wave 2 added two classes. CodeQL caught 0 of the 13 classes that both tools miss. Its TOCTOU queries fired on none of 4 planted shapes that meet the documented preconditions. zizmor does not read a `Dockerfile` path ([gha-lint-extend §2, §3, §6](ci-testing/gha-lint-extend.md#3-codeql-on-the-shapes-the-corpus-lacks-new-pairs-fixtures)).
- Verify: the CI log contains `^ran: actionlint`, `^ran: zizmor`, `^did not run:` and `^green does not cover:`.

**GHA-GATE-12 (CONSIDER).** Enable CodeQL with the `actions` language and Scorecard at repository level, on their own schedule (public repositories or GHAS). List them, poutine and octoscan under `did not run:` in the gate. Never add poutine or octoscan to the blocking gate.
- Rationale: wave 2 measured CodeQL CLI 2.27.6 with `codeql/actions-queries` 0.6.41 (`security-extended`). It caught 9 of 59, every one already caught by actionlint or zizmor, with 0 twin false positives. Run locally it costs 20 to 25 s and about 770 MB, against 0.014 s for actionlint. So it stays CONSIDER and stays out of the local gate. Its single unique catch is GHA-GATE-16. `secrets-in-artifacts` and the TOCTOU queries did not fire on planted shapes ([gha-lint-extend §1-§3](ci-testing/gha-lint-extend.md#2-codeql-on-the-59-pair-corpus)). Hosted default setup was not measured. poutine caught 9 of 59 and octoscan 19 of 59, with no class that the pair missed. octoscan added 8 twin false positives and rejects valid YAML anchors ([gha-lint-calibration §8, §9](ci-testing/gha-lint-calibration.md#8-poutine-and-octoscan)).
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

**GHA-GATE-15 (MUST, wave 2).** Validate every `action.y(a)ml` in the gate with `check-jsonschema --schemafile <vendored github-action.json>`. Use check-jsonschema 0.40.0, pinned under GHA-GATE-02's terms.
- Vendor the SchemaStore schema in the repository. Record its blob hash in a header comment or a sidecar file. Never pass an `http(s)://` URL to `--schemafile`.
- Refresh the copy only at a pin bump, and re-run the planted pairs when you do.
- When the schema rejects a key that GitHub documents, patch the vendored copy and record why. Never delete the key (GHA-FLOW-27).
- Rationale: as of 2026-12 the schema (blob `659b89cf`) caught 4 classes in 0.28 s that actionlint never reads and zizmor passes in silence. They are a composite output without `value`, composite `pre:`/`post:`/`pre-if:`/`post-if:`, a misspelt key (`deprecation-message` for `deprecationMessage`) and a shell-less composite `run:`. Their clean twins gave 0 failures. A schema fetched at gate time changes verdicts without a diff, like an unpinned tool ([gha-lint-extend §5](ci-testing/gha-lint-extend.md#5-schema-check-against-github-actionjson)). The detected defects belong to GHA-UNIT-05, GHA-UNIT-11 and SH-CI-06.
- Verify: `git ls-files -z -- '.github/*' '*askfile*.y*ml' 'Makefile' '*.sh' | xargs -0 -r grep -n -E 'check-jsonschema[^|;]*--schemafile[^|;]*github-action'` is non-empty. `git ls-files -z | xargs -0 -r grep -n -E 'check-jsonschema[^|;]*--schemafile +https?://'` prints nothing. Re-run 2026-12-11: the first grep hits both the URL form and the vendored form. The second hits only the URL form.

**GHA-GATE-16 (SHOULD, wave 2).** Enable CodeQL `actions` at repository level when a `workflow_run` workflow downloads an artifact. The download can be `actions/download-artifact`, `gh run download` or github-script `downloadArtifact`. List CodeQL under `did not run:` in the local gate.
- Rationale: CodeQL is the only measured tool that flags artifact poisoning. A `workflow_run` workflow downloaded an artifact and ran a file from it. CodeQL reported `actions/artifact-poisoning/critical` with no twin false positive. actionlint was silent. zizmor reported only generic `dangerous-triggers`, on the twin too ([gha-lint-extend §3](ci-testing/gha-lint-extend.md#3-codeql-on-the-shapes-the-corpus-lacks-new-pairs-fixtures)). SHOULD, not MUST: one planted shape, and hosted default setup was not measured. Whether the query models `gh run download` is not measured either. GHA-SEC-07 owns the defect.
- Verify: `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -l --null -E 'workflow_run' | xargs -0 -r grep -l -E 'download-artifact|gh run download|downloadArtifact'` lists the files in scope. When it is non-empty, `gh api repos/OWNER/REPO/code-scanning/default-setup --jq .languages` contains `actions`, or a workflow passes `languages: actions` to `github/codeql-action/init`. Re-run 2026-12-11: it lists a `workflow_run` file with `gh run download` and is quiet on a `push` file with `download-artifact`.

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
- Rationale: combined with `--list`, it silently passes a `needs` on a job that `rules` removed. On a `needs` cycle it never returns (killed after 15 s, rc 137) ([gl-lint-calibration §6](ci-testing/gl-lint-calibration.md#6-gitlab-ci-local)). On the server, only the dry run catches the removed-job case; static lint answers `valid:true`. So this invocation is the only offline detector for GL-FLOW-15 ([gl-lint-live §4](ci-testing/gl-lint-live.md#4-what-simulation-does-and-does-not-simulate)).
- Verify: `git ls-files -z | xargs -0 -r grep -n -E 'validate-dependency-chain'` shows `timeout -s KILL` and `</dev/null` on the same line, and no `--list`.

**GL-GATE-05 (MUST).** Each layer exits 0 when clean, 1 on failure, and 3 when clean but a layer was skipped. Each skipped layer prints `SKIP <tool>: <reason>`. Without a lint token, the server layer prints `SKIP gitlab-ci-lint: no GL_LINT_TOKEN` and exits 3. The gate then also prints `NOT RUN (needs a GitLab token): <classes>`, naming the server-only classes. As of 2026-12 these are `only` with `rules`, `trigger` with `script`, an undeclared consumer input, `run:` with job-level `script`, a non-duration `expire_in`, and `needs` on a rule-removed job (dry run). A job may tolerate exit 3 only through `allow_failure: exit_codes: 3`, never through `allow_failure: true`.
- Rationale: 21 of 45 classes have no offline detector (17 silent, 4 skipped). A silent skip weakens the gate invisibly ([gl-lint-calibration §12, §13](ci-testing/gl-lint-calibration.md#13-defect-classes-only-a-reading-rule-catches)). The server alone catches c11, p01, p12, p25 and p27. Only its dry run catches p05 ([gl-lint-live §7](ci-testing/gl-lint-live.md#7-the-server-column-of-the-calibration-matrix)).
- Verify: in the gate script, every `skip=1` follows an `echo "SKIP`. With no token, `grep -c 'NOT RUN' gate.log` is 1 and `grep -c 'SKIP gitlab-ci-lint' gate.log` is 1. `git ls-files -z '.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r grep -n -E 'allow_failure:[[:space:]]*true'` shows no gate job.

**GL-GATE-06 (MUST).** In a pipeline with a `run:` job, skip gitlab-ci-local and print a `SKIP` line. Review that job against GL-FUNC. Never add `script:` to a `run:` job to satisfy `job must have script specified`.
- Rationale: gitlab-ci-local 4.78.0 fails every valid `run:` job. The schema accepts the deprecated `step:` as readily as `func:`. Adding `script:` to "fix" the error violates GL-FUNC-04 ([gl-lint-calibration §6](ci-testing/gl-lint-calibration.md#6-gitlab-ci-local)). The server layer is the machine check for `run:` jobs. CE 19.6.3 rejects a job-level `script`, `before_script` or `after_script` next to `run:`. It accepts an inherited `default: before_script`, the deprecated `step:` key and a Git `func:` reference, all with an empty `warnings` array. Those three stay reading items ([gl-lint-live §6 Q10](ci-testing/gl-lint-live.md#6-verdicts-on-every-queued-question)).
- Verify: if `git ls-files -z '.gitlab-ci.yml' '.gitlab-ci.yaml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r grep -l -E '^  run:'` lists files, the gate log has `SKIP gitlab-ci-local`, and no job holds both `run:` and `script:` (reading heuristic). The scope and the job-level indent keep GitHub step `run:` keys out. Re-run 2026-12-11: quiet on a repository with a GitHub `run:` step and a GitLab `script:` job; hits a GitLab job with `run:`. A pipeline indented with 4 spaces needs `^    run:`.

**GL-GATE-07 (MUST).** Use `gitlab-ci-local --skip-input-validation` only in the guarded branch that runs after a printed `SKIP` for array-index or function interpolation.
- Rationale: that flag removes the only local check of input type, `options` and `regex`, which caught 9 of the 13 component cases ([gl-lint-calibration §11](ci-testing/gl-lint-calibration.md#11-does-any-local-tool-validate-specinputs)).
- Verify: `git ls-files -z | xargs -0 -r grep -n -e '--skip-input-validation'` hits only that branch.

**GL-GATE-08 (MUST).** Never gate a GitLab pipeline on Checkov or KICS. A Checkov finding is advisory, and the reviewer checks it against GL-FLOW-03. Do not run KICS on GitLab CI files.
- Rationale: in Checkov 3.4.14, CKV_GITLABCI_3 returns PASSED unconditionally, CKV_GITLABCI_1 flags the documented `JOB-TOKEN` curl call, and the three checks together gave 1 real catch and 3 false positives. KICS has no GitLab queries. Its GitHub Action was compromised on 2026-03-23 ([Wiz](https://wiz.io/blog/teampcp-attack-kics-github-action)), and its Docker tags were overwritten on 2026-04-22 ([Docker](https://www.docker.com/blog/trivy-kics-and-the-shape-of-supply-chain-attacks-so-far-in-2026/); [gl-lint-calibration §8, §9](ci-testing/gl-lint-calibration.md#8-checkov)).
- Verify: `git ls-files -z '.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r grep -n -i -E 'checkov|kics'` shows no blocking job.

**GL-GATE-09 (MUST when a lint token is provisioned; otherwise GL-GATE-05's `SKIP`, exit 3).** Run the server layer as two `GET /projects/:id/ci/lint` calls, each with `include_merged_yaml=true`:
- static: `content_ref=<commit under test>`;
- dry run: `dry_run=true&dry_run_ref=<branch under test>&include_jobs=true`. Never omit `dry_run_ref`, which defaults to the default branch.

Fail the job on `valid:false` or on any HTTP error (`curl --fail-with-body`). Prove merge-request and schedule selection with the GL-FLOW-19 context matrix, because a dry run simulates only a push to the given ref. GL-GATE-13 owns the token. GL-GATE-14 limits glab. GL-GATE-15 covers which refs the dry run uses.
- Rationale: measured on a live CE 19.6.3 (wave 2), the static call caught 24 of 45 classes with 0 false positives. The dry run caught 25: it adds `needs` on a rule-removed job and costs 3 merge-request-only twins. Five of the server's catches have no offline detector: c11, p01, p12, p25 and p27 ([gl-lint-live §4, §7, §9](ci-testing/gl-lint-live.md#9-the-server-layer-script)). In a component project, `@$CI_COMMIT_SHA` resolves against the ref passed. A POST without a ref resolves it against the default branch and reports "content not found". The docs say the simulation "runs as a Git `push` event on the default branch" ([CI Lint](https://docs.gitlab.com/ci/yaml/lint/); [lint API](https://docs.gitlab.com/api/lint/)). Severity was SHOULD while the layer was unmeasured. It is MUST now that it has run end to end. gitlab.com 19.7 was not measured.
- Verify: `for p in 'content_ref=' 'dry_run_ref='; do git ls-files -z '.gitlab-ci.yml' '.gitlab-ci.yaml' ':(glob).gitlab/ci/**/*.yml' '*.sh' | xargs -0 -r grep -l -e "ci/lint?[^\"' ]*$p" | grep -q . || echo "missing $p"; done` prints nothing where a token is provisioned. Re-run 2026-12-11: it prints `missing dry_run_ref=` for a static-only call and stays quiet with both legs.

**GL-GATE-10 (SHOULD).** When a change touches `include`, `extends`, `default:` or an array key (`script`, `rules`, `needs`), read the merged result of each affected job. Use the `gitlab-ci-local --preview` output, or the server's `merged_yaml` when GL-GATE-09 runs.
- Rationale: the merged result is where these defects show. It shows an overriding job's `script` replacing the included array, a global `default: image` leaking into a component job, and an array input turned into the literal string `["a","b"]` (p04, c06, c13 passed every tool) ([gl-lint-calibration §6](ci-testing/gl-lint-calibration.md#6-gitlab-ci-local)). Every server leg passed them as well. `merged_yaml` shows the same collisions, so `--preview` is no longer the only merged view ([gl-lint-live §8](ci-testing/gl-lint-live.md#8-merged_yaml-is-the-oracle-for-what-lint-accepts-silently)).
- Verify: reading heuristic. The review cites the merged job for every job defined across more than one file.

**GL-GATE-11 (MUST).** Never claim that gitlab-ci-local verified any of these: `workflow:rules` suppression, `resource_group`, `timeout`, `id_tokens`, `CI_JOB_TOKEN` scope, protected-ref behaviour, masking, or rejection of an undeclared input. Never claim that CI Lint verified any of these: merge-request pipeline selection, `workflow:rules` on a merge-request event, `resource_group`, `timeout` enforcement, `id_tokens` content, `CI_JOB_TOKEN` scope, or a `default:` keyword reaching a `run:` job. A CI Lint result covers the creation chain for the push or tag ref it simulated, and its claim names that ref. A claim about any item above, and the fix for a symptom that shows only on the platform, cites a hosted pipeline id. The order to reproduce is: CI Lint, then gitlab-ci-local, then a retry with debug tracing (GL-SEC-09 limits it to private logs), then a scratch project or MR.
- Rationale: gitlab-ci-local applies only `workflow:rules:variables` ([parser.ts:136-150](https://github.com/firecow/gitlab-ci-local/blob/ee59143a698245ac96614579ddafd8c96da9c618/src/parser.ts#L136-L150)). It hard-codes `CI_COMMIT_REF_PROTECTED=false`, leaves `CI_JOB_TOKEN` empty, and let `timeout: 1m` pass a 75 s sleep. On a branch that no workflow rule admits, it still listed 15 jobs ([ci-local-execution §5, §7](ci-testing/ci-local-execution.md#5-gitlab-ci-local-measured-fidelity-table)). CI Lint refused a merge-request ref ("You do not have sufficient permission to run a pipeline on 'refs/merge-requests/1/head'"). It accepted `default: before_script` beside a `run:` job ([gl-lint-live §4, §6](ci-testing/gl-lint-live.md#4-what-simulation-does-and-does-not-simulate)).
- Verify: reading heuristic. Every such claim cites a pipeline id for the matching branch or source. Every "CI Lint passed" names the ref type it simulated.

**GL-GATE-12 (MUST).** Prepare every gitlab-ci-local run in four ways:
- test `rules:` with an unnamed `--list` plus `--variable`; never by naming the job (`--ignore-predefined-vars` only silences the warning for an overridden predefined variable, it changes no result);
- `git add` every fixture and template before the run;
- for a component self-test, set `origin` to the component's project path and include `@$CI_COMMIT_SHA`;
- pass `--fetch-includes` when a remote include may have changed.
- Rationale: naming a job runs it despite `when: never` (measured with `mr_only`). Untracked files are not synced into isolated jobs. The local component resolves only when the remote path matches ([parser-includes.ts:276-283](https://github.com/firecow/gitlab-ci-local/blob/ee59143a698245ac96614579ddafd8c96da9c618/src/parser-includes.ts#L276-L283)). Remote includes are cached after the first fetch ([README](https://github.com/firecow/gitlab-ci-local/blob/master/README.md)).
- Verify: every gitlab-ci-local command line used for a rule test contains `--list`. `git status --porcelain | grep '^??'` is empty for template and include paths. `git remote get-url origin` ends in the component path.

**GL-GATE-13 (MUST, wave 2).** Call the lint API with a project access token, role Developer, scope `read_api`, sent as a `PRIVATE-TOKEN` header on every call:
- never `CI_JOB_TOKEN`, in any header or query form;
- never an `api`-scope token in a lint job;
- never count a 200 as a pass when the request carried no `PRIVATE-TOKEN`.

Store the token as a masked CI/CD variable only where the gate runs on trusted pipelines.
- Rationale: these results were measured on CE 19.6.3 ([gl-lint-live §3](ci-testing/gl-lint-live.md#3-tokens-roles-and-ci_job_token-measured)):
  - `read_api` with Developer reaches both GET legs.
  - Reporter gets `valid:false` "Insufficient permissions to create a new pipeline" on the dry run.
  - `read_repository` and Guest get 403.
  - `api` is needed only for POST and glab, and it is write-capable.
  - A real `CI_JOB_TOKEN` was ignored in every form: 404 on a private project, 401 with `ci_lint_api_require_authentication` on, and 403 on POST.
  - On a public project with that setting off, the job-token request got 200. So did a request with no token at all.

  This settles the POST half that GL-GATE-09 left untested.
- Verify: `git ls-files -z | xargs -0 -r grep -n -E 'ci/lint' | grep -E 'CI_JOB_TOKEN|JOB-TOKEN|job_token'` prints nothing. `git ls-files -z | xargs -0 -r grep -n -E 'curl[^|;]*ci/lint' | grep -v 'PRIVATE-TOKEN'` prints nothing, but read a header set on another line. Re-run 2026-12-11: both greps are red on a `JOB-TOKEN` call and a header-less call, and quiet on the `PRIVATE-TOKEN` form. The token's scopes can be read with `curl -s -H "PRIVATE-TOKEN: $GL_LINT_TOKEN" "$CI_API_V4_URL/personal_access_tokens/self" | jq -c .scopes`, which should print `["read_api"]`. The dive did not run that call.

**GL-GATE-14 (MUST, wave 2).** Use `glab ci lint` only at a developer's desk, never in the gate job. Always pass `--dry-run --ref <branch>`. Read its message before treating exit 1 as a YAML defect.
- Rationale: glab 1.138.0 always POSTs, so it needs an `api` token, which GL-GATE-13 forbids in a lint job. It exits 0 or 1 only. Invalid YAML, 401, 403, 404, a missing file and an unreachable host all exit 1. It ignores `--ref` without `--dry-run` and still exits 0. Without `--dry-run --ref` it failed every `@$CI_COMMIT_SHA` component include, 13 of 13 with good twins included, because it resolves them on the default branch. `--include-jobs` prints no job list ([gl-lint-live §5](ci-testing/gl-lint-live.md#5-glab-ci-lint-behaviour-and-exit-codes); [lint.go](https://gitlab.com/gitlab-org/cli/-/raw/v1.138.0/internal/commands/ci/lint/lint.go)).
- Verify: `git ls-files -z | xargs -0 -r grep -n -E 'glab +ci +lint' | grep -v -e '--dry-run'` prints nothing. `git ls-files -z '.gitlab-ci.yml' '.gitlab-ci.yaml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r grep -n -E 'glab +ci +lint'` prints nothing. Re-run 2026-12-11: both are red on `glab ci lint --ref main` in `.gitlab-ci.yml`, and quiet without it.

**GL-GATE-15 (SHOULD, wave 2).** Choose the dry-run refs by what the pipeline runs on:
- add a second dry run with `dry_run_ref=<tag>` when any `rules` reads `$CI_COMMIT_TAG`;
- for a pipeline that runs only on merge requests by design, print the dry run's "The pipeline did not run" and "would have been empty" errors as `NOTE`, and rely on the static leg. Gate this exemption on a named variable, never on a blanket `|| true`.
- Rationale: a tag ref selects the tag pipeline. p05 flips from invalid on the branch to valid on the tag. The merge-request-only twins p01, p03 and p20 all tripped the empty-pipeline error. That error is a correct push simulation, not a defect ([gl-lint-live §4](ci-testing/gl-lint-live.md#4-what-simulation-does-and-does-not-simulate)). The exemption was not coded in the measured script, so this rule is SHOULD.
- Verify: when `git ls-files -z '.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r grep -l 'CI_COMMIT_TAG'` is non-empty, the gate holds a second `dry_run_ref=` leg. Reading heuristic: `grep -n 'would have been empty'` in the gate script finds the named exemption.

**GL-GATE-16 (MUST, wave 2).** On the static leg, fail when `merged_yaml` contains `$[[` (`jq -r .merged_yaml | grep -F '$[['`).
- Rationale: CE 19.6.3 lints `default: $[[ component.version ]]` in a `spec:inputs` default as valid. The literal reaches the job (`echo $[[ component.version ]]`), and `merged_yaml` is the only place it shows. The check flagged all three planted leaks ([gl-lint-live §6 Q4, §8](ci-testing/gl-lint-live.md#8-merged_yaml-is-the-oracle-for-what-lint-accepts-silently)). GL-INPUT-06 owns the defect.
- Verify: `git ls-files -z '*.sh' '.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r grep -n -F '$[['` hits the gate's check line, and the same files contain `include_merged_yaml=true`.

**GL-GATE-17 (SHOULD, wave 2).** On the static leg, flag every `variables:` value in `merged_yaml` that is unquoted and reads as a number, a boolean or null. Quote a value that is meant to be a number as well.
- Rationale: the server loads YAML 1.1 and answers `valid:true` while it turns `0755` into 493, `yes` into true, `3.10` into 3.1, `1:30` into 5400, `0x1F` into 31, `1_000` into 1000 and `~` into nil. Psych quotes real strings that look like numbers, so an unquoted scalar in `merged_yaml` was coerced. The 12-line check flagged 10 of 10 wrong fixtures and 0 of 10 twins ([gl-lint-live §8](ci-testing/gl-lint-live.md#8-merged_yaml-is-the-oracle-for-what-lint-accepts-silently), `scratch/gl-lint-live/varcheck.py`). It also sees included files that offline yamllint never reads. SHOULD, not MUST, for three reasons. The measured check reads only top-level `variables:`. It also flags an intended `RETRIES: 3`, which GL-FLOW-18 does not forbid. Its noise on real trees is not measured. GL-FLOW-18 owns the defect.
- Verify: reading heuristic. The gate pipes `.merged_yaml` into a check that matches an unquoted value with `^(|true|false|null|~|[-+]?[0-9][0-9_.:xXa-fA-FeE+-]*)$` under `variables:`.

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
| glab | 1.138.0; `ci lint` always POSTs (needs `api`); exit 0 valid, 1 everything else; `--ref` without `--dry-run` ignored; `--include-jobs` prints nothing | https://gitlab.com/api/v4/projects/gitlab-org%2Fcli/releases, https://gitlab.com/gitlab-org/cli/-/raw/v1.138.0/internal/commands/ci/lint/lint.go | 2026-12-09 |
| GitLab lint API auth setting | `ci_lint_api_require_authentication` introduced in 19.6; `false` on a fresh CE 19.6.3; gitlab.com value not measured | https://docs.gitlab.com/api/lint/ | 2026-12-11 |
| GitLab lint API tokens (CE 19.6.3, measured) | GET static and dry run: Developer `read_api`; POST: `api`; Reporter dry run `valid:false`; `CI_JOB_TOKEN` ignored on GET and POST (private 404, setting on 401, POST 403, public with setting off 200 as anonymous) | https://docs.gitlab.com/api/lint/ (docs: job token 401); measurement in ci-testing/gl-lint-live.md §3 | 2026-12-11 |
| GitLab server measured | CE 19.6.3 (`sha256:e77539eb…a1bc1e`), runner v19.6.2; gitlab.com 19.7 not measured | https://docs.gitlab.com/ci/yaml/lint/ | 2026-12-11 |
| `include_merged_yaml` | works on GET and POST; absent from both parameter tables, shown only in an example URL | https://docs.gitlab.com/api/lint/ | 2026-12-11 |
| `component.*` in an input default | lints clean on 19.6.3; the literal reaches `merged_yaml` (ci-gitlab-components.md records work item 601160 as closed by design) | https://gitlab.com/gitlab-org/gitlab/-/work_items/601160 | 2026-12-11 |
| CodeQL for Actions | CLI 2.27.6, `codeql/actions-queries` 0.6.41 (26 queries); 9 of 59 corpus catches, 0 unique; artifact poisoning unique on a new pair; TOCTOU 0 of 4 | https://github.com/github/codeql-cli-binaries/releases, https://codeql.github.com/codeql-query-help/actions/ | 2026-11-24 |
| SchemaStore `github-action.json` | blob `659b89cf`, 31027 bytes; `runs.using` enum `node12`, `node16`, `node20`, `node24` (GitHub docs list `node20`, `node24`) | https://github.com/SchemaStore/schemastore/blob/master/src/schemas/json/github-action.json | fetched 2026-12-11 |
| zizmor `secrets-outside-env` | auditor persona only, since 1.24.0 | https://docs.zizmor.sh/audits/ | 2026-12 |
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
| GHA-GATE-06 | **violated** | No `--persona` flag, so zizmor runs as regular (`:118`, `:124`). `www-setup/zizmor.yml:3` states "regular persona, medium floor (SH-CI-21)". Wave 2: an auditor run (offline, no config) gives 136 `secrets-outside-env` hits in 17 of 21 repositories (`e2e-mirror` 46, `ocx` 20, `ocx-mirror` 13). That backs keeping auditor advisory ([gha-lint-extend §4](ci-testing/gha-lint-extend.md#4-zizmor-auditor-on-the-gha-gate-06-config)) |
| GHA-GATE-07 | **violated** (SHOULD) | `conventions/.github/zizmor.yml:11-14` disables `self-repository` globally. Its reason is a local deploy contract, not a GHA-UNIT-09 exception. The fleet has 109 `./` references and 0 `$/` ([ci-gha-reuse.md](ci-gha-reuse.md)) |
| GHA-GATE-08 | **violated** | The task runs `--no-online-audits` (`:118`, `:124`), with no token assertion and no `failed to validate` check. An online run found 2 critical-advisory hits and 47 comment/SHA mismatches that CI cannot see ([fleet-github-posture.md:28](ci-audit/fleet-github-posture.md)) |
| GHA-GATE-09 | **violated** | The `# Generated by ocx-mirror` marker skips 904 of 1,390 workflow files (65 %) (`:115`, `:121`; [fleet-github-posture.md:169,213](ci-audit/fleet-github-posture.md)). `conventions/fleet.toml:217` excludes `release.yml` from zizmor by file (`zizmor_ignore`). The drift guard (`verify-generated.yml`) proves that a file matches its template, not that the template is safe |
| GHA-GATE-10, -11 | new commitment | There is no `action.yml` grep layer and no `ran:` or `did not run:` lines. 16 of 17 fleet actions are composite ([fleet-github-shape.md](ci-audit/fleet-github-shape.md)) |
| GHA-GATE-12 | not measured | The audits did not check whether CodeQL `actions` or Scorecard are enabled. A local wave-2 run (`security-and-quality`) found 0 alerts on `conventions`. It found 3 untriaged `actions/untrusted-checkout/medium` alerts: `ocx` `deep-repo.yml:212,275` and `grimoire` `verify-deep.yml:454`. The owner should triage them against GHA-SEC-05/06 ([gha-lint-extend §3](ci-testing/gha-lint-extend.md#3-codeql-on-the-shapes-the-corpus-lacks-new-pairs-fixtures)) |
| GHA-GATE-15 | new commitment | `workflows:lint` has no `action.yml` schema layer. 16 of 17 fleet actions are composite, which is the shape the schema checks ([fleet-github-shape.md](ci-audit/fleet-github-shape.md)) |
| GHA-GATE-16 | applies to 1 file; CodeQL status not measured | The GHA-GATE-16 grep over 21 fleet repositories (run 2026-12-11) found 5 `workflow_run` files. One of them downloads an artifact: `ocx-sh/website/.github/workflows/lighthouse-comment.yml:7,80` (`gh run download`). Its comments say the artifact is read only as text. Whether CodeQL models `gh run download` is not measured |
| GHA-GATE-13, -14 | new commitment | No fleet act usage is recorded. Act cannot confirm the two features the fleet sets most: `concurrency` (122 of 201 core workflows) and `timeout-minutes` (absent on 409 of 522 core jobs) ([ci-local-execution §3](ci-testing/ci-local-execution.md#3-act-measured-fidelity-table)) |
| GL-GATE-01..17 | not applicable to the fleet | The fleet has no GitLab surface. On the exemplars, the final GL-GATE exits 0 on markdownlint, ruby, secret-detection and tbc-python, and exits 3 with 3 `SKIP` lines on opentofu (two-document pipelines, array-index inputs) ([gl-lint-calibration §10](ci-testing/gl-lint-calibration.md#10-exemplar-noise)) |
| Catalog SH-CI-21 | **contradicts** GHA-GATE-06/08 | `skills/shell-quality-reference/ci.md:115` prescribes the regular persona at `--min-severity medium` and `--offline` when no token is set. The map already proposes its supersession ([ci-topic-map.md:414](ci-topic-map.md)) |

## AI-agent failure modes

Ranked by how often they bite, grouped by mechanism. Wave 2 added no new failure class. Every wave-2 mistake below is a new instance of one of the six mechanisms. Class 6 is widened from exposure to exposure or over-grant, because handing a lint job a write-capable token has the same mechanism.

1. **The stale linter treated as the authority on syntax.** Seen as: deleting `cache-mode`, `queue`, `ubuntu-26.04` or `$/` after an actionlint error; "fixing" `syntax-check` noise in an `action.yml`; adding `script:` to a `run:` job; reading check-jsonschema errors on a template as real. Wave 2 adds a GitLab dry-run error ("would have been empty") on a merge-request-only pipeline read as a defect, with `rules:` edited until it passes. It also adds deleting a documented `action.yml` key that a stale vendored schema rejects. It bites most: 85 % of unconfigured exemplar findings are staleness. **Check:** the diff of a lint-fix commit removes no documented key (GHA-FLOW-27, GHA-GATE-15). Run actionlint only on workflows (GHA-GATE-05). Never run check-jsonschema on templates (GL-GATE-03). Skip `run:` jobs (GL-GATE-06). Apply the named merge-request-only exemption (GL-GATE-15).
2. **Silencing the gate instead of fixing it.** Seen as: a catch-all `ignore: '.*'`; `--no-online-audits` or `--offline` "to avoid the token"; disabling a security audit; a generated-file marker skip; `--skip-input-validation`; `allow_failure: true`. Wave 2 adds `|| true` on the dry-run leg. **Check:** the GHA-PIN-09 evasion grep, plus the GHA-GATE-03, -06, -09 and GL-GATE-05, -07, -15 greps.
3. **Treating a green result as proof.** Seen as: quoting regular zizmor as full coverage; a green actionlint with no shellcheck installed; act exiting 0 after running zero jobs; a clean Checkov run read as "safe"; `gitlab-ci-local --list` exit 0 read as "needs are valid". Wave 2 adds four instances:
   - a `CI_JOB_TOKEN` lint call that got 200 as an anonymous request;
   - `glab ci lint` exit 0 read as "the pipeline works";
   - zizmor's silence on an `action.yml` read as a pass;
   - CodeQL cited as TOCTOU coverage or as a superset of zizmor.

   **Check:** the `ran:`, `did not run:` and `green does not cover:` lines (GHA-GATE-11), `SKIP` and `NOT RUN` (GL-GATE-05), a count of the job lines (GHA-GATE-14), the separate dependency-chain run (GL-GATE-04), the `PRIVATE-TOKEN` grep (GL-GATE-13) and the schema layer (GHA-GATE-15).
4. **Overclaiming from a local run.** Seen as: "verified timeouts, concurrency or permissions with act"; testing a GitLab rule by naming the job; a PR-only `if:` reported as passing under `act push` with no payload; `workflow:rules` "blocked" or "allowed" in a local list. Wave 2 adds "CI Lint passed" stated as proof of merge-request selection or `default:` inheritance. **Check:** GHA-GATE-13 and GL-GATE-11 (a hosted run id, and the ref type CI Lint simulated), GHA-GATE-14 (`-e` payload) and GL-GATE-12 (`--list` plus `--variable`).
5. **Invented or remembered flags, keys and versions.** Seen as: `actionlint --strict`, `zizmor --severity high`, `zizmor --format sarif --exit-code`, `glab ci lint --file`, `act --env-file`; zizmor pinned at 1.30.1 or `1.2x` from memory; `regex: /^v\d+$/`. Wave 2 adds:
   - `glab ci lint --ref` without `--dry-run`, which is silently ignored;
   - `required: true` in `spec:inputs`, a GitHub habit that the server rejects;
   - `deprecation-message` for `deprecationMessage`;
   - composite `post:` and outputs with no `value`.

   **Check:** run `--help` before using a flag. Compare pins against the dated facts table. The GL-INPUT-05 grep catches slash-wrapped regexes. The GL-GATE-14 grep and the server and schema layers (GL-GATE-09, GHA-GATE-15) catch the rest.
6. **Credential exposure or over-grant through gate and local tooling.** Seen as: act running with the developer's `gh` token; `CI_DEBUG_TRACE` or `ACTIONS_STEP_DEBUG` committed to config. Wave 2 adds an `api`-scope token handed to a lint job "because glab needs it". **Check:** a token-length probe under act (GHA-GATE-14). `git ls-files -z | xargs -0 -r grep -n -E 'CI_DEBUG_TRACE: *.?true|ACTIONS_STEP_DEBUG: *.?true'` prints nothing (GL-SEC-09). The token's scopes read `["read_api"]` (GL-GATE-13).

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
  - add the `action.yml` schema layer (GHA-GATE-15) to `workflows:lint`;
  - either justify the global `self-repository` disable in conventions as a GHA-UNIT-09 exception, or remove it.
- **actionlint exit plan.** If upstream stays silent, which trigger moves the gate to a fork? Candidates: 12 months without a release, or a fork that passes a provenance, licence and second-maintainer check. Forks to assess: `kjanat/actionlint` (drop-in) and `jdx/jactionlint` (adds security checks).
- **GitLab server layer token.** Should adopters be told to provision a Developer `read_api` project access token for the lint job (GL-GATE-13)? The token would sit in a CI/CD variable that the merge-request pipelines of project members can read. The alternative is to accept `SKIP gitlab-ci-lint` (exit 3) as the norm. The scope question is settled: `api` is never needed. Only the provisioning decision remains.
- **Fleet CodeQL triage.** The 3 untriaged `untrusted-checkout/medium` alerts (`ocx` `deep-repo.yml:212,275`, `grimoire` `verify-deep.yml:454`) are findings for the owner. Are they real GHA-SEC-05/06 violations or gated checkouts?

### Deserves another research round

- **gha-lint-stack, online audits:** zizmor online with a fork-PR `github.token` and on private repositories. Rate limits, and whether the token can read private action repos.
- **gha-lint-stack, CodeQL residuals:** does an upstream fixture from `github/codeql` `actions/ql/test` make the TOCTOU and cache-poisoning queries fire? Does hosted default setup match the local SARIF? Does `artifact-poisoning` model `gh run download` and github-script `downloadArtifact`? The answers decide whether GHA-GATE-16 widens or rises to MUST.
- **gha-generated-workflows** (deferred "next" in the map): what generator test renders every template and gates the output, and how does it coexist with a drift guard?
- **ci-local-execution, act residuals:** whether a dummy `-s GITHUB_TOKEN` suppresses injection (source-inferred, not measured); cache scoping by branch; service hostnames for a job running in `container:`; the hosted side of composite `required: true` (scout conflict 14).
- **gl-component schema:** can a component-body schema that tolerates `$[[ ]]` turn the 17-of-33 noise into signal? c04, c06 and c13 still pass every offline and server layer.
- **gl-lint-live residuals:** gitlab.com's value of `ci_lint_api_require_authentication`. One anonymous `curl -s -o /dev/null -w '%{http_code}'` against a public project's lint endpoint answers it (200 or 401). Also, the noise of the GL-GATE-17 variables check on real trees, extended to job-level `variables:`.

### Handoffs (wave 2; the owning consolidation makes the edit)

- **GHA-UNIT-05, GHA-UNIT-11** ([ci-gha-reuse.md](ci-gha-reuse.md)): their `value` and `pre`/`post` greps can point to GHA-GATE-15, which catches both ([gha-lint-extend §7](ci-testing/gha-lint-extend.md#7-decisions)).
- **GL-INPUT-05, -06, -07** ([ci-gitlab-components.md](ci-gitlab-components.md)): RE2 lookahead is rejected, and an empty default that matches the regex is legal. GL-INPUT-06's detector is the GL-GATE-16 `merged_yaml` grep. `== true` is accepted and evaluates correctly, so GL-INPUT-07 is style only ([gl-lint-live §6 Q2-Q4](ci-testing/gl-lint-live.md#6-verdicts-on-every-queued-question)).
- **GL-FLOW-15, GL-FLOW-18** ([ci-gitlab-pipelines.md](ci-gitlab-pipelines.md)): GL-FLOW-15's detector is the server dry run or GL-GATE-04, never static lint. GL-FLOW-18 can name GL-GATE-17 as its server check.
- **GL-FUNC-04** ([ci-gitlab-functions.md](ci-gitlab-functions.md)) already records the job-level-only rejection and the silent `default:` inheritance.

## Sub-artifacts

- [ci-testing/gha-lint-calibration.md](ci-testing/gha-lint-calibration.md): actionlint and zizmor (plus poutine, octoscan, CodeQL, Scorecard) on a 59-pair planted corpus, exemplar noise, the staleness shim, persona and online decisions, and the gate commands and report wording.
- [ci-testing/gl-lint-calibration.md](ci-testing/gl-lint-calibration.md): yamllint, check-jsonschema, gitlab-ci-local, Checkov, KICS and the token-gated server layer on a 46-case corpus and 5 exemplars, plus the GL-GATE script and the 21 reading-only classes.
- [ci-testing/ci-local-execution.md](ci-testing/ci-local-execution.md): the measured fidelity of act 0.2.99 and gitlab-ci-local 4.78.0 against 35 features, the traps that look like success, the local-versus-hosted claim table, and the `ci-diagnose` reproduction ladder.
- [ci-testing/gl-lint-live.md](ci-testing/gl-lint-live.md) (wave 2): CI Lint on a live GitLab CE 19.6.3. It covers 1440 calls over 240 fixture sides, the token and `CI_JOB_TOKEN` matrix, glab exit codes, the server column of the 45-case matrix, `merged_yaml` as an oracle, the server-layer script and conflicts 23 to 25.
- [ci-testing/gha-lint-extend.md](ci-testing/gha-lint-extend.md) (wave 2): CodeQL `actions` 0.6.41 on the 59-pair corpus plus new artifact-poisoning and TOCTOU pairs. It also covers zizmor auditor noise, the SchemaStore `action.yml` schema check and the scope of `unpinned-images`.
- [ci-testing/refute-facts.md](ci-testing/refute-facts.md), [ci-testing/refute-checks.md](ci-testing/refute-checks.md): the wave-1 refutation passes (FACT and CHECK lenses).
- [ci-testing/scratch/](ci-testing/scratch/): fixtures, generators, raw tool output, the matrices, `gl-gate.sh`, `gl-lint-live/gl-gate-server.sh`, `gl-lint-live/varcheck.py`, CodeQL SARIF, and the act and gitlab-ci-local run scripts.

## Key sources

1. https://github.com/rhysd/actionlint/releases: actionlint release state (1.7.12, 2026-03-30).
2. https://github.com/rhysd/actionlint/blob/main/docs/config.md: `self-hosted-runner.labels` and `paths.<glob>.ignore`.
3. https://github.com/rhysd/actionlint/issues/719: the maintenance question and the forks.
4. https://docs.zizmor.sh/usage/: personas, online mode, exit codes, `--min-severity`.
5. https://docs.zizmor.sh/audits/: the audit catalogue, online-only audits, `self-repository`.
6. https://docs.zizmor.sh/configuration/: `disable` versus `ignore`, discovery.
7. https://github.com/SchemaStore/schemastore/blob/master/src/schemas/json/github-action.json: the `action.yml` schema behind GHA-GATE-15.
8. https://codeql.github.com/codeql-query-help/actions/: the CodeQL Actions query set and its help pages (artifact poisoning, TOCTOU preconditions).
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

### Wave 2 (2026-12-11)

Folded in [gl-lint-live.md](ci-testing/gl-lint-live.md) and [gha-lint-extend.md](ci-testing/gha-lint-extend.md). No ID was renumbered, retired or reused. GHA-GATE-15/16 and GL-GATE-13..17 are new. No new failure class was added. Class 6 was widened, and every other wave-2 mistake is an instance of an existing class.

- **Verdict:** added item 5 (the `action.yml` schema layer) and item 10 (documented gaps). Rewrote item 6 for the measured server layer (29 of 45 with both layers) and item 7 for CodeQL as measured. Item 9 now gives the residual counts as 14 for GitHub and 21/14 for GitLab.
- **GHA-GATE-06 (unchanged severity, rationale and Verify extended):** auditor over pedantic adds only `secrets-outside-env`. It hit 3 of 3 twin uses and 136 fleet hits, so auditor stays advisory. Pedantic is the persona that flags a tag-pinned `runs.image`. Added an auditor-placement grep.
- **GHA-GATE-10 (changed in place):** the shell-less composite bullet moved to GHA-GATE-15. The SH-CI-06 cell remains only as a fallback where that layer is absent. The node and `::set-output` greps stay, because the schema accepts both.
- **GHA-GATE-11 (changed in place):** the residual list gains TOCTOU or cache poisoning after a PR-target checkout (never credited to CodeQL) and the `Dockerfile` `FROM` behind `runs.image`. The count rises from 12 to 14.
- **GHA-GATE-12 (severity unchanged, CONSIDER):** replaced "UNVERIFIED (not run)" with the measurement: 9 of 59, 0 unique, 0 twin false positives, 20 to 25 s and about 770 MB.
- **GHA-GATE-15 (new, MUST):** validate `action.yml` against a vendored, hash-recorded SchemaStore schema. Never fetch it at gate time. Verify re-run on planted twins.
- **GHA-GATE-16 (new, SHOULD):** enable hosted CodeQL `actions` where a `workflow_run` workflow downloads an artifact. The trigger grep was widened past the dive's `download-artifact` to `gh run download` and `downloadArtifact`, because the only fleet file in scope uses `gh run download`.
- **GL-GATE-04 (rationale only):** static server lint misses `needs` on a rule-removed job, so this invocation is the only offline detector.
- **GL-GATE-05 (changed in place):** a server layer with no token prints `SKIP gitlab-ci-lint: no GL_LINT_TOKEN` and exits 3. `NOT RUN` now names the measured server-only classes.
- **GL-GATE-06 (rationale only):** the server is the machine check for `run:` with job-level scripts. `default:` inheritance, `step:` and Git `func:` stay reading items.
- **GL-GATE-09 (changed in place, SHOULD to MUST when a token is provisioned):** it now uses two GET calls (static `content_ref`, dry run `dry_run_ref`) with `include_merged_yaml`, instead of glab or POST with `api`. Measured end to end on CE 19.6.3. New Verify re-run.
- **GL-GATE-10 (changed in place):** the server's `merged_yaml` is accepted as the merged view next to `--preview`.
- **GL-GATE-11 (changed in place):** added the CI Lint claim limits: no merge-request selection, no `default:` into `run:`, and the simulated ref named in each claim.
- **GL-GATE-13 (new, MUST):** lint token is a Developer `read_api` project access token in a `PRIVATE-TOKEN` header. Never `CI_JOB_TOKEN` or `api`. Settles wave 1's "POST not tested" (R6).
- **GL-GATE-14 (new, MUST):** glab only at the desk, only with `--dry-run --ref`, exit 1 read with its message.
- **GL-GATE-15 (new, SHOULD):** a tag dry-run leg where `rules` read `$CI_COMMIT_TAG`. A named `NOTE` exemption for pipelines that run only on merge requests.
- **GL-GATE-16 (new, MUST):** fail on `$[[` in `merged_yaml`.
- **GL-GATE-17 (new, SHOULD):** the `variables:` coercion check on `merged_yaml`. It is SHOULD because the measured check reads only top-level `variables:`, flags intended numbers, and its real-tree noise is not measured.
- **Dated facts:** updated the glab and lint-auth rows. Added rows for the lint token matrix, the measured server version, `include_merged_yaml`, `component.*` defaults, CodeQL, the SchemaStore schema and `secrets-outside-env`.
- **Applied to the fleet:** added the GHA-GATE-15 and GHA-GATE-16 rows (1 file in scope, `lighthouse-comment.yml:7,80`). GHA-GATE-06 now carries the 136-hit auditor fact. GHA-GATE-12 carries 3 untriaged CodeQL alerts. GL rows now span 01..17.
- **Open questions:** the server-layer, CodeQL-on-corpus and auditor-noise research rounds were answered and removed. CodeQL is narrowed to its residuals. The token question is narrowed from scope to provisioning. Added fleet CodeQL triage, the gl-lint-live residuals and a handoffs list for GHA-UNIT-05/11, GL-INPUT-05..07, GL-FLOW-15/18 and GL-FUNC-04.
- **Conflict noted, not decided here:** gl-lint-live calls work item 601160 untriaged, while ci-gitlab-components records it as closed by design. GL-GATE-16 rests only on the measured silent literal, so the status does not change the rule.

Validation round 1 (2026-12-11), reference skill. GHA-GATE-08 reads any `WARN` or `fatal` line (offline, failed to validate, failed to parse input, no commit matching, no audit performed), excludes the zizmor config by exact path so `.github/workflows/zizmor.yml` counts, anchors its tool pattern, and accepts the `token:` input of zizmor-action. GHA-GATE-06 matches command forms only. GHA-GATE-09 uses the first-five-lines marker test. GHA-GATE-11 prints `FAIL` when a count is below 1. GHA-GATE-15 gains the vendoring command and the default-string note (SchemaStore types `default` as a string). GHA-GATE-03 names custom runner labels. The gate selects `.github/**` YAML only. Example fences in `lint-stack.md` are `text`, never run.

Validation round 2 (2026-12-11). GHA-GATE-08: only `fatal` and the four degradation WARN texts fail; the lockfile, YAML-anchor and `github_env` shell-type WARN lines print as notes (7 repositories). The rule Gate now prints `did not run:` for a missing shellcheck, a missing or timed-out zizmor and an empty workflow list, takes `GH_TOKEN` from `gh auth token`, falls back to `check-jsonschema --builtin-schema vendor.github-actions` (blob 83068c48, the same four planted classes caught and clean twins passed), and says to copy the zizmor template first. GHA-GATE-03 and F03 add the stale bundled input list class and the `ubuntu-24.04-firewall` label (`max-parallel: 0` and `shell: powershell` on a guarded matrix step are graded as workflow questions and a linter limit, never deleted). GHA-GATE-09 and GHA-FLOW-54 to 56: the generator marker is a comment line (`@generated`, `generated by`, `autogenerated`), `actions.lock` is excluded, `dist plan` and a drift test count as guards, and a recorded post-generation patch with a drift test is allowed. GATE-11 and FLOW-56 guards print `did not run:` instead of exiting. Checks: `tag_release.awk`, `job_permissions.awk`, `run_expr.awk`, `agent_prompt.awk`, `local_actions.sh` and `docker_final_stage.sh` gain fixtures and the new `job_missing.awk` ships with its own.

Validation round 3, fixer gha (2026-12-11). Gate: `$CHECKS` is the first fence line, tool versions are printed, zizmor takes the template through `--config` when the tree has none (never copied into a reviewed tree), steps 9 (`gh actions-lock --verify`) and 10 (comment-triggered files without the permission API). GHA-GATE-08 gets a fifth degradation text (`request error while accessing GitHub API` from impostor-commit) and two more benign texts (`github_env ... shell not supported`, `parallel steps` experimental, with a read-by-hand caveat); GHA-GATE-15 names top-level `env:` in action.yml; actionlint shim adds `windows-11-vs2026-arm` (hosted, GitHub docs read 2026-12-11), hyphenated and `missing input` stale-table entries and the `parallel:` cascade; zizmor template no longer trips the auditor cell. Checks: `credential_build.awk` new; `job_permissions.awk`, `run_expr.awk`, `copilot_setup.awk`, `tag_release.awk`, `local_actions.sh`, `agent_prompt.awk` fixed with fixtures; selftest 15 checks under gawk, mawk and busybox awk.
