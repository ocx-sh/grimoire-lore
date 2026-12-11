---
title: Held-out validation round 2, slice gh-units (GitHub action and reusable-workflow repositories)
round: 2
slice: gh-units
repos:
  - tj-actions/changed-files @ 1254cca6ac8b9c3047ba83a11b20c9dd8d9b0572
  - aquasecurity/trivy-action @ 475ab18123c21804f6ef7a5d0f5c80d7f136cc78
  - jakejarvis/s3-sync-action @ 7ed8b112447abb09f1da74f3466e4194fc7a6311
  - canonical/data-platform-workflows @ 5539aeb76df18b43f6b10f77bb45e51d6867f554
  - grafana/shared-workflows @ 9db747257befb42b5a69e806d2eb3f722110e0e0
date: 2026-12-11
---

# Held-out validation r2: gh-units

Subject: `rules/github-actions-quality.md` Gate, the 12 depth files (51 `sh` blocks, every one run on every tree), `checks/` (selftest 13 ok, each script run directly), `skills/ci-review/` (run on two trees), `skills/github-action-author/` (checklist against two units), `bundles/ci-essentials.toml` (members and the rule counts it states resolve). Not exercised: GitLab skills, `docs/` pages beyond the bundle, `ci-diagnose`.

Tools: actionlint 1.7.12 (PATH), zizmor 1.33.1, yamllint 1.38.0, check-jsonschema 0.40.0, shellcheck 0.11.0 (installed with `uv pip install --target`; another session later moved the directory to `~/.cache/research-lang/ci-tools/pyvenv`, results unaffected). `GH_TOKEN` from `gh auth token`. `octoscan` and `act` absent. Clones were `--depth 1` under `~/.cache/research-lang/exemplars/ci/heldout-r2/gh-units/` and are deleted. Excluded as seen before: every repository named in `github-exemplars.md`, `gitlab-exemplars.md` and the `heldout-r1-*` reports (listed and grepped first; none of the five appears).

## Repositories

| Repo | Kind | Files measured | Why picked |
|---|---|---|---|
| tj-actions/changed-files | JavaScript action (node24, committed `dist/`) | `action.yml`, 10 workflows | 221 `run:` expression hits, self-test via `uses: ./dir1`, dist-drift guard, a repository that was itself compromised in 2025 |
| aquasecurity/trivy-action | composite action (`action.yaml`) + `entrypoint.sh` | 1 action, 2 workflows | composite that maps inputs to `INPUT_*` env and sources a scratch file; tag ruleset exists |
| jakejarvis/s3-sync-action | Docker action, no workflow | `action.yml`, `Dockerfile`, `entrypoint.sh` | pure Docker unit with zero CI: tests the Gate on a tree with no `.github/workflows` |
| canonical/data-platform-workflows | 21 `workflow_call` workflows, 0 actions | 24 workflows | uses `cache-mode:` on 28 jobs, `$/` on 20, a considered tag-pin policy with its own `zizmor.yaml` |
| grafana/shared-workflows | 4 reusable workflows + 39 composite actions | 36 workflows, 39 actions | monorepo with per-component release tags, own `actionlint.yaml`, runtime checkout of itself for local actions |

## Runs

Gate = the rule's fenced block, copied step by step, run from each repository root with `GH_TOKEN` set. Step 2 and every `xargs` step ended 123 on findings, as the rule says; printed output was judged.

### tj-actions/changed-files

- Gate: step 2 actionlint 49 messages (45 shellcheck, 4 undefined properties `test_deleted_files`, `test_all_changed_files`, `input-skip_initial_fetch`, `changed_files`). Step 3 zizmor exit 14: 386 findings (6 high, 10 medium, 141 low, 227 ignored). Step 4 only INFO lines. Step 5 did not run (no vendored schema); with the vendored copy: ok. Step 6 empty (`using: 'node24'`). Step 7: 15 job lines, 4 MUST (`codacy-analysis.yml:26`, `sync-release-version.yml:13`, `update-readme.yml:13`, roots write), 11 SHOULD; identical to a PyYAML ground-truth walk of the 4 repositories that have workflows (15/0/11/1). Step 8 empty.
- Checks: `tag_release.awk` printed `sync-release-version.yml: no ancestry (release event)`; `run_expr.awk` 221 hits (first 8 are `toJSON(steps.*.outputs)` and file-list outputs in `echo`); `local_actions.sh` 5 hits (`uses: ./dir1`, `test.yml:131,165,665,703,780`); `composite_*`, `docker_final_stage.sh` empty.
- Blocks: PIN-06 hits verdict below; `untrusted-input-03` (SEC-04) empty; GHA-FLOW-50 block prints `sync-release-version.yml`; tag ruleset present (id 4185236, `tags`); environments `development`, `production`, `staging`, `copilot` printed.

Hits and verdicts:

| Hit | Verdict |
|---|---|
| `test.yml:131` etc. `uses: ./dir1` (`local_actions.sh`) | FALSE positive in spirit, TRUE by letter: `dir1` is this repository checked out at the PR head into a sub-directory (`test.yml:119-129`) so the job tests the freshly built `dist/` artifact. Rule has no sanctioned form (A7). |
| `sync-release-version.yml` no ancestry | TRUE: on `release: published` a `release-tagger` step moves the major tag with `contents: write`, and no job proves the release commit is on `main`. |
| `run_expr.awk` `${{ steps.changed-files-*.outputs.* }}` in `echo '...'` | TRUE (GHA-SEC-01): file names are attacker-class; zizmor reports `template-injection` at `matrix-example.yml:45` too. |
| actionlint `property "test_deleted_files" is not defined` | TRUE defect in the repository (assertion on an output no step defines passes vacuously); not a rule row (see Uncovered U7). |
| zizmor `self-repository` x80 | by design (every `uses: ./`); the author skill carries the `# zizmor: ignore` line, the Gate prints 80 help lines for a unit that self-tests. |
| zizmor `dangerous-triggers` `issue-comment-job-example.yml:7`, `workflow-run-example.yml:3` | TRUE (example workflows run in the repository; no live-permission API call, GHA-SEC-08, token read-only so low impact). |
| `test.yml:87` `if: github.actor != 'dependabot[bot]'` on the dist-drift step | not matched by SEC-04 block; TRUE gap (A5). |

### aquasecurity/trivy-action

- Gate: step 2 two messages (unknown label `ubuntu-2404-2core`, a shellcheck SC2086). Step 3 exit 13 (8 findings, 5 ignored). Step 4 empty. Step 5 did not run; with vendored copy ok. Step 6 empty. Step 7 `bump-trivy.yaml:16 ... root grant: none -> SHOULD`. Step 8 empty.
- Observation: `test.yaml` has job blocks but no root `permissions:`; Gate step 7 is silent, only zizmor's `excessive-permissions` warning names it (A8).
- Blocks: `actions-03` `INPUT_` grep printed 18 lines (A2). `tokens-and-oidc-04` printed `copilot` environment with `policy: null` (A9). `releases-02` printed tag ruleset `Tag Protection - Version Tags V3` (deletion rule). `lint-stack-04` 403 (needs `admin:repo_hook`): `did not run`.
- Author checklist on this unit (composite): inputs quoted defaults hold; outputs absent; `uses:` inner pins are SHA with exact tags and resolve (`# v0.3.1`, `# v6.1.0`); `$GITHUB_ACTION_PATH` handled; cache has an off input (`cache: 'false'`); Entrypoint row: `entrypoint.sh:12 source ./trivy_envs.txt`, file written to the caller workspace (U2). Step 5 greps hit `action.yaml:139 GITHUB_OUTPUT` and `:150 GITHUB_PATH`, both read and explained.

### jakejarvis/s3-sync-action

- Gate: step 2 empty (`xargs -r` on zero files; no canary line says "no workflow files": see A14), step 3 `No findings to report. Good job!` after completing `./action.yml`, steps 4 to 8 empty.
- Checks: `docker_final_stage.sh` exit 0 (no `USER`, no `WORKDIR`). Blocks: `actions-04` author grep hit `entrypoint.sh:42 sh -c "aws s3 sync ... $*"` (TRUE: `args:` is evaluated by `sh -c`); `supply-chain-02` Dockerfile block hit `Dockerfile:1 FROM python:3.8-alpine` (TRUE, GHA-PIN-04; also an EOL base and `AWSCLI_VERSION='1.18.14'`).
- Author checklist (Docker): step 2 Entrypoint row failed (above); step 3 pin row failed (`FROM` no digest); step 4 impossible (no `.github/workflows`), the skill says do not release.

### canonical/data-platform-workflows

- Gate: step 2 stock run 145 messages: 28 `unexpected key "cache-mode" for "job" section`, 20 `property "workflow_sha" is not defined`, 23 `reusable workflow call "$/..." ... not following the format`, 3 shellcheck. With the shipped `templates/actionlint.yaml` copied in, `actionlint -verbose` filtered exactly 48 and printed nothing else: the shim matched the stale classes one to one. Step 3 exit 13: 54 findings (22 low, 24 medium), 24 `excessive-permissions` (roots absent, jobs have blocks), 21 `anonymous-definition`. Step 4 INFO only. Steps 5, 6, 7, 8 empty/did not run (no actions; every job has a block, so step 7 is silent).
- Blocks: `supply-chain-02` Tier S prints 25+ lines `uses: actions/checkout@v7` (TRUE by the rule; the repository's `.github/zizmor.yaml` states a deliberate `ref-pin` policy limited to an allow-list, see A11). `expressions-and-yaml-04` prints each `cache-mode` use (reading cell).
- Author checklist step "Before you start" on this tree: `[ -f .github/zizmor.yml ] || cp template` copied over the repository's `.github/zizmor.yaml` policy: zizmor then loaded the template and the run changed from 54 findings (0 high) to 66 findings (34 high, unpinned-uses). A4.

### grafana/shared-workflows

- Gate: step 2 empty (the repository's own `.github/actionlint.yaml` carries runner labels). Step 3 exit 14: 156 findings (3 high, 9 medium, 102 low). Step 5 did not run; with vendored copy: 39 actions ok. Step 7: 11 lines, 2 MUST (`docker-build-push-multiarch.yml:220` root absent, `test-create-github-app-token.yaml:28` root write), 9 SHOULD.
- Checks: `local_actions.sh` hit `publish-techdocs.yaml:83,120` (`uses: ./_shared-workflows-publish-techdocs/actions/...`), TRUE. `run_expr.awk` 12 hits, 9 are `${{ matrix.instance }}` over a literal list (A13).
- Blocks: `supply-chain-02` printed 56 lines, 36 of them `# docker-build-push-image/v0.3.5`-style comments (A1); `actions-02` (GHA-UNIT-03 `required: true`) 49 lines in 22 of 39 actions (reading cell, not a defect); `tokens-and-oidc-04` printed `copilot`, policy null.
- Settings (ci-review step 5, GET only): default branch `main`; 1 required-status-checks rule, none unbound (`integration_id` all set); classic protection 404; no tag ruleset printed; `environments` only `copilot`; code-scanning and `actions/permissions` 403, `did not run`.

### ci-review, run literally on two trees

Tool lists, reference lookup, scope commands (`git diff --merge-base origin/HEAD` works in a depth-1 clone because the clone has `origin/HEAD`), Gate, selftest (`selftest ok: 13 checks`), checks, D1 to D11 reading, settings reads and the claim scan ran as written. One stale sentence (A3). Reports as the skill's step 7 format asks:

```text
# CI review: grafana/shared-workflows @ 9db7472
scope: 82 files (GitHub 82), 1 unit; generator marker: none
read: D1 clean, D2 clean, D3 findings, D4 findings, D5 not graded (no cache-mode use), D6 findings, D7 clean, D8 findings, D9 not touched, D10 not graded (no agent file), D11 clean

## Findings
| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
|---|---|---|---|---|---|---|
| 1 | MUST | GHA-PIN-06 | .github/workflows/publish-techdocs.yaml:77 | a caller runs the reusable workflow; it checks out this repository at the moving ref `main` and runs `./_shared-workflows-publish-techdocs/actions/aws-auth` inside an `id-token: write` job, so a push to `main` changes code the caller pinned by SHA | check: `publish-techdocs.yaml:83: uses ./_shared-workflows-publish-techdocs/... names no tracked action` | call the actions as `$/actions/...` (floors in GHA-UNIT-09) or pin `ref:` to `job.workflow_sha` |
| 2 | MUST | GHA-TOK-02 | .github/workflows/publish-techdocs.yaml:128 | the job holds `id-token: write` (line 57) and runs `sudo npm install -g @techdocs/cli@1.9.8`; a compromised package gets the OIDC token | read: `run: sudo npm install -g @techdocs/cli@1.9.8` | split into a build job without `id-token` and a publish job |
| 3 | MUST | GHA-TOK-01 | .github/workflows/docker-build-push-multiarch.yml:220 | root `permissions` absent, job `prepare-matrix` inherits the repository default | check: `job prepare-matrix has no permissions block; root grant: absent -> MUST` | root `permissions: {}` and a block per job |
| 4 | MUST | GHA-TOK-03 | .github/workflows/zizmor.yml:32 | `secrets: inherit` hands every secret to the called workflow | tool: zizmor `secrets-inherit` | pass the named secret |
| 5 | MUST | GHA-PIN-01 | .github/workflows/release.yml:25 | comment `# v5` is a moving major, the pin proves nothing | grep: `release-please-action@45996ed... # v5` (also `reusable-zizmor.yml:354 # v8`, `run-capslock/action.yaml:58`) | exact tag comment |
| 6 | SHOULD | GHA-TOK-01 | .github/workflows/test-govulncheck.yaml:32 | job without block under a read root | check (root `read -> SHOULD`) | add block |

ran: actionlint 1.7.12, zizmor 1.33.1 (pedantic, online=yes), shellcheck 0.11.0, check-jsonschema 0.40.0 (vendored schema), 8 awk and sh checks, selftest ok: 13 checks
did not run: code-scanning default setup (403), actions permissions (403), classic protection (404)
green does not cover: GHA-FLOW-06, GHA-FLOW-12, GHA-TOK-01, GHA-SEC-05, GHA-SEC-06, GHA-PIN-04
Verdict: block
```

```text
# CI review: tj-actions/changed-files @ 1254cca
scope: 13 files (GitHub 13), 1 unit; generator marker: none
read: D1 findings, D2 findings, D3 findings, D4 findings, D6 clean, D7 findings, D8 findings, D9 findings, D10 not graded (no agent file), D11 clean

## Findings
| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
|---|---|---|---|---|---|---|
| 1 | MUST | GHA-SEC-01 | .github/workflows/matrix-example.yml:29 | a PR adds a file whose name contains `'`; the example job expands `all_changed_files` into `echo '...'` and runs the rest of the name as shell | tool: zizmor template-injection `matrix-example.yml:45`; check: `run_expr.awk` line 29 | map to `env:` |
| 2 | MUST | GHA-TOK-01 | .github/workflows/update-readme.yml:4 | root `contents: write`, `pull-requests: write`, job has no block, trigger is `push` to `main` | check: `root grant: write -> MUST` | root `{}`, job block |
| 3 | MUST | GHA-FLOW-50 | .github/workflows/sync-release-version.yml:7 | `release: published` runs `release-tagger` (moves the major tag) with write token and no ancestry job | check: `no ancestry (release event)` | ancestry job first |
| 4 | MUST (PLAUSIBLE) | GHA-SEC-08 | .github/workflows/issue-comment-job-example.yml:7 | any commenter starts the job; token is read-only so impact is runner time; guard not found | tool: zizmor dangerous-triggers | live permission check or delete the example |
| 5 | MUST | GHA-PIN-02 | .github/workflows/codeql.yml:50 | comment `# v3.29.5`, SHA is `v4.38.3` | tool: zizmor ref-version-mismatch | resolve the comment from the SHA |
| 6 | SHOULD | GHA-UNIT-14 | .github/workflows/test.yml:87 | the dist-drift step is skipped for `dependabot[bot]`, so a dependency PR can ship an unrebuilt `dist/` | read: `if: github.actor != 'dependabot[bot]'` | no actor condition on the drift check |

ran: actionlint 1.7.12, zizmor 1.33.1 (pedantic, online=yes), shellcheck 0.11.0, check-jsonschema 0.40.0, 8 checks, selftest ok: 13 checks
did not run: code-scanning default setup (403), actions permissions (403)
green does not cover: GHA-FLOW-06, GHA-FLOW-12, GHA-SEC-05, GHA-SEC-06, GHA-PIN-04
Verdict: block
```

Claim scan on both reports printed nothing.

## Artifact defects

Line numbers are the shipped artifact as of this run.

| id | file:line | defect | evidence | proposed fix | kind |
|---|---|---|---|---|---|
| A1 | `skills/github-actions-quality-reference/supply-chain.md:64` and `:68` (GHA-PIN-01 Tier S and Tier L greps) | The version-comment alternation `v?[0-9]+(\.[0-9A-Za-z-]+)+` rejects an exact release tag that carries a component prefix, e.g. `# docker-build-push-image/v0.3.5`. Rule text says the comment is "the tag as published". | grafana/shared-workflows: 36 of 56 printed lines are such pins; `gh api repos/grafana/shared-workflows/commits/docker-build-push-image/v0.3.5` resolves to the pinned SHA `210fd866`; zizmor `ref-version-mismatch` stays silent on them | allow a prefix: `#[[:space:]]*([A-Za-z0-9._-]+/)?v?[0-9]+(\.[0-9A-Za-z-]+)+`; say in the row that a component tag is exact | false-positive |
| A2 | `skills/github-actions-quality-reference/actions.md:86-88` (GHA-UNIT-12 `INPUT_` grep, "prints nothing in a composite action") | The grep matches the compliant pattern the row recommends: a step `env:` mapping written `INPUT_X: ${{ inputs.x }}`. Reliance is reading an unset `INPUT_*`, not setting it. | trivy-action `action.yaml:166-183` and `:215` print 18+ lines; the file's own comment quotes the docs sentence that composites get no `INPUT_*` and sets them itself | exclude assignments: pipe through `grep -v -E 'INPUT_[A-Z0-9_]+:[[:space:]]*\$\{\{'` and keep reads (`$INPUT_` inside `run:` with no env mapping) | false-positive |
| A3 | `skills/ci-review/SKILL.md:70` | Says a Gate fence writes `zizmor.err` into the working directory and asks to delete it. The Gate now sends stderr to `ZERR=$(mktemp)`; the file never appears, and the "check `git status` shows nothing new" tail points at a ghost. | rule `rules/github-actions-quality.md:36` (`ZERR=$(mktemp)`, no `zizmor.err`); `grep -rn zizmor.err` over rules and skills hits only this line | delete `zizmor.err (GitHub) and`; keep the GitLab clause | fact |
| A4 | `skills/github-action-author/SKILL.md:65` | `[ -f .github/zizmor.yml ] \|\| cp template .github/zizmor.yml` tests one spelling. A repository with `.github/zizmor.yaml` gets a second file that takes precedence and silently replaces its policy. | data-platform-workflows (`.github/zizmor.yaml` with `forbidden-uses` allow-list and `unpinned-uses: ref-pin`): zizmor 1.33.1 findings 54 (0 high) before, 66 (34 high) after the copy; trivy-action has a root `zizmor.yaml` | test every spelling and both locations: `ls .github/zizmor.y*ml zizmor.y*ml 2>/dev/null \| grep -q .`; same for `actionlint.y*ml` | procedure |
| A5 | `skills/github-actions-quality-reference/untrusted-input.md:84` (GHA-SEC-04 block comment) | The block states that `!=` on `github.actor` "is a skip condition that grants nothing, so it is not matched". True for a privileged step, false when the skipped step is a verification: a bot actor then bypasses the integrity check. | changed-files `test.yml:87`: `Verify Changed files` (the committed `dist/` drift check) is `if: github.actor != 'dependabot[bot]'`; SEC-04 grep prints nothing on the tree | add a second grep for `actor[^=]*!=` and a reading line: a check step skipped by actor identity is a finding (see U1) | missing-rule |
| A6 | `rules/github-actions-quality.md:43` (Gate step 5), `lint-stack.md` GHA-GATE-15 | The MUST schema layer prints `did not run` on every adopter that has not vendored the schema: all 5 trees here, including the 3 action repositories where it matters most. `check-jsonschema --builtin-schema vendor.github-actions` exists in 0.40.0, ran `ok` on all 3, and is not mentioned. Its blob (`83068c48`, 31255 bytes) differs from the recorded SchemaStore blob `659b89cf`, so it is a different snapshot. | `check-jsonschema --builtin-schema vendor.github-actions action.y*ml` -> `ok -- validation done` x3; `grep -n -i builtin` over the reference prints nothing | add a fallback line: absent vendored file runs `--builtin-schema vendor.github-actions` and the report line names `builtin, check-jsonschema 0.40.0`; state which of the four planted classes the builtin copy catches before relying on it | missing-rule |
| A7 | `skills/github-actions-quality-reference/supply-chain.md:56` and `checks/local_actions.sh` (GHA-PIN-06, MUST) | No sanctioned form for a same-repository self-test of a freshly built unit checked out into a sub-directory, and the check cannot tell it from fetching foreign code. The two cases need different verdicts. | changed-files `test.yml:119-131`: `repository: ${{ github.event.pull_request.head.repo.full_name }}` `path: dir1` then `uses: ./dir1` (5 hits); grafana `publish-techdocs.yaml:77,83` is the TRUE case (`repository: grafana/shared-workflows`, `ref: main`) | have the awk read the preceding `actions/checkout` `repository:` and `path:`: same `github.repository` or `head.repo.full_name` -> print as `SHOULD: self-checkout`, other repository -> MUST; add one sentence to the row | severity |
| A8 | `skills/github-actions-quality-reference/checks/job_permissions.awk` (Gate step 7), `tokens-and-oidc.md:60` (GHA-TOK-01) | Non-Negotiable 5 requires root `permissions: {}`. Step 7 prints only jobs without a block; a workflow whose jobs all carry blocks and whose root is absent prints nothing. Only zizmor `excessive-permissions` (pedantic) names it, and only online-or-offline alike. | trivy-action `test.yaml` (both jobs have `contents: read`, no root): step 7 silent, zizmor `warning[excessive-permissions] test.yaml:1:1`; data-platform-workflows: 24 such warnings, step 7 silent | add `FILE: root permissions absent -> MUST (SHOULD when every job has a block)` to the awk's `flush()` | missing-rule |
| A9 | `skills/github-actions-quality-reference/tokens-and-oidc.md:113`, `skills/ci-review/references/github.md:262` (GHA-TOK-05 environments cell) | The cell lists every environment. GitHub auto-creates `copilot` with `policy: null, rules: []`; a literal reader counts it as a failing publish environment. | both grafana/shared-workflows and tj-actions/changed-files print `{"name":"copilot","policy":null,"rules":[]}`; neither publishes with it | filter to names that a workflow's `environment:` uses, or add: ignore `copilot` unless a job names it | false-positive |
| A10 | `rules/github-actions-quality.md:41` (Gate step 3) | The step prints `did not run: zizmor, no GH_TOKEN` although the owner is `gh auth login`-ed and a token is one command away; the Gate never says how to get one. A literal agent in a logged-in shell reports a MUST layer as not run. | on this machine `GH_TOKEN` is unset and `gh auth status` is green; `GH_TOKEN=$(gh auth token)` made step 3 run; a bogus token gave `fatal: no audit was performed` and step 4 caught it (held) | `: "${GH_TOKEN:=$(gh auth token 2>/dev/null)}"` before step 3, still `did not run` when empty | procedure |
| A11 | `rules/github-actions-quality.md` Non-Negotiable 9 (GHA-PIN-01, MUST) | No exception for an allow-listed, same-vendor tag pin policy with a stated rationale (long-term-support branches that must take patch releases at once). Real good projects write it down in config and keep it. | canonical/data-platform-workflows `.github/zizmor.yaml`: `forbidden-uses.allow: [canonical/*, actions/*, docker/login-action]` and `unpinned-uses: ref-pin`, with a paragraph of rationale; 25+ `@v7` hits in the Tier S grep | decide: keep MUST and add the fixture as "reasoned exception, still a finding"; or add a documented exception clause with required allow-list and the compromise-response (GHA-PIN-12) link. Owner call, flagged not fixed | severity |
| A12 | `skills/github-actions-quality-reference/checks/tag_release.awk` (GHA-FLOW-50/62) | Prints `no ancestry (release event)` for any `release: published` workflow with a write scope, including one that publishes nothing (changed-files `sync-release-version.yml` opens a PR and moves a tag). Verdict TRUE there, but the message does not say which credential tripped it. | `sync-release-version.yml: no ancestry (release event)`; the tool names no line | print the line of the write scope and of the `release:` trigger | procedure |
| A13 | `skills/github-actions-quality-reference/checks/run_expr.awk` header | Only `matrix.os` is excepted. A `matrix.<key>` over a literal list is printed on every use and costs a read each. | shared-workflows: 9 of 12 hits `${{ matrix.instance }}` / `matrix.version` over `[dev, ops, invalid]` | document that a literal matrix key passes at classification, or skip keys whose matrix values are static in the same file | false-positive |
| A14 | `rules/github-actions-quality.md:38-47` (Gate steps 2, 7, 8) | A tree with no workflow files (s3-sync-action) runs steps 2, 7, 8 as `xargs -r` over nothing and prints nothing: reads as a pass. The closing `ran:` line asks for file counts but no step prints them. | s3-sync-action: all three steps empty, only step 3 printed a line | add a canary as in `actions.md` Source Lists: `git ls-files ... \| awk 'END{if(NR==0) print "did not run: no workflow files"}'` | procedure |
| A15 | `skills/github-action-author/SKILL.md:148` (step 2 Entrypoint) and the rule set | The skill says "No rule row owns this yet" for an action that evaluates an input string, and step 5 only greps. This run found it in a second, unrelated action. | s3-sync-action `entrypoint.sh:42 sh -c "aws s3 sync ... $*"` (every `args:` word is shell-evaluated); round 1 hadolint-action `eval "$COMMAND"`; the step 5 grep caught both | promote to a GHA-UNIT row (MUST) with the grep from step 5 as verification | missing-rule |

## Uncovered mechanisms

| # | Mechanism | Evidence | Class |
|---|---|---|---|
| U1 | A verification step (drift, signature, test) skipped by actor identity: `if: github.actor != 'dependabot[bot]'` | changed-files `test.yml:87` | new class candidate, nearest ID GHA-SEC-04 (its grep ignores `!=`); also weakens GHA-UNIT-14 |
| U2 | A composite action passes state to its script through a file in the caller's workspace and `source`s it (`rm -f trivy_envs.txt; touch`, then `source ./trivy_envs.txt`) instead of `$RUNNER_TEMP` | trivy-action `action.yaml:164-168`, `entrypoint.sh:11-12` | new class candidate (weak: the file is recreated first), sibling of GHA-UNIT-12; a consumer file of that name is truncated and left behind on cancel |
| U3 | Reusable workflow that checks out its own repository at a floating ref to run local actions in a credential job | grafana `publish-techdocs.yaml:77,83,120` (`ref: main`, `id-token: write`) | instance of GHA-PIN-06 and GHA-TOK-02; `job.workflow_sha` or `$/` is the fix, neither named in PIN-06's verification |
| U4 | Docker action whose entrypoint `sh -c`s its `args:` | s3-sync-action `entrypoint.sh:42` | new MUST candidate (A15), two repositories across r1 and r2 |
| U5 | Unmaintained Docker unit: EOL base `python:3.8-alpine`, `AWSCLI_VERSION=1.18.14`, no digest, no CI at all | s3-sync-action `Dockerfile:1,13` | instance of GHA-PIN-04 for the digest; the staleness half has no row |
| U6 | Output of a file-listing action expanded into `echo '...'` in example workflows | changed-files `matrix-example.yml:29`, `multi-job-example.yml:29`, `test.yml:143` (`for file in ${{ ...modified_files }}`) | instance of GHA-SEC-01 (workflow-derived value inherits attacker class); tools caught it |
| U7 | Self-test asserts on a step output the step never defines, so the comparison runs against an empty string | changed-files actionlint `property "test_deleted_files" is not defined` (4 sites) | new class candidate under GHA-UNIT-16 (self-test strength); actionlint catches it, no row tells the reader to treat that message as a finding |

## What held

- Gate step 2 plus `templates/actionlint.yaml`: on data-platform-workflows 145 stock messages, 48 filtered (28 `cache-mode`, 20 `workflow_sha`, `$/` messages), the remaining 3 shellcheck lines kept; `Filtered N` matched the shimmed uses.
- Gate step 3/4 as a pair: no token printed `WARN ... offline mode` (caught by `^ *WARN `); a bad token printed `fatal: no audit was performed` (caught by `^fatal`). Exit codes 13 and 14 were findings, as written.
- Step 7 equals a YAML parser: 15, 0, 11 and 1 jobs without a block on the four workflow trees, line for line, with root class and severity right.
- Step 6 and the author step 5 grep: `node24` quiet on changed-files; the `eval`/`sh -c` grep found the s3-sync entrypoint injection.
- `docker_final_stage.sh`, `composite_*.awk`, `agent_prompt.awk`: silent and correct on the clean units; `selftest.sh` `selftest ok: 13 checks`.
- `local_actions.sh` found the real run-time-fetched local action in grafana (`publish-techdocs.yaml:83`), and every file-list command with `:(glob)` pathspecs worked unchanged under gawk and dash (mawk and busybox not run here).
- GHA-PIN-02 side: zizmor `ref-version-mismatch` found 4 wrong version comments in changed-files and 3 in shared-workflows that the grep cell cannot see; the rule's choice to run zizmor online is what finds them.
- `check-jsonschema --schemafile` with the vendored SchemaStore blob `659b89cf`: 0 failures on 5 `action.yml`/`action.yaml` sets (39 in shared-workflows); fetch URL and hash in the author skill were right.
- The 51 depth-file `sh` blocks all ran under dash with only `CHECKS` set; the only literal-reader stops were placeholders the blocks name (`BAD_SHA`, `GATE_LOG`, `AGENT_FILE`, `{owner}/{repo}` resolved from `origin`) and `AGENT_HAS`, which the "Agent File List" block sets once and the following blocks need in the same shell (stated in that section).
- Bundle: five skill members and two rules exist; "twenty-one non-negotiables and twelve depth files" matches the rule and the reference skill.
- Settings reads: GET-only blocks ran, 403 and 404 answers are what the skill tells the reader to list under `did not run`.
