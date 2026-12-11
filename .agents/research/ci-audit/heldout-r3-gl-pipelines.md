---
title: Held-out validation, round 3, gl-pipelines (GitLab project pipelines)
round: 3
slice: gl-pipelines
repos:
  - gitlab.com/gitlab-org/cluster-integration/gitlab-agent @ 11819585511b723906fcd7847f29b2cb66c0920a
  - gitlab.com/gitlab-org/gitlab-docs @ 12db688a47e929038daf99a2473ddce3bf26154a
  - gitlab.com/coolercontrol/coolercontrol @ 0d73fb93b03091b9d83da941d0f299a7a9150182
  - gitlab.com/gitlab-org/gitlab-elasticsearch-indexer @ 6d6fe8ffe4f3c4ad6d8234ab3be054134aea3c92
  - gitlab.com/gitlab-org/gitlab-shell @ 98e25cc1862af408c4c23e26dca6e5f636135da0
date: 2026-12-11
tools: yamllint, check-jsonschema, gitlab-ci-local 4.78.0 (all from ~/.cache/research-lang/ci-tools), GNU awk 5.2.1, sh (dash) for the depth-file blocks, Python 3.14. No GL_LINT_TOKEN, no GL_TOKEN, no glab.
---

# Held-out r3, gl-pipelines

Executed literally as an agent with only the shipped artifacts. None of the five repositories appears in `github-exemplars.md`, `gitlab-exemplars.md` or any `heldout-r1-*` / `heldout-r2-*` report (grepped first). Clones were shallow under `~/.cache/research-lang/exemplars/ci/heldout-r3/gl-pipelines/` and are deleted at the end. Every clone stayed clean: `local_gate.sh` removed `.gitlab-ci-local/` each time (I removed the one my own `--file` experiment made).

## Repositories

| Repo | CI shape | Why picked |
|---|---|---|
| gitlab-org/cluster-integration/gitlab-agent | `.gitlab/.gitlab-ci.yml` (a custom CI config path, no root `.gitlab-ci.yml`), 11 includes under `.gitlab/ci/`, spec:inputs with `include: inputs:`, OIDC to GCP, resource_group + environment + `on_stop`, multi-project trigger, tag release | the richest file set; non-root pipeline path |
| gitlab-org/gitlab-docs | root file + `.gitlab/ci/*.gitlab-ci.yml` glob include, review apps with `on_stop`, Pages deploy with `resource_group`, docker image builds, `extends`-driven `.retry`, pipeline-type variables set in `workflow:rules` | deploy-class jobs through `extends` |
| coolercontrol/coolercontrol | one 1,600-line `.gitlab-ci.yml`, YAML anchors and `<<` merges, tag + prerelease rehearsal flow, ~25 package-registry upload jobs, Docker Hub login, dependabot component | release pipeline, anchors |
| gitlab-org/gitlab-elasticsearch-indexer | one file, scheduled release MR job with a token in a remote URL, tag-creating job with `retry`, remote glab download with checksum | scheduled release, token handling |
| gitlab-org/gitlab-shell | one file, `parallel:matrix`, `!reference` as rules value, workflow with `$CI_MERGE_REQUEST_IID`, `release:prepare` / `release:tag` jobs | `!reference` and rule-less jobs |

## Runs

Commands: the Gate block of `rules/gitlab-ci-quality.md` steps 1 to 9 copied into one script with `CHECKS` set to the catalog checkout; then all 52 `sh` fences of the 11 depth files (extracted mechanically, run with `sh`, 120 s cap, `| head -40`), plus `workflow_rules.awk`, `changes_paths.awk`, `include_vars.awk`, `trigger_files.awk`, `gl_lint.py tags|trig` and `include_ref.awk` by hand, plus `selftest.sh` (`selftest ok: 19 checks`). Steps 3, 4 and 7b were spaced 30 s apart. The first pass ran the five trees in parallel and hit HTTP 429 on 7b for two of them: my doing, not an artifact defect; both were rerun alone.

### gitlab-agent

| Step | Result |
|---|---|
| 1 yamllint | clean |
| 2 check-jsonschema | `SKIP` for 5 files (two documents, `!reference` as mapping value), then `ok`. Held. |
| 3, 4, 7b gitlab-ci-local | **cannot run as written**: `.gitlab-ci.yml not found in cwd ... could not be found`, exit 1, printed as raw tool output, not `did not run:`. With `--file .gitlab/.gitlab-ci.yml` the tool then rejects the valid `after_script: null` (unset idiom) in `ci-image:release`: `'after_script' property type must be string`, exit 1 |
| 5 spec | 3 `NODEFAULT` in `.gitlab/ci/ci-image.gitlab-ci.yml:12-16`: FALSE POSITIVE (A-04) |
| 6 vars | clean |
| 7 gljobs | trigger without `mirror` (`.gitlab/.gitlab-ci.yml:1000`), 30+ deploy-class lines (`autoflow:*`, `ci-image:*`, `www:autoflow`). TRUE for missing `interruptible: false` and `timeout`; "without default-branch or tag rule" is PLAUSIBLE (rules arrive through `extends`, read in the merged file) |
| 8, 8b | no functions, clean |
| 9 | `SKIP gitlab-ci-lint`, `NOT RUN`, exit 3. Held |
| GL-FLOW-03 block | `git ls-files ... ':(glob).gitlab-ci.yml' \| xargs awk workflow_rules.awk` read **no file** and printed nothing, which the block defines as "compliant". By hand on `.gitlab/.gitlab-ci.yml` it prints `tag rule is when: never` (A-03) |

Block hits and verdicts (depth fences):
- GL-CAT-10 (consuming-components.md:51): 5 `component: ${CI_SERVER_FQDN}/...@2.2.1|3.5.0|...` TRUE (exact tags, not SHA). `ref: '3.4.0'` for an `include:project` (consuming-components.md:66, GL-CAT-13) TRUE: neither SHA nor `refs/tags/`.
- GL-SEC-18 (supply-chain.md:81): `image: registry.gitlab.com/gitlab-org/release-cli:latest` (`.gitlab/.gitlab-ci.yml:986`, the `release:` job) TRUE, MUST. `name: "${CI_IMAGE}"`, `name: autoflow-loadtest/northstar`, `artifacts:name`, `environment:name` FALSE POSITIVE (A-09).
- GL-SEC-22 (supply-chain.md:108): `curl -fsSL -o "$HOME/bin/gitlab-tofu" ".../raw/$[[ inputs.opentofu_component_version ]]/src/gitlab-tofu.sh"` TRUE (executed script, no checksum, in an environment job). **Missed**: `curl -fsSL ".../docker-credential-gcr_linux_...tar.gz" | tar xz` in `ci-image:release` (an OIDC credential job, `.gitlab/ci/ci-image.gitlab-ci.yml:100`, 199): no `-o`, so neither regex sees it (A-08).
- GL-FLOW-50 (run-control.md:179): `file_gate.awk` lists `.gitlab/.gitlab-ci.yml` (release job on `$CI_COMMIT_TAG`, no `merge-base --is-ancestor`) TRUE, MUST. A weaker home-made variant sits at `:921` (`git branch --remotes --contains "tags/..." | grep "${CI_DEFAULT_BRANCH}"`: a substring match, an instance of GL-FLOW-50).
- GL-SEC-13 (`gl_lint.py trig`): `.theseus:runway:deploy` multi-project trigger without `inherit: variables: false` (`theseus.gitlab-ci.yml:343`) PLAUSIBLE (variables list is explicit; read).
- GL-SEC-09 (tokens-and-secrets.md:130): `echo "$CI_REGISTRY_PASSWORD" | docker login ... --password-stdin` (`ci-image.gitlab-ci.yml:89`) and `echo -n "$USER:$PASS" | base64 -w0` into a variable: FALSE POSITIVE (A-07).
- GL-GATE-01 / GL-SEC-03 greps over the whole repo (`*.yaml` Helm charts, `build/deployment/...yaml`) print 15 non-CI files: noise (A-12).
- GL-INPUT-04 (inputs.md:63): every `--env "$[[ inputs.env_name ]]"` in a script body TRUE as candidates; `env_name` has no `options` or `regex` (checked): instance of GL-INPUT-04, SHOULD-grade here because the includer is a trusted `include: inputs:` caller, MUST by row.
- components.md:47 prints `root: README.md or .gitlab-ci.yml missing`: noise in a non-component project (A-11).

### gitlab-docs

| Step | Result |
|---|---|
| 1 | clean |
| 2 check-jsonschema | exit 123, `$.review_stop.environment: {'action': 'stop'} is not valid`. FALSE POSITIVE (A-02): `name:` comes from `extends: .review-environment` |
| 3, 4 | `ok gitlab-ci-local preview` / `chain`. Held |
| 5, 6 | clean. 8, 8b clean. 9 `SKIP`/exit 3 |
| 7 | `pages: deploy job without interruptible: false / timeout / default-branch or tag rule`, `review_stop: environment: only a label?` |
| 7b merged | 25 lines: `bare retry` on `compile_*`, `review`, `review_stop`, `pages`, `test:image:*` (from hidden `.retry: retry: 2`, `rules.gitlab-ci.yml:58`), `deploy job with retry` on `review`, `review_stop`, `pages`, plus `danger-review: retry on stuck_or_timeout_failure` that comes from the **included component** the project cannot edit (A-13). Held: step 7 alone printed none of the retry lines, 7b caught them |

Block hits:
- GL-CAT-11 `danger-review@~latest` (`test.gitlab-ci.yml:17`) TRUE MUST; GL-CAT-10 `lychee@0.2.0` (`:11`) TRUE.
- GL-SEC-18: `image: alpine:latest` (`build-and-deploy...:152`, the job that holds `DELETE_ENVIRONMENTS_TOKEN`), `gitlab-docs:latest` (`:175`, the Pages deploy), `hadolint/hadolint:latest-alpine` (`test:315`), `busybox` TRUE. `image: "docker:${DOCKER_VERSION}"` is correctly passed.
- GL-FLOW-13 block (includes-and-reuse.md:59) hit `curl ... "...review_apps?limit=1000&dry_run=false&private_token=$DELETE_ENVIRONMENTS_TOKEN"`: FALSE POSITIVE (A-05), the `&name` anchor regex matches a URL query string.
- GL-FLOW-03: `workflow_rules.awk` printed nothing and the block has the open-MR guard (a `push`-scoped variant above the MR accept). Held.
- GL-COMP-05 block (components.md:95) lists the project's own `component: gitlab.com/...` consumer lines and the API URL: FALSE POSITIVE in a non-component project (A-10).
- GL-SEC-29 block (tokens-and-secrets.md:128) printed nothing, but `$CI_PROJECT_PATH !~ /^gitlab-org/` (`build-and-deploy...:28`) is a start-only anchor: the review-app job runs for `gitlab-org-evil/x`. **Missed** (A-06).
- GL-SEC-05 (tokens-and-secrets.md:75): `docker login -u gitlab-ci-token -p $CI_JOB_TOKEN $CI_REGISTRY` in `.docker_prepare` reaches MR pipelines (`.rules_docker_image_tests` has `MR pipeline` + `changes:`): TRUE MUST (MR-rule exclusion absent).
- GL-GATE-08/GL-SEC-03 `api/graphql` grep prints 17 hits in `content/_data/*.yaml` (the docs site data): FALSE POSITIVE (A-12).
- GL-FLOW-29 "deploy job without default-branch or tag rule" on `pages`: the rules are `.rules_pages` that test `$DOCS_PROJECT_PIPELINE_TYPE == "Default branch pipeline"`, a variable the root `workflow:rules` derives from the ref. PLAUSIBLE FALSE POSITIVE (A-14).

### coolercontrol

| Step | Result |
|---|---|
| 1, 2 | clean / `ok` |
| 3, 4, 7b | **cannot run as written** on valid input: `Invalid .gitlab-ci.yml configuration! property 'tags' must not have fewer than 1 items at bundler.tags ... and 24 more`, exit 1, printed raw. The `tags: []` jobs come from the included `dependabot-standalone@7.10.0` component. `--ignore-schema-paths "#/definitions/tags/minItems"` makes the preview run (A-01) |
| 5, 6, 8, 8b | clean; 9 `SKIP`, exit 3 |
| 7 | `build_docker_debian`, `build_docker_alpine`: deploy-class lines (they `docker login` and push) TRUE |

Block hits: GL-CAT-02 block (catalog-release.md:47) prints ~30 `curl --header "JOB-TOKEN: ..." --upload-file ...` lines that lack `--fail`: outside its row (the block is for a component self-test) but a TRUE real defect, see "Uncovered mechanisms" 1. GL-SEC-22 (supply-chain.md:111) TRUE twice: `curl --silent -L --output ~/.docker/cli-plugins/docker-buildx $BUILDX_URL` where `$BUILDX_URL` is read from `raw.githubusercontent.com/.../main/.../buildx-lab-releases.json` `.latest`: a floating, unchecksummed binary run in a job that then does `docker login` with `$DH_REGISTRY_PASSWORD` (MUST in a credential job). GL-SEC-18: `rust:latest`, `fedora:latest`, `curlimages/curl:latest` x7, `release-cli:latest`, `docker:dind` TRUE; `ubuntu:jammy`, `debian:bookworm`, `ubuntu:rolling`, `rust:alpine` printed as no-digit tags (A-15). GL-CAT-10 `dependabot-standalone/template@7.10.0` TRUE (comment says "Pinned exactly"). GL-SEC-20 `gl_lint.py tags` prints 27 jobs "no tags: and default: has none": TRUE by the row, but the project relies on the GitLab.com untagged default (A-16). GL-SEC-09: `cat $GPG_KEY | gpg --batch --import` and `echo "$DH_REGISTRY_PASSWORD" | docker login --password-stdin` FALSE POSITIVE (A-07). GL-FLOW-50: `file_gate.awk` lists `.gitlab-ci.yml` (tag pipeline, no ancestry; the project uses a rehearsal-on-default-branch check `prerelease_verify`, which is a different, adequate-looking guard that the row cannot recognise) PLAUSIBLE. GL-FLOW-03: `workflow:rules` ends in a bare `- when: always`, `workflow_rules.awk` is silent, yet every job carries its own `$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` `when: never` (A-17).

### gitlab-elasticsearch-indexer

| Step | Result |
|---|---|
| 1 to 4, 5, 6, 8, 8b | clean / `ok`; 9 `SKIP` exit 3 |
| 7 | `build-package-and-qa: trigger without strategy: mirror` (the file has `strategy: depend` at `:322`), `version_tag: bare retry`, `release_create_mr: deploy job without interruptible/timeout` |
| 7b | adds `danger-review: retry ...` from the included component |

Block hits: GL-SEC-28 (tokens-and-secrets.md:126) TRUE: `REPO_URL: "https://oauth2:${INDEXER_RELEASE_TOKEN}@..."` then `git remote set-url origin $REPO_URL` (`.gitlab-ci.yml:436`, scheduled release job). GL-FLOW-32 `version_tag: retry: 2` TRUE but carries a written justification (re-entrant job, 5xx absorption): the row's `{max: 2, when: [...]}` fits it, so a rewrite is possible and the MUST stands. GL-SEC-22 `curl -fsSL -o glab.tar.gz` followed by `sha256sum -c` correct (`:449-451`) and flagged anyway (the block says read each: held); `curl -sS -o /dev/null -w '%{http_code}'` (`:498`) FALSE POSITIVE (A-08b); `bash -c 'curl --location ... scip' | tar xzf -` (`:246`) missed (A-08). GL-SEC-18: `${GITLAB_DEPENDENCY_PROXY_ADDRESS}alpine:latest` x6 TRUE; `golang:${GO_VERSION}` passes; GL-SEC-19 lists the same lines (variable prefix not in the allow-list): the variable is set to `""` in one workflow rule: PLAUSIBLE FALSE POSITIVE. GL-CAT-02 block flags `apk add --no-cache bash curl jq` (`:151`, `:284`, `:298`, `:438`): FALSE POSITIVE (A-18).

### gitlab-shell

| Step | Result |
|---|---|
| 1 to 6, 8, 8b | clean / `SKIP` for `!reference` in step 2; 9 exit 3 |
| 7 / 7b | `build-package-and-qa: trigger without strategy: mirror` TRUE; 7b adds `danger-review` retry lines from the component |
| `workflow_rules.awk` | `.gitlab-ci.yml:306: modules: job has no rules under an MR workflow (GL-FLOW-02)` and `:313: lint:` TRUE: `modules:tidy` and `lint` run only in main and tag pipelines. The job name printed is cut at the first colon (`modules:tidy` printed as `modules`, A-19) |

Block hits: GL-SEC-09 `CI_DEBUG_SERVICES: "true"` at top-level `variables:` (`.gitlab-ci.yml:24`) TRUE. GL-CAT-10 `danger-review@2.1.0`, `golang-code-intel@v0.1.2` TRUE. GL-SEC-18 `name: registry.gitlab.com/gitlab-org/build/cng/gitaly:master` (a `services:` entry on a moving branch tag) TRUE (printed). `${DEFAULT_IMAGE}`/`${FIPS_IMAGE}` printed by GL-SEC-19: variable set in the file; PLAUSIBLE FALSE POSITIVE. `release:prepare` / `release:tag` create the tag inside the pipeline: the row's carve-out for GL-FLOW-50 applies and `file_gate.awk` printed nothing for the file. Held.

### ci-review on the two most interesting trees

The skill's SKILL.md steps 1 to 7 were followed with `GL_REF`, `GL_CHECKS` set, `SCRATCH=$(mktemp -d)`, the Gate fence from the rule, `selftest.sh`, the dimension tables of `references/gitlab.md` and the step 6 refutation. Settings read (step 5): all rows listed `did not run: no token`. Neither platform's reference needs the GitHub half.

**gitlab-docs** (scope: 8 GitLab files, 1 unit; read: L1 findings (matrix filled by reading), L2 findings, L3 findings, L5 findings, L6 findings, L7 findings, L8 not touched, L9 not graded (no token)):

| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
|---|---|---|---|---|---|---|
| 1 | MUST | GL-CAT-11 | .gitlab/ci/test.gitlab-ci.yml:17 | a new `danger-review` release changes the MR job with no review | check: `danger-review@~latest` | pin to a 40-hex SHA with `# x.y.z` |
| 2 | MUST | GL-CAT-10 | test.gitlab-ci.yml:11 | tag `0.2.0` moved by its maintainer changes the job | check: `lychee@0.2.0` | pin SHA |
| 3 | MUST | GL-FLOW-32 | rules.gitlab-ci.yml:58 | `.retry` gives every extending job a bare `retry: 2`, including `review`, `review_stop`, `pages` (deploy-class): a failed deploy script runs 3 times | tool: 7b `pages: bare retry`, `deploy job with retry` | `retry: {max: 2, when: [runner_system_failure, runner_interrupted]}` and none on deploy jobs (GL-FLOW-33) |
| 4 | MUST | GL-SEC-18 | build-and-deploy.gitlab-ci.yml:152, :175 | `alpine:latest` / `gitlab-docs:latest` change between runs; the first job holds `DELETE_ENVIRONMENTS_TOKEN`, the second deploys production Pages | check | tag + digest |
| 5 | MUST | GL-SEC-05 | docker-images.gitlab-ci.yml:20 | a Developer's MR pipeline (`.rules_docker_image_tests`) runs `docker login -p $CI_JOB_TOKEN` with MR code | grep | MR exclusion + protected-ref rule |
| 6 | MUST | GL-FLOW-26 | build-and-deploy.gitlab-ci.yml:170 | a new push cancels a running Pages deploy | check | `interruptible: false` |
| 7 | SHOULD | GL-SEC-29 | build-and-deploy.gitlab-ci.yml:28 | `$CI_PROJECT_PATH !~ /^gitlab-org/` lets `gitlab-org-x/docs` deploy a review app | read | `!~ /^gitlab-org\//` |
| 8 | SHOULD | GL-FLOW-31 | .gitlab-ci.yml | no `default: timeout:`, none on deploy jobs | check | set timeouts |

Dropped at step 6: the check-jsonschema `environment: {action: stop}` hit (tool limit: `name` arrives through `extends`); the `pages` "no default-branch rule" line (rules select by the pipeline-type variable the workflow sets, PLAUSIBLE only); GL-FLOW-13 query-string hit; `alpine:latest` inside `delete_stopped_environments` stays (it is real). Uncovered, reported outside the table: `private_token=$DELETE_ENVIRONMENTS_TOKEN` in a URL query string (`build-and-deploy...:161`).
`ran:` yamllint, check-jsonschema, gitlab-ci-local 4.78.0 (preview, chain, merged), 13 awk/py checks, selftest 19 ok. `did not run:` CI Lint (no `GL_LINT_TOKEN`), all settings rows (no token), L1 dry-run matrix rows (MR rows read by hand). `green does not cover:` GL-FLOW-19, GL-FLOW-20, GL-SEC-07, GL-SEC-10, GL-SEC-11, GL-SEC-14, GL-SEC-15, GL-SEC-23, GL-SEC-25, GL-GATE-05, GL-GATE-10, GL-GATE-11. Verdict: block. Claim scan: no hit.

**gitlab-agent** (scope: 12 GitLab files, 1 unit; read: L1 not graded (the GL-FLOW-03 block reads no file for a non-root path; matrix read by hand: `workflow:rules` first rule `when: never` for unforced branches), L2 findings, L3 findings, L4 findings, L5 findings, L6 findings, L7 findings, L9 not graded):

| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
|---|---|---|---|---|---|---|
| 1 | MUST | GL-FLOW-50 | .gitlab/.gitlab-ci.yml:984 | anyone who may push a tag releases an unmerged commit through `release:` | check (`file_gate.awk`) + read | `ancestry` job |
| 2 | MUST | GL-SEC-18 | .gitlab/.gitlab-ci.yml:986 | `release-cli:latest` runs in the release job | check | version + digest |
| 3 | MUST | GL-SEC-22 | autoflow-loadtest.gitlab-ci.yml:145; ci-image.gitlab-ci.yml:100 | an unchecksummed script / binary runs in jobs with GCP OIDC | check; read (the second is not printed by the check) | commit checksum, `sha256sum -c` |
| 4 | MUST | GL-CAT-10 / 13 | .gitlab/.gitlab-ci.yml:53, scan.gitlab-ci.yml:7-20, `.gitlab/.gitlab-ci.yml:58` | component tags and `ref: '3.4.0'` can be moved | check | SHA / `refs/tags/` |
| 5 | MUST | GL-FLOW-26 | autoflow-loadtest.gitlab-ci.yml:202 and 10 more, ci-image.gitlab-ci.yml:112, :157 | pushes cancel running `tofu apply` and image pushes | check | `interruptible: false` |
| 6 | MUST | GL-FLOW-21 | .gitlab/.gitlab-ci.yml:1000 | trigger without `strategy: mirror` | check | `strategy: mirror` |
| 7 | MUST (PLAUSIBLE) | GL-SEC-13 | theseus.gitlab-ci.yml:343 | multi-project trigger forwards variables unless the explicit list is complete | check | `inherit: variables: false` |
| 8 | MUST | GL-INPUT-04 | autoflow-loadtest.gitlab-ci.yml:242-479 | `$[[ inputs.env_name ]]` has no `options`/`regex`, reaches `eval` and script bodies | check | `options:` |
| 9 | SHOULD | GL-FLOW-31 | ci-image.gitlab-ci.yml:112 and 6 others | no job timeout | check | `timeout:` |

Dropped at step 6: `NODEFAULT` for `ci-image.gitlab-ci.yml` (the file is included with `inputs:`, so a required input is valid: tool limit A-04); the `echo "$CI_REGISTRY_PASSWORD" | docker login --password-stdin` GL-SEC-09 hit; `strategy: depend` of `theseus` (read; a documented choice). `did not run:` gitlab-ci-local (custom CI path, A-03), CI Lint, settings (no token). Verdict: block.

### Step (4), the author-skill checklist

The slice is project pipelines, not reuse units, so no author skill was followed. The agent repo's `ci-image.gitlab-ci.yml` (a `spec:inputs` file included with `inputs:`) is the nearest thing to a unit; it is graded by the component rows only if the reader treats it as one, which `gl_lint.py` decides by file name (A-04).

## Artifact defects

Line numbers are in the shipped files under `/home/mherwig/.herdr/worktrees/grimoire-lore/ocx-lore-duo`.

| id | file:line | defect | evidence | proposed fix | kind |
|---|---|---|---|---|---|
| A-01 | skills/gitlab-ci-quality-reference/checks/local_gate.sh:21-34 (`classify`) and rules/gitlab-ci-quality.md Gate steps 3, 4, 7b | `gitlab-ci-local` rejects a valid expanded config (a third-party component with `tags: []`) with `property 'tags' must not have fewer than 1 items`, exit 1, printed raw: the gate reads red and loses its merged layer (7b), and no `did not run:` line exists for it | coolercontrol, `dependabot-standalone@7.10.0`; `--ignore-schema-paths "#/definitions/tags/minItems"` makes the preview succeed | add a `classify` case for `definitions/tags/minItems` that retries with `--ignore-schema-paths` or prints `did not run: ... schema rejects tags: [] from an included component (GL-GATE-04)`; add it to GL-GATE-04's misfire list | cannot-run |
| A-01b | same, `classify` lacks `key: null` | `after_script: null` / `before_script: null` (the documented unset idiom, used in `ci-image:release`) is rejected by `gitlab-ci-local` (`'after_script' property type must be string`); the artifact lists the misfire only for `variables: null` (includes-and-reuse.md:39) | gitlab-agent, `--file .gitlab/.gitlab-ci.yml --preview` | add `property type must be string` + `null` to the known misfires and say the layer is `did not run:` | cannot-run |
| A-02 | skills/gitlab-ci-quality-reference/checks/gl_files.sh `schema` mode; rules/gitlab-ci-quality.md Gate step 2; lint-and-local.md:49 (GL-GATE-03) | vendor schema rejects `environment: {action: stop}` when `name:` arrives through `extends`; the SKIP list knows two-document and `!reference` only, so step 2 exits 123 with a finding | gitlab-docs `review_stop` (`build-and-deploy...:136`) | SKIP (or list under `did not run`) a pipeline file with an `environment:` mapping that lacks `name:`, or name the construct in GL-GATE-03 and ci-review SKILL.md step 2.6 | false-positive |
| A-03 | rules/gitlab-ci-quality.md Gate step 3, 4, 7b; run-control/rules-and-workflow.md:65 (GL-FLOW-03/04 block); checks/local_gate.sh:49-51 | a project whose CI config path is not the root (`.gitlab/.gitlab-ci.yml`): `gl_files.sh` lists it, but `local_gate.sh` runs the tool with no `--file` and prints `.gitlab-ci.yml could not be found` (exit 1, a "finding"), and the GL-FLOW-03/04 blocks read only `:(glob).gitlab-ci.yml` and print nothing, which is documented as compliant | gitlab-agent: workflow with a `when: never` tag path invisible | local_gate: detect no root file and use `--file` of the first `gl_files.sh pipeline` entry, or print `did not run: CI config path is not the root`; the blocks: use `gl_files.sh pipeline` filtered to files with a `workflow:` | procedure |
| A-04 | skills/gitlab-ci-quality-reference/checks/gl_lint.py:466 | `pipeline = Path(path).name.endswith(".gitlab-ci.yml")` treats every `foo.gitlab-ci.yml` as the pipeline root, so a spec header in an `include: local:` file whose caller passes `inputs:` prints `NODEFAULT` (GL-INPUT-02, MUST) for a valid required input | gitlab-agent `ci-image.gitlab-ci.yml:12-16` (includer passes all three at `.gitlab/.gitlab-ci.yml:62-65`), also the glob-named `.gitlab/ci/*.gitlab-ci.yml` convention of gitlab-docs | decide root-ness by the file being the one named `.gitlab-ci.yml` (or `ci_config_path`) and treat other files as component-like; or print `NODEFAULT` as read-me when another file includes it with `inputs:` | false-positive |
| A-05 | skills/gitlab-ci-quality-reference/includes-and-reuse.md:59 (GL-FLOW-13 block) | the anchor regex `&[A-Za-z_]...` matches `&dry_run=false&private_token=` in a URL inside a `script:` line, and `*name` may match shell globs | gitlab-docs `build-and-deploy...:161` | restrict to `&name` after `: `, `- ` or at line start (`(^\|[[:space:]:-])&name([[:space:]]\|$)`) | false-positive |
| A-06 | skills/gitlab-ci-quality-reference/tokens-and-secrets.md:128 (GL-SEC-29 block) and the row at :123 | the block greps `=~` only; a negated start-anchored test `$CI_PROJECT_PATH !~ /^gitlab-org/` is the same weakness (prefix match, `gitlab-org-evil/x` passes the guard) and prints nothing | gitlab-docs `build-and-deploy...:28` | extend the regex to `[=!]~`; require `$` or `\/` after the namespace | missing-rule (check gap on an existing row) |
| A-07 | skills/gitlab-ci-quality-reference/tokens-and-secrets.md:130 (GL-SEC-09 block) | the pipe filter exempts only `\| curl\|wget`; `echo "$PASS" \| docker login ... --password-stdin` (the recommended form), `\| base64 -w0`, `cat $FILE_VAR \| gpg --import` print as hits on every repo that logs in to a registry | gitlab-agent `ci-image:89`, coolercontrol `:628 :909 :971`, indexer | add `docker login`, `--password-stdin`, `gpg`, `glab auth login --stdin`, `crane auth login` to the allowed sinks | false-positive |
| A-08 | skills/gitlab-ci-quality-reference/supply-chain.md:111 (GL-SEC-22 second command) and the row at :106 | the "downloads written to a file" regex needs `-o`/`-O`/`--output`/`wget`; `curl -fsSL URL \| tar xz` and `bash -c 'curl ...' \| tar xzf -` extract and run an unchecksummed binary with no hit, including in an OIDC credential job (a MUST by the row) | gitlab-agent `ci-image.gitlab-ci.yml:100,199`; indexer `.gitlab-ci.yml:246` | add `\|[[:space:]]*(tar\|unzip\|gunzip\|bsdtar)` after a curl/wget to the second command | missing-rule (check gap) |
| A-08b | same block | `curl -sS -o /dev/null -w '%{http_code}'` is a health probe, not a download; it prints | indexer `.gitlab-ci.yml:498` | skip `-o /dev/null` | false-positive |
| A-09 | skills/gitlab-ci-quality-reference/checks/image_refs.awk; supply-chain.md:82 | the awk prints every `name:` key (artifacts:name, release asset `name:`, environment:name, workflow:name) and only skips a step `name:` under `run:`: 25 of 41 printed lines in one file are not images | coolercontrol (artifacts and release links), docs, agent | track the parent key and read `name:` only under `image:` or a `services:` item | false-positive |
| A-10 | skills/gitlab-ci-quality-reference/components.md:95 (GL-COMP-05 block) | no component canary: the block lists `.gitlab-ci.yml`, `.gitlab/ci` and README, so a consumer's `include: component: gitlab.com/...` line and any `.../api/v4` URL print in a non-component project | gitlab-docs, coolercontrol, agent | gate the block on `templates/` existing (like blocks 16, 21, 25, which have a canary) | false-positive |
| A-11 | skills/gitlab-ci-quality-reference/components.md:47 (GL-COMP-01 block) | prints `root: README.md or .gitlab-ci.yml missing` for any project with a custom CI path, with no component canary | gitlab-agent | same canary as A-10 | false-positive |
| A-12 | skills/gitlab-ci-quality-reference/tokens-and-secrets.md:84, :19 (`api/graphql`, `**/*.yml`/`*.yaml` pathspecs), lint-and-local.md:56 | whole-repository `**/*.yml` / `*.yaml` pathspecs read Helm charts, docs-site data and k8s manifests: 17 `ee/api/graphql/` doc URLs and 15 non-CI YAML paths print | gitlab-docs `content/_data/*.yaml`; gitlab-agent `deploy/fairway/charts/...` | limit the pathspec to `gl_files.sh all` (as ci-review "Scope by hand" says for `.github/`) | false-positive |
| A-13 | checks/local_gate.sh `merged` and gljobs.awk output format | 7b findings from an included Catalog or template job (`danger-review: retry on stuck_or_timeout_failure`) carry no origin, so a reader cannot tell the project's own line from a component's; the project cannot fix a component | gitlab-docs, indexer, shell | print the include or component the job came from when `gitlab-ci-local` expanded it, or tell the reader to attribute these to the component pin (GL-CAT-10 / GL-CAT-14) | procedure |
| A-14 | skills/gitlab-ci-quality-reference/checks/gljobs.awk (`deploy job without default-branch or tag rule`) | rules that test a variable set by `workflow:rules` (`$DOCS_PROJECT_PIPELINE_TYPE == "Default branch pipeline"`) satisfy GL-FLOW-29 but are reported as a missing ref rule | gitlab-docs `pages` (`.rules_pages`) | keep the message but add `(rules test a variable: read workflow:rules)` when a rule has no `$CI_COMMIT_*` token | false-positive |
| A-15 | skills/gitlab-ci-quality-reference/supply-chain.md:75 (GL-SEC-18) and checks/image_refs.awk | the heuristic "a tag passes when it holds a digit" is inconsistent: `debian:12` and `node:20` pass, `debian:bookworm` and `ubuntu:jammy` print; both float. The row is MUST for `:latest`/untagged only, but the check prints codename tags as findings | coolercontrol `ubuntu:jammy` x6, `debian:bookworm` x2 | classify printed lines: `:latest`/bare = MUST; floating tag = SHOULD; say that a digit proves nothing about mutability | severity |
| A-16 | skills/gitlab-ci-quality-reference/supply-chain.md:77 (GL-SEC-20) + `gl_lint.py tags` | the row is SHOULD but its wording is "Never rely on the untagged runner"; a GitLab.com project that deliberately uses the shared untagged runner prints 27 jobs and the ci-review L7 prompt lists it among MUST-sounding items | coolercontrol (27 jobs) | say in the row that on GitLab.com the untagged target is a documented shared runner (GL-F36) and the finding is SHOULD only; keep it MUST-ish only on self-managed | severity |
| A-17 | skills/gitlab-ci-quality-reference/rules-and-workflow.md:53 (GL-FLOW-03) and checks/workflow_rules.awk (`catchall`) | self-contradiction: the rationale says "a final bare `when:` is enough to cause [two pipelines]", the equivalence sentence says an equivalent block "either guards the open-MR branch pipeline or ends in a bare `- when: always`", and the awk accepts the catch-all as MR accept and tag admit. A workflow ending in `- when: always` with a guard only in the jobs prints nothing | coolercontrol `workflow:rules` ends in `- when: always`; each job restates the guard | drop "or ends in a bare `- when: always`" or say it needs the GL-FLOW-19 matrix and make the awk print `read: catch-all admits push and MR pipelines` | fact |
| A-18 | skills/gitlab-ci-quality-reference/catalog-release.md:53 (GL-CAT-02 block) | `grep 'curl '` matches `apk add --no-cache bash curl jq` and `apt-get install curl`; the block has no component canary | indexer `:151 :284 :298 :438` | `grep -E 'curl[[:space:]]+-'` or exclude install lines (the GL-SEC-22 block already does) | false-positive |
| A-19 | skills/gitlab-ci-quality-reference/checks/workflow_rules.awk:46 | `sub(/:.*$/, "", jn)` cuts a job name at the first colon: `modules:tidy` prints as `modules`, `lint` ok; names like `autoflow:loadtest:01:run` cannot be searched | gitlab-shell `:306` | strip only the final `:` (`sub(/:[[:space:]]*$/, "", jn)`) | false-positive (cosmetic) |
| A-20 | skills/gitlab-ci-quality-reference/checks/gl_files.sh vs the Gate fence | the Gate (`gl_files.sh all`) does not run `gl_lint.py tags`, `trig`, `workflow_rules.awk`, `include_ref.awk`, `trigger_files.awk`, `changes_paths.awk`, `include_vars.awk`: they exist only in depth-file blocks, so a gate-only run misses GL-SEC-20, GL-SEC-13, GL-FLOW-02 on a root file, GL-CAT-13. `include_ref.awk` and `gl_lint.py trig` found real hits (agent `ref: '3.4.0'`, theseus trigger) | gitlab-agent | add them as steps 7c to 7e or state in the Gate that depth blocks carry them | procedure |

## Uncovered mechanisms

1. **Publish call whose HTTP failure is swallowed** (new CLASS candidate, MUST/SHOULD). coolercontrol runs ~25 `curl --header "JOB-TOKEN: ..." --upload-file X "$PACKAGE_REGISTRY_URL/X"` without `--fail`: a 401/403/500 returns exit 0 and the release job `release_create` links to a missing package. Nearest rows: GL-FLOW-64 (a wait whose failure is swallowed) and GL-CAT-02 (`--fail` on a component self-test curl). Proposed: `curl` that uploads (`--upload-file`, `-T`, `-X PUT|POST`) in a deploy-class or tag job needs `--fail-with-body`/`-f`. Check: `grep -E 'curl[^#|]*(--upload-file|-T )' | grep -v -E -e '--fail|-f[sS]?'`.
2. **A credential on the command line** (new CLASS candidate, SHOULD). gitlab-docs `docker login -u gitlab-ci-token -p $CI_JOB_TOKEN $CI_REGISTRY` in `.docker_prepare`: docker itself warns, and the value shows in the process list of a shared runner. GL-SEC-05 lists the line but only as a credential job. No row says `--password-stdin`.
3. **Token in a URL query string** (instance of GL-SEC-09 / GL-SEC-28, not caught by either block). gitlab-docs `...?private_token=$DELETE_ENVIRONMENTS_TOKEN`; the token reaches the access log of any proxy and `curl -v` output. The GL-SEC-28 regex needs `oauth2:...@` or `remote add`. Add `(private_token|access_token|token)=\$` to the GL-SEC-28 block.
4. **`workflow:rules:variables` first-match-only** (new CLASS candidate, SHOULD). gitlab-agent comments "Only the first matching rule applies, hence one rule per combination" and writes three near-identical rules for `build_image_repository` x `build_image_tag`. A second matching rule's `variables:` is ignored, so a combination written as two independent rules silently drops one variable. No GL row or fact covers it (grep over the 12 files).
5. **`resource_group:` cannot read `CI_PIPELINE_ID`** (agent comment, `CI_IMAGE_RESOURCE_GROUP: "ci-image-${CI_PIPELINE_IID}"`): the project uses `CI_PIPELINE_IID` instead. The GL-FLOW-28 block flags `CI_PIPELINE_ID` as "keyed per pipeline"; the underlying failure (the variable does not exist at resource-group evaluation time) is not stated. Instance of GL-FLOW-28; add the fact.
6. **Release by commit-title regex** (coolercontrol `$CI_COMMIT_TITLE =~ /^Release [0-9]+\.[0-9]+\.[0-9]+$/` sets `RELEASE_REHEARSAL` and runs prerelease jobs automatically): anyone who can push to the default branch triggers an automatic prerelease build chain by wording a commit. Instance of GL-FLOW-29 (selection by an attacker-controlled string); the row names refs, not commit text.
7. **`!~` prefix guard** (instance of GL-SEC-29, A-06).
8. **`git branch --remotes --contains "tags/$TAG" | grep "$CI_DEFAULT_BRANCH"`** as a tag-ancestry check (agent `:921`): substring match (`main-old` matches `main`) and `exit 0` skips only the stable tag, not the release. Instance of GL-FLOW-50.
9. **Unpinned dependency fed from a floating JSON on `main`** (coolercontrol, buildx URL read from `raw.githubusercontent.com/docker/actions-toolkit/main/...json`, key `.latest`): instance of GL-SEC-22 (version in URL fails), the check hit it.
10. **Commit-back and push loops**: GL-FLOW-62 block hit only `indexer :588 git push -u origin $RELEASE_BRANCH`; the job guard (`$SCHEDULE_TYPE == "weekly_release"`, `when: never` elsewhere) is adequate. Held.
11. **Pipeline-type variable pattern** (docs): `workflow:rules` sets `DOCS_PROJECT_PIPELINE_TYPE` and every job tests it. Not a defect; the artifacts have no row for it, and the GL-FLOW-19 matrix is the only way to prove selection (A-14).

## What held

- `gljobs.awk` plus `local_gate.sh merged` caught the retry-through-`extends` hidden in `.retry` (25 merged lines, 0 from step 7): the GL-FLOW-32 design claim ("file run printed 1, merged run 24") reproduced on gitlab-docs.
- The `check-jsonschema` SKIP lines for two-document files and `!reference` mapping values fired exactly where the rule says (agent 5 files, shell 1).
- `selftest.sh`: 19 checks ok on this machine.
- `server_lint.sh` printed `SKIP` + `NOT RUN (needs a GitLab token): ...`, exit 3, five times; the gate's end lines are well-formed.
- `file_gate.awk` on GL-FLOW-50: listed the two repos with tag releases and no ancestry (agent, coolercontrol) and stayed silent on gitlab-shell, whose pipeline creates its own tag.
- GL-SEC-28 caught `https://oauth2:${INDEXER_RELEASE_TOKEN}@...` once per regex, with the surrounding `git remote set-url`.
- GL-SEC-22 second command correctly lists `curl ... -o file` followed by `sha256sum -c` as "read each" (indexer), and the floating buildx download (coolercontrol).
- `workflow_rules.awk` job-without-rules message found a real defect: gitlab-shell `modules:tidy` and `lint` never run in MR pipelines.
- `gl_lint.py trig` and `include_ref.awk` found real misconfigurations (agent theseus trigger, `ref: '3.4.0'`).
- The ci-review procedure ran to the end on two trees without a dead end; the only stall was the custom CI path (A-03) and its raw error.
