# ci-review on GitHub Actions

The dimension table, the reading prompts, the checks, the settings reads and the residual list for
a GitHub review. `$GHA_REF` and `$GHA_CHECKS` are the variables of `SKILL.md`. Read only the
depth files of the dimensions that have files in scope. The row IDs resolve in the depth file named
in the table. This file defines no rule.

Contents: [Dimensions](#dimensions-d1-to-d11) · [Reading prompts](#reading-prompts) ·
[Checks](#checks) · [Agent files](#agent-file-selector) · [Settings](#settings-reads-get-only) ·
[Green gate](#what-a-green-gate-does-not-prove)

## Dimensions D1 to D11

"Rows" is the Non-Negotiables row number of the GitHub table in `SKILL.md`. A dash means the
dimension has no Non-Negotiables row and the depth file is the only source.

| Dim | Reads | Rows | Depth rows | Check |
|---|---|---|---|---|
| D1 untrusted input | `$GHA_REF/untrusted-input.md` | 1 | GHA-SEC-01 to 04 | none |
| D2 triggers and payloads | `$GHA_REF/triggers.md` | 2, 3 | GHA-SEC-05 to 08, GHA-FLOW-29 to 39 | none |
| D3 tokens, permissions, OIDC, environments | `$GHA_REF/tokens-and-oidc.md` | 4, 5, 6, 7, 8 | GHA-SEC-09, GHA-TOK-01 to 07 | `job_permissions.awk` |
| D4 supply chain | `$GHA_REF/supply-chain.md` | 9, 10 | GHA-PIN-01 to 13 | `local_actions.sh` |
| D5 cache and artifacts | `$GHA_REF/cache-and-artifacts.md` | 6 | GHA-CACHE-01 to 06 | none |
| D6 run control and required checks | `$GHA_REF/run-control.md` | 11, 12, 13, 14, 15 | GHA-FLOW-01 to 16, 28, 57 to 60 | none |
| D7 expressions and YAML | `$GHA_REF/expressions-and-yaml.md` | 16, 17, 18 | GHA-FLOW-18 to 27, 40, 41 | none |
| D8 reuse contracts | `$GHA_REF/reusable-workflows.md`, `$GHA_REF/actions.md` | 20 | GHA-UNIT-01 to 07, 09 to 15, GHA-FLOW-17 | `composite_outputs.awk`, `composite_prepost.awk`, `docker_final_stage.sh` |
| D9 releases | `$GHA_REF/releases.md` | 19 | GHA-FLOW-50 to 53, GHA-UNIT-16, 18 to 22 | `tag_release.awk` |
| D10 agents | `$GHA_REF/agents-in-workflows.md` | 21 | GHA-AGENT-01 to 14 | `agent_prompt.awk`, `copilot_setup.awk` |
| D11 gate config | `$GHA_REF/lint-stack.md` | 18, 20 | GHA-GATE-01 to 16, GHA-FLOW-54 to 56 | none |

Read `$GHA_REF/references/facts.md` when a finding rests on a version, a date, a limit or a
retirement, and cite the fact as `[GHA-Fnn]`.

## Reading prompts

Ask each question of every file in the dimension. A yes is a candidate. Step 6 of `SKILL.md`
decides whether it becomes a finding.

**D1 untrusted input**
- Does a `${{ }}` of an attacker-class or collaborator-class value sit inside `run:`, a
  github-script `script:`, or an action input that the action evaluates as a script, command,
  template or message body? Attacker-class values are event titles, bodies, comments, branch names,
  `github.head_ref` and `github.ref_name` (GHA-SEC-01, GHA-SEC-02).
- Does a workflow-derived value (`needs.*.outputs`, `steps.*.outputs`, `inputs.*`, a non-literal
  `matrix.*`) inherit an attacker class and reach `run:`? (GHA-SEC-01)
- Is a value written to `$GITHUB_ENV`, `$GITHUB_PATH` or `$GITHUB_OUTPUT` before a closed-set
  validation? (GHA-SEC-03)
- Is a privileged step gated on `github.actor`, `github.triggering_actor` or `github.actor_id`
  equalling a bot? (GHA-SEC-04)
- The tools see direct `github.event.*` in `run:` only. Read action inputs outside the tool's list
  and newline injection into `$GITHUB_OUTPUT` by hand.

**D2 triggers and payloads**
- Which trigger starts the workflow? `pull_request_target`, `workflow_run`, `issue_comment` and other
  comment or review events are privileged triggers. Under one of them, does a checkout name the PR
  head (`ref:` or `repository:`) and does anything run from it: a build, a test, a script, a package
  manager, a local action? (GHA-SEC-05, GHA-SEC-06)
- Does the opt-in line carry a reason? A checkout of the PR head under a privileged trigger is data
  and nothing from it runs.
- A `workflow_run` consumer of a PR run: does it gate on `workflow_run.event`, the conclusion and
  the head repository, set root `permissions: {}`, resolve the PR by head SHA, extract into a
  temporary directory and refuse symlinks? (GHA-SEC-07)
- A comment-triggered handler: does it call the live `collaborators/<login>/permission` API and
  require `admin` or `write`? (GHA-SEC-08)
- Payload reads: `github.event.pull_request.*` on a path a non-PR event reaches,
  `workflow_run.pull_requests[0]` with no fallback, `github.event.before` without `!created`, a
  deploy on `closed` without `merged == true`. Check each against the event-field table in
  `$GHA_REF/triggers.md` (GHA-FLOW-35 to 38).
- `schedule`: a cron minute of `0` or a `*/N` step, no `workflow_dispatch`, no alert job
  (GHA-FLOW-29 to 32).
- GitHub scheduled a default block of `pull_request_target` on public repositories from 2026-12-02,
  and enforcement was not observed (as of 2026-12, [GHA-F16]). A workflow that adds one is a
  finding regardless.

**D3 tokens, permissions, OIDC and environments**
- Root `permissions: {}` and a `permissions:` block on every job? `write-all`, `read-all`, or an
  underscore scope key such as `artifact_metadata`? (GHA-TOK-01, GHA-TOK-07)
- A credential job holds `id-token: write`, a write scope used to release or publish, or a publish
  or deploy secret. Does it run build, test, install or dependency code, or restore a cache?
  (GHA-TOK-02)
- `secrets: inherit`, `toJSON(secrets)`, `fromJSON(secrets.X)`, or a secret mapped at workflow or
  job `env:` instead of the step that uses it? (GHA-TOK-03, GHA-TOK-04)
- Does a publish, deploy or federating job name an `environment:`? Whether that environment has a
  branch or tag policy is a settings read (step 5, GHA-TOK-05).
- OIDC trust policy in the diff or the repository: exact `aud`, exact `sub` bound to an environment
  or a protected ref, no `StringLike` wildcard, no condition on `ref_protected` (GHA-TOK-06).
  Repositories created, renamed or transferred after 2026-07-15 emit the immutable `sub`
  (as of 2026-12, [GHA-F19]).
- Does every `actions/checkout` set `persist-credentials: false`, except a job that runs
  `git push`? (GHA-SEC-09)

**D4 supply chain**
- Is every remote `uses:` a 40-hex SHA with an exact `# vX.Y.Z` comment, first-party actions and
  reusable-workflow calls included? (GHA-PIN-01)
- Does the SHA resolve from the action's own repository at the version the comment names? A SHA from
  memory, from a fork or from another version is an invented pin (GHA-PIN-02):

  ```sh
  gh api "repos/$OWNER/$NAME/commits/$TAG" --jq .sha
  ```

- Does the repository use the lockfile tier (`.github/workflows/actions.lock`)? Never switch the
  tier unasked (GHA-PIN-03).
- Container images by digest, tools from a versioned URL with a digest from an independent source,
  no download piped into a shell (GHA-PIN-04, GHA-PIN-05).
- Every `uses: ./x` names a committed action (GHA-PIN-06). Every pin has an updater with a stated
  cooldown, and zizmor runs online on every workflow pull request (GHA-PIN-07 to 09).
- A pin bump in response to a reported compromise follows GHA-PIN-12, not a version bump.

**D5 cache and artifacts**
- A release, publish, deploy, attest or `id-token` job: is `cache-mode: none` set, and is every
  setup-action cache off (`setup-go` `cache`, `setup-uv` `enable-cache`, `setup-node`
  `package-manager-cache`)? (GHA-CACHE-01)
- `cache-mode: write` or `write-only` on a low-trust trigger; a reusable workflow called without a
  cap under one (GHA-CACHE-02, GHA-CACHE-03).
- A cache key without `runner.os`, the toolchain and the lockfile hash (GHA-CACHE-04). A matrix
  `upload-artifact` with a fixed name, or `path: .` (GHA-CACHE-05, GHA-CACHE-06).

**D6 run control and required checks**
- A workflow that feeds branch protection has one gate job: `if: always()`, `needs:` every job, and
  a body that fails unless every result is `success` or `skipped`. A `contains(needs.*.result,
  'failure')` form must also test `cancelled`: a timed-out leg is `cancelled` (GHA-FLOW-01).
- A required workflow has no `paths`, `paths-ignore` or `branches` filter on `pull_request` or
  `merge_group`, and lists `merge_group:` when a merge queue is on (GHA-FLOW-04, GHA-FLOW-05).
- An `if:` after a failed or skipped dependency names a status function (GHA-FLOW-06). A bot that
  opens a PR uses an App token (GHA-FLOW-07).
- Deploy, publish, release, pages and registry-push jobs: `cancel-in-progress: false`; caller and
  callee concurrency groups differ (GHA-FLOW-09, GHA-FLOW-11).
- `timeout-minutes` on release, publish, deploy, self-hosted and credential jobs; `fail-fast: false`
  on test matrices; exact runner labels on release jobs (GHA-FLOW-12, 14, 16, 28).
- An alert, a gate or a `workflow_run` consumer that reacts to a broken run: does it treat
  `cancelled` as broken and never rely on `timed_out`? (GHA-FLOW-60)

**D7 expressions and YAML**
- A string output used as a bare condition; `${{ }}` inside an `if: |` block; a membership test with
  `contains('a,b', x)`; `cond && falsy || other` (GHA-FLOW-18, 19, 21).
- Unquoted `paths`, `branches` and `tags` patterns; version-like scalars such as `3.10`; `run: >`
  (GHA-FLOW-23, GHA-FLOW-24).
- A diff that deletes or renames `cache-mode`, `concurrency.queue`, a runner label or `$/` after a
  linter error (GHA-FLOW-27, GHA-GATE-03).
- `fromJSON()` of a value that can be empty (GHA-FLOW-41).

**D8 reuse contracts**
- `workflow_call` inputs have a `type`; data returns through `on.workflow_call.outputs`; every secret
  is declared; the caller's job sets the permissions ceiling (GHA-UNIT-02, 04, 06, 07).
- A composite action: each output has `value:`; no `pre:`, `post:`; scripts reached through
  `github.action_path`; the deprecation key is `deprecationMessage` (GHA-UNIT-05, 11, 12, 13).
- A JavaScript action declares `node24` and commits its `dist/`. A Docker action's final stage sets
  no `USER` or `WORKDIR` (GHA-UNIT-10, 14, 15).
- An action input's `required: true` is never relied on (GHA-UNIT-03).

**D9 releases**
- A `push: tags` workflow: is there a verify job with `fetch-depth: 0` and a `merge-base
  --is-ancestor` test before any job that holds a publish credential? Is the test fail-closed
  (GHA-FLOW-50)? Is a tag that another workflow must start on created with an App token
  (GHA-FLOW-51)? Does a `workflow_dispatch` release refuse to publish unless the ref is the default branch, the version matches an anchored pattern and no tag for it exists (GHA-FLOW-52)?
- A shared action or reusable workflow: self-test, full `vX.Y.Z` tags only, draft releases with
  immutability, no floating major below 1.0 (GHA-UNIT-16, 18 to 22).
- The tag ruleset is a settings read (step 5, GHA-FLOW-53).

**D10 agents**
- Does any agent input (`prompt:`, `direct_prompt`, `claude_args`, `custom_instructions`) carry event
  text? Identifiers only (GHA-AGENT-01).
- Is the trigger authorised by live write permission, and does a writing agent read only text by
  write-permission users? (GHA-AGENT-02)
- `allowed_bots` or `allowed_non_write_users` set to `'*'`; `--allowedTools '*'`, a bare `Bash`,
  `--dangerously-skip-permissions`; no `--permission-mode` or `--max-turns` (GHA-AGENT-03, 04).
- A PAT or secret as `github_token`; `id-token: write` with no reason comment (GHA-AGENT-05).
- A checkout of PR code under a comment, target or `workflow_run` trigger; `allow_fork_prs`
  (GHA-AGENT-06). A cache in an agent job (GHA-AGENT-07).
- `steps.<agent>.outputs.*` or an agent-written file reaching `run:`, `gh api` or `git push`
  (GHA-AGENT-08).
- `.github/workflows/copilot-setup-steps.yml` and gh-aw `.md` sources follow GHA-AGENT-12 and
  GHA-AGENT-13.

**D11 gate config**
- Is the gate present, pinned and fail-closed (GHA-GATE-01 to 08)? Does `.github/actionlint.yaml`
  hold a dated comment per entry and no catch-all regex? Does `zizmor.yml` disable only the three
  named audits? Is a generated file excluded from the gate by a marker (GHA-GATE-03, 06, 09)?
- Does a generator workflow carry a drift guard, and does a PR edit a rendered file without its
  source (GHA-FLOW-54 to 56)?
- Any claim that `act` verified permissions, tokens, OIDC, concurrency or timeouts needs a hosted run
  id (GHA-GATE-13).

## Checks

Each runs from the repository root. Files are the git-fed list of the dimension; `.sh` checks list
their own. `selftest.sh` runs all of them on their fixtures.

| Script | Row | Files it reads |
|---|---|---|
| `job_permissions.awk` | GHA-TOK-01, also GHA-AGENT-05 | `.github/workflow[s]/*.yml` and `*.yaml` |
| `tag_release.awk` | GHA-FLOW-50 | the same list |
| `agent_prompt.awk` | GHA-AGENT-01 | the same list |
| `composite_outputs.awk` | GHA-UNIT-05 | `**/action.yml` and `**/action.yaml` |
| `composite_prepost.awk` | GHA-UNIT-11 | the same list |
| `copilot_setup.awk` | GHA-AGENT-12 | `.github/workflows/copilot-setup-steps.yml` |
| `docker_final_stage.sh` | GHA-UNIT-15 | each Docker action's `action.yml` and its Dockerfile |
| `local_actions.sh` | GHA-PIN-06 | every `uses: ./x` in the workflows |

## Agent-file selector

An agent file is a workflow that calls an agent action. D10 applies to these files only:

```sh
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -l -E -e 'anthropics/claude-code-(base-)?action|anthropics/claude-code-security-review|openai/codex-action|google-github-actions/run-gemini-cli|google-gemini/gemini-cli-action|actions/ai-inference' --
```

The list covers the agents the tools name (as of 2026-12). Extend it for any other agent action. A
gh-aw source is a `.github/workflows/*.md` file: it is an agent file too.

## Settings reads (GET only)

Run with `gh` logged in. `REPO` is `example-org/example-repo` in the form `owner/name`.

```sh
# GHA-FLOW-03: each required check is bound to its producing app. Prints nothing when bound.
gh api "repos/$REPO/rules/branches/$BRANCH" --jq '.[] | select(.type=="required_status_checks") | .parameters.required_status_checks[] | select(.integration_id==null)'
# classic branch protection: each entry carries an app_id, never -1
gh api "repos/$REPO/branches/$BRANCH/protection/required_status_checks" --jq '.checks[]'
# GHA-FLOW-53: tag rulesets. Then read creation, update and deletion rules and a minimal bypass list.
gh api "repos/$REPO/rulesets" --jq '.[] | select(.target=="tag") | .name'
gh api "repos/$REPO/rulesets/$RULESET_ID"
# GHA-TOK-05: an environment used by a publish job with empty rules and a null policy fails
gh api "repos/$REPO/environments" --jq '.environments[] | {name, rules: [.protection_rules[]?.type], policy: .deployment_branch_policy}'
# GHA-GATE-12: hosted CodeQL for Actions
gh api "repos/$REPO/code-scanning/default-setup" --jq .languages
# GHA-PIN-11: platform enforcement of SHA pins prints true
gh api "repos/$REPO/actions/permissions" --jq .sha_pinning_required
```

- The GitHub Actions app id is 15368, observed on a live ruleset (as of 2026-12). An
  `integration_id` of another value names another producer.
- On the Free plan, environments configure on public repositories only. A repository converted to
  private keeps its environments, but their rules and secrets are ignored (as of 2026-12): a private
  Free repository has no environment gate.
- A 403 or 404 goes under `did not run: <row>, <status>`. An organisation-level policy can answer
  403 to a repository token.

## What a green gate does not prove

The `green does not cover:` line of a GitHub review names the residual classes by ID. Each is
read, never run. The first block is the list of GHA-GATE-11. The second is the list of rules the
tools were measured blind to.

| Class | Row |
|---|---|
| `if: always()` after a failed `needs` | GHA-FLOW-06 |
| missing `timeout-minutes` | GHA-FLOW-12, GHA-FLOW-28 |
| deploy `cancel-in-progress` | GHA-FLOW-09 |
| release-matrix `fail-fast` | GHA-FLOW-14 |
| float versions and folded `run: >` | GHA-FLOW-24 |
| type-mismatched conditions and YAML 1.1 words | GHA-FLOW-26 and reading |
| composite `shell:` and the Node runtime | GHA-GATE-10, GHA-GATE-15 |
| permission choice versus need | GHA-TOK-01 |
| TOCTOU checkout after an approval gate; cache poisoning after a PR-target checkout | GHA-SEC-05, GHA-SEC-06, GHA-CACHE-02 |
| the `FROM` line of a Dockerfile named by `runs.image` | GHA-PIN-04 |
| action inputs interpreted outside the tool's list; newline injection into `$GITHUB_OUTPUT` | GHA-SEC-02, GHA-SEC-03 |
| event text in an agent prompt | GHA-AGENT-01 |
| executing a downloaded artifact; an `author_association` gate | GHA-SEC-07, GHA-SEC-08 |
| `id-token: write` on a build job | GHA-TOK-02 |
| an unknown or underscore `permissions:` scope key | GHA-TOK-07 |
| colliding matrix artifact names | GHA-CACHE-05 |

CodeQL for Actions caught 0 of the 13 classes both tools miss (as of 2026-12, [GHA-F13]). Never
credit it with TOCTOU or cache poisoning.
