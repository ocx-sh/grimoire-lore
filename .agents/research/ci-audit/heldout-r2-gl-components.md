---
title: Held-out validation round 2, GitLab components slice
round: 2
slice: gl-components
repos:
  - gitlab.com/arigaio/atlas @ c5772aa1bc8ca4b30a33d222c4461a3ddc830939
  - gitlab.com/blauwe-knop/tools/ci-components @ ff8c4e33c07caca239251cceafe2cd0a9a80af94
  - gitlab.com/dellavrite-terraform-modules/dellavrite-ci-modules @ ab8ca25a0838ee9fe0ccd6594b9448b2112f11bf
  - gitlab.com/m13tLabs/gitlab-cleaner @ a337d725ee7d23af5b6aec41fab042dd3da043a0
  - gitlab.com/op_so/components/extra @ 2444f2c5506bc5704b521666a8681e1143f5b63c
date: 2026-12-11
---

# Held-out round 2: GitLab components

Method: an agent holding only the shipped artifacts. Gate block of `rules/gitlab-ci-quality.md` copied
verbatim per tree; every `sh` fence of the 11 depth files (54 blocks; 2 skipped, see Runs) and every
`checks/` script run on each tree; `ci-review` and `gitlab-component-author` followed literally on
trees 2/4/3. Tools: yamllint, check-jsonschema 0.40.0 (`~/.cache/research-lang/ci-tools/pyvenv`),
gitlab-ci-local (`ci-tools/gcl`), mawk/gawk. No GL token: CI Lint layer not run on any tree.

## Repositories

All five are in the live Catalog (GraphQL `ciCatalogResources`, released 2026-12-09 to 12-11), none in
`github-exemplars.md`, `gitlab-exemplars.md` or `heldout-r1-*`. Clones deleted at the end.

| Repo | Shape | Files |
|---|---|---|
| arigaio/atlas | 25 `templates/*.yml`, release via `release:` job, `release-cli:latest` | 28 |
| blauwe-knop/tools/ci-components | 14 `templates/*/template.yml`, pipeline creates the tag, README-sync commit-back | 23 |
| dellavrite-terraform-modules/dellavrite-ci-modules | 19 components + `partials/` local includes, deploy/Flux/Argo, RU docs | 90 |
| m13tLabs/gitlab-cleaner | 1 component + GitHub workflows beside it, dogfooded at `$CI_COMMIT_SHA` | 20 |
| op_so/components/extra | 4 components, YAML anchors, releases through `semantic-release` | 39 |

## Runs

Gate steps 1 to 9 on every tree (script `gate.sh`, text copied from rule lines 36-44, `CHECKS` absolute).

| Repo | 1 yamllint | 2 schema | 3 preview | 4 chain | 5 spec | 6 vars | 7 gljobs | 8 func | 9 server |
|---|---|---|---|---|---|---|---|---|---|
| atlas | clean | ok | silent rc0 | silent rc0 | clean | clean | clean | clean | SKIP exit 3 |
| blauwe-knop | clean | ok | silent | silent | 1 VARDEFAULT | clean | 2 (create:tag) | clean | SKIP |
| dellavrite | clean | ok | silent | silent | 15 VARDEFAULT | clean | 25 deploy/retry | clean | SKIP |
| m13tLabs | clean | ok | silent (fetched 8 remote files) | silent | 1 VARDEFAULT | clean | 3 (cleanup job) | clean | SKIP |
| op_so | clean | `SKIP` (root has `spec:` header, GL-GATE-03) | silent | silent | clean | clean | 1 (molecule retry) | clean | SKIP |

Gate hit verdicts:

- blauwe `.gitlab-ci.yml:190 create:tag` no `interruptible: false`, no `timeout`: TRUE (job pushes a tag and a README commit, so not lock-only).
- dellavrite `bare retry` at `check-dependencies:29`, `check-image-vulnerabilities:38`: FALSE positive, the value is `retry: 0` (D7).
- dellavrite `retry when value outside the allow-list` `sonarqube:58`: TRUE (`stuck_or_timeout_failure` plus `exit_codes`).
- dellavrite 4 jobs `resource_group job without default-branch or tag rule` (deploy, deploy-sync, flux-bump, kubectl-deploy): rules use `$CI_COMMIT_BRANCH == $DEV_BRANCH` style env-branch variables, so the check misfires on a gitflow layout (D6). `deploy job without interruptible: false/timeout`: TRUE, `.deploy_core` in `partials/` carries neither.
- m13tLabs `cleanup-branches:48` resource_group, no interruptible/timeout: TRUE (job deletes branches in other projects).
- op_so `molecule:61 retry when script_failure`: TRUE per GL-FLOW-32 (test job).
- VARDEFAULT (21 lines): information by design, mostly image-tag defaults such as `'$CI_REGISTRY_IMAGE'`; m13t's is a `rules` array default (D1, D2).

Steps 3 and 4 were checked outside the Gate by running `gitlab-ci-local --preview` directly: it does run (m13t downloads 8 files, 15 s), so the silence is success, not a skip.

Depth-file blocks (54 `sh` fences, `CHECKS` exported, cwd = tree). Skipped: `rules-and-workflow.md:118` (needs `$T`, token) and `lint-and-local.md:193` (labelled wrong). Results of the blocks that returned material:

| Block | atlas | blauwe | dellavrite | m13t | op_so | Verdict |
|---|---|---|---|---|---|---|
| GL-CAT-01 counts | 0 vs 25 | 0 vs 14 | 0 vs 19 | 1 vs 1 | 2 vs 4 | TRUE x4 (see D16) |
| GL-CAT-04 `release:` count | 1 | 2 | 2 | 1 | 0 | op_so publishes through the Releases API (D11) |
| GL-CAT-05 / `release-cli:latest` | hit | hit (+ pinned v0.24.0 in template) | hit | n/a | n/a | TRUE |
| GL-CAT-09 marker count | 0/25 | 0/14 | 0/19 | 0/1 | 0/4 | TRUE x5 (hand tables); op_so `--check` line is `ruff format --check` (D12) |
| GL-CAT-17 | `v1` | none | none | none | none | TRUE (rolling major tag) |
| GL-COMP-01 license | ok | `root: no license file` (has `LICENCE`, `LICENCE-NL`) | no license file TRUE | ok | ok | D3 |
| GL-COMP-02 / 03 | hit (spec defaults `latest`) | literal prefixed job keys, `variables:` top level in 3 files | `variables-default` aggregate (documented exception) | none | `variables:` at `docker.yml:188` | TRUE (GL-COMP-02); literal prefixed keys are the SHOULD form |
| GL-COMP-06 latest | 26 `default: latest` (atlas CLI version) | none | 7 | none | 4 `:latest@sha256:` | atlas, dellavrite TRUE; op_so FALSE (D4) |
| GL-INPUT-04 script inputs | 76 lines | 56 | 0 | 0 | 24 | candidates only; each needs a header read (D9 notes cost) |
| GL-INPUT-10 hyphen names | `atlas-version` etc. | none | none | `dry-run`, `job-name` | none | TRUE (CONSIDER) |
| GL-SEC-17 constant key | `atlas-bin`, `atlas-grant-cache` | none | none | none | none | TRUE (cached executable, constant key) |
| GL-SEC-18 | `release-cli:latest` | `release-cli:latest` | `:latest` x6 | none | digest-pinned `:latest@sha256` | TRUE / TRUE / TRUE / n/a / FALSE (D4) |
| GL-SEC-20 tags | all jobs untagged | same | same | same | same | shared-runner SaaS default; SHOULD, TRUE by text |
| GL-SEC-22 | `curl atlasgo.sh \| sh` x25 | `curl -o` jar, helm `curl \| tar` | `curl -o /usr/local/bin/argocd` | none | `wget -O taskfile` | TRUE (pipe-to-shell MUST in atlas), rest SHOULD without checksum |
| GL-SEC-27 | none | none | none | none | `tcp://docker:2375` x3 | TRUE (dind without TLS) |
| GL-SEC-28 | `migrate-diff.yml:110` oauth2 token in remote URL | `.gitlab-ci.yml:203`, `release/template.yml:75` | none | none | none | TRUE x3 |
| GL-SEC-05 credential job | n/a | `docker/template.yml:208 id_tokens` | none | `.github/workflows/*: secrets: inherit` | none | m13t hits are GitHub files (D14) |
| GL-FLOW-50 ancestry | no | no | no | n/a | n/a | TRUE x3, see D5 |
| GL-FLOW-13 anchors | none | none | `*h)` shell case arms, `&pullRequest` | none | real anchors, all defined in file | dellavrite hits FALSE (shell/URL text); op_so correct |

`checks/` scripts run directly on all trees: `changes_paths`, `include_vars`, `trigger_files`, `include_ref`, `func_job_scripts`, `func_default_scripts`, `func_exec_inject`, `func_script_inject`, `func_yml.sh`, `gl_lint.py trig|tags|semver`, `file_gate.awk`, `workflow_rules.awk`: no crash, no `did not run`. Findings: `workflow_rules.awk` on op_so prints `tag rule is when: never` (TRUE to the rule text; op_so tags come from semantic-release, see U4). `gl_lint.py tags` over `all` lists every template job (the depth block correctly uses `pipeline`). `selftest.sh`: `selftest ok: 18 checks` under gawk and mawk.

### ci-review, run literally on blauwe-knop and dellavrite

Steps followed: Before-you-start exports, scope commands, `gl_files.sh pipeline > gl-all.txt`, gate, self-test, `gljobs.awk` over `gl-all.txt`, `gl_lint.py trig`, `gitlab-ci-local --preview > merged.yml`, then dimensions L1 to L7 by hand.

- Scope: `git diff --merge-base origin/HEAD` is empty on a clean clone (0 lines), so the whole-setup branch applies. The GitLab pathspec lists 15 files for blauwe.
- Step 1 `gl-all.txt` holds 1 file (`.gitlab-ci.yml`); the 14 components are not in it (D9). Step 3 therefore ran `gljobs.awk` on the root only and reported the 2 `create:tag` lines; the 14 template files were reached only through the rule's Gate (`all` list).
- `gitlab-ci-local` left `.gitlab-ci-local/` in the tree (`git status` showed `??`), as the skill warns; removed.
- L5/L6 by hand on blauwe: `BK_CI_JOB_TOKEN` write token embedded in the remote URL (`.gitlab-ci.yml:203`, `release/template.yml:75`, GL-SEC-28); `create:tag` pushes the default branch with that token (U1); no component self-test at `$CI_COMMIT_SHA`, a pyyaml structure check stands in (GL-CAT-01).
- L3/L4 by hand on dellavrite: deploy jobs extend `.deploy_core` from `partials/deploy-core.yml`, which the Gate lists do not read (D8); env-branch rules (D6); `eval echo "\$${ARGOCD_TOKEN_VAR}"` input-named variable (GL-INPUT-09 hit, read: indirect name, not value); `argocd app wait ... || true` (U3); `git push -o ci.skip` in `deploy-core.yml:31` (U1).
- Report parts ship: findings, `ran:`, `did not run:` (server lint, settings rows, no token), `green does not cover:`, Verdict. The skill's step 6 refute pass dropped the dellavrite `retry: 0` hit as a tool misfire.

### gitlab-component-author checklist, one unit (m13tLabs `templates/cleanup-branches.yml`)

- Step 1 layout: file, README, self-test, LICENSE present; the Done grep prints two README lines (`gitlab.example.com` host examples), a false positive (D10).
- Step 2: `gl_lint.py spec templates/*.yml templates/*/template.yml` aborts in sh/zsh (`no matches found`) because the second glob matches nothing; the skill says pass only existing files, which is followable but the printed command is not runnable as is (D10). On the single file: 1 VARDEFAULT, `rules` typed array with default (GL-COMP-07 ok), `regex` anchored, `expand: false` variable for the free-text exclude input (the GL-INPUT-04 fallback), kebab-case names (GL-INPUT-10 CONSIDER).
- Step 3 body: single emitted job from `job-name`, `stage` input, image `m13t/gitlab-cleaner` + numeric `version` tag (no digest), `resource_group` without `interruptible: false`/`timeout`, rules default `schedule`/`web` with no protected-ref guard on a job that holds an `api`-scope token (GL-SEC-05, SHOULD in a component).
- Step 4: dogfood include at `$CI_COMMIT_SHA` present, no assertion job and no second include with a distinct `job_name` (GL-CAT-02 SHOULD).
- Step 5: `gl_lint.py semver .gitlab-ci.yml` exits 1 `no SEMVER_TAG variable in any file`; the project releases from GitHub workflows, so the step dead-ends for a mirror (D17).

## Artifact defects

Paths relative to the catalog root. kind: false-positive / cannot-run / severity / missing-rule / fact / procedure.

| id | file:line | defect | evidence | proposed fix | kind |
|---|---|---|---|---|---|
| D1 | rules/gitlab-ci-quality.md:40 | The Gate line for step 5 names NODESC as non-failing but not VARDEFAULT; the output of a real component repo is 15 lines of `VARDEFAULT ... review the use site` that a literal reader must triage or treat as failing | dellavrite: 15 lines, all image-name or registry defaults whose use sites are `image:` / script `$VAR` expansion | Add "VARDEFAULT is information, exit 0" to the step 5 comment (inputs.md:52 already says it) | procedure |
| D2 | skills/gitlab-ci-quality-reference/inputs.md:76 | "`$VAR` in `spec:inputs:rules:if` is `null`" has no path a reader can map to a file: input named `rules` with `if:` items, or the `rules:` spec key? m13tLabs ships a `rules` input whose default holds `$CI_PIPELINE_SOURCE == "schedule"` and documents it as working; the check prints VARDEFAULT on it | m13tLabs `templates/cleanup-branches.yml:37-41`; CE measurement not repeated here | State the exact YAML shape measured and whether `$VAR` inside an `if:` string of a `rules` input default evaluates; otherwise mark UNVERIFIED (the file's own rule: no MUST on it) | fact |
| D3 | skills/gitlab-ci-quality-reference/components.md:51 | License check `:(glob)LICENSE*` misses `LICENCE`, `COPYING`, `UNLICENSE`; prints `root: no license file` for a repo that has `LICENCE` and `LICENCE-NL` | blauwe-knop root | Glob `LICEN[CS]E*`, `COPYING*`, `UNLICENSE*`, or case-insensitive pathspec | false-positive |
| D4 | skills/gitlab-ci-quality-reference/supply-chain.md:87 (also components.md:80, GL-COMP-06) | The `:latest` grep ignores `@sha256:`; the first GL-SEC-18 command already excludes digests, the second does not. `jfxs/ansible:latest@sha256:cc9b...` is immutable and is exactly the Renovate-managed form GL-SEC-19 recommends | op_so: 4 hits (`docker.yml:25,116`, `molecule.yml:9`, `ansible-galaxy-publish.yml:9`), all digest-pinned | Add `grep -v '@sha256:'` to both second commands, or state in GL-SEC-18 / GL-COMP-06 that a digest overrides the tag | false-positive |
| D5 | rules/gitlab-ci-quality.md:63 (row 9), run-control.md:170 | GL-FLOW-50 is a Non-Negotiable MUST but none of the 4 tag-release trees has an `ancestry` job; blauwe avoids the hole another way (the pipeline creates the tag from a default-branch commit, `create:tag`). Anyone who may push tags can still publish on 3 of 4 | atlas, blauwe (manual tags unguarded), dellavrite, 0 of 3 carry `is-ancestor` | Keep MUST for projects that publish with a human-pushed tag, and name the accepted equivalent (tag created by the pipeline from the default branch plus tag protection) in the row; ci-review should grade 'tag protection setting' as the substitute | severity |
| D6 | skills/gitlab-ci-quality-reference/checks/gljobs.awk (GL-FLOW-29 branch); run-control.md:116 | `resource_group job without default-branch or tag rule` fires on deploy rules written against env-branch variables (`$CI_COMMIT_BRANCH == $DEV_BRANCH \| $STAGE_BRANCH \| $PROD_BRANCH \| =~ $RELEASE_BRANCH`) and on `when: manual` gates; four dellavrite component jobs print it with no component-SHOULD marker | dellavrite deploy, deploy-sync, flux-bump, kubectl-deploy | Accept `$CI_COMMIT_BRANCH == $VAR` and `$CI_COMMIT_REF_PROTECTED == "true"`; print `(component: SHOULD)` when the file is under `templates/` | false-positive |
| D7 | skills/gitlab-ci-quality-reference/checks/gljobs.awk (retry), run-control.md:144 | `retry: 0` is reported `bare retry`; it disables retry and is what GL-FLOW-32 wants for a scanner job | dellavrite `check-dependencies/template.yml:29`, `check-image-vulnerabilities/template.yml:38` | Skip `retry: 0`; keep `retry: N` for N >= 1 | false-positive |
| D8 | skills/gitlab-ci-quality-reference/checks/gl_files.sh:104 | `all` and `pipeline` follow `include: local:` only from pipeline files. GL-COMP-02 allows a component to `include:` its own project files, so `partials/*.yml` is invisible to every Gate step and depth block, including `.deploy_core` / `.sync_core` hidden jobs the deploy checks need | dellavrite: `gl_files.sh all \| grep -c partials` is 0; its 3 partials carry the shared `before_script`, tokens and `git push` loop | In `templates`/`all`, also follow `local:` includes found in template bodies (same depth cap); until then add a rule line "read template-local includes by hand" | cannot-run |
| D9 | skills/ci-review/SKILL.md:130,197 | Step 1 writes `gl-all.txt` from `gl_files.sh pipeline` and step 3 runs GitLab checks "over gl-all.txt"; for a component project that omits every `templates/` file, so `gljobs.awk`, `gl_lint.py` and the script-input checks never see the product. Also GL-INPUT-04 and `input_script.awk` print every use (76 lines on atlas) with no join to the header constraint, so the reading step is per-line | blauwe: `gl-all.txt` = 1 file vs `all` = 15; atlas 1 vs 26 | Use `gl_files.sh all` when the tree has root `templates/`; give `gl_lint.py` a `scriptinputs` mode that joins the use to `type`/`options`/`regex` | procedure |
| D10 | skills/gitlab-component-author/SKILL.md:111 and :138 | (a) Step 1 Done grep `[:/.]example` matches legitimate `gitlab.example.com` in README prose; (b) step 2 command `gl_lint.py spec templates/*.yml templates/*/template.yml` aborts (`no matches found` in zsh, literal pattern error in sh) in any single-layout project | m13t README.md:66,70; m13t has no `templates/*/` | (a) Restrict to the placeholder names the copied files carry (`EXAMPLE`, `example-component`); (b) print the command as `sh "$CHECKS"/gl_files.sh templates \| xargs -0 -r python3 -I ... spec` | false-positive |
| D11 | skills/gitlab-ci-quality-reference/catalog-release.md:62 (GL-CAT-04, MUST), skills/gitlab-component-author/SKILL.md "What agents get wrong" (Releases API) | The row states the Catalog does not publish an API-created release and bans the Releases API. op_so/components/extra has no `release:` key anywhere (nor in `core/semantic-release@v2.0.4`); `.releaserc` ends in `@semantic-release/gitlab` (REST release creation), and the Catalog lists v3.5.8 (2026-12-11), v3.5.7 (12-10), v3.5.6 (12-09) | GraphQL `ciCatalogResource(fullPath:"op_so/components/extra").versions`; block GL-CAT-04 prints `0` | Re-measure on CE 19.6.3 with a Releases-API release and a Catalog-enabled project; if listed, downgrade the MUST to SHOULD and fix the rationale; if the plugin goes through another path, say which | fact |
| D12 | skills/gitlab-ci-quality-reference/catalog-release.md:112 (GL-CAT-09 block) | The "CI file runs the generator with a check" test greps any `--check` or `git diff --exit-code`; it passes on unrelated linters (a false negative of the rule's intent) | op_so `.gitlab-ci.yml:91: ... ruff format --check .` printed as the generator check while the README has 0 markers for 4 components | Grep for the generator script name instead, or require the marker count to equal the component count first | false-positive |
| D13 | rules/gitlab-ci-quality.md:38-39 | Steps 3 and 4 print nothing on success and nothing when the tool ran but was skipped; the run is indistinguishable from a no-op, yet the rule requires an `ran:` line | all 5 trees: both steps silent, rc 0; proof only by running the tool by hand | `local_gate.sh` prints `ok gitlab-ci-local <mode>` on success | procedure |
| D14 | skills/gitlab-ci-quality-reference/tokens-and-secrets.md:75 and :124 blocks (GL-SEC-05, GL-SEC-09, GL-SEC-12 and the other `**/*.yml` pathspec blocks) | Pathspec `**/*.yml` scans `.github/workflows/`, so a mixed repo reports GitHub `secrets: inherit` and `release:` job names as GL-SEC-05 credential jobs | m13tLabs: `.github/workflows/ci.yml:49`, `release.yml:28,49` in the GL-SEC-01/05 and GL-SEC-28 output | Exclude `:(exclude).github/**`, or feed the blocks from `gl_files.sh scripts` like GL-SEC-28's first command | false-positive |
| D15 | skills/gitlab-ci-quality-reference/lint-and-local.md:163 | `gl_lint.py vars --merged "$LINT_JSON"` with the variable unset prints `did not run: : [Errno 21] Is a directory: '.'`, which reads as a tool crash | all 5 trees, block run standalone | Guard with `: "${LINT_JSON:?set by the GL-GATE-09 block}"` | cannot-run |
| D16 | skills/gitlab-ci-quality-reference/catalog-release.md:43 (GL-CAT-01, MUST) | 3 of 5 healthy Catalog projects have no `component:@$CI_COMMIT_SHA` self-test (atlas 0/25, blauwe 0/14, dellavrite 0/19); blauwe validates structure with a pyyaml job, dellavrite with `tools/lint-fixtures` + gitlab-ci-local. Only m13tLabs passes | counts in Runs | Keep MUST for a component whose behaviour a consumer cannot see in YAML; accept a named alternative (structural validator plus fixtures) as SHOULD, or state this expected failure rate in the row | severity |
| D17 | skills/gitlab-component-author/SKILL.md:226,229 | Step 5 Done says `gl_lint.py semver .gitlab-ci.yml` prints nothing; for a project with an inline tag regex (blauwe, dellavrite) or a mirror that releases elsewhere (m13t) it exits 1 `no SEMVER_TAG variable in any file` and the step offers no next action | m13t, blauwe, dellavrite | Add: "no variable: move the pattern into `SEMVER_TAG` (GL-CAT-06); a release made outside this repo is `did not run`" | procedure |
| D18 | skills/gitlab-ci-quality-reference/components.md:68 (GL-COMP-03 verification, first command) | The first command prints every top-level key of a `templates/*.yml` file, including `variables:`, `workflow:` and literal prefixed job keys; blauwe prints 55 lines for 14 correct components (prefixed `docker:build:` is the documented SHOULD form). The "prints nothing" claim never holds for a component with fixed names | blauwe `components.72.sh` output | Split: print only keys without `:`/`-` component prefix (the generic-name MUST), list the prefixed ones as SHOULD | false-positive |

## Uncovered mechanisms

| # | Mechanism | Where | Class |
|---|---|---|---|
| U1 | Commit-back from CI to the default branch: bot push with a write token, a retry/rebase loop, and the loop guard (`git push -o ci.skip` in dellavrite, `changes: RELEASE_NOTES.md` in blauwe, none in atlas `migrate-diff`). GL-SEC-06 covers only the job-token push that triggers no pipeline; nothing says a pipeline that pushes must not re-trigger itself or that the pusher needs push access to a protected branch | blauwe `.gitlab-ci.yml:190-250`, dellavrite `partials/deploy-core.yml:25-33`, `flux-bump/template.yml:87-95`, atlas `migrate-diff.yml:107-110` | NEW class candidate (MUST for self-trigger loop, SHOULD for token scope) |
| U2 | A component reads undeclared consumer variables as part of its contract (`$DEV_BRANCH`, `$STAGE_BRANCH`, `$PROD_BRANCH`, `$RELEASE_BRANCH`, `$SKIP_SECURITY`, `$DISABLE_JOBS`, `BK_CI_JOB_USER/TOKEN`). Server lint catches an undeclared input, not a variable; a missing variable turns a rules `if` silently false and the job vanishes | dellavrite rules in 12 templates, op_so `rules` blocks, blauwe release/helm | NEW class candidate (SHOULD: declare them as inputs, or list them in the README and fail a `.pre` job when unset) |
| U3 | Verification step that cannot fail: `argocd app wait ... \|\| true` in a deploy job, and `sync` exit handled by a `/tmp/sync_exit` file. The wait is the deploy gate, so a failed rollout reports green | dellavrite `partials/sync-core.yml:15-20` | instance of shell-quality (error swallowing); no GL-FLOW row for "deploy job must fail on failed rollout" |
| U4 | Releases created outside the `release:` keyword (semantic-release plugin) and tag pipelines suppressed by `workflow:rules` (`$CI_COMMIT_TAG when: never`) | op_so | instance of GL-CAT-04 / GL-FLOW-03; changes the fact check D11 |
| U5 | Cached executable under a constant key: `.atlas-bin/atlas` cached with `key: atlas-bin`, run on every pipeline of the project; protected-ref separation is the only guard | atlas, 25 templates | instance of GL-SEC-17 + GL-SEC-15 (executable cache); the row does not distinguish a cache of data from a cache of an executable |
| U6 | Secret passed as an input value: `atlas login --token $[[ inputs.atlas-cloud-token ]]` and `https://oauth2:$[[ inputs.gitlab-token ]]@...`; the interpolation happens at pipeline creation, so a literal token typed into the include lands in `merged_yaml` and the job log | atlas `migrate-diff.yml:105,110` | instance of GL-INPUT-09 (the check flags the name only for `*_variable`/password names; `atlas-cloud-token` printed in inputs.63 but not inputs.97) |
| U7 | Input holding a variable name, resolved with `eval echo "\$${NAME}"` | dellavrite `sync-core.yml:10` | instance of GL-INPUT-04 (not caught: the name reaches `eval` through a job variable, so `input_script.awk` is blind) |
| U8 | Dead-end for `.gitlab-ci.yml` mirror pipelines: m13t's GitLab pipeline "lints the mirror" while the real release lives in `.github/workflows` | m13t | not a rule gap; scope note for ci-review (a repo with two CI systems is two units, the skill says so; the GL-SEC blocks do not, D14) |

## What held

- All 9 Gate steps ran as written on all 5 trees with no tool crash; `xargs` exit 123 handling was accurate (clean greps ended 123 and were judged by output). `SKIP check-jsonschema ... GL-GATE-03` fired correctly on op_so's two-document root.
- `selftest.sh` passed under gawk and mawk (18 checks); every awk script ran under both without edits.
- `gl_lint.py` read all 5 trees (YAML anchors in op_so, Cyrillic text in dellavrite, quoted `"$[[ inputs.job-name ]]":` keys in m13t) without a `did not run`.
- `gl_files.sh` lists matched the real layouts (`templates/*.yml`, `templates/*/template.yml`) and the canary stayed silent; `local_gate.sh` fetched remote components (m13t, op_so) and exited 0.
- GL-FLOW-18/GL-GATE-17 `vars` (clean on all), GL-FLOW-01 (no `only`/`except` anywhere), GL-CAT-13/12 (no `include:remote`, no project include without ref), GL-FLOW-21 (no trigger jobs), GL-COMP-05 literal host (no hit), GL-SEC-01 `CI_JOB_JWT` (no hit).
- True positives worth keeping: GL-SEC-28 token in remote URL (3 sites), GL-SEC-22 `curl | sh` (atlas, 25 sites), GL-SEC-27 dind on tcp 2375 (op_so), GL-CAT-05 `release-cli:latest` (3 trees), GL-CAT-09 hand tables (5/5, 21% drift rationale matches), GL-FLOW-32 timeout retry reason (dellavrite sonarqube), GL-INPUT-04 `expand: false` fallback matches what m13t does for the free-text regex input.
- GL-CAT-17 correctly flagged atlas `v1`; Catalog GraphQL shows `v1` is not a listed version while `1.19.2` is (consistent with GL-F09).
- ci-review step 2 item 2 (judge by output, not exit) and the "empty list is not a pass" canary both behaved as written.
