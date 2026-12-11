---
title: "GitHub Actions trust facts: permission scopes, OIDC claims, cache-mode semantics, advisory text, EMU usernames, zizmor audit name"
topic: ci-gha-security
agent: gha-trust-facts (wave 2 deep dive)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 21
scope: |
  Settles the facts that the consolidation ci-gha-security.md left open, from primary docs, runner source (tag v2.336.0),
  zizmor 1.33.1 source and planted fixtures run through actionlint 1.7.12 and zizmor 1.33.1. No hosted run was made.
  Not covered: server-side behaviour that only a hosted run shows (marked NOT MEASURED, each with its experiment).
---

# GitHub Actions trust facts (as of 2026-12-11)

## Table of contents

1. Summary
2. Findings
   1. `models` scope
   2. OIDC `ref_protected`
   3. Scoped secrets and the secrets-permission split
   4. Artifact-metadata and attestation permissions
   5. GHSL-2025-091 primary text
   6. Enterprise Managed Users username charset
   7. Cache-mode: defaults, callee clamp, `ACTIONS_CACHE_MODE`
   8. zizmor `unsafe-checkout` versus `dangerous-checkout`
   9. Local experiment: fixtures, tool responses, greps
   10. Decision table
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- `models` is NOT in the 17-scope `permissions:` table of the workflow-syntax page, but actionlint 1.7.12 and zizmor 1.33.1 both know it (`read`/`none` only). It gates GitHub Models inference with `GITHUB_TOKEN`. Grant `models: read` only to a job that calls it.
- The OIDC docs claim table has no `ref_protected`, but the live provider metadata lists it in `claims_supported`. Do not write a trust condition on it until a decoded token shows its value (NOT MEASURED).
- Scoped secrets and the secrets-permission split are roadmap only. No changelog title among 931 entries from 2026-03 to 2026-12 mentions them. Keep "nothing shipped" in the dated-facts row.
- `artifact-metadata` is the `permissions:` key (hyphen). The changelog prose writes `artifact_metadata` (underscore); the workflow-syntax page and actionlint use the hyphen. An underscore key is rejected by actionlint.
- The artifact-metadata REST endpoints list `artifact-metadata` read/write and no `contents` row. Whether `contents` still works after the 2026-02-03 deprecation is NOT MEASURED. Grant `artifact-metadata: write` on attest jobs that call storage-record APIs. `POST /repos/{owner}/{repo}/attestations` needs `attestations: write` only.
- GHSL-2025-091 is `ansys/pymapdl` `migrator.yml:93`: `${{ github.event.comment.body }}` inside a `github-script` template literal under `issue_comment`, with `contents: write` and a bot token. It is the canonical GHA-SEC-02 example.
- Enterprise Managed Users logins are alphanumerics, dashes and `_<shortcode>`. A `github.actor` cannot carry shell metacharacters on EMU or github.com. Bot logins add `[bot]`. GHA-SEC-01 keeps `actor` at SHOULD; this confirms conflict 16.
- Cache defaults: `push`, `workflow_dispatch`, `repository_dispatch`, `delete`, `registry_package`, `page_build` and `schedule` write the default-branch scope. `pull_request_target`, `issue_comment`, `workflow_run` and every other event that resolves to the default branch get `read`. `pull_request` (merge-ref scope) is not affected.
- A callee that asks for more than the caller's explicit cap is NOT silently clamped: "the run does not start and GitHub reports a validation error". GHA-CACHE-03's "caps the callee" stays, but add the failure mode.
- With no explicit cap on the calling job, a callee may request `write` even on a low-trust trigger. Set `cache-mode: read` on the `uses:` job.
- `ACTIONS_CACHE_MODE` is exported only by `NodeScriptActionHandler.cs:81-83` and `ContainerActionHandler.cs:242-244`. `run:` steps, composite included, never see it.
- zizmor 1.33.1 reports the opt-in as `unsafe-checkout`. The source module is `dangerous_checkout.rs` and the docs heading is `dangerous-checkout`. Only `# zizmor: ignore[unsafe-checkout]` suppresses; `ignore[dangerous-checkout]` does not.
- The 2026-12-02 changelog is a reminder post ("The enforcement date hasn't changed"). It is not an observation of enforcement.
- GitHub added a read-only cache token for untrusted default-branch events on 2026-06-26, before `cache-mode` GA (2026-09-10). The default is platform behaviour, not opt-in.

## Findings

### 1. `models` scope

- The workflow-syntax page lists 17 scopes: `actions`, `artifact-metadata`, `attestations`, `checks`, `code-quality`, `contents`, `copilot-requests`, `deployments`, `discussions`, `id-token`, `issues`, `packages`, `pages`, `pull-requests`, `security-events`, `statuses`, `vulnerability-alerts`. Fetched and grepped: the whole 2.1 MB page has no `models` token ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax); `scratch/gha-trust-facts/web/ws.txt`).
- Yet a scope `models` exists. GitHub's own post: "Giving permissions to use GitHub Models is one line in your permissions block" with `permissions: contents: read / issues: write / models: read` ([blog](https://blog.github.com/ai-and-ml/generative-ai/automate-your-project-with-github-models-in-actions/)). The 2025-05-15 changelog says the toolset "requires the `models:read` permission for fine-grained Personal Access Tokens (PATs) and GitHub Apps" ([changelog](https://blog.github.com/changelog/2025-05-15-modelsread-now-required-for-github-models-access/)).
- Tools know it: zizmor 1.33.1 `excessive_permissions.rs` has `("models", Severity::Low)` with the comment "What does the write permission even do here?" ([source](https://raw.githubusercontent.com/zizmorcore/zizmor/v1.33.1/crates/zizmor/src/audit/excessive_permissions.rs)). actionlint 1.7.12 accepts `models: read` and rejects `models: write`: `"write" is invalid as permission of scope "models". available values are "read", "none"` (`actionlint-out.txt`).
- What it gates: inference calls to GitHub Models with `GITHUB_TOKEN`. UNVERIFIED on the docs side: the workflow-syntax table omits it, so the docs and the platform disagree; the exact gating (rate limit, org policy) was not measured.
- Two ways the scope list lags: actionlint's scope list (`actions … statuses`) lacks `code-quality`, `copilot-requests` and `vulnerability-alerts` that the docs list. NOT MEASURED: whether actionlint rejects those. Hosted experiment: none needed; run `actionlint` on a file with `copilot-requests: write`.

### 2. OIDC `ref_protected`

- Docs claim list (fetched 2026-12-11) has `actor`, `actor_id`, `base_ref`, `check_run_id`, `environment`, `event_name`, `head_ref`, `job_workflow_ref`, `job_workflow_sha`, `ref`, `ref_type`, `repository_visibility`, `repository`, `repository_id`, `repository_owner`, `repository_owner_id`, `repo_property_*`, `run_id`, `run_number`, `run_attempt`, `runner_environment`, `workflow`, `workflow_ref`, `workflow_sha`. No `ref_protected` ([oidc docs](https://docs.github.com/en/actions/reference/security/oidc); `web/oidc.txt`: `grep -c ref_protected` = 0). The page itself says: "To see all the claims supported by GitHub's OIDC provider, review the claims_supported entries at https://token.actions.githubusercontent.com/.well-known/openid-configuration".
- That document (fetched, `web/oidc-config.json`) lists `claims_supported`: `actor, actor_id, aud, base_ref, check_run_id, enterprise, enterprise_id, environment, environment_node_id, event_name, exp, head_ref, iat, iss, issuer_scope, job_workflow_ref, job_workflow_sha, jti, nbf, ref, ref_protected, ref_type, repository, repository_id, repository_owner, repository_owner_id, repository_visibility, run_attempt, run_id, run_number, runner_environment, sha, sub, workflow, workflow_ref, workflow_sha`. It includes `ref_protected`.
- Verdict: ADVERTISED, undocumented, value NOT MEASURED. A provider can advertise a claim and omit it from a token. Experiment that settles it: a hosted job with `id-token: write` that decodes the JWT payload (`jq -R 'split(".")[1]|@base64d|fromjson|.ref_protected'`) on a protected and an unprotected branch. Until then GHA-TOK-06 binds `sub` to an environment or exact ref and does not rely on `ref_protected`.

### 3. Scoped secrets and the secrets-permission split

- Roadmap post (2026-03-26, "Updated March 30, 2026"): "Secrets in GitHub Actions are currently scoped at the repository or organization level." Planned: "Secrets are no longer implicitly inherited"; "write access to a repository will no longer grant secret management permissions", moving to "a dedicated custom role". Timeline rows: scoped secrets and reusable-workflow inheritance public preview "3-6 months", GA "6 months"; secrets permission GA "3-6 months" ([roadmap](https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/)). The 3-6 month windows from 2026-03-26 ended between 2026-06-26 and 2026-09-26.
- I listed every changelog URL for 2026-03 through 2026-12 (931 slugs, `web/allcl.txt`) and grepped titles for `secret|scoped|custom-role|permission|token|cache|oidc`. Hits are secret scanning, npm tokens, `artifact-metadata`, immutable OIDC subjects, and `cache-mode`. No title announces scoped secrets or a secrets-permission split. Also read the four "GitHub Actions early/late month updates" roundups (2026-02-05, 03-19, 04-02, 09-03): no match.
- Verdict: nothing shipped as far as titles show (as of 2026-12-11). This is absence of evidence from titles, not a docs-body search. The existing dated-facts row stays; add "no changelog title through 2026-12-11". Settling experiment: look for a `secrets` custom-role permission in an organisation's custom repository role editor; not possible without a hosted org.

### 4. Artifact-metadata and attestation permissions

- Key spelling: workflow-syntax lists `artifact-metadata: read|write|none` and describes it "artifact-metadata: write permits an action to create storage records on behalf of a build artifact" ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). The 2026-01-13 changelog prose writes `artifact_metadata` ([changelog](https://blog.github.com/changelog/2026-01-13-new-fine-grained-permission-for-artifact-metadata-is-now-generally-available/)). actionlint rejects the underscore: `unknown permission scope "artifact_metadata". all available permission scopes are … "artifact-metadata" …` (`actionlint-out.txt`). The hyphen is correct in YAML.
- Changelog quote: the permission "replaces the broader `contents:read` and `contents:write` permissions for the artifact metadata APIs. Transition any workflows currently using the contents permission for artifact metadata APIs to the new artifact_metadata permission before February 3, 2026, when support for the old permission will be deprecated."
- Endpoint tables: "Repository permissions for "Artifact metadata"" lists seven `/orgs/{org}/artifacts/…` endpoints: POST `deployment-record`, `deployment-record/cluster/{cluster}`, `…/jobs`, `storage-record` need write; the three GETs need read. No `contents` row for them ([permissions for apps](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps); [REST artifact-metadata](https://docs.github.com/en/rest/orgs/artifact-metadata): "The fine-grained token must have the following permission set: "Artifact metadata" repository permissions (write)").
- Attestations: `POST /repos/{owner}/{repo}/attestations` "the attestations:write permission is required"; `GET …/attestations/{subject_digest}` "attestations:read" ([REST attestations](https://docs.github.com/en/rest/repos/attestations)). Neither page lists `contents` or `artifact-metadata` there.
- Verdict: required scope per docs = `artifact-metadata` (storage and deployment records), `attestations` (attestation endpoints). `contents` works after the deprecation date: NOT MEASURED (docs list no `contents` row, which suggests rejection). Settling experiment: hosted job with `permissions: {contents: write}` only, `gh api -X POST orgs/OWNER/artifacts/metadata/storage-record …`; expect 403 if retired.

### 5. GHSL-2025-091 primary text

Published 2025-09-02 on [securitylab.github.com/advisories/GHSL-2025-091_ansys_pymapdl/](https://securitylab.github.com/advisories/GHSL-2025-091_ansys_pymapdl/) (the old guessed URL without the project suffix returned 404):

- Title: "GHSL-2025-091: Code injection vulnerability in a GitHub Actions workflow of ansys/pymapdl". Timeline: reported 2025-08-04, fixed 2025-08-05.
- Summary: "A code injection vulnerability was identified in the GitHub Actions workflow migrator.yml of the ansys/pymapdl project on the latest main branch, enabling potential attackers to execute arbitrary code with privileged context and leak repository secrets."
- Analysis: "The GitHub action at .github/workflows/migrator.yml:93 executes user input from a comment body in the github-script action", the line being `` commentBody = `${{ github.event.comment.body }}`; ``. Trigger `issue_comment` (lines 29-30), `contents: write` (line 57), secret `PYANSYS_CI_BOT_TOKEN` (line 74). Credit: "discovered by CodeQL and an AI agent developed by the GitHub Security Lab".
- Use: it is a real-world instance of GHA-SEC-01 and -02 (attacker text in a `github-script` `script:`), and it was found by a machine, so an AI reviewer should find it too. It is not a `pull_request_target` case.

### 6. Enterprise Managed Users username charset

- "GitHub will normalize any non-alphanumeric character in your account's username into a dash." "Usernames for user accounts on GitHub can only contain alphanumeric characters and dashes (`-`)." "Normalized usernames also can't start or end with a dash" and "can't contain two consecutive dashes." GitHub appends "an underscore and your enterprise's shortcode"; "Usernames, including underscore and short code, must not exceed 39 characters." ([EMU usernames](https://docs.github.com/en/enterprise-cloud@latest/admin/managing-iam/iam-configuration-reference/username-considerations-for-external-authentication)).
- Settled for EMU: `[A-Za-z0-9-]` plus `_<shortcode>`. No `$`, backtick, quote, `;`, `&`, space or newline. Not settled: GHES, and bot logins (`name[bot]` contains `[` `]`, glob characters but no command separator; NOT MEASURED charset for apps). `github.actor` therefore is not an injection vector on github.com or EMU; GHA-SEC-01 SHOULD tier stands. The zizmor High on `actor` comes from its catch-all list (consolidation conflict 16), unchanged by this finding.

### 7. Cache-mode (docs and runner source, no hosted run)

**Defaults by trigger.** Docs: only `push`, `workflow_dispatch`, `repository_dispatch`, `delete`, `registry_package`, `page_build`, `schedule` "can create or overwrite caches in the default branch's scope. Runs triggered by any other event that resolves to the default branch are given read-only access … such as `pull_request_target`, `issue_comment`, and `workflow_run`" ([dependency-caching](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)). "The `pull_request` event is not affected. Caches created by a `pull_request` run are already scoped to the merge ref."

| Trigger | Default (docs) | Source |
|---|---|---|
| `pull_request_target` | read | dependency-caching |
| `issue_comment` | read | dependency-caching |
| `workflow_run` | read (changelog: "fork-pull-request `workflow_run` cascades"; a `workflow_run` started by a collaborator is NOT MEASURED) | dependency-caching, [2026-06-26 changelog](https://blog.github.com/changelog/2026-06-26-read-only-actions-cache-for-untrusted-triggers/) |
| `schedule` | write (listed trusted) | dependency-caching |
| `pull_request`, fork or not | not a default-branch scope; merge-ref scope; the docs assign no `read` default. NOT MEASURED whether a fork `pull_request` token is write inside its own scope | dependency-caching; changelog: "any trigger that uses a non-default-branch scope, such as `pull_request` and `release`, keeps read-write caching permission" |
| `issues`, other unlisted events on the default branch | read ("any other event that resolves to the default branch") | dependency-caching |

The changelog gives the test: a read token is issued when "the triggering event is untrusted, meaning someone other than a repository collaborator can trigger the event" and "the workflow execution context and cache scope come from the shared default-branch SHA".

**Callee clamp.** "An explicit `cache-mode` on the calling job, or inherited from the caller workflow, limits the cache access the called workflow can request. If the calling job neither sets nor inherits an explicit `cache-mode`, the called workflow can explicitly request `write` even when the caller's low-trust trigger defaults to `read`. … If a called workflow declares a `cache-mode` that requests access beyond this explicit limit, the run does not start and GitHub reports a validation error." `read` and `write-only` do not overlap, so a `write-only` caller cannot call a callee that declares `read`. So: not silently clamped; it is a hard failure. The exact error text is NOT MEASURED (server-side). Experiment: caller job `cache-mode: read` calling a callee with `cache-mode: write`, in a scratch public repo; read the run annotation.

**`ACTIONS_CACHE_MODE` in `run:`.** Docs: "`ACTIONS_CACHE_MODE` is only set in the environment of JavaScript and Docker container actions. It is not available to `run` steps, including `run` steps in composite actions." Runner source at tag v2.336.0 confirms (PR [#4538](https://github.com/actions/runner/pull/4538), merged 2026-07-09: "Export env `ACTIONS_CACHE_MODE` to steps from the `actions_cache_mode` job variable in `NodeScriptActionHandler` and `ContainerActionHandler`"):

```text
src/Runner.Worker/Handlers/NodeScriptActionHandler.cs:81  if (ExecutionContext.Global.Variables.TryGetValue("actions_cache_mode", out var cacheMode) && !string.IsNullOrEmpty(cacheMode))
src/Runner.Worker/Handlers/NodeScriptActionHandler.cs:83      Environment["ACTIONS_CACHE_MODE"] = cacheMode;
src/Runner.Worker/Handlers/ContainerActionHandler.cs:242  (same condition)
src/Runner.Worker/Handlers/ContainerActionHandler.cs:244      Environment["ACTIONS_CACHE_MODE"] = cacheMode;
src/Runner.Worker/JobExtension.cs:176-179               context.Output($"Cache mode: {cacheMode}");   // job-start log line only
```

`grep -n -i 'cache_mode\|CacheMode'` over `ScriptHandler.cs` and `CompositeActionHandler.cs` at the same tag returned nothing (files in `scratch/gha-trust-facts/runner/`). So a `run:` step cannot read the mode. The job log prints `Cache mode: <mode>` at job start (the PR body's `Actions cache-mode:` wording was changed by a later commit).

### 8. zizmor `unsafe-checkout` versus `dangerous-checkout`

- Source v1.33.1 `crates/zizmor/src/audit/mod.rs:30` declares `pub(crate) mod dangerous_checkout;`. In `dangerous_checkout.rs:33`: `audit_meta!(DangerousCheckout, "unsafe-checkout", "unsafe Git checkout");`. There is no `unsafe_checkout.rs` (404). The rule ident, the one users see and ignore, is `unsafe-checkout` ([source](https://raw.githubusercontent.com/zizmorcore/zizmor/v1.33.1/crates/zizmor/src/audit/dangerous_checkout.rs)).
- [docs.zizmor.sh/audits](https://docs.zizmor.sh/audits/) has the heading and anchor `dangerous-checkout` ("Detects dangerous Git checkout patterns"; fix: do not use `allow-unsafe-pr-checkout: true`). No `unsafe-checkout` heading. So the docs lag the code.
- Experiment (`fixtures/.github/workflows/prt-*.yml`, `zizmor-out.txt`):
  - `prt-opt-in.yml` (opt-in, no ignore): `error[unsafe-checkout]: unsafe Git checkout` at `:13:11`. JSON idents: `['anonymous-definition','concurrency-limits','dangerous-triggers','unpinned-uses','unsafe-checkout']`.
  - `prt-ignore-unsafe.yml` (`# zizmor: ignore[unsafe-checkout]`): finding suppressed, `5 findings (2 ignored)`.
  - `prt-ignore-dangerous.yml` (`# zizmor: ignore[dangerous-checkout]`): `error[unsafe-checkout]` still fires, `(1 ignored)` only the `dangerous-triggers` ignore.
- Verdict: use `unsafe-checkout` in every ignore comment and grep. Docs name is a stale alias. GHA-SEC-06's "match either name" must become "the rule is `unsafe-checkout`; an `ignore[dangerous-checkout]` is a silent no-op".

### 9. Local experiment and greps

Fixtures: `scratch/gha-trust-facts/fixtures/.github/workflows/` (`scopes-ok`, `scopes-underscore`, `prt-opt-in`, `prt-ignore-unsafe`, `prt-ignore-dangerous`, `cache-modes`). Versions: actionlint 1.7.12, zizmor 1.33.1 (`--offline --persona pedantic`).

| Planted | actionlint 1.7.12 | zizmor 1.33.1 pedantic |
|---|---|---|
| `models: read`, `artifact-metadata: write`, `attestations`, `id-token` (`scopes-ok`) | clean | no `excessive-permissions`; only `undocumented-permissions` (4 hits), `anonymous-definition`, `concurrency-limits` |
| `artifact_metadata: write`, `models: write`, `ref_protected: read` (`scopes-underscore`) | `[permissions]` error on `artifact_metadata` (unknown scope) and on `models: write` (only read/none); `ref_protected` also reported (2 `ref_protected` lines) | silent on all three: no unknown-scope audit |
| top-level `cache-mode: write`, job `cache-mode: write-only`, `uses:` job `cache-mode: read` (`cache-modes`) | `[syntax-check]` "unexpected key "cache-mode"" at workflow and job level | one `error[cache-poisoning]` at the `write-only` job; the top-level `write` under `pull_request_target`/`workflow_run`/`issue_comment` was not reported separately |
| `allow-unsafe-pr-checkout: true` | clean | `unsafe-checkout` (see 8) |
| `${{ env.ACTIONS_CACHE_MODE }}` and `$ACTIONS_CACHE_MODE` in a `run:` step | clean | clean |

Greps, run on the fixture set in a throwaway `git init` (red on the bad file, quiet on `scopes-ok.yml`):

```sh
# underscore scope names (invalid YAML keys)
git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E '^[[:space:]]+(artifact_metadata|code_quality|copilot_requests|pull_requests|security_events|id_token|vulnerability_alerts):'
# models is read/none only
git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E '^[[:space:]]+models:[[:space:]]*write'
# ref_protected used as a permission or trust claim
git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E '^[[:space:]]+ref_protected:'
# opt-in line without the correct zizmor ignore name
git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E 'allow-unsafe-pr-checkout:[[:space:]]*true' | grep -v -E 'zizmor: ignore\[unsafe-checkout\]'
# ACTIONS_CACHE_MODE used where it is never set (any hit in a run: step is dead logic)
git ls-files -z '.github/workflows/*' '*action.y*ml' | xargs -0 -r grep -n 'ACTIONS_CACHE_MODE'
```

Observed: the first three flagged only `scopes-underscore.yml` lines 9, 10, 11; the fourth flagged `prt-opt-in.yml:13` and `prt-ignore-dangerous.yml:13` and not `prt-ignore-unsafe.yml`; the fifth flagged `cache-modes.yml:19,21`; none flagged `scopes-ok.yml`.

### 10. Decision table (per fact)

| # | Fact | Verdict | Quote or evidence | Rules touched |
|---|---|---|---|---|
| 1 | `models` in `permissions:` | SETTLED as exists (read/none), docs table silent | blog "one line in your permissions block"; zizmor `("models", Severity::Low)`; actionlint read/none | TOK-01 (default-grants list: add `models: read` for Models calls) |
| 2 | `ref_protected` claim | ADVERTISED in `claims_supported`, absent from docs table; value NOT MEASURED | `web/oidc-config.json` | TOK-06 unchanged |
| 3 | Scoped secrets, secrets-permission split | Roadmap only; no changelog title through 2026-12-11 | roadmap table rows | dated-facts row unchanged, add scan date |
| 4 | Scope for artifact-metadata and attestation APIs | `artifact-metadata` (hyphen) and `attestations`; `contents` working NOT MEASURED | REST tables; changelog 2026-01-13 | TOK-02 attest line stays; add spelling note |
| 5 | GHSL-2025-091 text | SETTLED | quoted above | SEC-01/-02 example |
| 6 | EMU charset | SETTLED for EMU; GHES and bot charset NOT MEASURED | quoted above | SEC-01 SHOULD stays |
| 7a | Defaults by trigger | SETTLED from docs and changelog; fork `pull_request` token mode NOT MEASURED | table in 7 | CACHE-02 |
| 7b | Callee clamp | SETTLED: validation error, run does not start; message text NOT MEASURED | quoted in 7 | CACHE-03 corrected |
| 7c | `ACTIONS_CACHE_MODE` in `run:` | SETTLED: not set | file:line in 7 | CACHE-03 |
| 8 | zizmor audit name | SETTLED: `unsafe-checkout` | mod.rs:30, dangerous_checkout.rs:33, experiment | SEC-06 |

## Normative guidance candidates

1. **GHA-TOK-01 addendum (SHOULD).** A job that calls GitHub Models grants `models: read` and nothing broader; never write `models: write`. Rationale: the scope accepts `read`/`none` only (actionlint: `"write" is invalid … available values are "read", "none"`). Verify: `grep -n -E '^[[:space:]]+models:[[:space:]]*write'` finds nothing; `actionlint` reports `[permissions]`.
2. **GHA-TOK-01 addendum (MUST).** Write permission scope names with hyphens (`artifact-metadata`, `pull-requests`, `security-events`, `id-token`), never underscores. Rationale: the changelog prose uses `artifact_metadata`, copying it gives an invalid key. Verify: the underscore-scope grep in finding 9; `actionlint` `[permissions]` unknown scope. zizmor does not report it.
3. **GHA-TOK-02 (confirm, MUST).** An attest job lists `attestations: write`, `id-token: write`, `contents: read` and adds `artifact-metadata: write` only when it calls the storage-record or deployment-record APIs. Do not rely on `contents: write` for those APIs. Rationale: REST tables list `artifact-metadata`, not `contents`; changelog deprecation date 2026-02-03. Verify: `grep -n -E 'artifacts/metadata|storage-record|deployment-record'` on the workflow, then read the job's `permissions:` for `artifact-metadata`. `contents` fallback: NOT MEASURED.
4. **GHA-TOK-06 (confirm, MUST).** Do not write an OIDC trust condition on `ref_protected`. Bind `sub` to an environment or exact protected ref. Rationale: the claim is advertised but undocumented; its value is NOT MEASURED. Verify: `grep -n 'ref_protected'` over trust policies and workflows finds nothing.
5. **GHA-CACHE-02 (confirm, MUST).** Write a low-trust workflow's cache access as `read` or `none`; never `write`/`write-only` on `pull_request_target`, `workflow_run`, `issue_comment`, `issues`. Rationale: those events default to `read`; an explicit write "can bypass the secure default read-only cache restriction and reintroduce cache-poisoning risk" (workflow-syntax warning). Verify: the file-restricted grep in GHA-CACHE-02.
6. **GHA-CACHE-03 (rewrite, SHOULD).** A job that calls a reusable workflow which caches sets `cache-mode: read` (or `none`) on the `uses:` job. Never rely on a silent clamp: a callee that asks for more fails with a validation error and the run does not start. Rationale: with no caller cap, a callee may request `write` even on a low-trust trigger. Verify: every `uses: ./.github/workflows/…` or cross-repo workflow job in a low-trust file has `cache-mode:`; `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E '^[[:space:]]+uses:[[:space:]]*[^[:space:]]+\.ya?ml'` then read each.
7. **GHA-CACHE-03 (confirm, SHOULD).** Do not read `ACTIONS_CACHE_MODE` in `run:` steps or composite `run:`. Rationale: set only for JS and container actions (`NodeScriptActionHandler.cs:83`, `ContainerActionHandler.cs:244`). Verify: `git ls-files -z '.github/workflows/*' '*action.y*ml' | xargs -0 -r grep -n 'ACTIONS_CACHE_MODE'` finds nothing outside action source.
8. **GHA-SEC-06 (rewrite, MUST).** Name the rule `unsafe-checkout` in every suppression: `# zizmor: ignore[unsafe-checkout] <reason>`. Rationale: 1.33.1 ident is `unsafe-checkout`; `ignore[dangerous-checkout]` is a no-op (observed). Verify: the opt-in grep in finding 9 prints nothing; `zizmor --offline` shows no `unsafe-checkout` on files with an ignore.
9. **GHA-SEC-02 (add example, MUST).** Never put `${{ github.event.comment.body }}` (or any comment, issue or PR text) in a `github-script` `script:`, even in a template literal. Rationale: GHSL-2025-091 `migrator.yml:93`, `issue_comment` + `contents: write`. Verify: the GHA-SEC-02 grep; `zizmor --persona regular` `template-injection`.
10. **GHA-SEC-01 (confirm, SHOULD).** Keep `github.actor` in `run:` at SHOULD route-through-`env:`. Rationale: EMU and github.com logins are `[A-Za-z0-9-]` (+ `_shortcode` on EMU), so no shell metacharacter; the risk is spoofable identity, not injection. Raise to MUST only for GHES after the charset is measured there. Verify: `grep -n -E '\$\{\{[^}]*github\.actor'` in `run:` blocks.
11. **Dated-facts row.** Keep "scoped secrets: roadmap only" and add "no changelog title through 2026-12-11". Verify at each refresh: list `https://github.blog/changelog/month/MM-2026/` and grep titles `secret|scoped|custom-role`.
12. **Dated-facts row.** `pull_request_target` default block: the 2026-12-02 post is a reminder ("The enforcement date hasn't changed"). Do not mark "enforced and observed" until a blocked run is seen.

## AI-agent angle

| Mistake | Smallest check |
|---|---|
| Copies `artifact_metadata: write` from the changelog prose | underscore-scope grep; `actionlint` |
| Writes `models: write` or `models: admin` | `models` grep; `actionlint` |
| Trusts `ref_protected` in a cloud trust policy because it appears in a provider claim list | `grep ref_protected` |
| Writes `# zizmor: ignore[dangerous-checkout]` from the docs page; the finding still fires and the agent adds more ignores | opt-in grep; rerun zizmor |
| Reads `$ACTIONS_CACHE_MODE` in a `run:` step to branch behaviour; always empty | `grep ACTIONS_CACHE_MODE` |
| Assumes a callee's looser `cache-mode` is clamped; instead the run fails to start | `cache-mode` on every caching `uses:` job |
| Treats `github.actor` as a shell injection vector and "fixes" it with heavy escaping, or as safe identity | reading rule: spoofing, not injection |
| States scoped secrets or the secrets role as available | dated-facts row |
| Puts attest-job `contents: write` in place of `artifact-metadata: write` | attest-job reading check |

## Contested / evolving

- **Docs versus platform on scopes.** `models` is live but absent from the docs table (as of 2026-12-11); tool lists lag both ways (actionlint lacks `code-quality`, `copilot-requests`, `vulnerability-alerts`). Trend: docs table catches up; use zizmor's list plus the docs list and treat unknown scope errors from actionlint as lag only after checking the docs page.
- **`cache-mode` semantics.** Defaults changed twice: read-only token for untrusted triggers (2026-06-26), `cache-mode` GA (2026-09-10). Runner export shipped 2026-07 (v2.336.0). Expect more variables; do not hard-code the trigger list, re-read the dependency-caching page.
- **zizmor audit name.** Docs say `dangerous-checkout`, code says `unsafe-checkout`; a rename of the docs (or an alias) is likely. Re-test on each zizmor bump.
- **Scoped secrets.** Roadmap windows have expired without a changelog title. Trend: late; re-check monthly.
- **`pull_request_target` block.** Scheduled 2026-12-02, still not observed (as of 2026-12-11).

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | Workflow syntax, `permissions` table, `cache-mode` | 2026-12 (primary) | 17-scope list; `artifact-metadata`; no `models` |
| https://docs.github.com/en/actions/reference/security/oidc | OIDC claim table | 2026-12 (primary) | Documented claims; points to `claims_supported` |
| https://token.actions.githubusercontent.com/.well-known/openid-configuration | Live OIDC provider metadata | fetched 2026-12-11 (primary) | `ref_protected` advertised |
| https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching | Cache defaults, clamp, `ACTIONS_CACHE_MODE` | 2026-12 (primary) | Trigger table, validation error text |
| https://github.com/actions/runner/pull/4538 | PR exporting `ACTIONS_CACHE_MODE` | merged 2026-07-09 (primary) | Intended behaviour and files |
| https://raw.githubusercontent.com/actions/runner/v2.336.0/src/Runner.Worker/Handlers/NodeScriptActionHandler.cs (and `ContainerActionHandler.cs`, `JobExtension.cs`, `ScriptHandler.cs`) | Runner source at the tag | 2026-07-20 (primary) | file:line proof |
| https://blog.github.com/changelog/2026-06-26-read-only-actions-cache-for-untrusted-triggers/ | Read-only cache token change | 2026-06-26 (primary) | Rule for who gets read, and which triggers keep write |
| https://blog.github.com/changelog/2026-01-13-new-fine-grained-permission-for-artifact-metadata-is-now-generally-available/ | artifact-metadata GA | 2026-01-13 (primary) | Deprecation of `contents` for these APIs |
| https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps | Endpoint permission tables | 2026-12 (primary) | `Artifact metadata` and `Attestations` rows |
| https://docs.github.com/en/rest/orgs/artifact-metadata | REST artifact-metadata | 2026-12 (primary) | Per-endpoint permission text |
| https://docs.github.com/en/rest/repos/attestations | REST attestations | 2026-12 (primary) | `attestations:write` for create |
| https://securitylab.github.com/advisories/GHSL-2025-091_ansys_pymapdl/ | GHSL-2025-091 | 2025-09-02 (primary) | Primary advisory text |
| https://docs.github.com/en/enterprise-cloud@latest/admin/managing-iam/iam-configuration-reference/username-considerations-for-external-authentication | EMU usernames | 2026-12 (primary) | Charset and normalization |
| https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/ | 2026 security roadmap | 2026-03-26, updated 03-30 (primary) | Scoped secrets timeline |
| https://raw.githubusercontent.com/zizmorcore/zizmor/v1.33.1/crates/zizmor/src/audit/dangerous_checkout.rs | zizmor audit source | v1.33.1 (primary) | Rule ident `unsafe-checkout` |
| https://raw.githubusercontent.com/zizmorcore/zizmor/v1.33.1/crates/zizmor/src/audit/excessive_permissions.rs | zizmor permission severities | v1.33.1 (primary) | `models` Low, `artifact-metadata` Medium |
| https://docs.zizmor.sh/audits/ | zizmor audit docs | 2026-12 | Stale `dangerous-checkout` heading |
| https://blog.github.com/changelog/2026-12-02-github-actions-will-block-pull-request-target-by-default-in-affected-public-repo/ | PRT enforcement reminder | 2026-12-02 (primary) | "enforcement date hasn't changed"; not an observation |
| https://blog.github.com/changelog/2025-05-15-modelsread-now-required-for-github-models-access/ | `models:read` requirement | 2025-05-15 (primary) | What `models` gates |
| https://blog.github.com/ai-and-ml/generative-ai/automate-your-project-with-github-models-in-actions/ | GitHub Models in Actions | 2025 | `models: read` workflow example |
| https://github.blog/changelog/month/MM-2026/ (months 03-12, 931 slugs) | Changelog index scan | 2026-12-11 | Absence of a scoped-secrets entry |
