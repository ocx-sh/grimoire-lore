---
title: "Refute pass (FACT lens) for ci-gha-security.md"
date: 2026-12-11
---

# Refutations

## GHA-TOK-06 (rationale quote)
- Problem: the quote is not on the cited page. The rule quotes Unit 42 as "trusted the entire repository, not a specific workflow on a protected branch".
- Evidence: https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/ reads "The trusted-publisher binding trusted the entire repository rather than a specific workflow on a protected branch." ("rather than", not "not").
- Fix: use the exact wording, or drop the quote marks and paraphrase.

## GHA-SEC-08 (permission values)
- Problem: `maintain` can never appear in the `permission` field of `GET /repos/{r}/collaborators/{u}/permission`. An agent that tests for the literal string `maintain` against `.permission` never matches it. It relies on the mapping to `write`.
- Evidence: https://docs.github.com/en/rest/collaborators/collaborators#get-repository-permissions-for-a-user : "legacy base roles of admin, write, read, and none, where the maintain role is mapped to write and the triage role is mapped to read."
- Fix: say "`.permission` is `admin` or `write` (maintain maps to write); use `.role_name` to name maintain or custom roles".

## GHA-SEC-01 (internal contradiction)
- Problem: the MUST says the first three classes (attacker, collaborator, workflow-derived) are never expanded into executable text. The table allows workflow-derived "only when the producer is proven literal or validated". A reader gets two different answers.
- Evidence: rule text "Do not expand a value from the first three classes into executable text" versus the table row for workflow-derived.
- Fix: the MUST names attacker and collaborator, and says workflow-derived is allowed only under the table's condition. Or add "unless validated" to the MUST.

## Dated facts: actionlint row (wrong item type)
- Problem: the row says "issues #745, #762 open". #745 is a pull request ("Support cache-mode"), not an issue. #762 is the issue.
- Evidence: https://github.com/rhysd/actionlint/issues/745 shows PR #745 "Support cache-mode" by NVolcz, unmerged. The rhysd/actionlint latest release is still v1.7.12 (2026-03-30), which matches the row.
- Fix: write "PR #745 and issue #762 open".

## Dated facts: source URL does not carry the claim (claims true, citation wrong)
- Row "checkout credential stored in a `$RUNNER_TEMP` file": the release page https://github.com/actions/checkout/releases/tag/v6.0.0 says only "Persist creds to a separate file" and shows 20 Nov. `$RUNNER_TEMP` is stated in the checkout README ("stores credentials in a separate file under `$RUNNER_TEMP`"). Fix: cite the README. The year 2025 is not on the page.
- Row "checkout v7 fork guard": the changelog names v7 and the 2026-07-20 enforcement date. It does not name v2.8.0, v3.7.0, v4.4.0, v5.1.0 or v6.1.0. Those tags exist and were published on 2026-07-20 (`api.github.com/repos/actions/checkout/releases/tags/<tag>`: "[BREAKING] backport `allow-unsafe-pr-checkout` to vN"). The facts are right. Fix: add the releases URL.
- Row "`ACTIONS_CACHE_MODE`... runner v2.336.0": PR #4538 does not name a version. The release v2.336.0 (published 2026-07-20) body does contain "4538" and "CACHE_MODE". The fact is right. Fix: cite the release.
- GHA-SEC-09 and GHA-CACHE-06 cite "Unit 42" for tokens leaking through `.git/config` in artifacts. The only Unit 42 URL in Key sources (monitoring-npm-supply-chain-attacks) does not say this. It is the ArtiPACKED research, which is not cited. Fix: add the ArtiPACKED URL.

# Nits and unresolved wording
- GHA-SEC-06: zizmor 1.33.1 binary emits `unsafe-checkout` (scratch zizmor-right.txt:75). The https://docs.zizmor.sh/audits/ page lists only `dangerous-checkout` ("added v1.33.0") and the repo has `audit/dangerous_checkout.rs`. The rule names both, so it is acceptable. Keep the note, and do not state one name as authoritative.
- Verdict item 2 says "As of 2026-12, public repositories block `pull_request_target` by default" as fact. The Dated-facts row and conflict map 5 say enforcement is not observed. Soften the Verdict ("scheduled 2026-12-02; assume blocked").
- Catalog: `publish.yml` of the catalog (checkout without `persist-credentials: false`, per catalog-inventory.md:77) breaks GHA-SEC-09 unless it carries the `git push` exception comment. This is a fleet finding, not a rule defect.
- No catalog contradiction found with rust CI-01/03/14, GRADLE-CI-10, CS-CI-08, TS-PKG-16, GO-REL-11 beyond those the file already lists.

# Checked and NOT refuted
Facts confirmed against primary sources:
- PRT default block: enforced 2026-12-02, moved from 11-02. The page says "Starting December 2, 2026". Public repos only, not GHES.
- PRT ref and SHA change: effective 12/8/2025.
- Checkout v7 and `allow-unsafe-pr-checkout`: v7.0.0 published 2026-06-18, backports 2026-07-20, v1 excluded ("V1 of actions/checkout will not receive this change"), v6.0.3 and v4.3.1 pre-backport.
- `cache-mode` GA 2026-09-10: values read, write, write-only, none. Workflow and job level. Low-trust default is read. Callee cap quote "a called workflow cannot receive more cache access than its caller granted" is on the changelog.
- Immutable OIDC `sub`: `repo:octocat@123456/my-repo@456789:...`, `@` delimiter note of 2026-06-10, enforced from 2026-07-15 for new repos, renames and transfers, not GHES.
- `artifact-metadata` permission: GA 2026-01-13, `contents` deprecated 2026-02-03. Key name `artifact-metadata` confirmed in workflow-syntax.
- Workflow execution protections GA 2026-09-17.
- `permissions: {}` syntax, and unspecified scopes become none.
- zizmor 1.33.1 (2026-11-22): `cache-poisoning` fully suppressed under `cache-mode: none` since 1.31.0. `secrets-outside-env` auditor-only since 1.24.0. `dangerous-triggers` covers `issue_comment` since 1.31.0. `artipacked` lowered on checkout v6+ since 1.17.0. `bot_conditions.rs` flags the bot actor ids 29110, 49699333 and 27856297.
- Scorecard permissions.go: an empty permission set records `PermissionLevelNone`.
- Runner `FileCommandManager.cs` splits each line on the first `=` (`Split('=', 2)`). download-artifact README: default path `$GITHUB_WORKSPACE`.
- Runner v2.336.0 (2026-07-20) release includes #4538. Latest runner is v2.339.0 (2026-12-10). PR #4538 touches `NodeScriptActionHandler` and `ContainerActionHandler`.
- actionlint 1.7.12 (2026-03-30) is still the latest release. #745 and #762 are open.
- upload-artifact v7.0.2 and download-artifact v8.0.2 are the latest. `actions/cache` latest is v6.1.0. Upload-artifact retention is 90 days by default, with `retention-days` and `include-hidden-files`.
- setup-node: `package-manager-cache` default true (latest v7.2.0). setup-uv: `enable-cache: auto` skips release, tag push, `pull_request_target` and `workflow_run`. setup-python `cache:` is opt-in. setup-gradle `cache-disabled` exists.
- npm trusted publishing: CLI 11.5.1+, Node 22.14.0+, parent and child need `id-token: write`, first publish within 2 days.
- TanStack: 2026-05-11, 84 malicious versions, OIDC token read from runner memory, valid provenance.
- Secure-use: a JSON blob secret lowers the chance of redaction.
- Environments, Free plan: protection rules and environment secrets are ignored on a private repo. The page states it for a repo converted from public to private only.

Rules checked without a refutation: GHA-SEC-02, 03, 04, 05, 06, 07, 09; GHA-TOK-01, 02, 03, 04, 05; GHA-CACHE-01, 02, 03, 04, 05, 06 (rule-level facts above). Verdict items 3 to 8 are consistent with the rules.

# Could not verify
- GraphQL `CommentAuthorAssociation` wording for MEMBER and COLLABORATOR (the fetched page was only the index).
- `fail-on-cache-miss` behaviour under a denying cache mode (nothing in the changelog or workflow-syntax). The GHA-CACHE-03 text is inference.
- Whether `run:` steps see `ACTIONS_CACHE_MODE` (the file already says UNVERIFIED).
- Deployment branch policy availability on the Free plan, and "Prevent self-review" plan availability.
- The v3 artifact date (2025-01-30) and the `actions/cache` v1/v2 date (2025-02-01) were not re-fetched.
- The Unit 42 2024 artifact-leak claim (see above).
- Fleet counts in "Applied to the fleet" (out of scope for the FACT lens).
