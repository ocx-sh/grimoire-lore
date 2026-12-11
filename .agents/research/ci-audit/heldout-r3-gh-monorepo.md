---
title: Held-out validation round 3, GitHub monorepos and large projects
round: 3
slice: gh-monorepo
repos:
  - llvm/llvm-project @ 85e2032697bfc1a8d267b1f02438c6a56a31d930
  - langchain-ai/langchain @ 60caa26cc4a791b6803d603cd7427d69d04795de
  - pola-rs/polars @ 7622d31a7832cefa3aa5bacff7dec8de405718e8
  - open-telemetry/opentelemetry-collector-contrib @ 1148d043a54339e6b48ddeb52b197f08cccd3169
  - apache/arrow @ 9a3ccba8e64e22070b5dd80a68588a6c04f489c2
date: 2026-12-11
---

# Held-out round 3: gh-monorepo

Deliverable is defects in the shipped artifacts, not in the repositories. Listed and grepped `github-exemplars.md`, `gitlab-exemplars.md` and `heldout-r1/r2-*.md` first: none of the five appears (r1/r2 used rust, bevy, airflow, grafana, pytorch, ripgrep, fd, nushell, cli, goreleaser, deno, next.js, uv and others). Shallow clones in `~/.cache/research-lang/exemplars/ci/heldout-r3/gh-monorepo/` (deleted at the end). Tools: actionlint 1.7.12, zizmor 1.33.1 online (token from `gh auth token`, 4730 calls left), shellcheck 0.11.0 and check-jsonschema from `~/.cache/research-lang/ci-tools/pyvenv` (none on the default PATH: with the default PATH, step 1 prints `did not run: shellcheck` and every `shellcheck` hit below vanishes), gawk 5. GET calls only. No `act`, no `octoscan` (their cells are `did not run`). I copied `templates/actionlint.yaml` and `templates/zizmor.yaml` into each clone after the first pass, as the rule's Gate prose tells a reader to, and re-ran.

## Repositories

| Repo | Why it fits | CI shape |
|---|---|---|
| llvm/llvm-project | path-computed project list (`.ci/compute_projects.py`) instead of event path filters, ruleset requires two work jobs by name, self-hosted runner pools, hourly `schedule`, `workflow_run` comment relay, `$/` self-repository calls, local actions under `.github/workflows/<dir>/` | 88 workflows, 7 `action.yml`, 8 `pull_request_target` / `workflow_run` files |
| langchain-ai/langchain | dynamic per-package matrix from changed files, `merge_group`, `✅ CI Success` gate, `workflow_call` release with trusted publishing, App tokens | 27 workflows, 1 composite |
| pola-rs/polars | per-language path-filtered test workflows, many release workflows, no root `permissions:` in most files | 24 workflows, 2 `action.yml` |
| open-telemetry/opentelemetry-collector-contrib | label-gated platform legs, `merge_group`, 11 individually required contexts via ruleset, `dorny/paths-filter` scoped tests, comment-approval handler, generated component workflows, `$/` calls | 44 workflows, 1 composite |
| apache/arrow | 26 workflows, ASF tag pins, `issue_comment` bot, nightly `schedule`, reusable matrix includes | 26 workflows, 2 `action.yml` |

## Runs

Commands, per repo, all copied from the shipped artifacts: (1) the rule's Gate fence extracted verbatim from `rules/github-actions-quality.md` and run with `CHECKS` set; (2) all 51 `sh` fences of the 12 depth files, extracted by script and run with `BRANCH` set to the default branch, `agent_files` chained from the `AGENT_HAS` block; (3) `run_expr`, `job_missing`, `tag_release`, `composite_*`, `local_actions`, `docker_final_stage`; `selftest.sh` printed `selftest ok: 14 checks`. Nothing mutating ran (grepped every fence for `push`, `-X`, `release create`, `rm` first; the `act` and `gh release` examples are fenced as examples).

| Repo | actionlint (before / after shim) | of which shellcheck | zizmor pedantic online (after template config) | job_permissions MUST / SHOULD | schema layer |
|---|---|---|---|---|---|
| llvm | 307 / 183 | 161 | 136 (24 high) | 1 / 84 | 1 TRUE (`desciption` typo, `unprivileged-download-artifact/action.yml`) |
| langchain | 45 / 45 | 44 | 160 (19 high) | 5 / 22 | 1 TRUE (`env:` at top level of `uv_setup/action.yml`) |
| polars | 52 / 52 | 41 | 287 (171 high) | 44 / 7 | clean |
| otel-contrib | 88 / 10 | 0 | 85 (4 high) | 0 / 58 | clean |
| arrow | 148 / 148 | 142 | 338 (144 high) | 3 / 59 | 1 TRUE (`odbc-windows/action.yml` has no `description`) |

Step 6 (`set-output`, node12/16/20) and step 8 (`agent_prompt.awk`) printed nothing on all five. Verdicts follow.

### llvm/llvm-project

- Gate step 2: 121 `runner-label` and 12+10 `$/` messages before the shim; after the template shim, 99 `ubuntu-26.04` messages are gone and the `$/` messages are gone. Residue: 17 custom pool labels (`llvm-premerge-linux-runners` and others, `depot-ubuntu-24.04-16`, `apple-runners`) = configuration, the template says to add them: TRUE, followable. `property "test-command" is not defined` (build-libc-container.yml:42) and 2x `input "upload" ... has the default value "false", but it is also required` are TRUE repo findings, not staleness.
- zizmor: 14 `unpinned-images` (TRUE: `container: image: ...:latest` in libcxx workflows), 8 `dangerous-triggers` (4 are `pull_request_target` metadata-only: `merged-prs.yml:10`, `new-prs.yml:10`, `subscriber.yml:4`, `test-suite.yml:9`; the rule's GHA-SEC-05 "metadata-only" carve-out covers them: TRUE-with-reason), 1 `template-injection` (`hlsl-test-all.yaml:78`, `ninja ${{ inputs.TestTarget }}`, collaborator-class `workflow_call` input: TRUE, GHA-SEC-02).
- `job_permissions.awk`: `commit-access-review.yml:14` MUST (root `write`): TRUE. 84 SHOULD lines under `contents: read` roots: TRUE but low value, see D-12.
- `tag_release.awk`: `release-tasks.yml: no ancestry` + `no full fetch` TRUE (a `llvmorg-*` tag push holds `contents: write` in the `release` environment and runs no `merge-base --is-ancestor`; GHA-FLOW-50 MUST). `release-asset-audit.yml: no ancestry (release event ... credential line 49)` FALSE positive: line 49 is `environment: name: main-branch-only, deployment: false` on a read-only audit; `environment:` counted as credential.
- Depth cells: FLOW-38 fired on `premerge.yaml` and `ci-post-commit-analyzer.yml`, FALSE positive (D-01). FLOW-60 fired on `issue-write.yml:32`, FALSE positive (D-02). AGENT-04 bare-`Bash` grep fired on `libcxx-pr-conformance-tests.yaml:314` (`name: Add Git Bash to the path`), FALSE positive (D-03). UNIT-09 fired on 28 `uses: ./.github/actions/...` in a consumer repo: TRUE as a SHOULD reading, noise as a block. PIN-07 printed nothing: TRUE (no Dependabot or Renovate config for Actions in the tree).
- `run_expr.awk`: 65 hits, 48 `matrix.*`, 7 `secrets.*`/`github.token`, 1 `inputs.TestTarget` real. `secrets.GITHUB_TOKEN` inside `skopeo login -p ${{ secrets.GITHUB_TOKEN }}` (`build-ci-container-windows.yml:81`) is TRUE at SHOULD (argv exposure), rated as the doc says.

### langchain-ai/langchain

- Gate: zizmor 4 `dangerous-triggers` (`require_issue_link`, `pr_labeler`, `block_fork_main_prs` are `pull_request_target` with a "never check out PR head" comment; `remove_waiting_on_author` not re-read: TRUE-with-reason for the first three), 2 `template-injection` errors (`pr_labeler_backfill.yml:45`, `tag-external-issues.yml:137`, `'${{ inputs.max_items }}'` inside github-script: TRUE, GHA-SEC-02, `run_expr` agrees), 12 `github-app` (TRUE, GHA-TOK-08), 5 `secrets: inherit` at `check_diffs.yml:83..141` (TRUE, rule 7), 14 `excessive-permissions`.
- `job_permissions.awk`: 5 MUST (`pr_lint_trailer.yml:13`, `refresh_model_profiles.yml:46,148`, `_refresh_model_profiles.yml:89`, root `write`): TRUE.
- Schema layer: `.github/actions/uv_setup/action.yml::$: Additional properties are not allowed ('env' was unexpected)`: TRUE and consequential (the `with: version: ${{ env.UV_VERSION }}` reads an unset `env`, so the pin silently becomes the action default). Strong evidence for GHA-GATE-15.
- Step 4b printed `WARN ... impostor_commit: fast path impostor check failed for astral-sh/setup-uv: request error while accessing GitHub API` on 3 of 3 runs: neither benign nor degradation list (D-10).
- `tag_release.awk` printed nothing: TRUE (`_release.yml` is `workflow_dispatch` plus `workflow_call`; GHA-FLOW-61 territory). `job_missing.awk`: `_release.yml:903 publish` no `timeout-minutes` TRUE (MUST, release job).
- Triggers cell GHA-FLOW-08 reading: `check_diffs.yml` serves `push: [master]`, `pull_request` and `merge_group` with `cancel-in-progress: true` unconditionally: TRUE instance of GHA-FLOW-08's "file that serves both" clause.

### pola-rs/polars

- Gate: 165 `unpinned-uses` (TRUE, `@v7`, `@release/v1`), 44 `job_permissions` MUST (root absent, TRUE and the single largest MUST count of the round), `release-rust.yml:11 constant expression "false"` (TRUE, repo dead code).
- actionlint residue after the template: `review-relay.yml:24` `missing input "app-id" which is required by action "actions/create-github-app-token@v3"` and `:26` `input "client-id" is not defined`: stale actionlint input table, not a repo defect. The template's third-class example regex cannot silence either (D-05).
- `copilot_setup`, agent cells: `did not run: no agent file listed`.

### open-telemetry/opentelemetry-collector-contrib

- Gate: after the template shim actionlint drops 88 to 10; the 10 are `windows-11-vs2026-arm` x7 and three CNCF/Oracle pool labels. `windows-11-vs2026-arm` is not in the shim and not in actionlint 1.7.12's table: I could not verify whether it is a GitHub-hosted label (UNVERIFIED), so the template's "hosted label vs configuration" rule cannot be applied by a literal reader (D-06).
- zizmor 48 `template-injection` all in `build-and-test.yml` (workflow-derived `steps.*.outputs` and `matrix.*`, read as TRUE-low).
- `job_permissions.awk`: 0 MUST, 58 SHOULD. GHA-SEC-04 cell hits `github.actor != 'dependabot[bot]'` in 20+ `if:` lines: documented SHOULD reading, TRUE.
- UNIT-12 cell printed nothing on `setup-go-tools/action.yml` although it runs `./.github/workflows/scripts/free-disk-space.sh` (D-04). The second UNIT-23 cell printed `testbed/runtests.sh` and a MongoDB test script, outside any action (D-08).
- Required contexts (GET `rules/branches/main`): 11 individually required work contexts (`unittest`, `windows-unittest`, `lint`, `checks`, `integration-tests`, `scoped-tests`, ...), no aggregate gate.

### apache/arrow

- Gate: 126 `unpinned-uses` (ASF allows tag pins, TRUE against Non-Negotiable 9), 7 `cache-poisoning`, 4 `github-env` errors, 3 `template-injection` errors, 3 `excessive-permissions`; actionlint 148 (142 shellcheck). `description is required in metadata` for `odbc-windows/action.yml`: TRUE.
- Branch rules (GET): `deletion`, `non_fast_forward` only; no required status checks at all, so GHA-FLOW-01 has nothing to bind to. The FLOW-01 cell still lists every workflow as "no gate" (D-07).
- `comment_bot.yml`: `issue_comment`, job holds `CROSSBOW_GITHUB_TOKEN`; authorisation is `author_association in {OWNER, MEMBER, COLLABORATOR}` inside `dev/archery/archery/bot.py:149-150`. The GHA-SEC-08 cell prints nothing because the YAML never names `author_association` (D-11).

### Per-cell outcome across the 51 fences

41 ran to a result on all five trees. Exit 123 with output is the documented `xargs` behaviour, not a failure. `cannot run as written`: none syntactically. Needs-input cells printed `did not run:` correctly (`BAD_SHA`, `BASE`, `C`, `WF_FILE`, `AGENT_FILE`, `octoscan`): correct fail-closed. Cells 02 to 05 of `agents-in-workflows.md` fail with `agent_files: command not found` when run alone; they chain from block 01 (D-09). `lint-stack.md` code-scanning GET returned 403 (`admin:repo_hook` scope): prints the cell's own `did not run`, correct.

### ci-review, run literally on langchain and llvm

Both followed SKILL.md steps 1 to 7: scope lists (langchain 29 files, llvm 81, 0 generated markers, 0 inert copies), gate = the Gate fence above, checks, dimensions D1..D11, settings, refute, report. Dead end found at step 1: the scope list pathspec includes my untracked template copies (`--others`), harmless but a reviewer who copies the templates before the review grades them (they matched the `auditor` cell, D-04). Step 4 step 2 tells the reader to cap blocks at `head -50`: on llvm `tokens-and-oidc-02` prints 204 lines and `run-control-03` 279; the cap hides the FLOW-04 half that holds the real finding, so reading order matters (D-07).

```text
# CI review: langchain-ai/langchain @ 60caa26
scope: 29 files (GitHub 29, GitLab 0), 1 unit
read: D1 findings, D2 findings, D3 findings, D4 findings, D5 clean, D6 findings, D7 clean, D8 findings, D9 findings, D10 not graded (no agent file), D11 clean
| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
| 1 | MUST | GHA-SEC-02 | .github/workflows/pr_labeler_backfill.yml:45 | a write user dispatches with max_items set to `1'); fetch(...)//` and the script runs with the App token | tool: template-injection; check: run_expr `${{ inputs.max_items }}` | pass via env: and read process.env |
| 2 | MUST | GHA-TOK-01 | .github/workflows/pr_lint_trailer.yml:13 | root `pull-requests: write` is inherited by the job | check: job_permissions `root grant: write -> MUST` | root `permissions: {}`, job block |
| 3 | MUST | GHA-FLOW-12 | .github/workflows/_release.yml:903 | `publish` hangs holding the Release environment for 6 hours | check: job_missing | `timeout-minutes` |
| 4 | MUST | GHA-GATE-15 | .github/actions/uv_setup/action.yml:23 | top-level `env:` is not valid; `${{ env.UV_VERSION }}` is empty, uv unpinned | tool: check-jsonschema | move into step `env:` |
| 5 | SHOULD | GHA-FLOW-08 | .github/workflows/check_diffs.yml:31 | a push to master cancels the earlier master run, losing its result | read: `cancel-in-progress: true` | `${{ github.event_name == 'pull_request' }}` |
| 6 | MUST (PLAUSIBLE) | GHA-FLOW-01 | .github/workflows/check_diffs.yml:46 | adding the label `ci-ignore` skips `build` and everything that needs it; `ci_success` treats skipped as pass | read: `if: ${{ !contains(... 'ci-ignore') }}` | see C-1 below |
ran: actionlint 1.7.12, zizmor 1.33.1 (pedantic, online=yes), shellcheck 0.11.0, check-jsonschema builtin, 9 awk checks, selftest ok 14
did not run: settings rows GHA-FLOW-53, GHA-TOK-05 (no admin scope), octoscan
green does not cover: GHA-SEC-05, GHA-SEC-06, GHA-FLOW-06, GHA-FLOW-12 (settings half)
Verdict: block
```

```text
# CI review: llvm/llvm-project @ 85e2032
scope: 81 files (GitHub 81), 1 unit
read: D1 findings, D2 findings, D3 findings, D4 findings, D6 findings, D8 clean, D9 findings, D10 not graded (no agent file)
| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
| 1 | MUST | GHA-FLOW-50 | .github/workflows/release-tasks.yml:7 | a `llvmorg-*` tag pushed from an unmerged branch creates a release under `contents: write` | check: tag_release `no ancestry` | ancestry job before `release-create` |
| 2 | MUST | GHA-TOK-01 | .github/workflows/commit-access-review.yml:14 | root grant is a write | check: job_permissions | root `{}` |
| 3 | MUST | GHA-SEC-02 | .github/workflows/hlsl-test-all.yaml:78 | a dispatching collaborator injects into `ninja ${{ inputs.TestTarget }}` | tool: template-injection | env: |
| 4 | SHOULD | GHA-FLOW-02 | settings: ruleset `required_status_checks` | required `Build and Test Linux` is a work job; if `premerge-compute` fails, the job is skipped and the check reports success | platform: GET rules/branches/main | require an aggregate gate |
| 5 | SHOULD | GHA-PIN-04 | .github/workflows/libcxx-run-benchmarks.yml:37 | `container:` image by tag, a moved tag changes the toolchain | tool: unpinned-images | digest |
| 6 | SHOULD | GHA-PIN-07 | (absent) | no updater config for Actions | grep: block GHA-PIN-07 printed nothing | add dependabot.yml |
ran: actionlint 1.7.12 (183 messages: 161 shellcheck, 17 pool labels), zizmor 1.33.1 (pedantic, online=yes), shellcheck 0.11.0, check-jsonschema builtin, 9 awk checks
did not run: GHA-TOK-05 (no admin scope), octoscan
green does not cover: GHA-SEC-05, GHA-SEC-06, GHA-FLOW-06
Verdict: block
```

Finding 6 of langchain is PLAUSIBLE, not established: whether a triage user may label is a settings read (`did not run`). Claim scan on both reports printed nothing.

### Author checklist (github-action-author) on one unit

Unit: `opentelemetry-collector-contrib/.github/actions/setup-go-tools/action.yml` (composite, 4 inputs). Followed SKILL.md steps 1, 2, 3, 5 (Gate) as a reviewer of an existing unit: kind composite fits; inputs typed as strings, booleans quoted `"true"` (compliant); pins are 40-hex with `# vX.Y.Z` (compliant, GHA-PIN-01); step 2 `$GITHUB_ENV` write of `GOPROXY` is a literal (UNIT-04 clean). Fails the UNIT-12 reading: `chmod +x ./.github/workflows/scripts/free-disk-space.sh` and the call resolve inside the caller's checkout; the shipped cell misses it (D-04). The checklist has no step that tells an author of a repo-local composite (not published, caller owns the script) whether UNIT-12 applies: dead end, D-04b. Second unit, `langchain/.github/actions/uv_setup/action.yml`: Gate step 5 catches the top-level `env:`; no checklist step names "an expression context that the unit does not define" (`env` in a composite `with:`), so the reader relies on the schema layer only.

## Artifact defects

| id | file:line | defect | evidence | proposed fix | kind |
|---|---|---|---|---|---|
| D-01 | skills/github-actions-quality-reference/triggers.md:163 | GHA-FLOW-38 cell (`HAS` closed type, `LACKS` `pull_request\.merged`) fires on the documented idiom "run on `closed`, skip every job with `github.event.action != 'closed'`" so a concurrency group cancels in-progress runs | llvm `premerge.yaml:16` (`- closed`) and `:32` (`github.event.action != 'closed'`); `ci-post-commit-analyzer.yml:19` both listed by the cell | `LACKS='pull_request\.merged\|action[[:space:]]*!=[[:space:]]*.closed'`; add the cancel-on-close idiom as an allowed reason | false-positive |
| D-02 | skills/github-actions-quality-reference/run-control.md:114 | GHA-FLOW-60 cell flags any `conclusion == 'failure'` without `cancelled`, including a positive list `success \|\| failure` that excludes cancelled on purpose | llvm `issue-write.yml:32` (`conclusion == 'success' \|\| ... == 'failure'`) | skip a hit whose expression also names `success`, or say a positive list is compliant | false-positive |
| D-03 | skills/github-actions-quality-reference/agents-in-workflows.md:74 | the GHA-AGENT-04 bare-`Bash` grep runs over every workflow, not only agent files; `(^\|[ "',=])Bash([ "',]\|$)` matches the word in a step `name:` | llvm `libcxx-pr-conformance-tests.yaml:314` `- name: Add Git Bash to the path` printed in a tree with no agent | scope the grep to `agent_files` and anchor to `allowedTools`/`tools:` keys | false-positive |
| D-04 | skills/github-actions-quality-reference/actions.md:83 | GHA-UNIT-12 regex `\./[A-Za-z]` cannot match `./.github/...` or `./.ci/...`, the commonest repo-local script path; false negative on a real hit. Also `chmod +x ./x` is not seen | otel `setup-go-tools/action.yml` runs `./.github/workflows/scripts/free-disk-space.sh` and `chmod +x ./.github/...`; cell printed 0 lines on otel | `\./[A-Za-z.]`; and state in the row whether a repo-local (unpublished) composite owes `action_path` (D-04b: no checklist step decides it) | false-positive (false negative) |
| D-05 | skills/github-actions-quality-reference/templates/actionlint.yaml:27 | the third-class example regex `input "[a-z_]+" is not defined ...` cannot match a hyphenated input (`client-id`), and the same stale table also prints a second message `missing input "app-id" which is required by action ...` that the example does not cover | polars `review-relay.yml:24,26` and otel use `actions/create-github-app-token@v3` with `client-id`; after the template two actionlint lines remain; `echo 'input "client-id" ...' \| grep -E 'input "[a-z_]+" ...'` prints 0 | change class to `[a-z_-]+`, add the `missing input` twin, name `create-github-app-token@v3 client-id` as the measured instance | fact |
| D-06 | skills/github-actions-quality-reference/templates/actionlint.yaml:7 | shim lists only `ubuntu-26.04` and `ubuntu-26.04-arm`; otel uses `windows-11-vs2026-arm` (7 jobs) which actionlint 1.7.12 rejects, and the template gives a literal reader no way to tell hosted from pool | otel gate residue: 7x `label "windows-11-vs2026-arm" is unknown` | add the label with a verified GHA-F entry, or say how to decide (UNVERIFIED: not confirmed as hosted) | fact |
| D-07 | skills/github-actions-quality-reference/run-control.md:73 | the GHA-FLOW-01/04 cells print an inventory the reader cannot judge before the required-context read (cell 3 comes after); 130 to 279 lines per tree, and the instruction "Each one listed must produce no required check" needs the settings call first; on arrow there are no required checks so the whole list is moot. `head -50` (ci-review step 4) truncates before the filter hits | per-tree line counts of `run-control-03.out`: arrow 130, langchain 95, llvm 279, otel 184, polars 97 | reorder: required contexts first, then print only files that produce one; print `no required status checks` when the ruleset and classic reads are both empty | procedure |
| D-08 | skills/github-actions-quality-reference/actions.md:116 | the block holds the scoped GHA-UNIT-23 cell (line 108) and an unscoped duplicate; the unscoped one reads every `**/*.sh` in the repo and labels the output "unit's own scripts" | otel: `testbed/runtests.sh:22`, `receiver/mongodbreceiver/testdata/.../setup_top_query.sh:14` printed; no action manifest there | delete the duplicate (and the duplicate drift-guard cell at 105/113) | false-positive |
| D-09 | skills/github-actions-quality-reference/agents-in-workflows.md:97 | blocks 02 to 05 call `agent_files` defined in block 01, standalone they fail with `agent_files: command not found`; and on a tree with no agent the cells print up to six `did not run: no agent file listed`, which the report format would force into `did not run:` although the correct entry is `not applicable` | 5 of 5 trees; stderr of `agents-in-workflows-02..05` | say "run 01 to 05 in one shell" at the top of the cells; print `n/a: no agent file` | procedure |
| D-10 | skills/github-actions-quality-reference/lint-stack.md:99 | GHA-GATE-08 measured list does not name `WARN ... impostor_commit: fast path impostor check failed for <action>: request error while accessing GitHub API`; Gate step 4b prints it as a "note" while an audit named in the line did not complete | langchain, 3 of 3 runs, valid token, rate limit healthy, action `astral-sh/setup-uv` | add the text to the measured table with a verdict (degradation or benign) and what the reader does | fact |
| D-11 | skills/github-actions-quality-reference/triggers.md:81 | GHA-SEC-08 cell greps only YAML for `author_association`; authorisation done inside an invoked script is invisible and the silence reads as a pass | arrow `comment_bot.yml:25` runs `archery trigger-bot`, `dev/archery/archery/bot.py:149-150` authorises by `author_association in {'OWNER','MEMBER','COLLABORATOR'}`: exactly the anti-pattern, 0 hits | extend the cell to scripts the workflow names, and require the report to list "authorisation in script: read by hand" under `did not run:` | missing-rule |
| D-12 | rules/github-actions-quality.md (Gate step 7) and skills/github-actions-quality-reference/checks/job_permissions.awk | 84 SHOULD lines (llvm), 59 (arrow), 58 (otel) under a `contents: read` root drown the 1 to 5 MUST lines; no summary count line | llvm: 1 MUST, 84 SHOULD | print the MUST lines first and a trailing `N SHOULD under a read root` count | severity |
| D-13 | skills/github-actions-quality-reference/checks/tag_release.awk:8 | `environment:` is counted as a credential even with `deployment: false` and no write scope, so a read-only audit workflow on the `release:` event gets the GHA-FLOW-62 line | llvm `release-asset-audit.yml:49` (`environment: ... deployment: false`, root `contents: read`) | ignore an environment block that sets `deployment: false`, or require a write scope too | false-positive |
| D-14 | skills/github-actions-quality-reference/checks/run_expr.awk | no class tag on a hit; 168 hits on five trees, 24 `matrix.*` in arrow, 48 in llvm, 35 in otel, 7 `secrets.*`; real SEC-01/02 findings were 4. The untrusted-input.md:58 cell leaves `matrix.` out on purpose, the check does not, so two cells disagree | `re-*.txt` counts: arrow 34, langchain 29, llvm 65, otel 38, polars 2 | prefix each hit with `[matrix]`, `[secret]`, `[input]`, `[steps]`, `[event]` and print `[input]`, `[event]` first | severity |
| D-15 | skills/github-actions-quality-reference/templates/zizmor.yaml:5 | the template's own comment text `--persona=auditor` matches the GHA-GATE-06 auditor cell (lint-stack.md:86) the moment the template is copied to `.github/zizmor.yml` | `.github/zizmor.yml:5` printed by the cell on all five trees after the copy | reword the comment ("the auditor persona") or exclude `zizmor.y*ml` from the cell | false-positive |
| D-16 | skills/github-actions-quality-reference/run-control.md:64 (GHA-FLOW-02, GHA-FLOW-01) | the row says "require only gate checks" (MUST) and `gate-job.yaml` treats `skipped` as pass; two of five large projects break the first and one defeats the second with a label: otel requires 11 work contexts directly, llvm requires two work jobs whose `needs: premerge-compute` makes a failed compute job read as success | otel ruleset contexts (`unittest`, `windows-unittest`, ...), llvm ruleset (`Build and Test Linux`, `Build and Test Windows`), `premerge.yaml:73,76` | keep MUST, add to the rationale the skipped-by-failed-`needs` hole and the label skip (see C-1, C-2) | missing-rule |

## Uncovered mechanisms

| id | mechanism | evidence | class or instance |
|---|---|---|---|
| C-1 | **Label-skippable gate.** A label on the PR flips an `if:` on the job every other job `needs`, or on the legs themselves; the gate counts `skipped` as pass, so a triage-level label bypasses all required CI. The rule's gate template and GHA-FLOW-01 bless `skipped` without saying the upstream skip must not be author- or label-controlled. Expensive legs "run only in the merge queue" (otel `Run Windows`, `Run Darwin`) are a reasonable form: the skipped leg is required, the queue run is the real check. | langchain `check_diffs.yml:46` (`!contains(github.event.pull_request.labels.*.name, 'ci-ignore')` on the root job; `ci_success` at 210 exits 1 only on failure or cancelled); otel `build-and-test-arm.yml:26`, `build-and-test-windows.yml:154` (`contains(... 'Run Windows') \|\| github.event_name == 'merge_group'`) | **new failure class** (adjacent to GHA-FLOW-01 and GHA-SEC-04; candidate MUST for a gate whose root job is label-skippable, SHOULD with a merge-queue run as the compensating control) |
| C-2 | **Required work job skipped by a failed `needs`.** Ruleset requires a work job by name; its `needs:` compute job fails, the job is skipped, GitHub reports the required context as success. | llvm `premerge.yaml:73` (`needs: premerge-compute`, `if: ... projects_to_build != ''`), ruleset contexts `Build and Test Linux/Windows` | instance of GHA-FLOW-02 (rationale), with a new reason line |
| C-3 | **Approve-by-comment binds to the head at script time.** The handler reads `headRefOid` after the comment, then polls up to ~2 minutes for runs awaiting approval and approves them; a push after the maintainer's review and before the poll gets approved unreviewed. | otel `approve-workflows.sh:38,44-62` (`HEAD_SHA=$(gh pr view ... headRefOid)`; backoff loop 5 to 60 s) | **new failure class** (TOCTOU between review and approval; sits between GHA-SEC-08 and GHA-SEC-05); candidate SHOULD: carry the reviewed SHA in the command (`/workflow-approve <sha>`) or compare with the comment time |
| C-4 | **Authorisation by organisation team membership.** `gh api orgs/<org>/teams/<team>/memberships/<login>` as the live check, rather than `collaborators/<login>/permission`. Live, server-side, and arguably stronger for a triager role that has no `write`. GHA-SEC-08 names only the permission API, so a literal reviewer calls it a MUST finding. | otel `approve-workflows.sh:18-31`; the workflow also uses an App token with `permission-members: read` | severity / wording of GHA-SEC-08 (existing ID); instance of "reasonable good project breaks the row" |
| C-5 | **PR `closed` no-op run to cancel in-flight runs.** The workflow lists `closed` in `pull_request.types`, skips every job when `action == 'closed'`, and relies on the concurrency group to cancel the old run. | llvm `premerge.yaml:9-16,31`, `ci-post-commit-analyzer.yml:19` | instance of GHA-FLOW-08/38 (a positive pattern; the FLOW-38 cell misfires on it, D-01) |
| C-6 | **Build-to-publish integrity by job output.** The build job prints `sha256sum` of `dist/` as a job output, the publish job re-hashes the downloaded artifact and fails on mismatch before `pypa/gh-action-pypi-publish`. | langchain `_release.yml:164,633-645` (`Verify dist checksums`, `needs.build.outputs.dist-sha256sums`) | not covered by GHA-CACHE (artifact poisoning between jobs); candidate CONSIDER under GHA-CACHE-05 or GHA-FLOW-5x; new class "artifact integrity between build and credential job" |
| C-7 | **`!cancelled() && !failure()` on a publish job.** Passes when a `needs` job is skipped (e.g. `build`), then fails late at the download. Rule 13 names `!cancelled()` for work jobs and `always()` for gates; nothing names `!failure()` on a credential job. | langchain `_release.yml:915` | instance of GHA-FLOW-06 (status function on a credential job after skippable needs) |
| C-8 | **Composite input pinned through an invalid `env:` key.** Top-level `env:` in `action.yml` is ignored by GitHub, `${{ env.X }}` in a `with:` is empty: the version pin silently falls back to the action default. | langchain `uv_setup/action.yml:23-24,32` | instance of GHA-GATE-15 (schema layer catches it); no GHA-UNIT row says "env is not an action.yml key" |
| C-9 | **Local action under `.github/workflows/<dir>/`** that the Gate's `.github/workflows/*.yml` glob does not list but `**/action.yml` does; zizmor and the schema layer reach it. | llvm 5 manifests under `.github/workflows/` (`unprivileged-download-artifact`, `upload-release-artifact`, ...), one with a `desciption` typo | instance of the existing scope rule; the schema layer caught it, the awk checks (`job_*`) do not read it: worth a one-line note |
| C-10 | **Dynamic project list instead of path filters.** A compute job maps changed files to a project list; the required work job gates on `projects_to_build != ''`; no event-level `paths:` exists, so FLOW-04 cannot fire. | llvm `premerge.yaml:73-79` | instance of GHA-FLOW-04's intent (the compliant form); worth citing as the positive example next to the gate; subject to C-2 |

## What held

- Rule Gate fence: runs as written on all five trees in about 6 seconds each (online zizmor included), no syntax error, exit codes judged by output as the rule says; `xargs` 123 behaviour exactly as documented.
- Schema layer (GATE-15) found three real manifest defects no other tool saw: `env:` top-level (langchain), `desciption` typo (llvm), missing `description` (arrow). The builtin-copy note printed correctly each time.
- `job_permissions.awk` MUST/SHOULD split matched the manual read on every MUST (langchain 5, llvm 1, polars 44, arrow 3): no false MUST.
- `tag_release.awk` caught the real unprotected release (llvm `release-tasks.yml`) and printed the right two reasons.
- `run_expr.awk` and zizmor `template-injection` agreed on the real collaborator-class injections (langchain 2, llvm 1).
- Template shim: `$/` and `ubuntu-26.04` entries removed 124 of llvm's 307 and 78 of otel's 88 actionlint messages; the staleness class is real and the template's text applies.
- Fail-closed `did not run:` text on every cell that needs an input (`BAD_SHA`, `BASE`, `C`, `WF_FILE`, `AGENT_FILE`, `AGENT_HAS`) and on the 403 GET (`code-scanning/default-setup`): no silent pass.
- GHA-FLOW-08 prose predicted langchain's push-cancel defect; GHA-SEC-05 "metadata-only" carve-out matched the eight `pull_request_target` files of llvm and three of langchain; GHA-PIN-07 "silence is the finding" was right for llvm.
- ci-review procedure: scope split, generator scan (0 false hits, the `FNR <= 5` comment-line guard worked on five trees), refute step and the three-line report all executable literally; claim scan printed nothing.
