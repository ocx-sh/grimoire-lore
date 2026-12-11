---
title: "Thin CI with logic in a task runner: where it holds and where it breaks"
topic: ci-thin-pipeline
agent: ci-thin-pipeline (wave 2 deep dive, group ci-structure)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 24
scope: |
  Covers: boundary rule between a task runner (`task`, `just`, `mise` tasks, `make`, `nox`, Dagger) and the CI file; whether one task definition serving GitHub Actions and GitLab CI is a pattern; which concerns only the platform provides; fleet measurement; a local experiment under `act` and `gitlab-ci-local`.
  Not covered: CI run identity and detection variables (route to `rules/telemetry-quality.md`), shell inside `run:`/`script:` (route to SH-CI-*), per-ecosystem release pipelines. Nothing was run on hosted github.com or gitlab.com: hosted-only questions are marked NOT MEASURED.
---

# Thin CI with logic in a task runner

## Table of contents

1. Summary
2. Findings
   1. What the runners claim, quoted
   2. Fleet measurement
   3. Local experiment: one Taskfile, two platforms
   4. What only the platform provides
   5. Dagger is a different trade-off
   6. The boundary rule
   7. One unit for two platforms
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Put every command that a developer must be able to run locally (lint, test, build, package, generate) in the task runner. CI calls it with one line per step.
- Keep in the CI file everything only the platform can do: triggers, token permissions, secret injection, OIDC token minting, cache restore/save, artifact upload/download, service containers, matrix/parallel fan-out, concurrency, environments, runner selection, timeouts.
- A task may write platform-neutral outputs (a JUnit XML file, a package under `dist/`); the CI file declares and uploads them. The task never uploads, never mints tokens, never calls platform APIs.
- Pass secrets and tokens into tasks as environment variables mapped in the CI file; a task must run (and degrade) without them. The fleet's `ocx-sh/ocx/taskfile.yml:7-16` derives its cache credential from a file's existence for this reason.
- One Taskfile shared by two platforms is a recommended pattern for the task layer only. One CI file for both platforms does not exist; write two thin files.
- Platform features a task cannot reach lose fidelity on the other platform: `::warning` lines print literally on GitLab; `GITHUB_STEP_SUMMARY` is unset there; GitLab report artifacts need a YAML declaration.
- Task 3.x emits `::error title=Task '<t>' failed::` automatically when `GITHUB_ACTIONS=true` and has `output: group` markers for `::group::`; no Taskfile change is needed for the first. Measured locally.
- Task's `sources`/`generates` fingerprint lives in `.task/` inside the workspace; on an ephemeral runner it is empty, so "up to date" never fires unless the CI file caches `.task`. Measured locally.
- `gitlab-ci-local` 4.78.0 sets `GITLAB_CI=false` (real runners set `true`) and mints no `id_tokens`; do not trust it for detection or OIDC logic.
- `act` 0.2.99 in host mode ran in an empty `hostexecutor` directory; use a container image and `--bind` to test a task call.
- Fleet, measured: 224 of 983 `run:` steps call `task` (22.8 percent; 31.7 percent excluding the generated `ocx-sh/e2e-mirror`), 214 of those in two lines or fewer. 288 inline `run:` blocks still have five or more lines.
- Dagger (1.0-beta docs, as of 2026-12) needs a container engine in the job: dind on GitLab. Treat it as an opt-in architecture, not a drop-in task runner.
- Reject "CI-agnostic" logic that branches on `GITHUB_ACTIONS`/`GITLAB_CI` inside tasks beyond output decoration; a branch on platform means the logic belongs in the CI file.
- Tool versions here: Task 3.53.1, act 0.2.99, gitlab-ci-local 4.78.0, actionlint 1.7.12.

## Findings

### 1. What the runners claim, quoted

All fetched 2026-12-11.

- Task: "A fast, cross-platform build tool inspired by Make", and it should "give everyone the same entry point—locally and in CI" ([taskfile.dev](https://taskfile.dev/)). Task fingerprints with `sources`/`generates`; `method` default is `checksum`; `run` default `always` ([schema](https://taskfile.dev/docs/reference/schema)).
- Task output page: "When `GITHUB_ACTIONS=true`, Task automatically emits an annotation when a task fails" (`::error title=Task 'build' failed::exit status 1`), and `output.group.begin`/`end` provide "the markers a CI system uses for collapsible logs", example `begin: '::group::{{.TASK}}'` ([guide/output](https://taskfile.dev/docs/guide/output)). Colour is enabled when `CI=true`.
- just: "a command runner, not a build system"; loads `.env` files; needs an `sh` unless another shell is chosen ([man](https://just.systems/man/en/)). The man page fetched had no CI section. UNVERIFIED: whether just documents a GitHub Actions setup.
- mise: "Use tasks for builds, tests, linters, development servers, and other commands that teammates and CI should run the same way" ([mise tasks](https://mise.jdx.dev/tasks/)). Dependencies "can run in parallel; their order in `depends` does not set a sequence".
- Dagger: "third-generation CI" with sandbox, scheduler, container runtime, cache and tracing "vertically integrated" ([docs.dagger.io](https://docs.dagger.io/)). Current docs (1.0-beta) describe Cloud Checks: "You do not need a CI workflow file" ([next/adopting/triggers/github-actions](https://docs.dagger.io/next/adopting/triggers/github-actions)). The classic path is the `dagger/dagger-for-github` action, documented at `@v8.4.0` with `verb` default `call`, `check`, `cloud-token` inputs ([README](https://raw.githubusercontent.com/dagger/dagger-for-github/main/README.md)).

### 2. Fleet measurement

Script: `scratch/ci-thin-pipeline/fleet.py` (PyYAML, `python3 -I`); output `scratch/ci-thin-pipeline/fleet-output.txt`. Scope: `.github/workflows/*.y*ml` and `.github/actions/*/action.y*ml` of 21 repositories under `/home/mherwig/dev/{ocx-sh,grimoire-rs}`, 205 files. A step "calls task" when its `run:` text matches `(^|[\s;&|(])task(\s|$)` (approximate; a word "task" in prose can match).

| Measure | Count |
|---|---|
| `run:` steps | 983 |
| ... calling `task` | 224 (22.8 percent) |
| ... of those, 2 lines or fewer | 214 |
| inline `run:` steps | 759 |
| ... inline with 5 or more lines | 288 |
| `run:` steps excluding generated `ocx-sh/e2e-mirror` (277 steps, 0 task calls) | 706; 224 call task (31.7 percent); 183 inline with 5+ lines |
| `arduino/setup-task`-style setup steps | 42 |
| files referencing `secrets.` | 129 of 205 |
| steps referencing `secrets.` | 303 |
| files with `id-token: write` | 58 |
| `run:` bodies touching `ACTIONS_ID_TOKEN`* | 0 |
| `actions/cache` steps | 10 (cache-like `uses:` 39, loose regex) |
| local composite `uses: ./` | 62 |

Reading: the pattern holds where adopted (`ocx-sh/indexbot` 16 of 17 steps call task; `ocx-sh/catalog` 18 of 32) and is absent in `e2e-mirror`, `vscode`, `e2e-index`. Secrets, OIDC (`id-token: write` with no script-level token handling, so OIDC happens in actions such as login or attest steps) and caching all sit in the workflow YAML, none inside tasks. Local evidence of the credential boundary: `ocx-sh/ocx/taskfile.yml:6-16` documents that a `--bazelrc=$RUNNER_TEMP/bazel-cache.rc` startup option is derived from the file existing "never from a lane naming it" because fork PRs get no secrets and a developer shell has no `$RUNNER_TEMP`. Counts are an approximation (regex), not a census of intent.

### 3. Local experiment: one Taskfile, two platforms

Files: `scratch/ci-thin-pipeline/exp/{Taskfile.yml,.github/workflows/ci.yml,.gitlab-ci.yml,src/}`. Taskfile has `env`, `lint` (`sh -n`), `test` (deps lint), `package` (`sources`/`generates`, `tar`), `ci`. Versions: Task 3.53.1, act 0.2.99 (`-P ubuntu-latest=alpine:3.21 --pull=false --bind --container-options "-v <task dir>:/opt/task:ro"`), gitlab-ci-local 4.78.0, actionlint 1.7.12 (workflow lints clean).

GitHub (log: `scratch/ci-thin-pipeline/act-run.txt`). The whole workflow is `- run: /opt/task/task ci`.

```text
CI=true GITHUB_ACTIONS=true GITLAB_CI= WS=<workspace> PWD=<workspace>
...
::warning file=src/hello.sh,line=1::demo annotation
test ok
Summary - ### tests ok          (act rendered the GITHUB_STEP_SUMMARY write)
-rw-r--r-- 1 root root 3584 pkg.tar
Job succeeded
```

GitLab (log: `scratch/ci-thin-pipeline/glcl-run.txt`): `script: [task env, task test]` then `pack` with `needs: [check]`.

```text
CI=true GITHUB_ACTIONS= GITLAB_CI=false WS=<workspace> ...
check > ::warning file=src/hello.sh,line=1::demo annotation      (literal text, no annotation)
check > (no step summary file on this platform)
pack  exported artifacts in 54 ms     PASS check / PASS pack
```

What had to differ:

| Concern | GitHub | GitLab | Task-side consequence |
|---|---|---|---|
| detect CI | `CI=true`, `GITHUB_ACTIONS=true` | `CI=true`, `GITLAB_CI=true` on a real runner; `gitlab-ci-local` printed `GITLAB_CI=false` | branch only on `CI`, or not at all; route detection to the telemetry set |
| workspace | `GITHUB_WORKSPACE` | `CI_PROJECT_DIR` | use relative paths from the Taskfile root; never read either |
| artifact hand-off | `actions/upload-artifact` step (not run here) | `artifacts: paths:` declared in YAML; `needs:` carries it | task writes `dist/pkg.tar`; CI declares it |
| annotations | `::warning` on stdout is a workflow command ([docs](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands)); Task adds `::error` itself | literal text | a task may print them; GitLab needs `artifacts:reports` |
| step summary | `GITHUB_STEP_SUMMARY` file | none | write only if the variable is set |
| secrets | mapped with `env:` from `secrets.X` | masked/protected variables arrive as env | task reads `$TOKEN`, never the platform context |
| OIDC | `ACTIONS_ID_TOKEN_REQUEST_URL/TOKEN`, needs `id-token: write` | `id_tokens:` creates a named variable | not testable locally (below) |

Platform features lost when the task does the work (all local, from the runs above): the GitLab run lost annotation and summary; Task's automatic `::error` annotation fired only under `GITHUB_ACTIONS=true` (`scratch/ci-thin-pipeline/task-annotation.txt`: plain run, no annotation; `GITHUB_ACTIONS=true`, `::error title=Task 'boom' failed::exit status 1`; `GITLAB_CI=true`, none).

Fingerprint cache (`scratch/ci-thin-pipeline/task-fingerprint.txt`): first `task package` runs `tar`; second prints `Task "package" is up to date`; after `rm -rf .task` it runs again. `.task/` sits in the workspace, so a fresh runner always rebuilds unless `.task` (or the declared `generates`) is restored by `actions/cache` or GitLab `cache:`.

OIDC under `gitlab-ci-local` (`scratch/ci-thin-pipeline/glcl-oidc.txt`): a job with `id_tokens: MY_TOKEN: {aud: ...}` prints `token-set=` (empty), `CI_JOB_JWT_V2=` empty, `ACTIONS_ID_TOKEN_REQUEST_URL=unset`. The local emulator mints no token, so token logic is NOT MEASURED; the experiment that settles it is a hosted job on a scratch project that prints the claim names of the JWT payload.

Other gaps: `act` host mode (`-P ubuntu-latest=-self-hosted`) ran every step in an empty `~/.cache/act/<hash>/hostexecutor` (`ls -la` showed an empty directory, Task reported "No Taskfile found"), and `actions/checkout` there tries to fetch the real repository over the network. Use a container image with `--bind`. Alpine has no `bash`, so a step needs `shell: sh`. `GITHUB_STEP_SUMMARY` handling worked, `actions/cache` and `upload-artifact` were not exercised (NOT MEASURED).

### 4. What only the platform provides

A script inside the job cannot do these; the CI file must.

- OIDC: GitHub's job reads `ACTIONS_ID_TOKEN_REQUEST_URL` and `ACTIONS_ID_TOKEN_REQUEST_TOKEN`, and "Without `id-token: write`, the OIDC JWT ID token cannot be requested" ([OIDC reference](https://docs.github.com/en/actions/reference/security/oidc)). GitLab declares tokens with the `id_tokens` keyword and uses them by key name in `script` ([ID token auth](https://docs.gitlab.com/ci/secrets/id_token_authentication/)); the default `aud` is the GitLab instance domain. The permission or keyword is a CI-file statement, so a task that needs a token takes it as a parameter.
- Caching: `actions/cache` with `key`/`restore-keys`, branch scoping ("cannot restore caches created for child branches or sibling branches"), 10 GB per repository, eviction after 7 days unused ([caching reference](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)). GitLab `cache:` is per job ("Otherwise it is disabled"), paths relative to the project directory, runner-local unless distributed S3 cache is enabled ([GitLab caching](https://docs.gitlab.com/ci/caching/)). A task should only read and write a path; the key and the restore belong to the CI file. GitHub's `cache-mode` section exists on the caching page (quoted: "Use the `cache-mode` workflow key to grant jobs the least amount of cache access they need"); owned by `gha-cache-artifact-trust`.
- Service containers: `services:` on a Linux runner only; reachable by label in a container job, by `localhost:<port>` with mapped ports otherwise ([GitHub](https://docs.github.com/en/actions/using-containerized-services/about-service-containers)); GitLab services are reached by hostname or alias and inter-service networking needs `FF_NETWORK_PER_BUILD` ([GitLab services](https://docs.gitlab.com/ci/services/)). The task reads a host and port from env, not a hard-coded name: the name differs per platform.
- Reports: GitLab `artifacts:reports:junit` is declared in YAML and the job must create the file ([unit test reports](https://docs.gitlab.com/ci/testing/unit_test_reports/), [report types](https://docs.gitlab.com/ci/yaml/artifacts_reports/)). GitHub annotations and `GITHUB_STEP_SUMMARY` come through stdout or a file ([workflow commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands)); each step summary is capped at 1 MiB. The task writes the neutral report file; the CI file wires it.
- Secrets: GitHub does not pass secrets to the runner for fork-triggered workflows except `GITHUB_TOKEN` ([using secrets](https://docs.github.com/en/actions/how-tos/security-for-github-actions/security-guides/using-secrets-in-github-actions)); the `secrets` context is unavailable inside composite actions and must come in as an input ([contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)). GitLab variables arrive "as environment variables", masked values need 8+ chars on one line, and protected variables reach only protected refs ([variables](https://docs.gitlab.com/ci/variables/)). A task therefore must tolerate an absent credential (the `ocx` pattern above).
- Matrix and fan-out: GitLab `parallel:matrix` creates one job per combination and exposes values as variables ([matrix expressions](https://docs.gitlab.com/ci/yaml/matrix_expressions/)); GitHub `strategy.matrix` is in the `matrix` context ([contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)). A task accepts the axis as a variable (`task test OS=...`); fan-out stays in CI.
- Not covered by a task: triggers, `concurrency`, environment approvals, `timeout-minutes`, runner labels, path filters and `rules:`. These decide whether the job runs.

### 5. Dagger is a different trade-off

- Engine: on GitHub "The Dagger CLI attempts to find an existing Dagger Engine or spins up a new one inside the GitHub Actions runner" ([0.16 GitHub page](https://docs.dagger.io/0.16/ci/integrations/github-actions)). On GitLab the engine is "provisioned just in time" through a `docker:${DOCKER_VERSION}-dind` service with `DOCKER_HOST: tcp://docker:2376`; the Kubernetes executor must run only on nodes with pre-provisioned engines ([0.16 GitLab page](https://docs.dagger.io/0.16/ci/integrations/gitlab)). Both pages are 0.16-era; the 1.0-beta page for GitLab returned 404 at `/ci/integrations/gitlab` and `next/adopting/triggers/gitlab` covers only Cloud Checks. UNVERIFIED: current GitLab self-hosted instructions for 1.0-beta.
- Consequence: a task runner needs a binary; Dagger needs a container runtime, privileged or dind on GitLab. Cache persists only with a persistent engine or Dagger Cloud; the docs do not describe cache on standard ephemeral runners (UNVERIFIED).
- Cloud Checks ("You do not need a CI workflow file") move the trigger into a vendor service for repos on GitHub, GitLab.com or Entire. That removes the CI file entirely, which also removes everything in section 4 from your control. Not a pattern for a published rule; mention as an alternative architecture.

### 6. The boundary rule

Decision: a command belongs in the task runner iff it is (a) meaningful on a developer machine with no CI variables set, and (b) needs no platform-issued credential, token or API. Everything else stays in CI.

Goes in the task runner: lint, format check, unit/integration test, build, package, generate, report file production, version computation, anything with branching, loops or more than a few lines, anything that also runs in a pre-commit hook.
Stays in CI: `on:`/`rules:`, `permissions`/`id_tokens`, secret mapping, `uses:` setup of toolchains and the task runner itself (version pinned), cache restore/save, artifact upload/download, services, matrix, concurrency, environments, timeouts, runner labels, publishing steps that need OIDC.
The seam: one CI step is `task <target>` (two lines at most, one `env:` block for secrets). The fleet numbers (214 of 224 task steps are 2 lines or fewer) show the shape is already in use.

### 7. One unit for two platforms

Decision: recommended pattern for the task definition, named trade-off for everything else.

- Pays off: identical local and CI behaviour, lint/test logic not copy-pasted across `.github/workflows/` and `.gitlab-ci.yml`, migration between platforms keeps the logic. The task layer is CI-agnostic by construction.
- Costs: (1) the task runner binary must be installed in every job (42 fleet steps set up Task); (2) platform features degrade (section 3 table); (3) the log becomes the runner's log, not the platform's per-step structure, so use `output: group` markers on GitHub only; (4) local emulators differ from real runners (`GITLAB_CI=false`, no OIDC); (5) cache keys and fingerprints (`.task/`) are CI-file concerns that a task cannot declare.
- A dual-platform repository needs two thin CI files plus a shared Taskfile; do not attempt a generated lowest-common-denominator CI file unless generation is already owned (see `gha-generated-workflows`).

## Normative guidance candidates

1. **Every `run:`/`script:` step with real logic calls a task target.** A step longer than 5 lines of shell moves to the task runner. Rationale: reproducible locally; 183 of 706 non-generated fleet steps break this. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r awk 'FNR==1{n=0} /run: *[|>]/{n=1; c=0; next} n&&/^ *[a-z-]+:/{n=0} n{c++; if(c>5) print FILENAME": "FNR}'` (reading heuristic: a `run: |` body over 5 lines).
2. **A CI step is `task <target>` plus an `env:` block; no other logic.** Rationale: the seam stays inspectable. Verify: read each step that has `run:` and confirm it is one command; `git ls-files -z '.github/workflows/*.yml' '.gitlab-ci.yml' | xargs -0 -r grep -nE '^\s+(- )?(run|script):'` lists candidates.
3. **Tasks never read platform context.** No `GITHUB_*`, `CI_*` (GitLab), `RUNNER_*` in a task body beyond `CI` and output decoration. Rationale: platform branching in a task means the logic belongs in the CI file. Verify: `git ls-files -z 'Taskfile*.yml' 'taskfiles/*' 'justfile' | xargs -0 -r grep -nE 'GITHUB_|GITLAB_CI|CI_PROJECT|RUNNER_'`; each hit needs a justification comment.
4. **Tasks never upload, mint tokens, or call platform APIs.** Rationale: only the platform provides these (section 4). Verify: `git ls-files -z 'Taskfile*.yml' 'taskfiles/*' | xargs -0 -r grep -nE 'ACTIONS_ID_TOKEN|id_tokens|upload-artifact|gh api|glab '`.
5. **Secrets enter tasks as environment variables mapped in the CI step; the task works without them.** Rationale: fork PRs and developer shells have none ([using secrets](https://docs.github.com/en/actions/how-tos/security-for-github-actions/security-guides/using-secrets-in-github-actions)). Verify: run the task with the variable unset; `grep -nE '\$\{\{ *secrets\.' ` must appear only in `env:` blocks, never inside `run:` text.
6. **Cache restore/save and the cache key stay in the CI file; the task only reads and writes a declared path.** Verify: `git ls-files -z 'Taskfile*.yml' 'taskfiles/*' | xargs -0 -r grep -nE 'actions/cache|cache-from|restore-keys'` returns nothing.
7. **If a Taskfile uses `sources`/`generates` and CI wants the skip, cache `.task/` explicitly.** Rationale: the fingerprint lives in the workspace, so a fresh runner rebuilds (measured). Verify: grep the CI file for `.task` next to `cache`; otherwise drop the up-to-date claim.
8. **Pin the task runner version in the CI setup step, same as any action.** Verify: the setup step carries a full version (`version: 3.53.1`) or SHA; `grep -nE 'setup-task' ` then read the `with:`.
9. **Reports are files; the CI file declares them.** The task writes JUnit XML to a fixed path; GitHub uploads or summarises it, GitLab declares `artifacts:reports:junit`. Verify: `grep -nE 'reports:' .gitlab-ci.yml` matches a path a task creates.
10. **Service endpoints come from env, not hard-coded service names.** Rationale: GitHub label versus GitLab alias differ. Verify: `grep -nE '(localhost|postgres|redis|mysql):[0-9]+' Taskfile*.yml taskfiles/*` returns nothing.
11. **Do not trust a local emulator for detection or OIDC.** `gitlab-ci-local` 4.78.0 set `GITLAB_CI=false`; it mints no `id_tokens`. Verify (reading heuristic): a rule that cites a local run for token behaviour is rejected; require a hosted run.
12. **Dual-platform repos share the Taskfile and keep two CI files.** Verify: one `Taskfile.yml` and both `.github/workflows/` and `.gitlab-ci.yml`; no `if: github.*` logic in the GitLab file's tasks.
13. **Decorate output per platform only through Task's own switches** (`output: group` with `::group::` on GitHub, automatic `::error` on `GITHUB_ACTIONS=true`). Verify: a Taskfile `output:` block uses `begin`/`end` that the target platform understands; do not echo `::` commands by hand in tasks that also run on GitLab (they print literally).
14. **Dagger is allowed only when the job has a container engine and the repo owns that cost.** Verify: GitLab job has a `docker:*-dind` service or a pre-provisioned engine; otherwise use a task runner.

## AI-agent angle

| Mistake an LLM makes | Why | Smallest mechanical check |
|---|---|---|
| Writes a 30-line `run: |` and also a Taskfile with the same commands | copies the workflow idiom | rule 1 awk; diff the command sets |
| Puts `${{ secrets.X }}` into a Taskfile or `run:` body | thinks Task templates GitHub contexts | `grep -n 'secrets\.' Taskfile*.yml` |
| Reads `GITHUB_WORKSPACE`/`CI_PROJECT_DIR` inside tasks | portability by detection | rule 3 grep |
| Echoes `::error::` by hand in a shared task, assuming annotations on GitLab | GitHub-only syntax | run the task under `gitlab-ci-local`; look for the literal `::` |
| Adds `if [ "$GITLAB_CI" = true ]` branches and trusts a local emulator | the emulator printed `false` | rule 11 |
| Declares `sources`/`generates` and expects CI to skip | does not know `.task/` is workspace-local | rule 7 |
| Uses `just` or `mise` on Windows runners without a shell setting | just needs `sh` unless configured | confirm `set shell` or a Windows-capable runner |
| Wraps `actions/upload-artifact` in a task via the `gh` CLI | "move everything into the task" | rule 4 grep |
| Assumes Dagger is "just another task runner" | docs now sell it as a CI platform | rule 14 |

## Contested / evolving

- "All logic in the task runner" versus "CI-native features first": the fleet shows 22.8 percent of steps call task, the rest are setup, upload and publish steps that must stay. The defensible line is the seam in section 6, not a percentage.
- Dagger moved in 2026 from a per-CI integration (`dagger-for-github`, dind on GitLab) to Cloud Checks ("no CI workflow file"), 1.0-beta docs as of 2026-12. Trend: engine-owned CI. The GitLab 1.0-beta page was not found; re-check before citing.
- Task added CI behaviours (automatic `::error` on `GITHUB_ACTIONS=true`, colour on `CI=true`); the page documents only GitHub. A GitLab-equivalent is not documented (UNVERIFIED beyond the local run showing none).
- `mise` tasks positioned as the CI-and-local entry point; `just` documents no CI setup on the fetched page. Task is the only runner in the fleet (42 setup steps); the choice is a project convention, not a researched ranking.
- `act` is a convenience, not a fidelity guarantee: version 0.2.99 here needed a container image to see the workspace; re-measure on upgrade.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://taskfile.dev/ | Task home page | 2026-12 fetched | Stated CI goal, platforms |
| https://taskfile.dev/docs/reference/schema | Task schema reference | 2026-12 | `sources`, `generates`, `method`, `run`, `output.group` |
| https://taskfile.dev/docs/guide/output | Task output guide | 2026-12 | Automatic `::error` on GitHub, `::group::` markers |
| https://just.systems/man/en/ | just manual | 2026-12 | Command-runner scope, `.env`, shell |
| https://mise.jdx.dev/tasks/ | mise tasks docs | 2026-12 | Task forms, CI statement |
| https://docs.dagger.io/ | Dagger home (1.0-beta) | 2026-12 | Positioning as CI |
| https://docs.dagger.io/next/adopting/triggers/github-actions | Dagger Cloud Checks | 1.0-beta | No workflow file |
| https://docs.dagger.io/0.16/ci/integrations/github-actions | Dagger GitHub integration | 0.16 era | Engine on the runner |
| https://docs.dagger.io/0.16/ci/integrations/gitlab | Dagger GitLab integration | 0.16 era | dind, `DOCKER_HOST`, Kubernetes |
| https://raw.githubusercontent.com/dagger/dagger-for-github/main/README.md | dagger-for-github README | v8.4.0 | Inputs and versions |
| https://docs.github.com/en/actions/reference/security/oidc | GitHub OIDC reference | 2026-12 | `ACTIONS_ID_TOKEN_*`, `id-token: write` |
| https://docs.gitlab.com/ci/secrets/id_token_authentication/ | GitLab ID tokens | 2026-12 | `id_tokens`, `aud` |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands | GitHub workflow commands | 2026-12 | Annotations, summary file, 1 MiB cap |
| https://docs.gitlab.com/ci/yaml/artifacts_reports/ | GitLab report types | 2026-12 | Declared in YAML |
| https://docs.gitlab.com/ci/testing/unit_test_reports/ | GitLab JUnit reports | 2026-12 | Job must create the file |
| https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching | GitHub dependency caching | 2026-12 | Key, scope, 10 GB, 7 days, `cache-mode` |
| https://docs.gitlab.com/ci/caching/ | GitLab caching | 2026-12 | Per-job, project-relative, runner-local |
| https://docs.github.com/en/actions/using-containerized-services/about-service-containers | GitHub service containers | 2026-12 | Linux only, hostnames |
| https://docs.gitlab.com/ci/services/ | GitLab services | 2026-12 | Aliases, `FF_NETWORK_PER_BUILD` |
| https://docs.github.com/en/actions/reference/workflows-and-actions/variables | GitHub default variables | 2026-12 | `CI`, `GITHUB_ACTIONS`, `RUNNER_TEMP` |
| https://docs.gitlab.com/ci/variables/predefined_variables/ | GitLab predefined variables | 2026-12 | `GITLAB_CI`, `CI_PROJECT_DIR` |
| https://docs.github.com/en/actions/reference/workflows-and-actions/contexts | GitHub contexts | 2026-12 | `secrets` not in composite, `matrix` |
| https://docs.github.com/en/actions/how-tos/security-for-github-actions/security-guides/using-secrets-in-github-actions | GitHub secrets guide | 2026-12 | Fork behaviour |
| https://docs.gitlab.com/ci/variables/ | GitLab variables | 2026-12 | Masking, protected |
| https://docs.gitlab.com/ci/yaml/matrix_expressions/ | GitLab parallel:matrix | 2026-12 | Fan-out as variables |
| Local: `scratch/ci-thin-pipeline/` | Fleet script, Taskfile, workflow, `.gitlab-ci.yml`, run logs | 2026-12-11 | Evidence for sections 2 and 3 |
