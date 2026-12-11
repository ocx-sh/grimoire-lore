---
title: Held-out validation r2, slice gh-lib-publish (Python and JS/TS libraries publishing to PyPI or npm)
round: 2
slice: gh-lib-publish
repos:
  - pallets/flask @ 49943b5a94413a530761350f04e896f76e8d620e
  - python-attrs/attrs @ d58e3a2c63cb392ffae9503ba49f547a3033a403
  - pytest-dev/pytest @ 29fb1dbcbb1355b15a60022a5670f3c8620789f8
  - colinhacks/zod @ 9758cb66f47e82328f80ca59974dad0707f9ed48
  - nodejs/undici @ ddf6e3aa6df7130d62b451fa8ca5e127ad94f703
date: 2026-12-11
---

# Held-out r2: gh-lib-publish

Agent had only the shipped artifacts. Tools: actionlint 1.7.12, zizmor 1.33.1 (online, `GH_TOKEN` from `gh auth token`), shellcheck 0.11.0, check-jsonschema 0.40 (the last two plus zizmor were already or newly installed in `~/.cache/research-lang/ci-tools/pyvenv`; zizmor and shellcheck-py were missing there and are now installed). `gh` used for GET calls only. No Docker started. Clones deleted at the end.

## Repositories

None appears in `github-exemplars.md`, `gitlab-exemplars.md`, `heldout-r1-*.md` (r1 gh-lib-publish used structlog, pydantic, axios, prettier, TanStack/query) or the fleet.

| Repo | Publishes | Updater | Shape |
|---|---|---|---|
| pallets/flask | PyPI trusted publishing, `push: tags ['*']`, env `publish` (reviewers, no policy) | none in repo | `permissions: {}` root, SHA pins, tag ruleset `~ALL`, no required checks on main |
| python-attrs/attrs | PyPI + TestPyPI, `release: published`, attestations, envs `release-pypi`, `release-test-pypi` (no rules) | Dependabot, cooldown 7 | Tier L (`actions.lock`), YAML anchors, gate job `required-checks-pass` |
| pytest-dev/pytest | PyPI, `workflow_dispatch` release, env `deploy` (branch policy + reviewers), attestations | Dependabot, cooldown 7 | `$/` self-repository refs, local composite `setup-tox`, `alls-green` gate, bot-made PRs |
| colinhacks/zod | npm via `npm stage publish` (stage-only trusted publisher), JSR, dispatch release, two envs, tag ruleset with deploy-key bypass | none | `nub`/pnpm, unpinned tags, 2 Claude workflows + pullfrog agent |
| nodejs/undici | npm, `push: main` + `paths: package.json`, env `release` (protected-branch policy + reviewers) | Dependabot, no cooldown | `pull_request_target` backport, many `max-parallel: 0` matrices |

Dropped: fastify/fastify (cloned and gated first). It publishes nothing from its own workflows, so it left the slice. Its output is cited only where marked "(fastify, dropped)".

## Runs

Commands: the rule's Gate fence extracted verbatim by `awk` from `rules/github-actions-quality.md` and run with `sh` from each repo root (`CHECKS` set to the checkout's `checks/`, `AGENT_ACTIONS`/`AGENT_HAS` set from `agents-in-workflows.md:40-42`); all 51 `sh` blocks of the 13 depth files, each run alone on each tree (255 runs, `timeout 120`); every `checks/` script on each tree plus `sh checks/selftest.sh` (`selftest ok: 13 checks`); the vendored-schema layer (step 5) on pytest's composite action; the shim templates `actionlint.yaml` and `zizmor.yaml` copied into trees and removed again. Placeholder blocks (`GATE_LOG`, `BAD_SHA`, `WF_FILE`, `AGENT_FILE`, `BRANCH`) printed their "set X" guard and exit 2: that is correct behaviour, not a defect.

### flask
- Gate: actionlint printed 3 shellcheck infos (SC2086 on `publish.yaml:25,44`) = TRUE (unquoted `${GITHUB_REF_NAME}`/`$GITHUB_ENV`, GHA-SEC-01 neighbour, `shell-quality`). zizmor: 11 findings (7 ignored): `known-vulnerable-actions` on `pypa/gh-action-pypi-publish@dc37677b` v1.14.2 (GHSA-5xjx-3w67-w9x9) = TRUE, GHA-PIN-12; 3 `undocumented-permissions` = FALSE positive here (audit the template disables). Step 7: 5 SHOULD lines, all root `{}` = TRUE but low.
- Blocks: `tag_release.awk` `publish.yaml: no ancestry`, `no full fetch` = TRUE (GHA-FLOW-50, MUST). `concurrency.group publish-...` with `cancel-in-progress: true` on a publish workflow = TRUE (GHA-FLOW-09, MUST). Env `publish`: reviewers, `policy: null` = TRUE (GHA-TOK-05, MUST). `paths-ignore`/`branches` on `pull_request` in `tests.yaml` = hit, but main has no required checks, so no stuck check (see D5). No updater file anywhere (GHA-PIN-07 silence) = TRUE: pins are SHA but the publish action pin is stale and vulnerable.
- Uncovered: `github.event.push.ref` (U1).

### attrs
- Gate: actionlint `codspeed.yml:50 label "codspeed-macro" is unknown` = known cause (custom runner label, shim section in `templates/actionlint.yaml`); zizmor `No findings`. Step 4 printed `WARN collect_inputs ... workflow lockfile` and `WARN audit ... YAML anchors` and would fail the gate = FALSE positive (D1). Step 7: 13 SHOULD lines (root `{}`; one read root).
- Blocks: `no ancestry` on `pypi-package.yml` = TRUE (GHA-FLOW-62, push tags plus `release: published`). Envs `release-pypi`, `release-test-pypi`: `policy: null`, no rules = TRUE (GHA-TOK-05). `cancel-in-progress: true` on `pypi-package.yml:15` (publish workflow) = TRUE (GHA-FLOW-09). Tier L: SEC/PIN tag-pin greps printed `actions.lock: Tier L, use the two commands below` = block understood the tier. Build job holds `id-token` + `attestations` and builds in the same job = TRUE but the named single-job build-and-sign exception (GHA-TOK-02 SHOULD).

### pytest
- Gate: actionlint printed 6 `specifying action "$/.github/actions/setup-tox" in invalid format` = documented FALSE positive (GHA-F03); copying `templates/actionlint.yaml` removed all 6 (held). zizmor 38 findings, 21 low: 5 `template-injection` (matrix `tox_env` in `run:`) = FALSE (matrix literal, `run_expr.awk` also lists them for reading), 4 `ref-version-mismatch` = TRUE (GHA-PIN-02: `codecov-action@303a32d7`, `alls-green@b5b5b37`, `create-pull-request@3ffccac` carry no `# vX.Y.Z`; `supply-chain-02` block lists the same three).
- Blocks: `deploy.yml`, `prepare-release-pr.yml`, `test.yml` listed by the FLOW-52 dispatch grep = TRUE for `deploy.yml` (no default-branch refusal, mitigated by env `deploy` branch policy). `test.yml:5,14 branches:` under `pull_request` = hit on GHA-FLOW-04, FALSE in effect (D5). Ruleset required contexts: `check`, `Changelog entry`, `docs/readthedocs.org:pytest` with no `integration_id` = TRUE (GHA-FLOW-03). `update-plugin-list.yml`: `GITHUB_TOKEN` PR, mitigated by draft plus `ready_for_review` (D6). `update-plugin-list.yml:79 if: steps.pr.outputs.pull-request-number` bare string-output condition = TRUE low (GHA-FLOW-18; producer emits empty or a number, so truthy by design).
- Step 5 (schema layer) with the vendored blob `659b89cf` (31027 bytes) on the composite action: `ok -- validation done`. Author checklist on `.github/actions/setup-tox/action.yml`: inputs described, defaults quoted, SHA pin with exact comment, cache off-switch input (`enable-cache`), env-mapped input: all pass; the only gap is that default `enable-cache: "true"` restores a cache in `deploy.yml`'s release-notes job (no credential there, fine).

### zod
- Gate: actionlint clean. zizmor 17 `unpinned-uses` errors (`actions/checkout@v7`, `anthropics/claude-code-action@v1`, `pullfrog/pullfrog@v0`) = TRUE (GHA-PIN-01); 13 `artipacked` = TRUE (GHA-SEC-09); 7 `excessive-permissions` errors = TRUE (`pullfrog.yml` root `id-token/contents/pull-requests/issues: write`; `iso-4217.yml`, `stale.yml` write at root). Step 7: 6 MUST lines (`release.yml` roots absent, `pullfrog.yml`, `stale.yml`, `iso-4217.yml`) = TRUE.
- Step 8 printed nothing on `pullfrog.yml` (action not in `AGENT_ACTIONS`) = miss (D4). It did list the two Claude workflows' `id-token` lines for reading.
- Blocks: `stage` job (id-token, env `npm`, `nub install`, `prepublishOnly`, `npm stage publish`) = TRUE GHA-TOK-02 in the "build and `npm stage publish` in one job" shape the row already names. `finish` job: `contents: write` + `id-token: write` runs `nub install --frozen-lockfile` and `jsr publish` = TRUE GHA-TOK-02. Dispatch release has a main-only refusal step in the first test job (`release.yml:38`), which satisfies GHA-FLOW-52 in substance but is not in the publish job. Tag ruleset `Release tags` (`creation`, `update`, `deletion`, bypass deploy key) = GHA-FLOW-53 held. Envs `npm`, `release-approval`: custom branch policy + reviewers = GHA-TOK-05 held. No updater file = GHA-PIN-07 TRUE.
- Settings: `required_status_checks` contexts `[]` with enforcement `non_admins`, no gate job in `test.yml` = TRUE (GHA-FLOW-01).

### undici
- Gate: actionlint printed `max-parallel` must be greater than zero ×5 (`ci.yml:60,75,90,181`, `nodejs-nightly.yml:35`) and `shell name "powershell" is invalid on macOS or Linux` (`ci.yml:161`, a `runner.os == 'Windows'` matrix step) = FALSE positives not in GHA-F03 (D7). zizmor 7 `template-injection` errors (`release-create-pr.yml:53,66`, `release.yml:98,100`, `nodejs-shared.yml:66-78`): `release-create-pr.yml:53` `npm version ${{ inputs.version || inputs.release_type }}` = TRUE GHA-SEC-01 (collaborator input in `run:`); `release.yml:98-100` = PLAUSIBLE (producer reads `package.json` on main). 3 `unpinned-images` (`autobahn-testsuite:latest`, `node:24`, `docker://docker`) = TRUE GHA-PIN-04. 5 `dependabot-cooldown` = TRUE GHA-PIN-08. 4 `secrets-inherit` = TRUE GHA-TOK-03 (reusable `nodejs.yml` calls).
- Blocks: `release.yml` `release` job: `id-token: write` + `contents: write`, `persist-credentials: true`, `npm install -g npm@latest`, `npm ci`, `npm publish` in one job = TRUE GHA-TOK-02 and GHA-PIN-05 (`@latest`; `supply-chain-02` printed `release.yml:73`). Env `release`: protected-branch policy + reviewers = GHA-TOK-05 held. No `concurrency` on `release.yml` = TRUE GHA-FLOW-09. `triggered-autobahn.yml` root absent = MUST TRUE. Step 5 and tag checks silent (no tags: see U2).
- Settings: classic protection `required_status_checks.enforcement_level: off`, contexts `[]` = TRUE (GHA-FLOW-01); the ruleset call returned `0` and `404` on the classic endpoint (D2).

### ci-review run (two trees: zod, undici)
Followed `skills/ci-review/SKILL.md` steps 1 to 7 literally. Scope step 1: `git diff --merge-base origin/HEAD` printed nothing on the shallow clones (not an error), file lists as expected (zod 8 workflows, undici 14). Generator scan: one hit, zod `pullfrog.yml:1` (D8). Steps 2/3: gate plus checks above, self-test ok. Step 5 settings: `rules/branches` count `0` for both; `actions/permissions` returned 403 (`did not run: GHA-PIN-11, 403`). Step 6 dropped two candidates: zod `claude.yml` (issue_comment trigger; refuted: `claude-code-action` checks write permission itself, marked not established by file, so listed PLAUSIBLE under D10), undici `backport.yml` (no PR head checkout: refuted).

```text
# CI review: colinhacks/zod
scope: 8 files (GitHub 8, GitLab 0), 1 unit
read: D1 clean, D3 findings, D4 findings, D6 findings, D9 clean (read by hand: release.yml), D10 findings

## Findings
| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
|---|---|---|---|---|---|---|
| 1 | MUST | GHA-PIN-01 | .github/workflows/release.yml:49 | a retagged `actions/checkout@v7` runs inside the release workflow | tool: `unpinned-uses` x17 | pin each `uses:` to a SHA with exact comment |
| 2 | MUST | GHA-TOK-01 | .github/workflows/release.yml:25 | root `permissions` absent, `test-node`, `lint`, `check-circular` run with the repository default token | check: `job_permissions.awk` `root grant: absent -> MUST` | root `permissions: {}` plus a block per job |
| 3 | MUST | GHA-TOK-02 | .github/workflows/release.yml:193 | `finish` holds `id-token` and `contents: write` and runs `nub install` before a JSR publish; an install script reads the OIDC token | read: `finish:` job, `nub install --frozen-lockfile` | install and pack in an earlier job, publish an artifact |
| 4 | MUST | GHA-AGENT-05 | .github/workflows/pullfrog.yml:14 | root grants `id-token`, `contents`, `pull-requests`, `issues: write` to an agent that holds 9 provider keys | read: `permissions:` at root | root `{}`, one narrow block on the job |
| 5 | MUST | GHA-FLOW-01 | .github/workflows/test.yml | no gate job and no required context, so a red matrix leg does not block merge | platform: classic protection `contexts: []`, `enforcement_level: non_admins` | add a gate job and require it |
| 6 | MUST | GHA-PIN-07 | .github/ | no updater: pins and tags never move | grep: block GHA-PIN-07 printed nothing | add `.github/dependabot.yml` with cooldown |
| 7 | MUST (PLAUSIBLE) | GHA-SEC-09 | .github/workflows/claude.yml:29 | checkout keeps the token in `.git/config` next to an agent step | tool: zizmor `artipacked` | `persist-credentials: false` |

ran: actionlint 1.7.12, zizmor 1.33.1 (pedantic, online=yes), shellcheck 0.11.0, 9 awk/sh checks (selftest ok: 13)
did not run: schema layer (no action.yml), GHA-PIN-11 (403)
green does not cover: GHA-GATE-11 residual classes (GHA-SEC-05, GHA-SEC-06, GHA-FLOW-06, GHA-FLOW-12)
Verdict: block

# CI review: nodejs/undici
scope: 14 files (GitHub 14, GitLab 0), 1 unit
read: D1 findings, D3 findings, D4 findings, D6 findings, D9 findings (read by hand: release.yml)

## Findings
| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
|---|---|---|---|---|---|---|
| 1 | MUST | GHA-SEC-01 | .github/workflows/release-create-pr.yml:53 | a dispatcher passes `version` = `1; curl x|sh` and `npm version` runs it with `contents: write` | check: `run_expr.awk` `${{ inputs.version || inputs.release_type }}` | map to `env:` and validate against `^[0-9]+\.[0-9]+\.[0-9]+$` |
| 2 | MUST | GHA-TOK-02 | .github/workflows/release.yml:54 | `npm ci` and `npm publish` share a job with `id-token` and `contents: write`, checkout keeps credentials | read: `release:` job | pack in a build job, publish the tarball |
| 3 | MUST | GHA-PIN-05 | .github/workflows/release.yml:73 | `npm install -g npm@latest` in the credential job pulls a mutable tool | grep: block GHA-PIN-05 | pin npm to an exact version |
| 4 | MUST | GHA-FLOW-01 | .github/workflows/ci.yml | no gate job; protection enforcement `off` | platform: `required_status_checks.enforcement_level: off` | add gate, require it |
| 5 | MUST | GHA-FLOW-09 | .github/workflows/release.yml | no concurrency group on a publish workflow: two merges touching `package.json` publish in parallel | read: no `concurrency:` key | `concurrency: {group: release, cancel-in-progress: false}` |
| 6 | MUST | GHA-TOK-01 | .github/workflows/triggered-autobahn.yml:9 | root absent: job uses the default token | check: `job_permissions.awk` | root `{}` |
| 7 | SHOULD | GHA-PIN-08 | .github/dependabot.yml:1 | 5 ecosystems, 0 cooldowns | tool: zizmor `dependabot-cooldown` x5 | `cooldown: default-days: 7` |
| 8 | MUST | GHA-PIN-04 | .github/workflows/autobahn.yml:26 | `autobahn-testsuite:latest` changes under the test | tool: zizmor `unpinned-images` | pin by digest |

ran: actionlint 1.7.12 (5 findings read as staleness, not graded), zizmor 1.33.1 (pedantic, online=yes), shellcheck 0.11.0, checks
did not run: GHA-PIN-11 (403), GHA-FLOW-03 (no admin read of classic protection)
green does not cover: GHA-GATE-11 residual classes
Verdict: block
```
Claim scan (`grep` of the skill's step 7) printed nothing on both reports.

## Artifact defects

| id | file:line | defect | evidence | proposed fix | kind |
|---|---|---|---|---|---|
| D1 | rules/github-actions-quality.md:42 | Gate step 4 fails on every `WARN` line, but zizmor prints two informational WARNs on a tree the set itself recommends: `one or more inputs uses a GitHub Actions workflow lockfile` (Tier L) and `one or more inputs contains YAML anchors` (GHA-FLOW-25). The known-WARN list in GHA-GATE-08 (lint-stack.md:99) names four other texts. | attrs gate log lines 39-40: `WARN collect_inputs ... lockfile`, `WARN audit ... YAML anchors`; tree is otherwise clean (`No findings`) | grep only the four named WARN texts plus `^fatal`: `-e 'offline mode' -e 'failed to validate' -e 'failed to parse input' -e 'no commit matching'`; or exclude `lockfile\|anchors` | false-positive |
| D2 | skills/github-actions-quality-reference/run-control.md:79 and skills/ci-review/references/github.md:113-117 | The required-check count reads `rules/branches/$BRANCH`, which omits classic branch protection; the classic endpoint `branches/$BRANCH/protection/required_status_checks` returns 404 without admin, indistinguishable from "none". The cell says `0 means none are required, which is a GHA-FLOW-01 finding`. | undici and zod: ruleset count `0`, classic call `404`; but `gh api repos/nodejs/undici/branches/main --jq .protection.required_status_checks` answers without admin (`enforcement_level: off`, `contexts: []`) | add the non-admin read `gh api repos/$REPO/branches/$BRANCH --jq '.protection.required_status_checks'` as the second source; say a 403/404 on the classic call is `did not run`, not "none" | procedure |
| D3 | skills/github-actions-quality-reference/agents-in-workflows.md:59 (block) | The block's AGENT-02/04 lines use `HAS="$AGENT_HAS"`, set only by a block 20 lines earlier. Run alone, `file_gate.awk` prints `file_gate.awk: HAS is required` to stderr per command, `xargs` exits 123, and the stdout is empty, which reads as "prints nothing, compliant". | `runs/*.agents-in-workflows-02/03/04.out` on all five trees: 2 to 3 `HAS is required` lines each, no hit; after exporting `AGENT_HAS` zod listed `claude.yml`, `claude-code-review.yml` | start every dependent block with `: "${AGENT_HAS:?run the Agent File List block first}"` | procedure |
| D4 | skills/github-actions-quality-reference/agents-in-workflows.md:40 and checks/agent_prompt.awk (default list) | `AGENT_ACTIONS` lacks `pullfrog/pullfrog`. Gate step 8 and every `AGENT_HAS` row stay silent on an agent that takes `prompt: ${{ inputs.prompt }}`, holds 9 provider keys and runs under a write root. | zod `pullfrog.yml:14-39`: step 8 printed nothing for it; AGENT-05 (root `permissions`) never fired from the agent rows | add `pullfrog/pullfrog` to the list; add a generic selector `^[[:space:]]+(prompt\|direct_prompt\|claude_args):[[:space:]]*.*\$\{\{` that selects a file regardless of action name | missing-rule |
| D5 | rules/github-actions-quality.md:68 (row 12) and run-control.md:65 (GHA-FLOW-04) | `branches:` under `pull_request` is a MUST, but a filter that lists exactly the branches the ruleset protects leaves no stuck "Pending" check. Two of five trees do it and are right. | pytest `test.yml:11-16` `branches: [main, "[0-9]+.[0-9]+.x"]`, ruleset requires `check` on main; flask `tests.yaml:6` `branches: [main, stable]` | keep `paths`/`paths-ignore` MUST; make `branches` a SHOULD that says "equal to the protected set; read the ruleset condition" | severity |
| D6 | skills/github-actions-quality-reference/run-control.md:68 (GHA-FLOW-07) | The row demands an App or PAT token for a bot PR whose gate must run. pytest ships a working alternative without a secret: open the PR as a draft with `GITHUB_TOKEN`, comment the instruction, and let the human undraft; `pull_request` lists `ready_for_review`. The row never mentions it, so a literal reader flags a sound design. | pytest `update-plugin-list.yml:56-100` (`draft: true`, comment `Please mark the PR as ready for review`), `test.yml:16-20` | add the draft + `ready_for_review` recipe as an accepted alternative; require that `ready_for_review` is in the gate workflow's `types` | severity |
| D7 | skills/github-actions-quality-reference/references/facts.md:32 (GHA-F03) and templates/actionlint.yaml | Gate step 2 reports valid, running workflows red: `max-parallel: 0` (`[syntax-check]`) and `shell: powershell` on a matrix step guarded by `runner.os == 'Windows'` (`[shell-name]`). Neither is in the F03 list or the shim, and the template says "never delete the keyword", so the reader has no instruction. `max-parallel: 0` meaning "unlimited" at GitHub is UNVERIFIED (the file is live and runs on every PR). | undici `ci.yml:60,75,90,181`, `nodejs-nightly.yml:35`, `ci.yml:161`; copying the shim left all six | measure and add the two messages to F03 as either stale-linter (shim entry) or workflow defect; until then, say how to grade a message not in F03 | fact |
| D8 | skills/ci-review/SKILL.md:118 (generator scan) | The scan matches any `generated\|do not edit` in the first five lines, then routes the finding "to the source the header names". A vendor template header names no source and allows edits. | zod `pullfrog.yml:1` `# PULLFROG ACTION - DO NOT EDIT EXCEPT WHERE INDICATED` is the only hit on 22 files | require the header to name a generator or source (`generated by`, `source:`, a path); otherwise read the file as hand-written | false-positive |
| D9 | skills/github-actions-quality-reference/tokens-and-oidc.md:111 (block comment) vs :108 (row) | The block comment says an environment "with empty rules and a null policy fails"; the row says it fails "when its policy is null, whatever its rules". A reader following the comment passes flask `publish` (reviewers, null policy). | flask: `{"name":"publish","policy":null,"rules":["required_reviewers"]}`; attrs both envs null with no rules | change the comment to "null policy fails, whatever its rules" | procedure |
| D10 | rules/github-actions-quality.md:41 (Gate step 3) | Run as written on a tree without `.github/zizmor.yml`, `--persona=pedantic` prints the three audits the template disables (`undocumented-permissions`, `concurrency-limits`, `anonymous-definition`) as findings, 3 of 4 low findings on flask and 23 of 57 on the dropped fastify run (8 `undocumented-permissions`, 15 `concurrency-limits`). The Gate text never says to install the template first or that those audits are not findings. With the template copied in, flask went from 11 to 1 finding (the true advisory). | flask gate log vs run with `templates/zizmor.yaml` | add one clause to the Gate: "a tree with no `.github/zizmor.yml` reads these three audits as noise; copy the template, do not report them" | procedure |
| D11 | skills/github-actions-quality-reference/checks/tag_release.awk | Fires `no ancestry (release event)` for a docs-site workflow whose `release: released` job only dispatches a website deploy with a fine-grained PAT (fastify `website.yml`, dropped from slice). Per the row's definition (a deploy secret) it is a hit, but the workflow also runs on `push: main`, where no ancestry job can apply. | fastify gate: `website.yml: no ancestry (release event)` | keep the hit; add to the row: a docs deploy that does not publish an artifact is SHOULD | severity |
| D12 | skills/github-actions-quality-reference/releases.md:46-48 (GHA-FLOW-50, 52, 62) | Three release shapes are covered (tag push, dispatch, `release: published`). The merge-triggered release (`push` to the default branch, `paths: package.json`, idempotency by a registry or release lookup) has no row, no check, and `tag_release.awk` stays silent. | undici `release.yml:3-8,14-45`; the whole set printed nothing for the trigger itself | add GHA-FLOW-63 (SHOULD): a push-to-default-branch release names its idempotency lookup, sets `concurrency` with `cancel-in-progress: false`, and holds the publish credential in an environment with a protected-branch policy | missing-rule |
| D13 | skills/github-actions-quality-reference/references/facts.md (GHA-F11 note at :83) | Held, no defect: `json.schemastore.org/github-action.json` still answers `Document Moved`; the raw GitHub URL returns 31027 bytes, blob `659b89cf`. | curl output; `check-jsonschema` printed `ok -- validation done` | none | fact |

## Uncovered mechanisms

| id | mechanism | where | class |
|---|---|---|---|
| U1 | An expression reads a property that the event payload does not carry (`github.event.push.ref`; the field is `github.event.ref`). It evaluates to empty without an error, so the concurrency group collapses to `publish-` for every tag. With `cancel-in-progress: true` (also GHA-FLOW-09) a second tag push cancels an in-flight PyPI publish. actionlint 1.7.12 and zizmor 1.33.1 are silent on it (flask gate log). | flask `publish.yaml:7` | New class candidate: "non-existent event-payload key in an expression". Closest rows GHA-FLOW-22 (plural typo) and GHA-FLOW-35 to 38 (payload fields). Proposed MUST-or-SHOULD row with a check: grep `github\.event\.(push\|workflow_dispatch\|schedule)\.` and compare keys against the event table in `triggers.md`. |
| U2 | Merge-triggered release by a `paths: package.json` filter and a registry/release lookup | undici `release.yml` | New class candidate (D12). |
| U3 | Stage-only npm trusted publisher: the OIDC job can only stage; a human approves with 2FA on npm; a second job on an environment waits (up to 30 days, no runner) and then creates the tag with a deploy key the tag ruleset exempts. The row GHA-TOK-02 names the `npm stage publish` single-job shape as a MUST finding, but no row records the shape as a legitimate compensating design, and GHA-FLOW-51 lists only an App token for bot-made tags (a deploy-key bypass is a second valid way). | zod `release.yml:5-12,193-250`, `.github/scripts/npm-stage-publish.sh` | Instance of GHA-TOK-02 and GHA-FLOW-51 with a missing exception clause, not a new class. Add the two-gate design (stage-only publisher plus 2FA approval) as a SHOULD downgrade for GHA-TOK-02 and the deploy-key bypass to GHA-FLOW-51/53. |
| U4 | Agent action with `prompt: ${{ inputs.prompt }}` outside the known list | zod `pullfrog.yml` | Instance of GHA-AGENT-01/05; selection gap, see D4. |
| U5 | `actions/checkout` pinned to a moving tag (`@v7`) in a release workflow with `id-token` in the same job | zod `release.yml:49`, `stage` job | Instance of GHA-PIN-01. |
| U6 | `npm install -g npm@latest` inside the OIDC publish job | undici `release.yml:73` | Instance of GHA-PIN-05; covered, the `@latest` grep hit. |
| U7 | A release PR created with `GITHUB_TOKEN` and `contents: write` also runs `npm version ${{ inputs.* }}` and pushes a branch | undici `release-create-pr.yml:52-60` | Instance of GHA-SEC-01 and GHA-FLOW-07. |

New class candidates: U1, U2.

## What held

- Gate fence: literal step order ran with `sh` (dash) on 5 trees; `ran:/did not run:/green does not cover:` lines are producible; steps 5 and 6 correctly printed `did not run` or nothing; steps 7 and 8 distinguish MUST (zod, 6 lines) from SHOULD (attrs, flask).
- `selftest.sh` printed `selftest ok: 13 checks`; `job_permissions.awk`, `run_expr.awk`, `tag_release.awk`, `local_actions.sh`, `docker_final_stage.sh`, `composite_*.awk` ran without error on all trees; `tag_release.awk` hits on flask and attrs were TRUE and carried the right message (`no ancestry`, `no full fetch`).
- Tier L handling (attrs): the `supply-chain-02` block detects `actions.lock` and does not report tag pins; ci-review step 4.3 states the same.
- `templates/actionlint.yaml` removed all `$/` messages on pytest; `templates/zizmor.yaml` reduced flask from 11 findings to the one true advisory; vendored schema blob `659b89cf` validated pytest's composite action.
- GHA-TOK-05 verification (null policy fails whatever the rules) correctly flagged flask and attrs and passed pytest, undici and zod's `npm` and `release-approval` envs.
- GHA-FLOW-53 (tag ruleset) read correctly on flask (`protect all tags`), pytest, zod (deploy-key bypass).
- GHA-FLOW-09 grep found the cancel-in-progress on publish workflows in flask and attrs; GHA-PIN-02 grep found pytest's missing version comments; GHA-PIN-12 knowledge: flask's stale `gh-action-pypi-publish` v1.14.2 pin was caught by zizmor `known-vulnerable-actions` online (the fact the rule says only an online run sees).
- Placeholder guards (`GATE_LOG`, `BAD_SHA`, `AGENT_FILE`, `WF_FILE`) fail loudly with a message, never silently.
- Author checklist on pytest's `setup-tox` composite: contract, quoting, pin, off-switch input and env mapping all matched GHA-UNIT rows.
