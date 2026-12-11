---
title: "GitHub Actions security: untrusted input, privileged triggers, tokens, secrets, OIDC, caches and artifacts (consolidated)"
topic: ci-gha-security
model: claude-opus-5-5
consolidates:
  - .agents/research/ci-gha-security/gha-untrusted-input.md
  - .agents/research/ci-gha-security/gha-privileged-triggers.md
  - .agents/research/ci-gha-security/gha-token-secrets-oidc.md
  - .agents/research/ci-gha-security/gha-cache-artifact-trust.md
  - .agents/research/ci-gha-security/gha-trust-facts.md (wave 2)
  - .agents/research/ci-gha-security/refute-facts.md
  - .agents/research/ci-gha-security/refute-checks.md
  - .agents/research/ci-gha-security/scratch/ (fixtures and tool outputs, read where a finding depends on them)
  - .agents/research/ci-audit/fleet-github-posture.md
  - .agents/research/ci-audit/fleet-github-shape.md
  - .agents/research/ci-audit/catalog-inventory.md
date: 2026-12-11
revised: 2026-12-11 (wave 2)
prefixes: [GHA-SEC, GHA-TOK, GHA-CACHE]
---

# GitHub Actions security (consolidated)

## Verdict

1. **Trust is decided by who controls a value, not by where it is read.** Every `${{ }}` falls into one of four classes: attacker, collaborator, workflow-derived or platform. Attacker and collaborator values never become executable text. Workflow-derived values (`needs.*.outputs`, `steps.*.outputs`, non-literal `matrix.*`, `inputs.*`) inherit the class of whatever wrote them and become executable text only when their producer is proven literal or validated. Passing a value through `env:` closes shell, `github-script` and composite sinks. It does not close sinks where an action evaluates its own input, writes to `$GITHUB_ENV`, `$GITHUB_PATH` or `$GITHUB_OUTPUT`, or splices text into an LLM prompt.
2. **`pull_request` runs PR code. `pull_request_target` only reads it as data.** Use `workflow_run` and `issue_comment` only with the gates listed below. GitHub scheduled a default block of `pull_request_target` on public repositories from 2026-12-02. Enforcement has not been observed (as of 2026-12), but the rules assume the block, so an agent that generates one has also produced an owner action. The 2026-12-02 changelog is a reminder post ("The enforcement date hasn't changed"), not an observation. The checkout v7 guard and its backport are a safety net, not the control: they miss `git fetch`, `gh pr checkout`, artifacts and `issue_comment`.
3. **Least token: root `permissions: {}` and a block on every job.** This is decided against root `contents: read` (conflict 7). An empty block costs no Scorecard points (settled in Scorecard source), and a job that forgets its block fails loudly instead of quietly inheriting.
4. **A job that holds a credential runs no build, install or test code and restores no cache.** This covers `id-token: write`, write scopes used for release or publish, and registry or deploy secrets. TanStack (2026-05) and Cline (2026-02) are this one rule broken twice. Such a job takes the build output as an artifact from the same run.
5. **`cache-mode` is real (GA 2026-09-10) and is the cache control.** Release, publish, deploy and attest jobs set `none`. Only credential-free jobs on the default branch seed caches. actionlint 1.7.12 rejecting the key is linter lag, not evidence the key is invalid. The `read` default covers every event that resolves to the default branch except `push`, `workflow_dispatch`, `repository_dispatch`, `delete`, `registry_package`, `page_build` and `schedule` (settled from the dependency-caching docs). The default does not bind a reusable workflow: called without an explicit cap, a callee may still request `write`, so a low-trust caller always caps it. A callee that asks for more than an explicit cap is not clamped; the run does not start.
6. **`persist-credentials: false` stays MUST on checkout v6+ (conflict 8).** v6 moved the token out of `.git/config`, but every later step can still read it.
7. **Severity follows the evidence.** `secrets.*` and `github.actor` expanded inside `run:` are SHOULD, not MUST (conflict 16): zizmor rates secrets Low/pedantic, and its High on `actor` comes from a catch-all heuristic. Wave 2 settled the login charset: github.com and Enterprise Managed Users logins are `[A-Za-z0-9-]` (EMU adds `_<shortcode>`), so `actor` cannot carry a shell metacharacter. Required environment reviewers are SHOULD, because a solo maintainer cannot approve their own run. Step-scoped secrets are SHOULD, because zizmor checks them only in the auditor persona. The environment's branch or tag policy is MUST.
8. **The lint tools are blind to half of these rules.** actionlint sees direct `github.event.*` in `run:` only. zizmor misses the following, measured on planted fixtures:
   - interpreting action inputs outside its 14-entry list;
   - newline injection into `$GITHUB_OUTPUT`;
   - prompts;
   - head checkout in `pull_request_target`;
   - executing a downloaded artifact;
   - `author_association` gates;
   - `id-token: write` on a build job;
   - a cache save under `pull_request_target`;
   - a reusable workflow called without a `cache-mode` cap under a low-trust trigger;
   - an underscore or otherwise unknown `permissions:` scope key;
   - colliding matrix artifact names.

   Each of those rules therefore carries a named reading check. The tools also err the other way: actionlint 1.7.12 rejects three valid scopes, and zizmor 1.33.1 names its checkout audit `unsafe-checkout` while its docs say `dangerous-checkout`, so a suppression copied from the docs does nothing.
9. **Names and semantics come from the implementation, not from prose.** Write `artifact-metadata`, not the changelog's `artifact_metadata`. `models` is a real scope (`read` or `none`) although the workflow-syntax table omits it. `ref_protected` is advertised by the OIDC provider but undocumented, so no trust condition rests on it. `ACTIONS_CACHE_MODE` reaches JavaScript and container actions only; a `run:` step never sees it (settled in runner source).
10. **Documented gaps (as of 2026-12-11).** Each item below needs a hosted run, a public scratch repository, an organisation or a cloud account. No rule depends on any of them, and each stays out of MUST until it is measured:
    - whether the `pull_request_target` default block is enforced, and the exact blocked-run annotation;
    - the value of `ref_protected` in a real token;
    - whether `contents` still authorises the artifact-metadata APIs after the 2026-02-03 deprecation;
    - the cache token mode of a fork `pull_request` inside its merge-ref scope, the default for a `workflow_run` started by a collaborator, and the text of the callee validation error;
    - whether an upload whose `path:` covers `$RUNNER_TEMP` reaches the checkout v6 credential file;
    - GCP attribute conditions and the AWS `job_workflow_ref` condition, both untested;
    - the login charset on GHES and for GitHub App bots;
    - scoped secrets and the secrets-permission split: no changelog title through 2026-12-11. That is absence from titles, not a search of docs bodies.

## The ruleset

Shell detail inside `run:` stays with SH-CI-07/08/09/10/23/24 (`skills/shell-quality-reference/ci.md`), and GHA-SEC cites those rows instead of restating them. The lint gate itself (tool versions, persona, the `cache-mode` ignore, fixture twins) is owned by `GHA-GATE` (ci-testing).

### GHA-SEC: untrusted input, privileged triggers, credentials on disk

**GHA-SEC-01 (MUST).** Classify each `${{ }}` as attacker, collaborator, workflow-derived or platform (table below). Never expand an attacker-class or collaborator-class value into executable text. Expand a workflow-derived value only when its producer is proven literal or validated (the table's condition); otherwise treat it like attacker text. That covers `run:`, `actions/github-script` `script:`, and a composite action's `run:` reading `inputs.*`. Instead, map the value in `env:` and read it with the interpreter's own syntax: `"$VAR"`, `$env:VAR` or `process.env.VAR`. Never use `${{ env.VAR }}`. A Windows step that handles such text uses `pwsh`, not `cmd`.
- Rationale: substitution happens before the shell parses the script, and quoting around `${{ }}` does not help. act ran a planted issue title as shell, and a job output carried the same payload into a second job ([dive F5](ci-gha-security/gha-untrusted-input.md)). The Ultralytics compromise (2024-12) was a branch name injected through a composite `run:`.
- Verification:
  - `actionlint` reports `[expression]`, but only for direct event fields.
  - `zizmor --offline --persona regular .` reports `template-injection` and covers `inputs`, `needs`, `matrix` and composite `action.yml`.
  - Reading grep: `git ls-files -z '.github/workflows/*' '*action.yml' '*action.yaml' | xargs -0 -r grep -n -E '\$\{\{[^}]*(github\.event\.|github\.head_ref|github\.ref_name|inputs\.|needs\.[^}]*\.outputs|steps\.[^}]*\.outputs|matrix\.|env\.)'`. A hit passes only if it sits under an `env:` key or a non-interpreting `with:` input.

| Class | Contexts | Inline in executable text |
|---|---|---|
| attacker | issue, PR, comment, review and release text; titles, bodies, labels; commit messages and author name or email; `github.head_ref`; `pull_request.head.ref`/`label`; `github.ref_name` on PR and tag triggers; `client_payload.*`; `workflow_run.head_branch`/`display_title`; artifact contents | never |
| collaborator | `inputs.*` of `workflow_dispatch` and `workflow_call` | never (zizmor High) |
| workflow-derived | `needs.*.outputs.*`, `steps.*.outputs.*`, non-literal `matrix.*`, `env.*`, `vars.*` | only when the producer is proven literal or validated. `needs.*.result` and `steps.*.outcome` are safe enums |
| platform | `github.sha`, `run_id`, `run_number`, `repository`, `event_name`, `runner.*`, numeric `*.number`, `pull_request.head.sha` | allowed; route through `env:` for uniformity |

`secrets.*` and `github.actor` inside `run:` are **SHOULD** route through `env:` (conflict 16, decided below). They become MUST once a project gates on `zizmor --persona pedantic`.

**GHA-SEC-02 (MUST).** Do not pass attacker-class or workflow-derived text into an action input that the action evaluates as a script, command, template or message body. Examples: github-script `script`, yq/jq `cmd`, ssh or azure `script`/`inlineScript`, slack `custom_payload`, `*_template`, gajira `comment`. Pass an identifier such as `github.event.comment.id` and let the action fetch the text, or validate the text to a literal in an earlier step.
- Rationale: `env:` cannot protect an input the action interprets. GHSL-2020-173 was code execution through double template evaluation in gajira-comment. GHSL-2025-091 (2025-09-02) is the github-script case. `ansys/pymapdl` `migrator.yml:93` put `${{ github.event.comment.body }}` in a JavaScript template literal inside `script:`, under `issue_comment`, with `contents: write` and a bot token. A template literal is not a quote. CodeQL and an AI agent found it, so an AI reviewer should find this shape too ([trust facts §5](ci-gha-security/gha-trust-facts.md)).
- Verification:
  - zizmor covers a hard-coded list of 14 actions only (`crates/zizmor/data/codeql-injection-sinks.json`).
  - For other actions, grep `git ls-files -z '.github/workflows/*' '*action.y*ml' | xargs -0 -r grep -n -E '^[[:space:]]+(script|cmd|inlineScript|custom_payload|comment|body|[a-z_]*_template)[[:space:]]*:.*\$\{\{'`. For each hit, read the action README to see whether it calls the input code, a template or a command.

**GHA-SEC-03 (MUST).** Do not write attacker-class or unvalidated workflow-derived text to `$GITHUB_ENV` or `$GITHUB_PATH`. Do not write it to `$GITHUB_OUTPUT` as `key=value` either. Validate it against a closed character set first (for example `case "$V" in (*[!A-Za-z0-9._/-]*) exit 1;; esac`), or write the text to a file under `$RUNNER_TEMP` and pass the path. This applies even after `env:` indirection.
- Rationale: the runner parses these files line by line, and each `NAME=VALUE` line sets a key. A newline in the value therefore adds a second key, which act showed overriding `admin=false`. This is settled in runner source: `src/Runner.Worker/FileCommandManager.cs` splits each line on the first `=` (main, last changed 2026-07-07).
- SH-CI-09/10 cover the delimiter form.
- Verification: `git ls-files -z '.github/workflows/*' '*action.y*ml' | xargs -0 -r grep -n -E 'GITHUB_(ENV|PATH|OUTPUT)'`, then read every hit. The broad pattern is deliberate: it catches `>>`, `>`, `tee -a` and pwsh `Add-Content $env:GITHUB_ENV`, which a redirect-only pattern misses. Each write must be a literal, a validated variable, or a heredoc with a per-write random delimiter. zizmor `github-env` fires only under dangerous triggers, and it fires on the trigger, not on the value.

**GHA-SEC-04 (MUST).** Do not gate a privileged step on `github.actor`, `github.triggering_actor` or `github.actor_id` equalling a bot.
- On `pull_request`, use `github.event.pull_request.user.login == 'dependabot[bot]' && github.event.pull_request.head.repo.full_name == github.repository`.
- Add `dependabot/fetch-metadata` where commit provenance matters.
- Rationale: `actor` is whoever acted last on the triggering context, so it can be spoofed. zizmor source also flags known bot `actor_id` comparisons, so `actor_id` is not a fix.
- Verification: zizmor `bot-conditions`, or `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E 'github\.(triggering_)?actor(_id)?[[:space:]]*[!=]='`.

**GHA-SEC-05 (MUST).** Build, test or run PR code only under `pull_request`.
- Use `pull_request_target` only as a data reader. All of these must hold:
  - the base branch is checked out;
  - the PR head sits in a subdirectory;
  - no step executes, installs, imports, sources or `cd`s into that subdirectory;
  - top-level `permissions: {}`;
  - no cache;
  - a comment states why the workflow is safe, beside `# zizmor: ignore[dangerous-triggers] <reason>`.
- In a privileged job, never fetch PR code by any other path: `git fetch …pull/…`, `gh pr checkout`, `curl` of PR content.
- Since 2025-12-08, `GITHUB_SHA` and `GITHUB_REF` under `pull_request_target` refer to the default branch. Name the PR head as `github.event.pull_request.head.sha` through `env:`.
- On a public repository, ship the owner's Actions event policy request with the workflow. Otherwise assume it is blocked (as of 2026-12). Prefer `pull_request` plus `workflow_run`, which needs no policy.
- Never switch a red fork or Dependabot `pull_request` job to `pull_request_target`. Those runs get a read token and no secrets by design.
- Rationale: the trigger carries secrets and a write-capable token, and the head-checkout-and-build idiom is the pwn request.
- Verification:
  - `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -l -E 'pull_request_target'`. Each file carries the comment, the ignore and `permissions: {}`.
  - In privileged files, `grep -n -E 'gh pr checkout|git (fetch|checkout)[^#]*pull/'` returns nothing.
  - Each `GITHUB_(SHA|REF)` hit has a stated reason.

**GHA-SEC-06 (MUST).** In a `pull_request_target` workflow, or a `workflow_run` workflow triggered by a PR, any checkout whose `ref:` or `repository:` names the PR head must set `allow-unsafe-pr-checkout: true`. Put the reason on the same line, written as the zizmor suppression: `allow-unsafe-pr-checkout: true # zizmor: ignore[unsafe-checkout] data only: <reason>`. Never write `ignore[dangerous-checkout]`: zizmor 1.33.1 does not honour that name, and the finding still fires (as of 2026-12). Pin `actions/checkout` in those files to a commit that contains the guard: v7.0.0 or later, or one of the backport releases v6.1.0, v5.1.0, v4.4.0, v3.7.0 or v2.8.0 (as of 2026-12). Never use v1 or a pre-backport patch such as v4.3.1, v5.0.1 or v6.0.3.
- Rationale: the guard throws on a fork-head checkout without the flag, so a data-reader that omits the flag fails closed. The flag is the review marker. Pre-backport commits have no guard. Floating majors received the guard silently; SHA pins of older patches did not.
- Verification:
  - In privileged files, `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E 'head[._](sha|ref|branch|repo|repository)|refs/pull/'`. The `[._]` covers `workflow_run.head_sha` and `github.head_ref`. Each checkout hit has the flag and the comment.
  - `grep -n -E 'actions/checkout@'`, compared against the guard tag table in [dive §4](ci-gha-security/gha-privileged-triggers.md).
  - zizmor 1.33.1 reports the opt-in line as `unsafe-checkout`. Settled in source: `dangerous_checkout.rs:33` declares `audit_meta!(DangerousCheckout, "unsafe-checkout", …)`. The docs heading `dangerous-checkout` is stale. The following command prints nothing: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E 'allow-unsafe-pr-checkout:[[:space:]]*true' | grep -v -E 'zizmor: ignore\[unsafe-checkout\]'`. Observed red on an opt-in without an ignore and on one with `ignore[dangerous-checkout]`, quiet on `ignore[unsafe-checkout]` ([trust facts §8](ci-gha-security/gha-trust-facts.md); re-run in this revision).

**GHA-SEC-07 (MUST).** A `workflow_run` consumer of a PR-triggered run must do all of the following:
- gate with `if:` on `workflow_run.event`, `conclusion` and head repository;
- set top-level `permissions: {}`;
- resolve the PR by head SHA and head repo, require exactly one open PR whose head has not moved;
- cap the artifact size (read it from the API);
- download into `mktemp -d -p "$RUNNER_TEMP"`;
- refuse symlinks;
- never execute, source or unpack the content into the workspace;
- post only text that has been validated.
- Rationale: the privileged workflow does not check out fork code, it downloads it. `download-artifact` extracts to `$GITHUB_WORKSPACE` by default (settled in its README, 2026-03-12).
- Verification:
  - In files with `workflow_run`, `grep -n -E 'unzip|tar -?x|bash \./|source |sh -c|eval '` finds nothing that touches the artifact path.
  - Every `download-artifact` step has a `path:` under `$RUNNER_TEMP`.

**GHA-SEC-08 (MUST).** `issue_comment` and other comment-triggered handlers authorise the commenter with `gh api repos/$REPO/collaborators/$LOGIN/permission`, requiring `.permission` to be `admin` or `write`. The field carries legacy base roles only: maintain maps to `write` and triage to `read`, so never test it for the string `maintain`. Use `.role_name` to name maintain or a custom role. Never use `author_association` alone. Never run PR code with a write token in such a handler; re-run the unprivileged `pull_request` workflow instead.
- Rationale: `MEMBER` means "a member of the organization that owns the repository", and `COLLABORATOR` means "invited to collaborate". Neither implies write access (settled in the GraphQL `CommentAuthorAssociation` enum descriptions, read in `octokit/graphql-schema` `schema.graphql` on 2026-12-11). The REST permission mapping is quoted from the collaborators API reference. Checkout v7 does not cover this event.
- Verification: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E 'author_association'`. Each hit in a comment-triggered file has a `/permission` API call in the same job.

**GHA-SEC-09 (MUST).** Every `actions/checkout` sets `persist-credentials: false`. The one exception is a job that runs `git push`: it sets `true` explicitly, with a comment, and uploads or caches nothing.
- Rationale: since v6.0.0 (2025-11-20) the token lives in a file under `$RUNNER_TEMP`. That file is readable by every later step, including third-party actions. Before v6 the token sat in `.git/config` and was swept into workspace uploads (Unit 42 ArtiPACKED, 2024-08-13: "The directory contains the hidden .git folder that stores the persisted GITHUB_TOKEN").
- Verification:
  - zizmor `artipacked`.
  - Compare the counts of `git ls-files -z '.github/workflows/*' '*action.y*ml' | xargs -0 -r grep -c -E 'uses:[[:space:]]*actions/checkout@'` and `grep -c 'persist-credentials: false'`.

### GHA-TOK: token, secrets, OIDC, environments

**GHA-TOK-01 (MUST).** Put `permissions: {}` at the workflow root and a `permissions:` block on every job, even if it only says `contents: read`. Never use `write-all` or `read-all`. A job that calls a reusable workflow must grant the callee's maximum need, because permissions are only kept or reduced down a call chain.
- Rationale: naming one scope sets every unnamed scope to `none`, and a job block replaces the root block. A job with no block inherits the repository default, which is `write` in many repos. Root `{}` makes an omission fail at checkout.
- Scorecard records an empty block as `PermissionLevelNone` (`checks/raw/permissions.go`, `validatePermissions`, main 2026-10-05), so `{}` loses no score.
- Supersedes GRADLE-CI-10 (root `contents: read`) and CS-CI-08 R6 ("top or every job").
- Verification:
  - Root: `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -L -E '^permissions:[[:space:]]*\{\}'` prints nothing.
  - Every job: the command below prints `file: job:` for each job under `jobs:` with no `permissions:` key, reusable-call jobs included, and prints nothing when every job has a block. It assumes the usual 2-space indentation (job keys at column 3, job keys' children at column 5); read any file indented differently. Neither the root grep nor `zizmor --persona auditor` or `pedantic` flags a job without a block under root `{}` (observed on a planted fixture).
    ```sh
    git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r awk '
    FNR==1{ if(j!=""&&!p) print f": "j; j=""; inj=0; f=FILENAME }
    /^jobs:/{inj=1; next}
    /^[^[:space:]#]/{ if(j!=""&&!p) print f": "j; j=""; inj=0 }
    inj && /^  [A-Za-z0-9_-]+:/{ if(j!=""&&!p) print f": "j; j=$1; p=0 }
    inj && /^    permissions:/{p=1}
    END{ if(j!=""&&!p) print f": "j }'
    ```
  - `grep -n -E 'permissions:[[:space:]]*(write-all|read-all)'` finds nothing.
  - `zizmor --persona auditor` reports no `excessive-permissions`. `write-all` showed only under auditor or pedantic in the experiment.

**GHA-TOK-02 (MUST).** A job that holds a credential runs no build, test, install or dependency code and restores no cache. Credentials here mean `id-token: write`, a `contents`/`packages`/`pages`/`deployments` write used to release or publish, or a registry or deploy secret. Such a job takes the build output as an artifact from the same run, without `run-id`, and checks its digest. Give `id-token: write` only to the job that federates; never put it at the workflow root.
- Rationale: in TanStack (2026-05-11), attacker code in a pipeline read the OIDC token. It then published 84 versions that carried valid provenance. Cline (2026-02) leaked publish tokens through a cache. zizmor misses `id-token` on a build job (fixture `d-idtoken-build`).
- Verification: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E 'id-token:[[:space:]]*write|(contents|packages|pages|deployments):[[:space:]]*write'`. Read each job for `npm (ci|install)|pnpm|yarn|pip install|uv sync|cargo (build|test)|go (build|test)|make|gradle|mvn|dotnet (build|test)|npx` and for cache inputs. No tool catches this.

Default grants for one job (the whole block):
- test, lint, build: `contents: read`
- release (create the GitHub Release): `contents: write`
- Pages deploy: `pages: write` and `id-token: write`
- PR comment: `pull-requests: write`
- attest: `id-token: write`, `attestations: write` and `contents: read`. Add `artifact-metadata: write` only when the job calls the storage-record or deployment-record APIs (scope GA 2026-01-13). `POST /repos/{owner}/{repo}/attestations` needs `attestations: write` alone. Never rely on `contents` for the artifact-metadata APIs: it was deprecated for them on 2026-02-03, and the REST tables list only `artifact-metadata` (whether `contents` still works is not measured)
- GitHub Models inference: `models: read`, plus `contents: read` if the job checks out (the scope takes `read` or `none` only)
- OIDC publish: `id-token: write` and `contents: read`
- container push: `packages: write` and `contents: read`
- code-scanning upload: `security-events: write` and `contents: read`

**GHA-TOK-03 (MUST).** Pass secrets to reusable workflows by name. Never use `secrets: inherit`, `toJSON(secrets)` or a structured secret read with `fromJSON(secrets.X)`. Store one value per secret.
- Rationale: an overprovisioned secret set reaches every step and action the callee runs. Fields read from a JSON secret are not redacted (GitHub secure-use; zizmor `unredacted-secrets`).
- Verification: zizmor `secrets-inherit`, `overprovisioned-secrets` and `unredacted-secrets`, or `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E 'secrets:[[:space:]]*inherit|toJSON\(secrets|fromJSON\(secrets\.'`.

**GHA-TOK-04 (SHOULD).** Map a secret only in the `env:` of the step that uses it. Never put it in workflow-level or job-level `env:`, and never write it to `$GITHUB_ENV`.
- Rationale: wider scopes hand the secret to every later step and third-party action, and masking does not cover derived copies.
- This is SHOULD, not MUST, because zizmor `secrets-outside-env` runs only in the auditor persona (since 1.24.0).
- Verification: `zizmor --persona auditor` `secrets-outside-env`. Also read the top-level and job `env:` blocks for `secrets\.`.

**GHA-TOK-05 (MUST).** Every job that uses a publish or deploy secret, or federates to a registry or cloud, names an `environment:`. That environment must have a deployment branch or tag policy that pins the release refs, and the secret or OIDC trust must be scoped to it.
- An environment with no rules counts as no gate.
- On the Free plan, environments can be configured on public repositories only. A repository converted to private keeps its environments, but their protection rules and secrets are ignored (as of 2026-12). A private Free repository therefore has no environment gate.
- Required reviewers plus "Prevent self-review" are **SHOULD** wherever the repository has more than one maintainer.
- Rationale: environment secrets are released only after the job's rules pass. A name alone protects nothing.
- Verification: `gh api repos/OWNER/REPO/environments --jq '.environments[] | {name, rules: [.protection_rules[]?.type], policy: .deployment_branch_policy}'`. An environment used by a publish job with empty rules and a null policy fails.

**GHA-TOK-06 (MUST).** Write cloud and registry OIDC trust conditions on the exact `aud` and an exact `sub` bound to an environment or protected ref.
- Never use `repo:ORG/REPO:*` or a `StringLike` wildcard.
- Write `sub` in the format the repository actually emits. Repositories created, renamed or transferred after 2026-07-15 emit `repo:OWNER@OWNER_ID/REPO@REPO_ID:…` (as of 2026-12). Re-check the trust after any rename, transfer or opt-in.
- On PyPI and npm trusted publishers, set the environment.
- Never write a condition on `ref_protected`. The provider lists it in `claims_supported`, but the docs claim table omits it and its value in a real token is not measured (as of 2026-12). Bind `sub` to an environment or an exact protected ref instead.
- Also SHOULD: add conditions on `repository_id`, `repository_owner_id` and `job_workflow_ref`.
- Rationale: in TanStack, "The trusted-publisher binding trusted the entire repository rather than a specific workflow on a protected branch" (Unit 42). Valid provenance proves which workflow and ref did the build, not that the build was clean.
- Verification:
  - Read the trust policy and grep it: `grep -n -E 'repo:[^" ]*\*|StringLike'` finds nothing. This catches an org-wide `repo:ORG/*:…`, an any-branch `…:ref:refs/heads/*` and `repo:ORG/REPO:*`, and stays quiet on `repo:ORG/REPO:environment:prod` (observed).
  - Decode a token from a test run and compare its `sub` with the condition.
  - `gh api repos/OWNER/REPO/actions/oidc/customization/sub`.
  - `grep -n 'ref_protected'` over trust policies and `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n 'ref_protected'` find nothing.

**GHA-TOK-07 (MUST).** Spell every `permissions:` scope key as the workflow-syntax table does, with hyphens: `artifact-metadata`, `pull-requests`, `security-events`, `id-token`. Never copy `artifact_metadata` from the changelog prose. `models` takes `read` or `none` only; never write `models: write`.
- Rationale: the 2026-01-13 changelog writes `artifact_metadata`, and the token dive copied it. The key the parser accepts is `artifact-metadata`. zizmor 1.33.1 reports no unknown scope, so a zizmor-only gate passes the typo ([trust facts §4, §9](ci-gha-security/gha-trust-facts.md)).
- Verification:
  - actionlint `[permissions]` reports `unknown permission scope "artifact_metadata"` and `"write" is invalid as permission of scope "models"`.
  - `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E '^[[:space:]]+([a-z]+_[a-z_]+:[[:space:]]*(read|write|none)|models:[[:space:]]*write)'` finds nothing. Observed red on `artifact_metadata: write`, `pull_requests: write` and `models: write`, and quiet on the hyphenated forms. A hit on a non-permission key is read and passed.
  - actionlint 1.7.12 also rejects three valid scopes, `copilot-requests`, `code-quality` and `vulnerability-alerts`, as unknown (observed 2026-12-11). That is linter lag, not a reason to drop the scope; the ignore is owned by GHA-GATE.

### GHA-CACHE: cache trust, keys, artifacts

**GHA-CACHE-01 (MUST).** Release, publish, deploy and attest jobs, and any job that holds `id-token` or a write scope, set `cache-mode: none` (keyword GA 2026-09-10, as of 2026-12). They also switch off the implicit cache of every setup action:
- setup-node: `package-manager-cache: false`;
- setup-uv: `enable-cache: false`;
- setup-gradle: `cache-disabled: true`;
- setup-python: omit `cache:`;
- `Swatinem/rust-cache` or `actions/cache`: none in the job.
- Rationale: a restore is a blind tar extraction into a job that holds a credential (Clinejection). The inputs remain needed because they survive a copy to a host without the keyword. zizmor suppresses `cache-poisoning` once `none` is in effect.
- Verification:
  - Each job matched by the GHA-TOK-02 grep contains `cache-mode: none`.
  - `git ls-files -z '.github/workflows/*' '*action.y*ml' | xargs -0 -r grep -n -E '^[[:space:]]*(cache|enable-cache)[[:space:]]*:' | grep -v -E ":[[:space:]]*[\"']?false[\"']?[[:space:]]*$"` finds nothing in those jobs. It catches quoted values and every ecosystem (`'npm'`, `gradle`, `maven`, `cargo`), not a fixed list.
  - Reading check for default-on caches, which no grep sees because the key is absent: `git ls-files -z '.github/workflows/*' '*action.y*ml' | xargs -0 -r grep -n -E 'actions/setup-node@|setup-gradle@|astral-sh/setup-uv@|Swatinem/rust-cache@|actions/cache(/restore)?@'` lists the steps. In each job from the GHA-TOK-02 grep, every setup-node step carries `package-manager-cache: false`, every setup-gradle step `cache-disabled: true`, every setup-uv step `enable-cache: false`, and no rust-cache or `actions/cache` step exists.
  - zizmor `cache-poisoning` reports nothing.
- actionlint 1.7.12 rejects the keyword, so the gate needs the named ignore owned by GHA-GATE.

**GHA-CACHE-02 (MUST).** Do not declare `cache-mode: write` or `write-only` on a low-trust trigger. A low-trust trigger is any event that resolves to the default branch other than `push`, `workflow_dispatch`, `repository_dispatch`, `delete`, `registry_package`, `page_build` and `schedule`. The common ones are `pull_request_target`, `workflow_run`, `issue_comment` and `issues` (as of 2026-12). On those triggers use `none` whenever PR or issue content, or a build, is touched. On those triggers, also set `cache-mode: read` or `none` on every job that calls a reusable workflow (the `uses:` job).
- Only credential-free jobs on the default branch (`push`, `schedule`) seed caches with `write`. PR test jobs use `read`.
- Rationale: an explicit `write` overrides the platform's read default on low-trust events. A default-branch entry can be restored by every branch. The default does not bind a callee: "If the calling job neither sets nor inherits an explicit `cache-mode`, the called workflow can explicitly request `write` even when the caller's low-trust trigger defaults to `read`" ([dependency-caching](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)). A callee in another file or repository would otherwise bypass the first sentence of this rule.
- Verification: the command below finds nothing. It restricts the search to low-trust files first, so a correct `push` seeding job with `cache-mode: write` stays green, and it matches quoted values. The `issues:` alternatives match the trigger, not an `issues: write` permission (observed both ways on planted fixtures).
  ```sh
  git ls-files -z '.github/workflows/*' | xargs -0 -r grep -l -E 'pull_request_target|workflow_run|issue_comment|^[[:space:]]*issues:[[:space:]]*$|^on:.*issues' | tr '\n' '\0' | xargs -0 -r grep -H -n -E "cache-mode:[[:space:]]*[\"']?(write|write-only)"
  ```
  zizmor `cache-poisoning` (1.31.0+). Neither tool catches an `actions/cache` save under `pull_request_target` with the default mode (fixture `b-prt-save`), so read for it. The file filter names the four common triggers only; read any workflow on another non-trusted default-branch event (for example `discussion_comment`) by hand.
  Caller cap: the command below lists every reusable-workflow call in a low-trust file. Each listed job carries `cache-mode: read` or `none`. Observed: it listed a capped and an uncapped call in a `pull_request_target` fixture and stayed quiet on a `push` caller. zizmor 1.33.1 `--persona auditor` reported no `cache-poisoning` on the uncapped call, so this listing is the only check.
  ```sh
  git ls-files -z '.github/workflows/*' | xargs -0 -r grep -l -E 'pull_request_target|workflow_run|issue_comment|^[[:space:]]*issues:[[:space:]]*$|^on:.*issues' | tr '\n' '\0' | xargs -0 -r grep -H -n -E '^[[:space:]]+uses:[[:space:]]*[^[:space:]]+\.ya?ml'
  ```

**GHA-CACHE-03 (SHOULD).**
- A job that calls a reusable workflow which caches sets `cache-mode` on the `uses:` job to cap the callee. On a low-trust trigger this is MUST under GHA-CACHE-02.
- Keep the callee's own `cache-mode` within the caller's cap. A callee that asks for more is not clamped: the run does not start and GitHub reports a validation error. `read` and `write-only` do not overlap, so a `write-only` caller cannot call a callee that declares `read`.
- Do not set `fail-on-cache-miss: true` in a job whose mode can deny a restore.
- Never read `ACTIONS_CACHE_MODE` in a `run:` step, a composite action's `run:` included: it is always empty there. Never gate logic on it. For diagnostics, read the `Cache mode: <mode>` line the runner logs at job start.
- Rationale: the docs say "the run does not start and GitHub reports a validation error" for a callee beyond the cap ([dependency-caching](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)). A denied restore is a silent miss. Runner v2.336.0 sets the variable only in `NodeScriptActionHandler.cs:81-83` and `ContainerActionHandler.cs:242-244`; `ScriptHandler.cs` and `CompositeActionHandler.cs` never touch it, and the docs say it "is not available to `run` steps" ([trust facts §7](ci-gha-security/gha-trust-facts.md)).
- Verification: `git ls-files -z '.github/workflows/*' '*action.y*ml' | xargs -0 -r grep -n -E 'fail-on-cache-miss:[[:space:]]*true|ACTIONS_CACHE_MODE'`. Any `ACTIONS_CACHE_MODE` hit in a workflow or `action.yml` is a finding; both tools stay silent on `$ACTIONS_CACHE_MODE` and `${{ env.ACTIONS_CACHE_MODE }}` in `run:` (observed). Read each `uses:` job that calls a callee with caching, and compare its cap with the callee's `cache-mode`.

**GHA-CACHE-04 (SHOULD).** Build a dependency or toolchain cache key as `<role>-${{ runner.os }}-${{ runner.arch }}-<toolchain>-${{ hashFiles('<lockfiles>') }}`.
- Never include `run_id`, `run_attempt`, `github.sha` or trace values.
- `restore-keys` may drop only the hash segment.
- Data that hands off within one run goes through an artifact named `…-${{ github.run_id }}-${{ github.run_attempt }}`, not `actions/cache`.
- Rationale: a key scoped to one run never hits, and a key without the attempt makes attempt 2 read attempt 1's leftovers. This one rule reconciles TEL-CI-10 (scratch) with TEL-BUILD-01 (build inputs).
- Verification: `git ls-files -z '.github/workflows/*' '*action.y*ml' | xargs -0 -r grep -n -E -A2 '^[[:space:]]*key:' | grep -E 'run_id|run_attempt|github\.sha'`. The `-A2` covers a `key: |` block whose value sits on the next two lines; read any longer block. Each hit is either scratch handed through an artifact (passes) or a build cache key (violation).

**GHA-CACHE-05 (MUST).**
- In a matrix job, each `upload-artifact` `name:` includes a `${{ matrix.* }}` value, and downloads use `pattern:` with `merge-multiple: true`.
- Keep `upload-artifact` and `download-artifact` on paired majors and bump them together.
- Never use artifact v3 (dead since 2025-01-30) or `actions/cache` v1/v2 (dead since 2025-02-01).
- Rationale: v4+ artifacts are immutable and unique per run, so the second matrix leg fails at runtime. Neither actionlint nor zizmor catches the collision (fixture `e-matrix-upload`).
- Verification:
  - For jobs with `strategy:`, read the `name:` under each `upload-artifact`.
  - `grep -n -E '(upload|download)-artifact@|actions/cache(/(save|restore))?@'`, and compare the majors.

**GHA-CACHE-06 (SHOULD).** Upload a named output directory. Never upload `.`, `${{ github.workspace }}`, `~` or `$RUNNER_TEMP`, and do not set `include-hidden-files: true` without an exclusion list. Set `retention-days` on every upload:
- 1 to 7 days for PR and test artifacts;
- at most 30 for build handoff;
- up to 90 only for release evidence.
- Rationale: artifacts are public on public repositories and have leaked tokens (Unit 42 ArtiPACKED, 2024-08-13). The default retention is 90 days, and the 2026-10-01 change widened what the setting covers, not the default.
- Verification: `grep -n -A8 -E 'upload-artifact@'`, then check each `path:` and `retention-days:`.

### Handed to other prefixes (not numbered here)

- **GHA-AGENT** (ci-cross-platform): the untrusted-input dive's LLM rule. Never splice event text into `prompt:`. Pass identifiers and let the agent fetch them with a read-only tool. An agent holding a write token or a shell tool does not run on outsider-authored text. No linter detects this (fixture 11) ([dive F8](ci-gha-security/gha-untrusted-input.md)).
- **GHA-GATE** (ci-testing):
  - an exact actionlint ignore for `unexpected key "cache-mode"` (rhysd/actionlint PR #745, issue #762);
  - the zizmor `--persona auditor` run needed to see `write-all` and `secrets-outside-env`;
  - an exact actionlint ignore for `unknown permission scope` limited to `copilot-requests`, `code-quality` and `vulnerability-alerts`, which actionlint 1.7.12 rejects although the workflow-syntax table lists them (observed 2026-12-11);
  - zizmor suppressions spelled `unsafe-checkout`, never `dangerous-checkout` (GHA-SEC-06);
  - bad/good fixture twins for each sink.
- **GHA-PIN** (ci-gha-supply-chain): the minimum checkout commit from GHA-SEC-06 is an input to the pin-floor policy.

### Dated facts

| fact | value | URL | source date |
|---|---|---|---|
| `pull_request_target` default block on public repos | enforced from 2026-12-02 (moved from 11-02); docs still in future tense on 2026-12-11; the 2026-12-02 post is a reminder ("The enforcement date hasn't changed"), not an observation; enforcement not observed | https://blog.github.com/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/ ; reminder https://blog.github.com/changelog/2026-12-02-github-actions-will-block-pull-request-target-by-default-in-affected-public-repo/ | 2026-11-02; 2026-12-02 |
| PRT workflow file and checkout from the default branch; `GITHUB_REF`/`SHA` = default branch; environment rules match the execution ref | effective 2025-12-08 | https://blog.github.com/changelog/2025-11-07-actions-pull_request_target-and-environment-branch-protections-changes/ | 2025-11-07 |
| checkout v7 fork guard, opt-out `allow-unsafe-pr-checkout` | v7.0.0 2026-06-18; backport enforced 2026-07-20 in v2.8.0, v3.7.0, v4.4.0, v5.1.0, v6.1.0; v1 excluded | https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/ (v7 and dates); backport tags at https://github.com/actions/checkout/releases | 2026-06-18 (note 2026-07-15); tags 2026-07-20 |
| checkout credential stored in a `$RUNNER_TEMP` file | v6.0.0 (release page: "Persist creds to a separate file") | https://github.com/actions/checkout#readme (states `$RUNNER_TEMP`); release https://github.com/actions/checkout/releases/tag/v6.0.0 | 2025-11-20 |
| `cache-mode` GA, values `read`/`write`/`write-only`/`none`; low-trust defaults `read` | all plans | https://blog.github.com/changelog/2026-09-10-control-github-actions-cache-access-with-cache-mode/ | 2026-09-10 |
| Cache default by trigger | `write` on the default branch only for `push`, `workflow_dispatch`, `repository_dispatch`, `delete`, `registry_package`, `page_build`, `schedule`; every other default-branch event (named: `pull_request_target`, `issue_comment`, `workflow_run`) gets `read`; `pull_request` and `release` keep read-write in their own non-default scope | https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching | 2026-12 |
| Read-only cache token for untrusted default-branch triggers | platform default, shipped before `cache-mode` GA | https://blog.github.com/changelog/2026-06-26-read-only-actions-cache-for-untrusted-triggers/ | 2026-06-26 |
| Reusable-workflow cache cap | no caller cap: callee may request `write` on a low-trust trigger; callee beyond an explicit cap: run does not start, validation error (text not measured) | https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching | 2026-12 |
| `ACTIONS_CACHE_MODE` exported to JS/container actions | runner v2.336.0 (release notes list #4538); set only in `NodeScriptActionHandler.cs:81-83` and `ContainerActionHandler.cs:242-244`, never in `run:` or composite `run:`; latest v2.339.0 (2026-12-10) | https://github.com/actions/runner/releases/tag/v2.336.0 (change: https://github.com/actions/runner/pull/4538; source https://raw.githubusercontent.com/actions/runner/v2.336.0/src/Runner.Worker/Handlers/NodeScriptActionHandler.cs) | 2026-07-20 |
| actionlint rejects `cache-mode` | 1.7.12 (2026-03-30) and main (2026-04-19); PR #745 ("Support cache-mode", unmerged) and issue #762 open | https://github.com/rhysd/actionlint/issues/745 | 2026-09-30 |
| zizmor version measured; `cache-poisoning` knows `cache-mode` and `dangerous-triggers` covers `issue_comment` since 1.31.0; `artipacked` lowered on checkout v6+ since 1.17.0; `secrets-outside-env` auditor-only since 1.24.0 | 1.33.1 | https://docs.zizmor.sh/audits/ | 2026-12 |
| zizmor checkout audit ident | `unsafe-checkout` in code (`dangerous_checkout.rs:33`); docs heading `dangerous-checkout`; `ignore[dangerous-checkout]` is a no-op | https://raw.githubusercontent.com/zizmorcore/zizmor/v1.33.1/crates/zizmor/src/audit/dangerous_checkout.rs | 1.33.1 (2026-11-22) |
| actionlint permission scope list | knows `models` (read/none) and `artifact-metadata`; rejects valid `copilot-requests`, `code-quality`, `vulnerability-alerts` as unknown | local run of actionlint 1.7.12 (this revision) | 2026-12-11 |
| `models` permission scope | `read` or `none`; gates GitHub Models inference with `GITHUB_TOKEN`; absent from the workflow-syntax 17-scope table | https://blog.github.com/changelog/2025-05-15-modelsread-now-required-for-github-models-access/ | 2025-05-15 (table checked 2026-12-11) |
| OIDC `ref_protected` claim | listed in `claims_supported`; absent from the docs claim table; value not measured | https://token.actions.githubusercontent.com/.well-known/openid-configuration | fetched 2026-12-11 |
| EMU username charset | `[A-Za-z0-9-]` plus `_<shortcode>`, at most 39 characters; GHES and app bots not measured | https://docs.github.com/en/enterprise-cloud@latest/admin/managing-iam/iam-configuration-reference/username-considerations-for-external-authentication | 2026-12 |
| GHSL-2025-091 | `ansys/pymapdl` `migrator.yml:93`, comment body in github-script `script:`, `issue_comment`; reported 2025-08-04, fixed 2025-08-05 | https://securitylab.github.com/advisories/GHSL-2025-091_ansys_pymapdl/ | 2025-09-02 |
| Immutable OIDC `sub` `repo:OWNER@ID/REPO@ID:…` | default for repos created, renamed or transferred after 2026-07-15; `@` delimiter since 2026-06-10; not on GHES | https://blog.github.com/changelog/2026-04-23-immutable-subject-claims-for-github-actions-oidc-tokens/ | 2026-04-23 |
| `artifact-metadata` permission | GA 2026-01-13; `contents` for those APIs deprecated 2026-02-03; YAML key is hyphenated (changelog prose writes `artifact_metadata`); REST tables list only `artifact-metadata` for storage- and deployment-record endpoints; whether `contents` still works is not measured | https://blog.github.com/changelog/2026-01-13-new-fine-grained-permission-for-artifact-metadata-is-now-generally-available/ ; https://docs.github.com/en/rest/orgs/artifact-metadata | 2026-01-13; 2026-12 |
| Workflow execution protections (event policies) | GA 2026-09-17 | https://blog.github.com/changelog/2026-09-17-workflow-execution-protections-in-github-actions-generally-available/ | 2026-09-17 |
| Scoped secrets, secrets-permission split | roadmap only; nothing shipped as of 2026-12-11; no changelog title among 931 slugs from 2026-03 to 2026-12 (titles only, not docs bodies); roadmap windows ended 2026-06-26 to 2026-09-26 | https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/ | 2026-03-26 |
| Artifact majors and limits | upload v7 (v7.0.0 2026-02-26), download v8; 500 per job; retention default 90, range 1–90; v3 dead 2025-01-30 | https://github.com/actions/upload-artifact | 2026-12 |
| Retention setting scope | now also covers checks, runs and statuses; public cap 90; default unchanged | https://blog.github.com/changelog/2026-10-01-actions-retention-now-covers-checks-runs-and-statuses/ | 2026-10-01 |
| `actions/cache` | current v6; v5 needs runner 2.327.1; legacy service off 2025-02-01 (v1/v2 fail) | https://github.com/actions/cache | 2026-12 |
| Implicit setup-action caches | setup-node v7 `package-manager-cache` defaults true; setup-uv `enable-cache: auto` skips release, tag, PRT and `workflow_run` | https://github.com/actions/setup-node | 2026-12 |
| Environments on Free plan | configurable on public repos only; on a repo converted to private, protection rules and environment secrets are ignored | https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments | 2026-12 |
| npm trusted publishing | CLI 11.5.1+, Node 22.14.0+; on `workflow_call` both parent and child need `id-token: write`; a configuration must publish within 2 days | https://docs.npmjs.com/trusted-publishers | 2026-12 |

## Conflicts resolved

| # | Conflict | Decision | Why |
|---|---|---|---|
| map 1 | Is `cache-mode` real? | Yes: GA 2026-09-10. Use it | Primary changelog and workflow-syntax quoted; zizmor 1.33.1 parses it. The actionlint error is linter lag (open issues) |
| map 5 | Is the PRT default block enforced? | Scheduled for 2026-12-02 and documented, but not observed. Rules assume it is blocked | The rule is the same either way, and a private-repo test proves nothing |
| map 6 | Which pins get the checkout guard? | A commit at or after a backport release, not "SHA versus tag" | Tag table measured by `curl` per tag ([dive §4](ci-gha-security/gha-privileged-triggers.md)) |
| map 7 | Root `{}` or `contents: read` | `{}` plus a block on every job | Scorecard source scores `{}` as none; zizmor's fix text says the same; `contents: read` hides a forgotten job block |
| map 8 | Does checkout v6+ still leak? | Not into the workspace, but readable on disk. MUST stays | checkout README and zizmor both lower severity without dropping the rule |
| map 15 | Retention change | 2026-10-01 widened the scope of the setting; the artifact default is still 90 days | Both sides were right about different things |
| map 16 | `secrets.*` and `github.actor` in `run:` | SHOULD | Measured: secrets Low/pedantic; actor High only through zizmor's catch-all TODO; logins cannot inject |
| map 17 | TEL-CI-10 versus TEL-BUILD-01 | GHA-CACHE-04: scratch versus content-addressed keys | They answer different questions; neither row needs editing beyond a pointer |
| intra | Untrusted-input rules 1–3 versus SH-CI-07/08/23/24 | GHA-SEC-01 owns trust classes and non-shell sinks; shell rows are cited, not restated | One owner per fact |
| intra | Token dive: reviewers MUST (rule 8) versus its own solo-maintainer finding | Branch or tag policy MUST, reviewers SHOULD | A solo maintainer cannot approve their own run |
| intra | Step-scoped secrets MUST (dive) | SHOULD | zizmor checks it only in the auditor persona; evidence is weaker than for `inherit` or `toJSON` |
| intra | Workflow execution protections GA: fetched (token dive) versus title-only (triggers dive) | GA 2026-09-17 accepted | The token dive fetched the changelog |
| intra | `actor_id` as a spoof fix (brief) | Rejected | zizmor `bot_conditions.rs` flags known bot ids too |
| UNVERIFIED | `$GITHUB_OUTPUT` newline injection, act-only evidence | Settled MUST | Runner `FileCommandManager.cs` parses one `NAME=VALUE` per line |
| UNVERIFIED | Default extraction path of `download-artifact` | Settled: `$GITHUB_WORKSPACE` | download-artifact README |
| UNVERIFIED | `author_association` semantics | Settled MUST for the permission API | GraphQL enum (octokit `schema.graphql`, read 2026-12-11): MEMBER means org member, COLLABORATOR means invited; neither means write |
| wave 2 | zizmor audit name: docs `dangerous-checkout` versus binary `unsafe-checkout` | `unsafe-checkout`; the docs name is stale | Source `dangerous_checkout.rs:33`; `ignore[dangerous-checkout]` observed as a no-op |
| wave 2 | `models` scope: absent from the docs table versus used by GitHub and known to both linters | Real scope, `read` or `none` | GitHub blog example and 2025-05-15 changelog; zizmor `("models", Severity::Low)`; actionlint accepts `read`, rejects `write` |
| wave 2 | `artifact_metadata` (changelog prose, token dive) versus `artifact-metadata` (workflow syntax) | Hyphen (GHA-TOK-07) | workflow-syntax table; actionlint rejects the underscore |
| wave 2 | `ref_protected`: provider metadata versus docs claim table | Advertised, never relied upon (GHA-TOK-06) | A provider can advertise a claim it omits from a token; value not measured |
| wave 2 | Callee cap: silent clamp (cache dive, open) versus failure | Validation error; the run does not start | dependency-caching docs quote |
| wave 2 | Cache defaults "not published beyond two names" (cache dive) | Published: seven trusted events write; every other default-branch event reads | dependency-caching docs and the 2026-06-26 changelog |
| wave 2 | actionlint scope list versus the docs scope list | The docs win; rejection of `copilot-requests`, `code-quality`, `vulnerability-alerts` is lint lag | Measured with actionlint 1.7.12 in this revision |

## Applied to the fleet

The fleet is read-only. Violations are findings for the owner.

**Satisfied**
- GHA-SEC-01 (attacker class): no event field, `head_ref` or `client_payload` is expanded in `run:` across 201 core and 1,189 mirror files. The rule is stated in-file at `ocx-sh/index/.github/workflows/governance.yml:171-173` ([ci-audit/fleet-github-posture.md:84,91](ci-audit/fleet-github-posture.md)).
- GHA-SEC-05: all three `pull_request_target` workflows are data readers. Example: `grimoire-lore/.github/workflows/validate.yml:58,66,88-98` has `permissions: {}`, the PR head in `pr-tree/` and `--ignore-scripts` ([posture:55-57](ci-audit/fleet-github-posture.md)).
- GHA-SEC-07: `ocx-sh/website/.github/workflows/lighthouse-comment.yml:75-79` refuses symlinks, artifacts over 100 MB and a wrong head SHA. `ocx/canary.yml:4-21` re-checks event, repo and the `main` tip ([posture:59-62](ci-audit/fleet-github-posture.md)).
- GHA-TOK-01 (core jobs): 0 core jobs lack a `permissions:` block, and 125 of 201 use root `{}` ([posture:103-106](ci-audit/fleet-github-posture.md)).
- GHA-TOK-02, worked pattern: `ocx-sh/ocx/.github/workflows/release.yml:23-27,264-266` signs only in `publish`. `indexbot` and `ocx-mirror-sdk` split `build` from `publish-pypi` ([posture:129-131,229](ci-audit/fleet-github-posture.md)).
- GHA-CACHE-01 partial: `ocx/release.yml:251` sets `cache: false`. `grimoire-lore/.github/workflows/publish.yml:33-37` sets `cache-mode: none` ([fleet-github-shape.md:128](ci-audit/fleet-github-shape.md)).
- GHA-CACHE-05: upload v7 and download v8 are paired fleet-wide ([shape:83](ci-audit/fleet-github-shape.md)).
- GHA-TOK-07, GHA-TOK-06 (`ref_protected`) and GHA-CACHE-03 (`ACTIONS_CACHE_MODE`): no fleet file uses an underscore scope, `models`, `ref_protected` or `ACTIONS_CACHE_MODE`. Measured in this revision by grep over 1,793 `.github` YAML files under `ocx-sh`, `grimoire-rs` and `ocx-contrib`.
- GHA-CACHE-02 (caller cap): no low-trust fleet workflow calls a reusable workflow. Both `validate.yml` data-reader gates set `cache-mode: none` (`ocx-sh/grimoire-lore/.github/workflows/validate.yml:71`, `grimoire-rs/index/.github/workflows/validate.yml:71`; same grep).

**Violated**
- GHA-TOK-01: 450 mirror jobs have no `permissions:` and inherit a repository default of `write` in 111 of 111 repos (`ocx-contrib/mirror-anchore/.github/workflows/mirror-syft.yml:83,135,569`). In core, 38 workflows have no root block and 27 use root `contents: read` ([posture:103-111](ci-audit/fleet-github-posture.md)).
- GHA-SEC-09: 1,459 mirror and 57 core checkouts persist credentials. `mirror-syft.yml:253` then runs a mirrored upstream binary with the workspace mounted read-write (:371-372) ([posture:111](ci-audit/fleet-github-posture.md)). The catalog's own `grimoire-lore/.github/workflows/publish.yml` checks out without `persist-credentials: false` because `gh auth setup-git` needs the token. It qualifies for the push exception only once it sets `true` explicitly with a comment ([catalog-inventory.md:77](ci-audit/catalog-inventory.md)).
- GHA-SEC-01 (workflow-derived class): upstream release tag strings reach `run:` text through `${{ matrix.version.version }}` and `${{ needs.discover.outputs.versions }}` in 150 `mirror-*.yml` files (`mirror-syft.yml:108,115,283`). No sanitiser was found (unverified). In `grimoire-rs/grimoire/.github/workflows/release.yml:148,313`, `needs.plan.outputs.*` is re-interpolated ([posture:85-93](ci-audit/fleet-github-posture.md)). SHOULD tier: 55 core and 900 mirror expansions of `secrets.GITHUB_TOKEN` and `github.actor` in `run:` (`mirror-syft.yml:45-49`).
- GHA-SEC-08: 122 `claude.yml`/`claude-write.yml` workflows gate on `author_association` only (`mirror-*/claude.yml:75-80`). `ocx-sh/ocx/.github/workflows/claude-write.yml` gates on MEMBER/OWNER with `contents: write` and `--allowedTools '*'` ([posture:64-66](ci-audit/fleet-github-posture.md)).
- GHA-SEC-06: `actions/checkout` v4.3.1 (pre-backport) ×21 in `ocx-sh/index` governance and render, and `governance.yml` is a `pull_request_target` file ([posture:57,190](ci-audit/fleet-github-posture.md)). The impact is low because that file never checks out the head. Separately, `grimoire-lore/.github/workflows/validate.yml:88-94` checks out `pull_request.head.sha` on v7.0.1 without `allow-unsafe-pr-checkout`. Per the guard code it should fail closed on fork PRs; this is derived from the code, not run ([triggers dive §4](ci-gha-security/gha-privileged-triggers.md)). No fleet file contains `allow-unsafe-pr-checkout` at all (grep of this revision), so the finding stands.
- GHA-TOK-02: `grimoire-rs/vscode/.github/workflows/release.yml:9-69` runs `npm ci`, tests and `npx --yes` publishers in a job that has workflow-level `contents: write` and `id-token: write`. `grimoire-rs/indexer/.github/workflows/release.yml:35-44` builds in the npm `id-token` job ([posture:212](ci-audit/fleet-github-posture.md)).
- GHA-TOK-03: `secrets: inherit` in 7 core workflows, for example `grimoire-rs/grimoire/.github/workflows/release.yml:334,347` ([posture:116](ci-audit/fleet-github-posture.md)).
- GHA-TOK-04 (SHOULD): workflow-level secrets in `vscode/release.yml:18-20` and `ocx/notify-discord.yml`. A masked secret is written to `GITHUB_ENV` at `ocx-sh/conventions/.github/actions/setup/action.yml:152` ([posture:115-117](ci-audit/fleet-github-posture.md)).
- GHA-TOK-05: 14 of 41 environments have no protection. `vscode` `release`, `indexbot` `pypi` and `ocx-mirror-sdk` `pypi` carry no rule. `OCX_ANNOUNCE_TOKEN` is a repository or org secret, not an environment secret ([posture:118-119](ci-audit/fleet-github-posture.md)).
- GHA-CACHE-01: 7 hand-written jobs with write permissions restore a cache. Examples: `vscode/release.yml` `setup-node cache: npm` (zizmor High), and `ocx/launcher-build.yml` with a toolchain cache next to `id-token`. Every mirror `push` job also uses the default cache of `setup-ocx` ([posture:159](ci-audit/fleet-github-posture.md)).
- GHA-CACHE-06 (SHOULD): 43 of 146 core uploads have no `retention-days` ([shape:132](ci-audit/fleet-github-shape.md)).

**New commitments.** These apply to any adopter, the fleet included:
- the `cache-mode` keyword on every credentialed job (GHA-CACHE-01/02);
- the opt-in flag as an audit marker, with its reason written as `# zizmor: ignore[unsafe-checkout] data only: <reason>` (GHA-SEC-06);
- a `cache-mode: read` or `none` cap on every reusable-workflow call from a low-trust trigger (GHA-CACHE-02);
- an owner-created event policy for each public-repo `pull_request_target` file (GHA-SEC-05);
- `artifact-metadata: write` on attest jobs that use those APIs;
- the immutable-subject format in trust policies (GHA-TOK-06).

**Not measured:**
- GHA-SEC-02, GHA-SEC-03 (attacker text), GHA-SEC-04, GHA-CACHE-04;
- OIDC trust policies, which are server-side ([posture:247](ci-audit/fleet-github-posture.md)).

## AI-agent failure modes

Ranked by how often each bites. Frequency comes from fleet zizmor counts: `artipacked` 1,513, `template-injection` 956, `excessive-permissions` 1,207 ([shape:182-202](ci-audit/fleet-github-shape.md)).

Wave 2 (2026-12-11) added one new class, 7, because its mechanism differs from the others: the agent follows prose that disagrees with the implementation. It also added instances to classes 3 and 6. Class 7 ranks last because the fleet shows no instance yet (grep of this revision); its rank is a guess, not a count.

1. **Stale-era idioms (training data predates 2025–2026).**
   - Mistakes:
     - writes `persist-credentials` defaults, or assumes v6 fixed the leak;
     - writes `pull_request_target` with a head checkout and a build for "fork CI with secrets";
     - treats `GITHUB_SHA` as the PR head;
     - writes `actions/cache@v2/v3` or `upload-artifact@v3`;
     - omits `cache-mode`, or deletes it because actionlint rejects it;
     - writes a root `contents: read`;
     - copies name-only or wildcard OIDC subjects.
   - Check: zizmor `artipacked`/`dangerous-triggers`, plus the GHA-SEC-05/06, GHA-CACHE-05 and GHA-TOK-06 greps.
2. **The quoting and indirection illusion.**
   - Mistakes:
     - quotes `"${{ … }}"` and calls it safe;
     - writes `${{ env.X }}` right after adding `env:`;
     - believes `env:` fixes `$GITHUB_OUTPUT`/`$GITHUB_ENV` writes and action inputs;
     - treats `needs`, `matrix` or `inputs` as trusted because they are not "event".
   - Check: `zizmor --persona regular` `template-injection`, plus the GHA-SEC-02/03 reading greps.
3. **Convenience privilege.**
   - Mistakes:
     - `secrets: inherit` as "the simple call";
     - `id-token: write` at the root "to make OIDC work";
     - one publish job that builds;
     - `cache: npm` on a release job "for speed";
     - `cache-mode: write` on `pull_request_target` "to make the cache work";
     - a caching reusable workflow called from a low-trust trigger with no `cache-mode` cap (wave 2).
   - Check: zizmor auditor `excessive-permissions`/`secrets-inherit`/`cache-poisoning`, plus the GHA-TOK-02 reading of credentialed jobs and the GHA-CACHE-02 caller-cap listing.
4. **Identity by label.**
   - Mistakes:
     - `github.actor == 'dependabot[bot]'`;
     - `author_association == 'MEMBER'` as authorisation;
     - an environment name taken as protection;
     - valid provenance taken as a clean build.
   - Check: zizmor `bot-conditions`, the `author_association` grep, `gh api …/environments`.
5. **Trusting tool silence.**
   - Mistakes:
     - treats a clean actionlint run as secure, though actionlint does not lint `action.yml`, triggers, permissions or secrets;
     - treats a clean zizmor run as complete, though zizmor misses everything listed in Verdict item 8.
   - Check: run the named reading heuristics on every privileged file, whatever the tool output says.
6. **Silencing the guard.**
   - Mistakes:
     - adds `allow-unsafe-pr-checkout: true`, `# zizmor: ignore[…]` or a broad actionlint ignore to turn a run green;
     - drops a valid scope (`copilot-requests`, `code-quality`, `vulnerability-alerts`) because actionlint 1.7.12 calls it unknown (wave 2).
   - Check: `grep -n -E 'allow-unsafe-pr-checkout|zizmor: ignore'`. Each hit has a reason comment on the same or the previous line. Every actionlint ignore matches one exact message.
7. **Prose over implementation (new class, wave 2).** Changelog prose, a docs page, a PR title or a provider claim list says one thing, and the parser, linter or runner does another.
   - Mistakes:
     - copies `artifact_metadata: write` from the changelog, or writes `models: write`;
     - writes `# zizmor: ignore[dangerous-checkout]` from the zizmor docs, sees the finding persist, then adds broader ignores (feeds class 6);
     - writes a trust condition on `ref_protected` because the provider advertises it;
     - reads `$ACTIONS_CACHE_MODE` in a `run:` step because the runner PR says it is exported "to steps"; it is always empty there;
     - assumes a callee's looser `cache-mode` is clamped, when the run does not start instead.
   - Check: actionlint `[permissions]` and the GHA-TOK-07 grep; the GHA-SEC-06 opt-in grep, then re-run zizmor after adding any ignore; `grep -n ref_protected`; the GHA-CACHE-03 `ACTIONS_CACHE_MODE` grep; compare each `uses:` job's cap with the callee's `cache-mode`.

## Open questions

### Needs an owner decision

1. **Catalog supersession.** Approve replacing rust CI-01, CI-03 and CI-14, GRADLE-CI-10 and CS-CI-08 R6 with pointers to GHA-TOK-01, GHA-SEC-09 and GHA-SEC-05/06. Moving the token-model statements out of REL-06, PY-PKG-10, TS-PKG-16, GO-REL-11 (whose single job holds `id-token`, `contents: write` and `attestations`, which contradicts GHA-TOK-02), SW-REL-16 and DN-REL-12 also needs approval. These edits change other sets.
2. **TEL pointers.** Approve adding a GHA-CACHE-04 pointer to TEL-CI-10 and TEL-BUILD-01, with their text unchanged.
3. **Fleet follow-ups (findings only, nothing changed).**
   - Confirm whether the three `pull_request_target` repositories are public, and if so whether an event policy allows those files.
   - Confirm whether `grimoire-lore/.github/workflows/validate.yml:88-94` fails on fork PRs under checkout v7.0.1.
   - Decide the generator fix for the 450 mirror jobs that have no permissions and persist credentials, which is one template change ([posture smell 1](ci-audit/fleet-github-posture.md)).
4. **Hosted-run resources.** The documented gaps in Verdict item 10 can only be closed with a public scratch repository, a test organisation and cloud test accounts. Decide whether to provide them. No rule waits on the answer.

### Deserves another research round

Wave 2 answered every desk-researchable question from wave 1. What remains is the hosted-run list in Verdict item 10 plus one fleet question:
- **ci-audit (fleet-side, gha-untrusted-input):** can the fleet mirror generator's version type carry shell metacharacters into `matrix.version.version` and `needs.discover.outputs.versions`? This decides whether the 150 `mirror-*.yml` GHA-SEC-01 findings are live or latent.

## Sub-artifacts

- [ci-gha-security/gha-untrusted-input.md](ci-gha-security/gha-untrusted-input.md): trust classes, eight sink families, 19 planted fixtures through actionlint, zizmor and act, conflict 16.
- [ci-gha-security/gha-privileged-triggers.md](ci-gha-security/gha-privileged-triggers.md): `pull_request_target` default block, 2025-12-08 ref change, checkout v7 guard and backport tag table, `workflow_run` artifacts, `issue_comment`, `repository_dispatch`.
- [ci-gha-security/gha-token-secrets-oidc.md](ci-gha-security/gha-token-secrets-oidc.md): permissions model and the root-block verdict, per-job grants, secrets, OIDC subjects and trust templates, environments, TanStack.
- [ci-gha-security/gha-cache-artifact-trust.md](ci-gha-security/gha-cache-artifact-trust.md): `cache-mode`, scopes and keys, release jobs and Clinejection, implicit setup-action caches, checkout credentials, artifacts v4+, the cache-key rule.
- [ci-gha-security/gha-trust-facts.md](ci-gha-security/gha-trust-facts.md) (wave 2): `models` scope, `ref_protected`, scoped-secrets status, artifact-metadata spelling and endpoints, GHSL-2025-091, EMU charset, cache defaults by trigger, callee cap, `ACTIONS_CACHE_MODE` in runner source, zizmor `unsafe-checkout`.
- [ci-gha-security/refute-facts.md](ci-gha-security/refute-facts.md) and [ci-gha-security/refute-checks.md](ci-gha-security/refute-checks.md): the FACT and CHECK refutation passes behind the first revision.

## Key sources

- https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target
- https://blog.github.com/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/
- https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/
- https://github.com/actions/checkout/blob/main/src/unsafe-pr-checkout-helper.ts
- https://blog.github.com/changelog/2026-09-10-control-github-actions-cache-access-with-cache-mode/
- https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching
- https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
- https://docs.github.com/en/actions/reference/security/secure-use
- https://docs.github.com/en/actions/reference/security/oidc
- https://securitylab.github.com/resources/github-actions-untrusted-input/
- https://securitylab.github.com/resources/github-actions-preventing-pwn-requests/
- https://docs.zizmor.sh/audits/
- https://github.com/actions/runner/blob/main/src/Runner.Worker/FileCommandManager.cs
- https://raw.githubusercontent.com/ossf/scorecard/main/checks/raw/permissions.go
- https://unit42.paloaltonetworks.com/monitoring-npm-supply-chain-attacks/
- https://unit42.paloaltonetworks.com/github-repo-artifacts-leak-tokens/
- https://adnanthekhan.com/posts/clinejection

## Revision log

2026-12-11. Inputs: [refute-facts.md](ci-gha-security/refute-facts.md) and [refute-checks.md](ci-gha-security/refute-checks.md). Every revised command was re-run on planted bad and good fixtures (git repos, `git add -f`) and went red on the bad file and quiet on the good file unless stated. No rule ID was renumbered, retired or demoted.

**FACT lens**

| Refutation | Decision | Change |
|---|---|---|
| GHA-TOK-06 quote wording | Accepted (re-fetched: "rather than", not "not") | Rationale now quotes the Unit 42 sentence verbatim |
| GHA-SEC-08 `maintain` never appears in `.permission` | Accepted (re-fetched REST reference: "maintain role is mapped to write") | Rule requires `.permission` `admin` or `write`, forbids testing for `maintain`, names `.role_name` for maintain and custom roles |
| GHA-SEC-01 MUST contradicts the table | Accepted | MUST now forbids attacker and collaborator text outright and allows workflow-derived text only under the table's literal-or-validated condition |
| actionlint #745 is a PR | Accepted | Dated-facts row and GHA-GATE handoff say "PR #745, issue #762" |
| checkout `$RUNNER_TEMP` row cites the wrong page | Accepted | Row cites the checkout README for `$RUNNER_TEMP`, keeps the v6.0.0 release for the version |
| checkout backport tags not on the changelog | Accepted (facts right) | Row adds the checkout releases URL for the five backport tags |
| `ACTIONS_CACHE_MODE` version not on PR #4538 | Accepted (facts right) | Row cites the runner v2.336.0 release, PR kept as the change link |
| "Unit 42, 2024" artifact leak uncited | Accepted (fetched ArtiPACKED, 2024-08-13) | GHA-SEC-09 quotes it, GHA-CACHE-06 cites it, URL added to Key sources |
| Nit: SEC-06 zizmor audit name | Accepted | Verification says match either `unsafe-checkout` or `dangerous-checkout`; neither is authoritative |
| Nit: Verdict 2 states the PRT block as fact | Accepted | Verdict 2 says scheduled from 2026-12-02, not observed, rules assume it |
| Nit: catalog `publish.yml` breaks GHA-SEC-09 | Accepted as a fleet finding | Added to "Violated" under GHA-SEC-09 |
| Could not verify: `CommentAuthorAssociation` wording | Settled | Enum descriptions read in `octokit/graphql-schema` `schema.graphql`: MEMBER "a member of the organization that owns the repository", COLLABORATOR "invited to collaborate". GHA-SEC-08 stays MUST |
| Could not verify / caveat: Free-plan environments | Settled, wording corrected | Docs: Free can configure environments on public repos only; a repo converted to private keeps rules and secrets but ignores them. GHA-TOK-05 and its dated-facts row reworded |

**CHECK lens**

| Refutation | Decision | Change (observed) |
|---|---|---|
| GHA-SEC-06 grep misses `workflow_run.head_sha` and `github.head_ref` | Accepted | Pattern `head[._](sha\|ref\|branch\|repo\|repository)\|refs/pull/`. Red on both planted forms, quiet on a `github.sha` checkout |
| GHA-SEC-03 grep misses pwsh, `tee -a`, `>` | Accepted | Pattern `GITHUB_(ENV\|PATH\|OUTPUT)` with a read of every hit. Red on all three forms, quiet on a `$RUNNER_TEMP` write |
| GHA-CACHE-01 misses quoted values, other ecosystems, absent setup-node key | Accepted | Key-based grep that drops only `false`. Red on `cache: 'npm'` and `cache: gradle`, quiet on `cache: false` and `package-manager-cache: false`. Added a named reading check over setup-node, setup-gradle, setup-uv, rust-cache and `actions/cache` steps for the off-switch keys |
| GHA-CACHE-02 command greps every file and goes red on a correct seed job | Accepted | File-restricted pipeline with quoted values and `grep -H`. Red on quoted `cache-mode: "write"` under `workflow_run`. Quiet on a `push` seeding job with `cache-mode: write` and `issues: write` permission, and on an `issues:` trigger job with `cache-mode: none` |
| GHA-TOK-01 "a block on every job" has no check | Accepted | Added a POSIX awk job-block check (2-space indent assumed, stated). Printed `root-only.yml: noblock:` and `wr.yml: a:`, skipped the job with a block, printed nothing on this repository's four workflows. Re-confirmed zizmor `auditor` and `pedantic` silent on that shape |
| GHA-TOK-06 grep misses org-wide and any-branch wildcards | Accepted | Pattern `repo:[^" ]*\*\|StringLike`. Red on `repo:ORG/*:…`, `…refs/heads/*`, `repo:ORG/REPO:*` and `StringLike`; quiet on `repo:ORG/REPO:environment:prod` with `StringEquals` |
| GHA-CACHE-04 misses multi-line `key: \|` | Accepted | `grep -A2` on `key:` lines, filtered for run values; limit (two continuation lines) stated. Red on the planted `key: \|` with `run_id`, quiet on a `hashFiles` key |
| GHA-SEC-01 grep omits `github.ref_name` | Accepted | `github\.ref_name` added to the alternation. Red on `echo "${{ github.ref_name }}"` |

**Wave 2 (2026-12-11)**

Input: [gha-trust-facts.md](ci-gha-security/gha-trust-facts.md). Every command new in this pass was run on planted fixtures (throwaway git repo, actionlint 1.7.12, zizmor 1.33.1). Each went red on the bad file and stayed quiet on the good file. No rule ID was renumbered, retired or demoted. One rule was added (GHA-TOK-07) and one failure class was added (7).

| Change | Where | Basis |
|---|---|---|
| Verdict 1: aligned with GHA-SEC-01 (workflow-derived values allowed only when proven literal or validated); the refute pass had fixed the rule but not the Verdict | Verdict | refute-facts GHA-SEC-01 |
| Verdict 2: the 2026-12-02 post is a reminder, not an observation | Verdict, dated facts | trust facts summary; reminder changelog |
| Verdict 5: low-trust default covers every default-branch event except seven trusted ones; uncapped callee may request `write`; over-cap callee fails | Verdict | trust facts §7 (dependency-caching docs) |
| Verdict 7: login charset settled for github.com and EMU; conflict 16 stands | Verdict | trust facts §6 |
| Verdict 8: two more zizmor blind spots (uncapped callee, unknown scope); tool errors in the other direction | Verdict | trust facts §8-9; caller-cap run of this pass |
| Verdict 9 added: names and semantics come from the implementation | Verdict | trust facts §1, §2, §4, §7 |
| Verdict 10 added: documented gaps moved out of Open questions | Verdict | trust facts NOT MEASURED items; unanswered wave-1 hosted-run questions |
| GHA-SEC-02: GHSL-2025-091 added as the github-script example | rule rationale | trust facts §5 |
| GHA-SEC-06 changed in place: the reason is `# zizmor: ignore[unsafe-checkout] data only: <reason>` on the opt-in line; `dangerous-checkout` forbidden; "match either name" removed | rule text, verification | trust facts §8; opt-in grep re-run |
| GHA-TOK-02 grants: attest line narrowed to storage- and deployment-record APIs, `contents` not relied on; `models: read` line added | default grants | trust facts §1, §4 |
| GHA-TOK-06 changed in place: never condition on `ref_protected`; grep added | rule text, verification | trust facts §2 |
| GHA-TOK-07 added (MUST): hyphenated scope keys, `models` read/none | new rule | trust facts §4, §9; actionlint run of this pass |
| GHA-CACHE-02 changed in place: low-trust defined from docs; caller cap on `uses:` jobs under low-trust triggers; caller-cap listing added; file-filter limit stated | rule text, verification | trust facts §7; fixture run (zizmor silent on uncapped call) |
| GHA-CACHE-03 changed in place: callee beyond cap fails, not clamped; `ACTIONS_CACHE_MODE` empty in `run:`, settled in runner source; grep scope widened to `action.yml` | rule text, verification | trust facts §7 |
| GHA-GATE handoff: actionlint scope-lag ignore; `unsafe-checkout` suppression name | handoffs | actionlint run of this pass (rejects `copilot-requests`, `code-quality`, `vulnerability-alerts`) |
| Dated facts: 9 rows added, 4 rows extended | dated facts | trust facts §1-8; actionlint run |
| Conflicts: 7 wave-2 rows | conflicts | trust facts §1, §2, §4, §7, §8; actionlint run |
| Fleet: TOK-07, TOK-06, CACHE-03 and CACHE-02 caller cap satisfied; SEC-06 finding confirmed (no `allow-unsafe-pr-checkout` anywhere) | Applied to the fleet | grep of 1,793 fleet `.github` YAML files in this pass |
| Failure class 7 added (prose over implementation); instances added to classes 3 and 6 | AI-agent failure modes | trust facts AI-agent angle |
| Open questions: wave-1 research items answered or moved to Verdict 10; owner item 4 (hosted-run resources) added; one fleet-side item kept | Open questions | this pass |
| Sub-artifacts, Key sources: trust facts, refute files and the dependency-caching page added | Sub-artifacts, Key sources | this pass |

Validation round 1 (2026-12-11). GHA-TOK-01 now grades a missing job block by the root grant: MUST when the root is absent or wide, SHOULD under `{}` or a read root (measured over uv, workers-sdk, core, deno and ruff; `job_permissions.awk` prints the class). GHA-TOK-02 gains the build-then-publish split and a SHOULD exception for single-job build-and-sign reusable builders. GHA-TOK-03 allows a structured secret in a unit that documents the contract (SHOULD). GHA-TOK-05 states that a null policy fails. GHA-TOK-07 reads a `with:` permissions string. New GHA-TOK-08 (MUST: an App token carries `permission-*` scopes and `repositories:`, never `skip-token-revoke: true`; sources: the create-github-app-token README and the zizmor `github-app` audit). New GHA-TOK-09 (SHOULD: never forward the OIDC request variables) and GHA-TOK-10 (SHOULD: an exact signer identity, never a `.*` regexp). GHA-SEC-01 reads through the new `run_expr.awk`. GHA-SEC-02 widens its key regexp, GHA-SEC-03 adds `**/*.sh`, GHA-SEC-04 matches `==` only, and the attacker-class row names the fork-head repository fields. GHA-SEC-05 grades a metadata-only `pull_request_target` workflow SHOULD. GHA-CACHE-01 aligns with the GHA-TOK-02 credential-job definition and grades a bot-commit job SHOULD. GHA-CACHE-04 allows a rolling save-only default-branch key with a `restore-keys` prefix (deno).

Validation round 2 (2026-12-11). GHA-SEC-04 gains a second grep for a verification step skipped by actor identity (`actor != 'dependabot[bot]'` on a drift check, SHOULD; changed-files). GHA-SEC-05, 06 and 07 anchor their trigger selectors on `^ *name:` so a trigger name inside an expression or `workflow_run_id` no longer selects a file; GHA-SEC-05 and 06 list privileged files whose checkout `ref:` is an expression (svelte); GHA-SEC-07's third command reads each download step's `path:` against `RUNNER_TEMP` (vscode). GHA-SEC-08 drops a low-trust moderation filter from the findings (claude-code); the `triage` floor of svelte is rejected, the `write` floor stays. New GHA-SEC-10 (SHOULD): a `push: tags` workflow whose patterns are a namespace (`ciflow/*`) is a PR trigger, not a release (pytorch, 78 files). GHA-TOK-01 prints a SHOULD line when the root block is absent and every job has one and reads quoted keys (cargo-dist). GHA-TOK-02 grep takes `make` and `npx` at command position and records the two-gate stage-only design as SHOULD (zod). GHA-TOK-05 ignores the auto-created `copilot` environment and the comment matches the row: a null policy fails whatever the rules. GHA-CACHE-01, GHA-TOK-02 and GHA-TOK-05 scope regexes read quoted `id-token` and scope keys. Settings cells print `did not run:` on a failed call.

Validation round 3, fixer gha (2026-12-11). New rows GHA-SEC-11 (SHOULD, approve-by-comment binds to the reviewed SHA; otel), GHA-TOK-11 (SHOULD, trusted publishing instead of a stored registry token; httpx against four OIDC repositories, PyPI docs read 2026-12-11), GHA-TOK-12 (SHOULD, no token in a remote URL; peaceiris, hashicorp), GHA-CACHE-07 (CONSIDER, build digest through a job output; langchain). GHA-SEC-08 accepts a live org-team or triage check as SHOULD, names `MEMBER` as not write, gets a primary cell over every comment-triggered file plus a script cell; GHA-SEC-07 names artifact-file-to-output; GHA-TOK-01 SHOULD for a single-job root grant without credential scope and for a workflow_call-only file; GHA-TOK-05 attest-only job SHOULD; GHA-TOK-08 `permission-workflows` needs a reason; GHA-TOK-02 gets `credential_build.awk`; quoted `uses:` in the SEC-09, TOK-08, AGENT and cache cells; GHA-SEC-01 trust classes: `github.ref`, typed `choice`/`boolean`/`number` inputs SHOULD (choice validation UNVERIFIED); `run_expr.awk` class tags and literal-matrix count line. Rejected: force-push of a protected branch as its own row (one repository, storybook), labelled agent cells (a header line breaks the print-nothing-when-clean contract).
