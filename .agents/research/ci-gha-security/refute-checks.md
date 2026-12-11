# Refutation report: verification lens, ci-gha-security.md

Method: planted wrong/right files under `scratch/refute-checks/{bad,good,g2,g3}` (git repos, files `git add -f`), ran every grep as written, ran actionlint 1.7.x and zizmor 1.33.1 (`~/.cache/research-lang/ci-tools/zizmor/bin/zizmor`). Runner script: `scratch/refute-checks/run.sh`.

## GHA-SEC-06 : grep misses two head-checkout forms
- Problem: `grep -E 'head\.(sha|ref|repo)|refs/pull/'` does not match `workflow_run.head_sha` (underscore) or `github.head_ref` (underscore). The rule explicitly covers `workflow_run` workflows.
- Evidence: `g2/.github/workflows/wr.yml` has `ref: ${{ github.event.workflow_run.head_sha }}` and `ref: ${{ github.head_ref }}` on checkout. The grep printed nothing (observed, empty output).
- Fix: use `head[._](sha|ref|branch|repo|repository)|refs/pull/`.

## GHA-SEC-03 : grep misses common write forms
- Problem: only `>> $GITHUB_*` is matched. PowerShell `Add-Content $env:GITHUB_ENV`, `| tee -a "$GITHUB_ENV"` and overwrite `> "$GITHUB_OUTPUT"` are silent. The rule mandates pwsh on Windows, so the pwsh form is the expected one.
- Evidence: `g2/.github/workflows/wr.yml` lines with those three forms; grep output empty (zizmor `github-env` did fire on two of them, but only because of the dangerous trigger, as the rule itself says).
- Fix: `grep -n -E 'GITHUB_(ENV|PATH|OUTPUT)'` over workflows and actions, then read each hit (every hit is a write or a mention, the count is small).

## GHA-CACHE-01 : cache grep misses quoted and other ecosystems; setup-node default not checked
- Problem: `cache:[[:space:]]*(npm|yarn|...)` misses `cache: 'npm'`, `cache: "npm"`, `cache: gradle`, `maven`, `bundler`, `cargo`. The required `package-manager-cache: false` (setup-node v7 defaults true) is an absent key, which no listed grep can detect.
- Evidence: `g2/.github/workflows/wr.yml` has `cache: 'npm'` and `cache: gradle`; the grep reported only the `actions/cache@v4` line.
- Fix: match `^[[:space:]]*(cache|enable-cache|cache-dependency-path)[[:space:]]*:` with any value other than `false`/empty, and add: every `setup-node@` step in a credentialed job must contain `package-manager-cache: false` (read, with the job list from the GHA-TOK-02 grep).

## GHA-CACHE-02 : command is not restricted to low-trust files, so it goes red on the right file
- Problem: the prose says "in files containing `pull_request_target|workflow_run|issue_comment|issues:`" but the command greps every workflow. The rule itself requires `cache-mode: write` for default-branch seeding jobs, so the check fires on correct files. Quoted `cache-mode: "write"` also escapes.
- Evidence: `g2/.github/workflows/seed.yml` (`on: push`, credential-free, `cache-mode: write`, correct per rule) printed `seed.yml:11: cache-mode: write`.
- Fix: `grep -l -E 'pull_request_target|workflow_run|issue_comment|^[[:space:]]*issues:' ... | xargs -r grep -n -E "cache-mode:[[:space:]]*[\"']?(write|write-only)"`.

## GHA-TOK-01 : verification checks only the root; "every job has a block" is unverified
- Problem: `grep -L '^permissions:[[:space:]]*\{\}'` passes a file whose jobs have no `permissions:`. The rule's central claim (a block on every job) has no command; zizmor auditor also stays silent for that shape.
- Evidence: `g2/.github/workflows/root-only.yml` (root `{}`, job `noblock` without a block): TOK01a printed nothing (pass); `zizmor --persona auditor` gave only `anonymous-definition` and `concurrency-limits`, no `excessive-permissions`.
- Fix: add a job-level check, for example `yq '.jobs | to_entries[] | select(.value.permissions == null and .value.uses == null) | .key'` per workflow (reusable-call jobs also need it, drop the `uses` filter), or name it a reading check. Without it the claim "an omission fails at checkout" is the only guard, and it fails at runtime, not in review.

## GHA-TOK-06 : grep misses the wildcard forms the rule forbids
- Problem: `repo:[^"]*:\*` only matches a `*` directly after a colon. `repo:ORG/*:ref:refs/heads/main` (org-wide wildcard) and `repo:ORG/REPO:ref:refs/heads/*` (any branch) pass. `StringLike` is not grepped at all.
- Evidence: planted lines `"repo:ORG/*:ref:refs/heads/main"`, `"repo:ORG/REPO:ref:refs/heads/*"`, `"repo:ORG/REPO:*"`, `"repo:ORG/REPO:environment:prod"`: only the third matched.
- Fix: `grep -n -E 'repo:[^" ]*\*|StringLike'` and read hits (the right line `repo:ORG/REPO:environment:prod` stays green).

## GHA-CACHE-04 : key grep misses multi-line keys (minor)
- Problem: `key:.*(run_id|...)` is single-line; `key: |` with the value on the next line is missed.
- Evidence: `wr.yml` `key: |` / `k-${{ github.run_id }}`: grep empty.
- Fix: `grep -n -E 'run_id|run_attempt|github\.sha'` inside `actions/cache` steps and read, or state the single-line limit.

## GHA-SEC-01 : reading grep omits `github.ref_name` (minor)
- Problem: the class table lists `github.ref_name` on PR/tag triggers as attacker class, but the regex alternatives are `github.event.`, `github.head_ref`, `inputs.`, `needs...outputs`, `steps...outputs`, `matrix.`, `env.`. A `${{ github.ref_name }}` in `run:` is not found.
- Evidence: by regex inspection and `bad` run: no `ref_name` alternative. (Not planted; low risk but real.)
- Fix: add `github\.ref_name` to the alternation.

## Could not refute (ran as written, red on wrong, quiet or reading-only on right)
GHA-SEC-02 (single-line only; multi-line `script: |` is caught by the SEC-01 grep), GHA-SEC-04, GHA-SEC-05, GHA-SEC-07 (not planted; `source ` also matches "open-source ", noisy only), GHA-SEC-08, GHA-SEC-09 (counts work but are per file and manual), GHA-TOK-02, GHA-TOK-03, GHA-TOK-05 (jq filter ran on null/empty policy shapes; `custom_branch_policies:true` counts as a policy, which is the intent), GHA-CACHE-03, GHA-CACHE-05, GHA-CACHE-06.

## Could not verify
GHA-TOK-04 and the zizmor `secrets-outside-env` claim (not planted); the GHA-SEC-07 download-artifact `path:` check (no fixture); GHA-TOK-05 against a live repo (needs admin token).

## Exemplar check (no refutation)
Under `~/.cache/research-lang/exemplars/ci/`: zizmor-src 11/11 workflows use root `{}` and all 22 checkouts set `persist-credentials: false`; setup-uv 5/6 root `{}`, 33/35. Counter-examples (gh-checkout, publish-immutable-action, harden-runner, actionlint: root `contents: read` or none, 0 to 1 persist false) are test or CI-of-an-action repos; not enough to demote SEC-09 or TOK-01. No exemplar uses `secrets: inherit` or `github.actor ==`.

## Generic-knowledge note
GHA-SEC-04 and GHA-TOK-03 are the closest to common knowledge, but the `actor_id` rejection and `toJSON(secrets)` findings change diffs; kept.
