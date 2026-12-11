---
title: Held-out validation round 1, GitHub monorepos and large projects
round: 1
slice: gh-monorepo
repos:
  - denoland/deno @ cce553420133a4c6369cf56a3105df85cf0746a8
  - vercel/next.js @ 945610ca12339ef2c8deac06e16cba6d188b77a7
  - home-assistant/core @ 8f3cfb1422b40147139baffdb5ae41db6d036ac8
  - astral-sh/uv @ ff3415a0f5a1b04046e63c89fa48f00a0871dbee
  - cloudflare/workers-sdk @ f851f31957828a6ff025064db9f1ed635e70eade
date: 2026-12-11
---

# Held-out round 1: gh-monorepo

Deliverable is defects in the shipped CI artifacts, not in the repositories. Tools: actionlint 1.7.12, zizmor 1.33.1 (online, `GH_TOKEN` from `gh auth token`), shellcheck 0.11.0 and check-jsonschema from `~/.cache/research-lang/ci-tools/venv`. `act` and `octoscan` are not installed (not installed, not tried).

Incident to disclose: the block `releases.md:150` mixes a "wrong" example with commands. Running every `sh` block literally, as the task required, executed `git tag -f v0 && git push --force origin v0` in all five clones. Every push was rejected (`Permission to vercel/next.js.git denied`, `Could not read from remote repository`); nothing changed upstream. The local `v0` tags were deleted. `gh release create "$TAG"` ran with an empty `$TAG` and failed with `tag required`. See artifact defect A01.

## Repositories

| Repo | Why it fits | CI shape | Not in exemplar files or fleet |
|---|---|---|---|
| denoland/deno | monorepo, generated workflows, tag-push release, dynamic skip outputs | 22 workflows, `ci.generated.yml` rendered from `ci.ts` (36 jobs, 7,500 lines), `ci-status` gate, `push: tags: '*'`, `actions/cache` rolling keys | yes |
| vercel/next.js | monorepo, dynamic matrices, `pull_request_target`, tag-push deploy | 31 workflows, `build_and_deploy.yml` with `tags: v*`, `secrets: inherit` (44 zizmor hits), `background:` and `wait:` step keys, 10 local actions | yes |
| home-assistant/core | huge repo, `$/` self-repository syntax, `actions.lock` (Tier L), gh-aw agent workflows | 25 workflows incl. 3 gh-aw `.md` sources plus `.lock.yml`, `workflow_run` trigger workflow, `ubuntu-26.04` | yes |
| astral-sh/uv | monorepo, cargo-dist generated release, path filters through a changes job, merge-queue era workflows | 49 workflows, 151 job-level permission gaps under a root `contents: read`, custom STS token broker, third-party runners (depot, namespace, codspeed) | yes (setup-uv is in the exemplar file, uv is not) |
| cloudflare/workers-sdk | pnpm monorepo, changesets, agent workflows, merge_group | 32 workflows, 4 local actions, `bonk` agent via `ask-bonk`, root `id-token: write` in `changesets.yml` | yes |

Greps over `github-exemplars.md`, `gitlab-exemplars.md` and the (nonexistent) `heldout-r*-*.md` found none of the five. No fleet repo (`ocx-sh/*`, `grimoire-rs/*`) is among them. Clones lived in `~/.cache/research-lang/exemplars/ci/heldout-r1/gh-monorepo/` and are deleted.

## Runs

### Gate block (rule `github-actions-quality.md:37-46`), run as written

`CHECKS` set to the absolute checks path, `GH_TOKEN` set, repo root cwd, steps 1 to 8 copied.

| Repo | 1 shellcheck | 2 actionlint (findings) | 3 zizmor | 4 degraded grep | 5 schema | 6 action greps | 7 job_permissions.awk | 8 agent_prompt.awk |
|---|---|---|---|---|---|---|---|---|
| deno | ok 0.11.0 | 136 (135 shellcheck, 1 runner-label) | exit 14; 647 findings, 53 high | no hit (grep rc 1) | traceback, schema file missing | 1 hit (node20) | 49 lines | silent |
| next.js | ok | 67 (52 shellcheck, 7 syntax-check, 6 runner-label, 2 expression) | exit 14; 377, 32 high | no hit | traceback | 3 hits (node20) | 33 | silent |
| core | ok | 138 (49 shellcheck, 40 runner-label, 26 action, 8 syntax-check, 6 permissions, 6 expression, 2 workflow-call, 1 if-cond) | exit 14; 96, 1 high | no hit | traceback | no hit | 9 | silent |
| uv | ok | 381 (209 shellcheck, 64 action, 55 runner-label, 39 workflow-call, 8 expression, 6 syntax-check) | exit 14; 167, 3 high | no hit | traceback | no hit | 157 | silent |
| workers-sdk | ok | 9 (6 shellcheck, 2 syntax-check, 1 action) | exit 14; 257, 22 high | no hit | traceback | no hit | 32 | silent |

Verdicts:

- Step 1: passes when shellcheck is on `PATH`. Without it (my first re-run of actionlint for three repos lacked the venv `PATH`) actionlint dropped from 136 to 1 finding on deno with no message: GHA-GATE-04 is real and was observed.
- Step 2: TRUE findings for shellcheck output. The `runner-label` and `action`/`workflow-call` findings are stale-linter noise. I copied `templates/actionlint.yaml` to `.github/actionlint.yaml` and re-ran. core 138 to 7, uv 381 to 63, next.js 15 to 14, workers-sdk 3 to 2, deno 1 to 1. The `$/`, `queue`, `cache-mode` and `copilot-requests` entries worked as designed. The residue is listed under A05, A06 and A07.
- Step 3: findings are real; exit 14 reads correctly (high present). `zizmor.err` held only `INFO` and `WARN` progress, step 4 stayed silent on all five. zizmor's own `WARN` on deno `couldn't parse expression ... ''ci-test-flaky''` (generated YAML with doubled quotes) is a parser gap, not degradation, and step 4 correctly ignores it.
- Step 5: cannot run as written on all four trees with an `action.yml` (deno 1, next.js 10, core, uv, workers-sdk 4): `FileNotFoundError: .github/schemas/github-action.json`, exit 123. See A03.
- Step 6: TRUE findings, rule 20 (node20): `deno .github/mtime_cache/action.yml:10`, `next.js .github/actions/{needs-triage,next-integration-stat,sccache}`. Printed `10:  using: node20` without a file name on deno (single file, `grep -n` omits the name). See A02. Exit code is inverted: `xargs` returns 0 with a hit and 123 when clean.
- Step 7: see A04. 270 hits over four repos; 227 sit in files whose root block is `contents: read` or similar, 15 in files with root `permissions: {}`.
- Step 8: silent on all five, but workers-sdk `bonk.yml` is a real agent job (`ask-bonk/ask-bonk/github`) with a comment body in its prompt. The script and the `AGENT_ACTIONS` list never recognise it. See A08.

### Reference-skill verification cells and `sh` blocks

All 54 blocks of the 12 depth files were extracted by script and run once per repo (`CHECKS` set, `CHECKS=` lines dropped, `AGENT_ACTIONS` and `REPO` set for the blocks that need them). Output lines per block, deno / next.js / core / uv / workers-sdk, exit codes in the artifacts reading `xargs` 123 = last grep empty:

| Block (fence line) | Rows | Lines (d/n/c/u/w) | Verdict |
|---|---|---|---|
| actions.md:34, expressions-and-yaml.md:45, lint-stack.md:39, releases.md:36, reusable-workflows.md:30, run-control.md:44, supply-chain.md:40 | canaries | 0/0/0/0/0 | held: no file list was empty |
| actions.md:48 | UNIT-03/05/13 | 1/2/8/6/0 | UNIT-03 hits are `required: true` reading seeds; UNIT-05 and 13 silent. held |
| actions.md:70 | UNIT-09..12 | 575/334/0 (timed out at 200 s)/1112/64 | `core` timed out: the block runs the wrong-form `actionlint` walk. See A10 |
| agents-in-workflows.md:55, 82 | AGENT-01..09 | 218-438 / 118-354 | every output line is a comment line or a `permissions:`/`id-token` line; reading cell unusable, A09 |
| lint-stack.md:105 | GATE-08..15 | 29-45 | unset `$GATE_LOG` gives `grep: : No such file`, A11 |
| lint-stack.md:158 | FLOW-54..56 | deno 47 / 3 / 4 / 4 / 1 | FP on deno and next.js, TRUE on uv, A12 |
| supply-chain.md:58 | PIN-01..05 | 363/19/138/17/36 | PIN-01 in Tier S: TRUE for deno (362 SHA pins without a version comment), workers-sdk (`# v6`, `# main`); core is Tier L and the block says so only in its header. PIN-05 matched a committed `dist/index.js` bundle (next.js `.github/actions/needs-triage/dist`). FP, A13 |
| supply-chain.md:104 | PIN-09..12 | 13,485 / 52,170 / 14,127 / 15,053 / 4,574 | with `$BAD_SHA` unset the PIN-12 `git log -S` prints the whole history. A14 |
| tokens-and-oidc.md:46 | SEC-09 | 34/82/44/102/74 | per-file counts, readable; TRUE: deno, next.js and uv checkouts lack `persist-credentials: false` in many files. held |
| tokens-and-oidc.md:64 | TOK-01..03 | 185/295/50/349/200 | TOK-01 hits discussed in A04 |
| tokens-and-oidc.md:99 | TOK-04 | 76/49/153/156/108 | reading seeds, no TRUE/FP split possible without a read |
| tokens-and-oidc.md:111 | TOK-05/06 | 4/22/9/12/6 | `gh api` environments: uv `automations`, `copilot` with null policy; TRUE (the `ai-policy.yml` job federates with `id-token: write` and no `environment:`). held |
| tokens-and-oidc.md:130 | TOK-07 | 0/0/0/14/0 | uv hits are a custom action's `with: permissions: \|` input (`pull_requests: write`), not a workflow scope. FP, A15 |
| untrusted-input.md:52 | SEC-01/02 | 187/433/1134/941/160 | precision low, A16 |
| untrusted-input.md:70, 81 | SEC-03/04 | 62/50/63/115/26, 0/0/0/0/1 | SEC-04 hit `github.actor == 'dependabot[bot]'` in workers-sdk `miniflare-dependabot-versioning-prs.yml:19`: TRUE (also zizmor `bot-conditions`) |
| triggers.md:50, 92, 140 | SEC-05..08, FLOW-29..39 | 915/147/266/600/120; 3-33; 91-897 | readable only after the file-gate hits; `gh api` rows 404/403 without admin, expected |
| cache-and-artifacts.md:42, 70 | CACHE-01..06 | 99/116/29/157/25; 268/59/124/205/27 | CACHE-04 FP on rolling caches, A17 |
| run-control.md:63 | FLOW-01..07 | 319/108/251/194/151 | `gh api` rows 403 (admin); the "no gate" list names non-PR workflows, reading step |
| run-control.md:102 | FLOW-60 | 0/4/7/0/0 | next.js `retry_test.yml`: reaction to `failure` only. Arguable FP, A18 |
| run-control.md:116, 153, 181 | FLOW-08..16, 57..59 | 6-68; 133-343; 51-281 | reading seeds; FLOW-09 TRUE on next.js (`cancel-in-progress: true` in `build_and_deploy.yml:23`, a workflow holding a deploy job) |
| expressions-and-yaml.md:62 | FLOW-18..22, 41 | 0/7/55/68/1 | FLOW-19 misses the real `if: >` + `${{ }}` case in core, A19 |
| expressions-and-yaml.md:88 | FLOW-23..26 | 0/0/25/1/6 | FLOW-26 glob matches product code (`homeassistant/**/*.py` 25 lines). FP, A20 |
| expressions-and-yaml.md:106 | FLOW-27, 40 | 0/7/38/109/1 | shim entries and `$/`, `queue`, `cache-mode` uses listed; held |
| lint-stack.md:179 | GATE-12/16 | 0 | held |
| lint-stack.md:138 | GATE-12 | 0-6 | `gh api repos/$REPO/...`: `$REPO` never defined, 404 (A11); with `REPO` set, 403 on all five (not admin) |
| lint-stack.md:198, 211, 235 | GATE wrong/right pairs | | "wrong" forms run as part of the block: `actionlint $(find ...) action.yml`, offline `zizmor .`. A01 |
| lint-stack.md:244 | act | | `act` not installed; `mkdir -p "$TMPDIR/empty-gh"` with `TMPDIR` unset tried `/empty-gh`, permission denied. A21 |
| releases.md:51, 72, 88 | UNIT-16..22 | 14-20; 27-103; 0-2 | `gh api` 404 on `$REPO`; UNIT-16 callers listed; UNIT-18 uv `release-prepare.yml:115 git push --force` TRUE reading seed |
| releases.md:150 | UNIT-19, 22 | | A01 |
| reusable-workflows.md:42, 57 | UNIT-02/04/06 | 0; 0/6/1/43/0 | reading seeds |
| agents-in-workflows.md:105, 122 | AGENT-10..14 | 0 or 123/13 | `octoscan` not installed: `did not run`. AGENT-13 grep hit core `check-requirements.md:27 min-integrity: unapproved`: TRUE reading seed |

### Checks scripts

- `selftest.sh`: `selftest ok: 11 checks` under gawk, mawk and busybox awk (`AWK='busybox awk' SH='busybox sh'`). held.
- `job_permissions.awk`: see step 7 and A04.
- `agent_prompt.awk`: silent on all five; false negative on `bonk.yml`, A08.
- `tag_release.awk`: deno `ci.generated.yml: no ancestry` and `no full fetch`; next.js `build_and_deploy.yml: no ancestry`, `no full fetch`. Both TRUE (both trigger on `push: tags` and publish from them). held.
- `local_actions.sh`: exit 0, silent on all five. held.
- `docker_final_stage.sh`, `composite_outputs.awk`, `composite_prepost.awk`, `copilot_setup.awk`: no input or silent. held (no Docker action, no `copilot-setup-steps.yml`, no composite `pre:`/`post:` in the five).
- Installing the reference skill in the repository (the path the rule names as default, `.claude/skills/...`) puts `checks/fixtures/docker_final_stage/{bad,good}/action.yml` into the `**/action.yml` file lists of gate steps 5 and 6. See A22.

### ci-review, run literally on core and deno

Reference skills found via an absolute path (the catalog checkout lies outside the repository, as the skill allows). `SCRATCH` set, `env.sh` used.

**Scope (step 1).** `git diff --name-only --merge-base origin/HEAD` printed nothing in both shallow clones (`origin/HEAD` resolves to `canary` or `main`, diff is empty), so the skill's "clean clone on the trunk: every CI file" branch applied: core 41 GitHub files, deno 22 workflows plus 1 action. Generator scan: core 3 gh-aw `.lock.yml` (line 3 marker, sources `.github/workflows/*.md`); deno 11 `.generated.yml` with `# GENERATED BY ./ci.ts -- DO NOT DIRECTLY EDIT` on line 1, sources `*.ts`. Both routed to the source per GHA-FLOW-56.

**Gates (step 2).** As in the table above. `ran:` actionlint 1.7.12, shellcheck 0.11.0, zizmor 1.33.1 pedantic online=yes; `did not run:` check-jsonschema layer (vendored schema absent), settings rows needing admin (403).

**Checks (step 3).** selftest ok; `job_permissions`, `tag_release`, `local_actions`, `agent_prompt` as above.

**core findings (abridged report)**

| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
|---|---|---|---|---|---|---|
| 1 | MUST | GHA-FLOW-19 | `.github/workflows/check-requirements.lock.yml:87` | `if: >` plus `${{ ... }}` leaves a trailing newline; the `activation` condition is a string that is always true, so the `workflow_run` fork guard never runs | tool: actionlint `if-cond` "always evaluated to true because extra characters are around ${{ }}"; zizmor `unsound-condition` (the one high finding) | fix in the gh-aw source `check-requirements.md` or upgrade gh-aw, never the lock file (GHA-FLOW-56) |
| 2 | MUST | GHA-TOK-01 (row 5) | `builder.yml:278`, `wheels.yml:26,103,154`, `e2e-tests.yml:37`, `translations.yml:19` | none: root is `permissions: {}`, so the missing job block inherits no scope | check: `job_permissions.awk` 9 hits | degrade to SHOULD when root is `{}` (A04) |
| 3 | SHOULD | GHA-PIN-03 | `ci.yaml`, 57 tag-pinned `uses:` | Tier L: `actions.lock` holds the tags | read: `.github/workflows/actions.lock` | none; the supply-chain block says "Tier S" and the review must read the tier |
| 4 | MUST (PLAUSIBLE) | GHA-AGENT-13 | `check-requirements.md:27` | `min-integrity: unapproved` lets unapproved content reach an agent | grep: AGENT-13 line | needs a dated reason adjacent; guard (role and fork validation in the lock `if:`) is the broken one of finding 1, so keep |
| 5 | SHOULD | GHA-GATE-03 | no `.github/actionlint.yaml` | a stock gate fails 138 times (40 runner-label for `ubuntu-26.04`, `$/`, `queue`, `cache-mode`) | tool | add the template shim, plus entries for `job.workflow_ref`, `job.workflow_sha` (A06) |

`ran:` actionlint 1.7.12, shellcheck 0.11.0, zizmor 1.33.1 pedantic online=yes, selftest 11 checks. `did not run:` settings (admin 403), GHA-AGENT-14 (octoscan absent), schema layer. `green does not cover:` GHA-FLOW-06, GHA-FLOW-12, GHA-SEC-05, GHA-SEC-06 (from `references/github.md`). Verdict: block.

**deno findings (abridged report)**

| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
|---|---|---|---|---|---|---|
| 1 | MUST | GHA-PIN-02 | `ci.generated.yml` (362 uses) | 40-hex SHA with no `# vX.Y.Z` comment: a bump cannot be reviewed | tool: zizmor `ref-version-mismatch` 362; grep PIN-01 363 lines | emit the comment in `ci.ts`, not the output |
| 2 | MUST | GHA-FLOW-50 | `ci.generated.yml:8-9` (`tags: '*'`) | any tag push runs the build and publish jobs without an ancestry check on a full clone | check: `tag_release.awk` `no ancestry`, `no full fetch` | add a verify job in `ci.ts` |
| 3 | MUST | GHA-SEC-09 | `ci.generated.yml` | checkouts keep the token (zizmor `artipacked` 48) | tool | `persist-credentials: false` in `ci.ts` |
| 4 | MUST | GHA-TOK-01 | 49 jobs | root `permissions:` is not `{}`; jobs without blocks inherit it | check | see A04 |
| 5 | SHOULD | GHA-CACHE-04 | `ci.generated.yml:279,418,429,645,656,1333` | sha-keyed `actions/cache/save` | grep | refuted for the rolling-cache pattern, see A17: the key has `restore-keys`, the save runs only on `main` |
| 6 | MUST | GHA-UNIT-14/GATE-10 | `.github/mtime_cache/action.yml:10` | `using: node20` is retired | grep gate step 6 | `node24` |
| 7 | SHOULD | GHA-FLOW-54 | `*.generated.yml` | refuted: the drift guard lives in `tools/lint.js:525-547`, not in a workflow file; the FLOW-54 grep scopes `.github/workflows/*` only | read | see A12 |

`green does not cover:` as above. Verdict: block.

Skill steps that dead-ended or cost time: step 2.1 (the fence's step 5 raises a traceback when the repository vendors no schema and the skill has no sentence for "fence step cannot run on a repository under review"); step 3 "Run only the checks the files in scope need" does not name the `SEC-01` greps of the depth files, so the largest false-positive source (A16) sits outside the skill's path; step 7 claim scan has no counterpart for the `did not run:` lines being empty.

### github-action-author checklist, run on one unit

Unit: `cloudflare/workers-sdk/.github/actions/install-python-uv/action.yml` (a composite action, 8 lines).

| Checklist step | Result |
|---|---|
| 1 pick the kind: composite, no `post`, Linux only, single job | pass |
| 2 contract: top-level `description` missing | fail: actionlint `description is required in metadata of "Install Python uv" action` [action]; GHA schema requires it |
| 2 inputs: none, `enable-cache: false` hard-coded | pass |
| 3 pin: `astral-sh/setup-uv@d0cc045... # v6` | fail GHA-PIN-02: comment is a floating major, not the exact release tag (zizmor `ref-version-mismatch`, 33 in this repo) |
| 4 self-test | fail: no test caller in the repository |
| 5 gate | actionlint finding above, zizmor `unpinned-uses` none |
| 6 release | n/a (internal unit, no release) |

No step dead-ended. The template-driven path (`templates/composite/action.yml`) would have supplied `description`.

## Artifact defects

| id | file:line in the shipped artifact | defect | evidence | proposed fix | kind |
|---|---|---|---|---|---|
| A01 | `skills/github-actions-quality-reference/releases.md:150-157` (also `lint-stack.md:198, 211, 235, 244`) | verification fences hold "wrong" examples next to the checks; the releases block contains `gh release create "$TAG"`, `git tag -f v0 && git push --force origin v0`; a literal reader who runs "every sh block" force-pushes and creates releases | I ran it: `git push --force origin v0` was attempted against five public repos and denied only by lack of permission | put every "wrong" and "right" illustration in a ```text fence or a fence marked `sh illustration`; keep only side-effect-free verification in ```sh; add "verification blocks are read-only" to the file header | procedure |
| A02 | `rules/github-actions-quality.md:43` | gate step 6 uses `grep -n` without `-H`; with one action file the hit has no file name (`10:  using: node20`) | deno has one `action.yml`; output line 10 alone. Every other block uses `-H` | add `-H` | cannot-run (output unreadable) |
| A03 | `rules/github-actions-quality.md:42` and `:46` | gate step 5 crashes with a traceback and exit 123 when `.github/schemas/github-action.json` is absent; the rule says "applies when the repository has an `action.yml`" and mentions vendoring but gives no command to vendor it and no `did not run:` instruction for a repository that lacks it | all four trees with an action: `FileNotFoundError: .../.github/schemas/github-action.json` | guard the step (`test -f .github/schemas/github-action.json \|\| echo "did not run: schema layer, no vendored schema"`) and name where `lint-stack.md` says how to vendor and record the hash | procedure |
| A04 | `rules/github-actions-quality.md:44` (row 5, line 70) and `tokens-and-oidc.md` GHA-TOK-01 | MUST "a block on every job" blocks projects whose root block already limits the token: of 270 hits on four repos, 227 sit under a root `contents: read` and 15 under root `permissions: {}` (core 9 of 9, a job with no block under root `{}` inherits no scope). The row's own rationale ("a job with no block inherits the repository default") is wrong whenever the workflow has a root block: a job inherits the workflow-level permissions | counts from `job_permissions.awk` joined to each file's root `permissions:`; core 9/9 under `{}`, workers-sdk 31/32 and uv 151/157 under a read root | state the inheritance correctly; keep MUST for roots broader than `contents: read` or absent (deno: 13 job hits in files with no root block), SHOULD where the root is `{}` or read-only. The awk script can skip a file whose root is `{}` | severity |
| A05 | `skills/github-actions-quality-reference/templates/actionlint.yaml` (labels block) and `lint-stack.md` GHA-GATE-03 (line 54) | the shim and the row cover only newer GitHub-hosted labels; custom larger-runner and third-party runner labels (`ubuntu-latest-16-core-oss`, `ubuntu-24.04-xl`, `depot-ubuntu-24.04-16`, `namespace-profile-macos-15`, `codspeed-macro-...`) make gate step 2 fail with `runner-label` and the artifacts give no instruction; the row also says never delete a label to silence | next.js 6, deno 1, uv 55 runner-label findings remain after the shim | add: larger-runner and third-party labels belong under `self-hosted-runner.labels` with a comment naming the provider; extend the GATE-03 reading to say they are not staleness but configuration | procedure |
| A06 | `templates/actionlint.yaml` (ignore list), `references/facts.md` | stale-linter messages not in the shim or facts: `property "workflow_ref" is not defined in object type` and `"workflow_sha"` (job context, 6 hits in core's gh-aw lock files); top-level workflow `description:` (`unexpected key "description" for "workflow" section`, workers-sdk `test-and-check-other-node.yml:2`, GitHub runs it: 5 of 6 recent runs ok/green) | core 7 residue findings; workers-sdk 2 | add the two job-context properties and the workflow `description` key as dated shim entries with a fact row each, or state that they are unverified | fact |
| A07 | `templates/actionlint.yaml` last comment, `lint-stack.md:54` | the "own entry per workflow for `background`/`wait`" instruction has no regex for what actionlint prints: a `wait:`-only step reports `step must run script with "run" section or run action with "uses" section`, a `background:` step reports `unexpected key "background" for step to ...` | next.js `build_reusable.yml:231,347,460,481,506,532` (6 findings, none matched by any template entry) | give both literal messages in the template comment | procedure |
| A08 | `agents-in-workflows.md:40` (`AGENT_ACTIONS`), `checks/agent_prompt.awk` | the agent-action list covers six actions only, so rules AGENT-01 to AGENT-11 and gate step 8 are silent on opencode-based agents (`ask-bonk/ask-bonk/github`), `gh-aw` lock files, Copilot and others. Also `agent_prompt.awk` sees only `github.event.*` in the prompt, not event text laundered through a step output | workers-sdk `bonk.yml:44-77`: the prompt is built in a prior step from `${{ github.event.comment.body }}` through `$GITHUB_OUTPUT`, passed as `prompt: ${{ steps.prompt.outputs.value }}`, with `permissions: write`, `contents: write`, `id-token: write`, `opencode_version: "latest"`; step 8 prints nothing | detect an agent step by the `prompt:`, `claude_args`, `model:` input names as well; flag a `prompt:` fed from `steps.*.outputs` when an earlier step in the job reads event text; document the list as an alternation to extend per repo with the exact way to find unknown agents (`grep -n 'prompt:'`) | missing-rule |
| A09 | `agents-in-workflows.md:55-81` (GHA-AGENT-05 `id-token` + comment lines grep) | the grep prints every comment line of every workflow (`^[[:space:]]*#`) to pair `id-token: write` with a reason comment; output is 218 to 438 lines per repo with no way to see a hit without reading it all | deno 218, next.js 577, core 438, uv 544, workers-sdk 386 lines | replace with a small awk that prints an `id-token: write` line only when no `#` line sits within 2 lines before or after | false-positive |
| A10 | `actions.md:70` block | block timed out at 200 s on core (exit 124), cause not isolated (the block mixes `gh api` and repo-wide greps) | core rc 124 | split the `gh api` rows into their own `settings` block, label each block read-only/settings | procedure |
| A11 | `lint-stack.md:105-125` (`$GATE_LOG`), `lint-stack.md:140` (`$REPO`), `releases.md:62` (`$REPO`, `$TAG`), `triggers.md:104` (`$WF_FILE`) | variables are used but not defined next to the block; `$REPO` is also written `{owner}/{repo}` elsewhere (`triggers.md:104`, `gh` resolves it itself) so two conventions coexist | `grep: : No such file` for GATE_LOG; `gh: Not Found (HTTP 404)` for `repos//code-scanning` | one convention: `{owner}/{repo}` in every `gh api`, and a one-line `GATE_LOG=...` in the GATE-11 block | cannot-run |
| A12 | `lint-stack.md:164-166` (GHA-FLOW-54, FLOW-55 greps) | FLOW-55 `git ls-files \| xargs grep` has no pathspec, so `allow-dirty` matches CLI flags of the product: deno 25 lines (`pack --allow-dirty` in tests), next.js 2. FLOW-54 scopes the drift guard to `.github/workflows/*`, so a guard in the repository's own lint tool is reported absent: deno `tools/lint.js:525-547` regenerates and compares. The one TRUE FLOW-55 hit, uv `dist-workspace.toml:7: allow-dirty = ["ci"]` (cargo-dist), is lost in the noise | counts above; uv hit was the only correct one | restrict FLOW-55 to `.github/**`, generator config files (`dist-workspace.toml`, `*.copier-answers*`, `.mirrorrc*`) and the known keys per generator; FLOW-54 reading step: "search the lint task for the generated file's name before reporting no guard" | false-positive |
| A13 | `supply-chain.md:58-80` (PIN-05 file selection `:(glob)**/.github/**`) | pattern runs over committed `dist/` bundles of local actions; minified JS contains `@latest`, `\| sh` | next.js `.github/actions/needs-triage/dist/index.js:1` (a 1-line, 300 KB hit) | exclude `**/dist/**` as the PIN-01 grep already excludes fixtures and node_modules | false-positive |
| A14 | `supply-chain.md:104-115` (PIN-12) | with `$BAD_SHA` unset the command is `git log -S ""` and prints the entire history, so "prints nothing" fails and a reader sees thousands of lines | next.js 52,170 lines | start with `: "${BAD_SHA:?set the compromised SHA}"` | cannot-run |
| A15 | `tokens-and-oidc.md:131-132` (TOK-07 grep) | matches any indented `word_word: read\|write\|none` line, including a third-party action's `with: permissions: \|` multi-line input | uv `ai-policy.yml:51-52`, `check-crates-policies.yml:46`, `fix-bug.yml:621` (`pull_requests: write` in the `astral-sh/github-actions/simple-token-service` input) | restrict to lines under a `permissions:` key whose parent is a job or the root (awk, like `job_permissions.awk`), or add "a hit under `with:` is not a workflow scope" to the reading | false-positive |
| A16 | `untrusted-input.md:52-60` (GHA-SEC-01 grep) | the "reading grep" matches every `${{ inputs.* \| matrix.* \| env.* \| steps.*.outputs }}` anywhere, including the compliant `env:` mapping the rule prescribes. Of 433 next.js hits 329 are YAML key lines, 39 are inside `run:` bodies; core 1,134 hits and 0 inside `run:` | my `run:`-body scan (python) over the five trees: deno 52 run-body hits, 0 attacker or collaborator class; next.js 39, 1 (`github.ref_name` in a scheduled workflow); core 0; uv 13, 0; workers-sdk 14, 0 | ship `checks/run_expr.awk` that prints only `${{ }}` inside `run:` bodies and `script:`-like inputs (an awk that tracks the block indent); keep the grep as the canary only | false-positive |
| A17 | `cache-and-artifacts.md` GHA-CACHE-04 (line 66) and block `:70` | the rule bans `github.sha` in any dependency or toolchain key; the documented rolling-cache pattern (unique `key` saved only on the default branch, restored through `restore-keys` prefix) is what Rust projects with growing `target/` use and fits the stated rationale for no hit. SHOULD severity is right, but the row names no exception and the grep flags it | deno `ci.generated.yml:279`: `key: '128-cargo-home-linux-x86_64-bench-${{ github.sha }}'`, `if: ... github.ref == 'refs/heads/main'`, matching `restore-keys: 128-cargo-home-linux-x86_64-bench-` on line 95 | add the exception: a save-only step on the default branch with a `restore-keys` prefix and no lockfile hash is allowed, with the retention caveat | severity |
| A18 | `run-control.md:102` (FLOW-60), rule row 15 | "anything that reacts to a broken run treats `cancelled` as broken" would make a retry workflow rerun a run a human cancelled; next.js's `retry_test.yml` and `retry_deploy_test.yml` retry only `conclusion == 'failure'` on purpose | next.js `retry_test.yml:24,90`, `retry_deploy_test.yml:25,49` flagged | split: alerting treats `cancelled` as broken, auto-retry does not; say which | severity |
| A19 | `expressions-and-yaml.md:56` (GHA-FLOW-19 text) and block `:62` | the text bans `${{ }}` inside `if: \|` but a folded `if: >` produces the same trailing newline; the verification grep (`if: *!`, `if: *${{.*}} *&&`) matches neither block-scalar form | home-assistant/core `check-requirements.lock.yml:87-88`: `if: >` then `${{ ... }}`, caught by actionlint `if-cond` and zizmor `unsound-condition` but not by the block | write `\|` and `>` in the rule text and add `grep -n -A1 -E 'if:[[:space:]]*[>\|][+]?[[:space:]]*$'` then check the next line for `${{` | false-positive (false negative of the verification) |
| A20 | `expressions-and-yaml.md:88-95` (FLOW-26 Python YAML loader grep) | the file list is the whole tree (`**/*.py`), not `.github/**` or `scripts/**` | core 25 lines of product code (`homeassistant/components/*/*.py`) | restrict to `.github/**`, `scripts/**`, `tools/**` | false-positive |
| A21 | `lint-stack.md:244-247` | `mkdir -p "$TMPDIR/empty-gh"` breaks when `TMPDIR` is unset (default on Linux and WSL): `mkdir: cannot create directory '/empty-gh'`. Also the "wrong" line `act pull_request` sits in the same fence (A01) | all five repos, stderr line | `d=$(mktemp -d)` | cannot-run |
| A22 | `rules/github-actions-quality.md:42-43` and `skills/github-actions-quality-reference/checks/fixtures/` | installing the reference skill project-level (`.claude/skills/...`) puts `checks/fixtures/docker_final_stage/{bad,good}/action.yml` into the `**/action.yml` lists of gate steps 5 and 6 and into zizmor's `.` scan; only `docker_final_stage.sh` excludes `checks/fixtures` | listed by the gate pathspec in a deno test install | add `':(exclude,glob)**/checks/fixtures/**'` to the steps 5, 6 file lists, as the PIN blocks do with `**/fixtures/**` | false-positive |
| A23 | `rules/github-actions-quality.md:44` and the rule's "Run every step from repository root" text | `job_permissions.awk` is the only gate step for GHA-TOK-01 but checks no root `permissions: {}`; four of five trees have a root block other than `{}`, and deno has files with none, which row 5 also requires | deno 13 job hits in files with no root `permissions:` | add a root check to the awk (`FILE: no root permissions`) or to the gate | missing-rule (verification gap) |
| A24 | `skills/ci-review/SKILL.md` step 2.1 and step 3 | (1) no instruction for a fence step that cannot run on the repository under review (A03); (2) "Run only the checks the files in scope need" lists the awk and sh checks but not the depth-file verification blocks, so the highest-noise greps (A16, A09, A12) are never reached by this skill's path; they are the "search seeds" step 4.2 refers to | skill run on core and deno | add to step 2: "a fence step whose input file is absent goes under `did not run:`"; in step 4 name which depth blocks to run per dimension and cap output (`\| head -50`) | procedure |
| A25 | `rules/github-actions-quality.md:35-38` | the rule states steps 1 to 8 print "nothing" when clean, but steps 2, 5 and 6 end in `xargs` which returns 123 on a clean `grep` and 0 on a hit; a runner that wraps the gate in `set -e` stops on a clean run | observed: step 6 `rc=123` clean, `rc=0` with hits | add one sentence on exit codes ("read the output, not the code; xargs maps grep's 1 to 123") | procedure |
| A26 | `skills/github-actions-quality-reference/references/facts.md:15` | the facts line names shellcheck 0.12.0 while the pip distribution of the shell tool in the CI tool venv is 0.11.0; the rule's step 1 would accept either. Not checked against a release page | `shellcheck --version` 0.11.0 | verify or soften "0.12.0" | fact (unverified) |

## Uncovered mechanisms

None is a clear new failure class; all instances of existing IDs, plus three with a verification gap.

| Mechanism | Evidence | Class |
|---|---|---|
| Concurrency group shared by the branch push and the tag push of one release SHA: with `cancel-in-progress: true` the skipped branch run cancels the production tag run; the team fixed it by adding `github.ref` and `github.sha` to the group | next.js `build_and_deploy.yml:15-23` (comment documents the incident) | instance of GHA-FLOW-09 and GHA-FLOW-11; not stated as a failure scenario in either row. Candidate wording for FLOW-09 |
| Agent job whose prompt is event text laundered through `$GITHUB_OUTPUT`, with a random delimiter and a `/bonk` comment trigger, authorised by an org-membership API call (`/orgs/cloudflare/members/{login}`) rather than `collaborators/{login}/permission` | workers-sdk `bonk.yml:14-77` | instance of GHA-AGENT-01 and GHA-SEC-08; the rule names one authorisation API, org membership is a weaker stand-in (CONSIDER wording) |
| `opencode_version: "latest"` and `# main` as the SHA comment on a pinned action | `bonk.yml:68,82` | instance of GHA-PIN-05 (tool download) and GHA-PIN-02; the PIN-05 grep matches `@latest` and URLs, not an input value `latest` |
| OIDC token exchanged at a custom STS for an app-scoped token, then used with `permissions: write`; the job holds `id-token: write` and no `environment:` | uv `ai-policy.yml:40-52`, environments `automations` and `copilot` with null policy | instance of GHA-TOK-05 and GHA-TOK-06 (credential job without an environment), not covered by the OIDC-to-cloud wording |
| Required checks fed by a `pre_build` job whose output skips the whole graph, and a gate skipped on the same output (`if: needs.pre_build.outputs.skip_build != 'true' && always()`) | deno `ci.generated.yml:7473-7510` | instance of GHA-FLOW-01 and FLOW-04: a skipped required job counts as success, so a wrong `skip_build` hides every check. The rule states the filter rule for `paths:`; not for job-level skip outputs. Candidate new MUST-or-SHOULD row: "a gate must not skip on the same output that skips its needs" |
| Auto-rerun of failed jobs from a `workflow_run` workflow | next.js `retry_test.yml`, `retry_deploy_test.yml` | instance of GHA-FLOW-60, see A18 |
| Workflow top-level `description:` and `job.workflow_ref` accepted by GitHub, rejected by actionlint 1.7.12 | A06 | instance of GHA-FLOW-27 (stale linter), missing fact rows |
| `uses: owner/repo/.github/actions/x@canary` on a `pull_request_target` workflow to avoid checking out PR code to resolve a local action | next.js `pull_request_auto_label.yml:65` | instance of GHA-PIN-01 (branch ref) and GHA-UNIT-09 (`$/` is the reviewed replacement); the artifacts do not name this reason for `$/` |

## What held

- Gate steps 1 to 4, 7, 8 run unchanged on five repositories of 7 to 150 workflow files in under 3 minutes each with `git ls-files` pathspecs, including `:(glob).github/workflow[s]/*.yml` (no pathspec failure, no `--` problem).
- `selftest.sh` passes under gawk, mawk and busybox awk, as claimed.
- The staleness shim works: `$/` (both forms), `concurrency.queue`, `cache-mode`, `copilot-requests`, `ubuntu-26.04` are removed on core (138 to 7) with `paths: .github/workflows/**/*.{yml,yaml}` matching real files.
- GHA-GATE-04 is real: actionlint without shellcheck on `PATH` dropped from 136 findings to 1 on deno, silently.
- GHA-GATE-08 held: zizmor stderr contained no `failed to validate` or `offline mode` line on five runs with a token.
- `tag_release.awk` was right on both tag-push publishers (deno, next.js); `local_actions.sh` quiet on five clean trees; the Tier S versus Tier L split in PIN-01/03 matched core's `actions.lock` and its `$/` references (the tool would otherwise call 57 tag pins violations).
- `agent_prompt.awk`, `copilot_setup.awk`, `composite_*`, `docker_final_stage.sh` produced no false positives on five real trees.
- SEC-04 (bot actor), SEC-09 (checkout credentials), TOK-05 (environment policy via `gh api`), CACHE-05 and FLOW-09 verification cells produced reading seeds with TRUE findings in the right repos (workers-sdk `miniflare-dependabot-versioning-prs.yml:19`, deno and uv checkouts, uv `automations` environment, next.js cancel-in-progress).
- Rule 19 and rule 20 scripts (`tag_release.awk`, step 6) found real defects: deno and next.js tag-push publishing without ancestry; node20 in four local actions.
