# Refute (FACT lens): ci-gha-reuse.md

## R1. GHA-UNIT-20 and dated fact "Immutable actions (ghcr)": wrong close date
- Problem: roadmap #592 closed 2025-12-11, not 2025-12-18 (rule rationale, dated-facts row, Verdict item 6).
- Evidence: `gh api repos/github/roadmap/issues/592 --jq '[.state,.state_reason,.closed_at]'` -> `closed, not_planned, 2025-12-11T18:44:49Z`.
- Fix: replace 2025-12-18 with 2025-12-11 in all three places.

## R2. GHA-UNIT-06: "Passing an undeclared secret is an error" has no source
- Problem: uncited claim; the how-to page does not say it.
- Evidence: fetched https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows: page does not state that passing an undeclared secret errors; says a missing secret resolves to empty string, and `required: true` on the secret is what fails the run. The quote "Secrets are only passed to directly called workflow." is confirmed.
- Fix: drop the sentence, or mark UNVERIFIED, or replace with "set `required: true` on `on.workflow_call.secrets.<id>` so a missing secret fails the run".

## R3. GHA-UNIT-15: MUST overreaches for WORKDIR
- Problem: docs call WORKDIR a recommendation; only USER is a prohibition.
- Evidence: dockerfile-support page: "Do not use the `USER` instruction in your `Dockerfile`" vs "It's recommended to not use the `WORKDIR` instruction". The rationale ("cannot reach GITHUB_WORKSPACE") was not found on the page.
- Fix: MUST for USER; SHOULD for WORKDIR; drop or source the GITHUB_WORKSPACE-mount claim.

## R4. GHA-UNIT-09 internal inconsistency on runner version
- Problem: rule says `./` only for runners "older than 2.338.0", but the rule's own rationale says workflows need 2.336.0 (manifests need 2.338.0). A runner 2.336/2.337 may use `$/` in workflows.
- Evidence: changelog 2026-07-30: "runner on version 2.336.0 or newer"; runner v2.338.0 release notes: "Accept $/ self-repository references in action manifests (#4669)".
- Fix: "older than 2.336.0 (workflows) or 2.338.0 (action manifests)".

## R5. Dated fact "workflow_dispatch ... payload 65,535 characters": not on cited page
- Problem: the cited changelog gives 25 inputs (was 10) only; 65,535 is not on it.
- Evidence: fetched https://blog.github.com/changelog/2025-12-04-actions-workflow-dispatch-workflows-now-support-25-inputs/: no payload figure; web search finds the number only in secondary blogs.
- Fix: remove the payload figure or cite an official page.

## R6. GHA-UNIT-02: MUST on `description` is stricter than the platform (not a false fact)
- Evidence: workflow-syntax: only `type` is mandatory for `workflow_call` inputs; `description`/`required` are not reference entries. Rule text implies platform enforcement ("Rationale" is about unset values, not description).
- Fix: label the `description` requirement as house policy, or split: type+default/required MUST, description SHOULD.

## R7. GHA-UNIT-01 verification/claim "Docker is Linux-only": not on cited page
- Evidence: dockerfile-support page has no Linux-only statement (closest: "supports the default Linux capabilities"). custom-actions concept page was not re-fetched, so unverified either way.
- Fix: cite the page that states it (custom-actions concept) or mark unverified.

## Could not verify (kept as-is)
- GHA-UNIT-01 Docker Linux-only quote; GHA-UNIT-12 `INPUT_*` (flagged UNVERIFIED in the file); GHA-UNIT-14 exemplar counts (13/16, 16/16), GHA-UNIT-16 counts (19/24, 16/24), setup-uv release.yml:73-110, check-dist.yml:48 (not re-checked); act 0.2.99 claims; actionlint 1.7.12 silent on defects (not re-run).

## Checked, NOT refuted
GHA-UNIT-03 (quote exact), -04 (GITHUB_ENV quote exact), -05 (outputs value documented required for composite), -07 (quote "can be only downgraded (not elevated)"), -08 (cancel quote), -10 (node24; docs still list node20 and node24; retired 2026-09-23; opt-out removed; all confirmed), -11 (docs list pre/post for JS/Docker only; runner#1478 open since 2021-11-12, label `future`, enhancement), -13 (`deprecationMessage` documented), -18 (tag cannot be deleted while release exists; name not reusable), -19 (draft quote "before the release becomes immutable" exact; `gh release verify` exists), -21 (no redirects quote exact), -16, -17, -22 (policy rules, no fact to refute). Dated facts confirmed: nesting 10/50 (was 4/20); 25 inputs; Node 20 date and opt-out; `runs.using` listing; `$/` changelog 2026-07-30, github.com only, GHES unavailable, runner 2.336.0 workflows / 2.338.0 manifests (release 2026-10-06); actionlint v1.7.12 2026-03-30, PR #732 open (created 2026-09-01), last main commit 2026-04-19, error text matches ignore pattern; zizmor self-repository since v1.30.0 (2026-08-30), 1.33.1 (2026-11-22); runner#1478; immutable releases GA 2025-10-28, new releases only; publish-immutable-action README "not ready for public use"; secrets context not available in composite (quote exact); checkout `update-main-version.yml` exists.

## Cross-rule / catalog contradictions
None found. Note only: GHA-UNIT-09 says `$/` "counts as a pin"; catalog rust-cargo CI-02 requires 40-char SHA pins for every `uses:`. GHA-PIN should state `$/` is exempt, else agents see a conflict.
