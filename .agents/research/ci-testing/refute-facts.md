# Refute (FACT lens): ci-testing.md

Checked 2026-12-11 by re-fetching primary sources. No rule fails outright. Three citation or wording defects, two weak claims.

## R1. Dated facts / GL-GATE-08: KICS GitHub Action compromise cited to the wrong page
- Problem: row "KICS incidents" cites the Docker blog for both events. The page covers only the Docker Hub image incident.
- Evidence: Docker blog (https://www.docker.com/blog/trivy-kics-and-the-shape-of-supply-chain-attacks-so-far-in-2026/) mentions no compromised GitHub Action. It confirms 2026-04-22 (`checkmarx/kics` tags `latest`, `v2.1.20`, `alpine`, `debian`, `v2.1.20-debian` overwritten). The 2026-03-23 Action compromise is real per Wiz (https://wiz.io/blog/teampcp-attack-kics-github-action: "35 tags hijacked ... March 23") and StepSecurity.
- Fix: add the Wiz URL (or StepSecurity) as the source for the 2026-03-23 half. The facts stay.

## R2. Dated facts / GHA-UNIT-09 exceptions (GHA-GATE-07): runner 2.338.0 not on the cited page
- Problem: the `$/` row and GHA-GATE-07 give "2.336.0 (workflows), 2.338.0 (action manifests)" from the 2026-07-30 changelog. That page says only "requires the GitHub Actions runner to be on version 2.336.0 or newer". A web search found 2.336.0 everywhere and no source for 2.338.0.
- Evidence: https://blog.github.com/changelog/2026-07-30-reference-same-repository-actions-with-self-repository-syntax/ . Also, the page says "available on github.com", not "GA".
- Fix: cite the page that holds 2.338.0 (docs metadata-syntax or runner release notes), or drop the 2.338.0 clause. Change "GA on github.com" to "available on github.com".

## R3. Dated facts: actionlint fork "unverified provenance"
- Problem: the row and verdict 2 say the fork has no verified provenance. The issue says the opposite about attestation.
- Evidence: https://github.com/rhysd/actionlint/issues/719 : kjanat "ships attested binaries, multi-platform images on GHCR and Docker Hub" and supports `concurrency.queue`, `ubuntu-26.04`, `$/`. The issue shows fork version 1.17.0 (Nix switch "1.7.12 -> 1.17.0"). I did not find "1.17.1". A second fork, `jdx/jactionlint`, is not named in the ruleset. The `NOASSERTION` licence was not checked.
- Fix: say "attested binaries claimed; maintainer identity and licence not verified". Drop or re-check "1.17.1". Name the jdx fork as a second candidate in the exit-plan question.

## R4. Dated facts / zizmor online-only audits: `ref-version-mismatch`
- Problem: the row lists `ref-version-mismatch` beside the online-only audits. Per docs it works offline.
- Evidence: https://docs.zizmor.sh/audits/ : row "ref-version-mismatch ... v1.14.0 | ✅ (works offline)". Online-only per docs: `impostor-commit`, `known-vulnerable-actions`, `ref-confusion`, `stale-action-refs`.
- Fix: move it out of the "online-only" list. Reword to "ref-version-mismatch is offline-capable, but fired only online in the measured run" (or drop the claim if it cannot be reproduced).

## R5. GHA-GATE-14 / act dated fact: "without -P act runs node:16-buster-slim"
- Problem: the source supports it only in part. In `cmd/root.go` master the default survey choice is Medium = `-P ubuntu-latest=catthehacker/ubuntu:act-latest`. `node:16-buster-slim` is the Micro option, chosen by the survey. The claim may still hold in the measured non-interactive case, but the cited source does not show it.
- Evidence: https://raw.githubusercontent.com/nektos/act/master/cmd/root.go (`Default: "Medium"`; `-P ubuntu-latest=node:16-buster-slim` under Micro). The `gh.GetToken` fallback when no `GITHUB_TOKEN` secret is set is confirmed.
- Fix: add "measured on 0.2.99 with no config file" and cite the run log. Do not present it as a source default.

## R6. GL-GATE-09: "`CI_JOB_TOKEN` cannot call the lint API"
- Problem: the docs state it for the GET `/projects/:id/ci/lint` endpoint under `ci_lint_api_require_authentication`. The POST endpoint was not shown.
- Evidence: https://docs.gitlab.com/api/lint/ : "Requests using CI_JOB_TOKEN ... 401". The `dry_run` and `include_jobs` params exist.
- Fix: narrow to "the GET project lint endpoint rejects `CI_JOB_TOKEN` with 401 (docs); POST not verified" or test POST.

## Checked and could NOT refute
GHA-GATE-02 (actionlint 1.7.12 dated 2026-03-30, no later release; zizmor 1.33.1 latest, 22 Nov, with 1.33.0 the same day; additions per 1.31.0, 1.32.0, 1.33.0 match the release notes), GHA-GATE-03 (`ubuntu-26.04` and `-arm` absent from `rule_runner_label.go`; zizmor `self-repository` since 1.30.0), GHA-GATE-06 (personas and "likely false positives" quote; "measure of last resort"; composite findings cannot be ignored in `zizmor.yml`; `anonymous-definition` and `concurrency-limits` pedantic-only; `secrets-outside-env` auditor-only), GHA-GATE-07, GHA-GATE-09, GHA-GATE-10, GHA-GATE-12 (structure only), GHA-GATE-13 (act `not_supported`: permissions, concurrency, timeout-minutes, continue-on-error, OIDC, environment all listed), GHA-GATE-01, -05, -11, GL-GATE-02 (yamllint 1.38.0, check-jsonschema 0.40.0, gitlab-ci-local 4.78.0 on 08 Dec; 4.75.0 "reject non-string rules:if"; 4.77.0 RE2), GL-GATE-08 (Checkov: 3 checks; `scan_conf` always returns PASSED; KICS Docker tag overwrite 2026-04-22), GL-GATE-09 (glab v1.138.0 on 2026-12-09; "runs as a Git push event on the default branch"; `ci_lint_api_require_authentication` in 19.6), GL-GATE-11 (act and CI Lint ladder facts only partly checkable).
Dated-fact rows that held: actionlint release and issue #719 dates, zizmor exit codes (0, 11-14, 1, 2, 3, SARIF no 11+), zizmor release, shellcheck 0.12.0, Scorecard 5.7.0 (19 Nov), act 0.2.99 (2026-11-28), gitlab-ci-local 4.78.0, check-jsonschema 0.40.0 (latest on PyPI), yamllint 1.38.0 (PyPI upload is 2026-01-13, not 2026-12-11; the table already says "pip index"), glab 1.138.0, array-index GA in 18.11 ("Feature flag removed"), Checkov 3 checks.

## Could not verify (no evidence either way)
- zizmor stderr strings `running in offline mode` and `failed to validate` (docs show no warning text; needs source or a run). GHA-GATE-08 depends on them.
- actionlint 1.7.12 linux_amd64 sha256 (checksum file redirects; not fetched). `main` HEAD `011a6d15` dated 2026-04-19. poutine 1.1.6 and octoscan 0.1.7 dates. Scorecard "immutable-release tag counts as pinned". `act-latest` 2.35 GB, Ubuntu 26.04.1.
- "Regular persona misses root write-all and `contents: write` on push": docs give no persona for `excessive-permissions`. It rests on the researcher's measurement.
- gitlab-ci-local "no `run:` support": the release page is silent on it. glab `ci lint` POST behaviour. check-jsonschema schema refresh date 2026-11-27 (changelog not read).

## Internal and catalog contradictions
None found within the file. GHA-GATE-06 "three disables only" and GHA-GATE-07 `self-repository` are reconciled in the text. SH-CI-21 conflict is declared and routed to the owner.
