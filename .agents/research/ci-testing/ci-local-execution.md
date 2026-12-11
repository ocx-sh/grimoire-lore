---
title: What act and gitlab-ci-local execute faithfully, and when a local run is evidence
topic: ci-local-execution (group ci-testing, wave 1)
agent: ci-local-execution
model: sonnet
date_researched: 2026-12-11
sources_count: 28
scope: |
  Covers act 0.2.99 (2026-11-28) and gitlab-ci-local 4.78.0 (2026-12-08): measured fidelity of 17 GitHub and 18 GitLab
  features against a planted repo and project, image sizes, wall times, and a decision table for the authoring skills
  and the `ci-diagnose` reproduction ladder. Does NOT cover step-runner / GitLab Functions local runs (cite
  `.agents/research/ci-gitlab-functions/gl-functions-run-local.md`), nor unit-testing a published action or component
  (dives gha-unit-test-release and gl-component-test-release cite the table here). No scout conflict is assigned to this slug;
  conflict 14 (composite `required: true`) is answered for the act side only.
---

# What act and gitlab-ci-local execute faithfully, and when a local run is evidence

All fixtures, logs and runner scripts: `.agents/research/ci-testing/scratch/ci-local-execution/` (call it `$S`):
`gh/` (GitHub repo), `gl/` (GitLab project), `glr/` (remote-component probe), `out/` (31 raw logs),
`run-act.sh`, `run-gcl.sh`, `setup-note.txt`. The nested `.git` directories were removed after the runs (re-create per `setup-note.txt`).

## Table of contents

- [Summary](#summary)
- [Findings](#findings)
  - [1. Versions, images, wall times](#1-versions-images-wall-times)
  - [2. act: what the maintainers say it skips](#2-act-what-the-maintainers-say-it-skips)
  - [3. act: measured fidelity table](#3-act-measured-fidelity-table)
  - [4. act: the three traps that look like success](#4-act-the-three-traps-that-look-like-success)
  - [5. gitlab-ci-local: measured fidelity table](#5-gitlab-ci-local-measured-fidelity-table)
  - [6. gitlab-ci-local: the traps that look like success](#6-gitlab-ci-local-the-traps-that-look-like-success)
  - [7. What a local run may and may not claim (decision table)](#7-what-a-local-run-may-and-may-not-claim-decision-table)
  - [8. The ci-diagnose reproduction ladder](#8-the-ci-diagnose-reproduction-ladder)
  - [9. Exact command lines](#9-exact-command-lines)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

- A green local run proves YAML wiring and script logic only: expression evaluation, `needs` outputs, matrix expansion, composite and reusable-workflow plumbing, `rules` on supplied variables, include and component interpolation. It never proves permissions, tokens, triggers, concurrency, timeouts, caching scope or runner tooling.
- act 0.2.99 ignores `concurrency`, `timeout-minutes`, `permissions`, `continue-on-error`, `environment`, OIDC and step summaries ([not_supported](https://nektosact.com/not_supported.html)); a job with `timeout-minutes: 1` slept 75 s and passed (`out/act-timeout.txt`).
- act injects the developer's own `gh` credential as `GITHUB_TOKEN` when none is supplied ([root.go:434-437](https://github.com/nektos/act/blob/9ae6f10002ba61c3af7112d2a2df1458e22d872a/cmd/root.go#L434-L437)); measured: `len=40` with gh configured, `len=0` with `GH_CONFIG_DIR=/nonexistent`. Always pass an explicit dummy.
- The act default image (`catthehacker/ubuntu:act-latest`, 2.35 GB on disk) lacks `gh`, `aws`, `az`, `pwsh`, `dotnet`, `java`, `go`, `cargo`; the GitHub `ubuntu-24.04` image lists all of them ([Ubuntu2404-Readme](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md)). A "command not found" under act is not a bug in the workflow; a pass does not prove tools exist.
- `act --matrix v:z` (a value not in the matrix) ran zero jobs and exited 0; a green exit with no job lines is a failure of the test, not a pass.
- gitlab-ci-local 4.78.0 runs real containers, so `image:` tooling is faithful (alpine had no `bash`, `git`, `curl`: same on GitLab); it implements `rules`, `needs`, dotenv, artifacts, cache, services, `spec:inputs` validation, local and remote `include: component`.
- gitlab-ci-local does NOT apply `workflow:rules` suppression (only its `variables`, [parser.ts:136-150](https://github.com/firecow/gitlab-ci-local/blob/ee59143a698245ac96614579ddafd8c96da9c618/src/parser.ts#L136-L150)), ignores `resource_group`, `timeout`, `id_tokens`; `CI_COMMIT_REF_PROTECTED` is hard-coded `"false"` and `CI_JOB_TOKEN` is empty.
- Naming jobs on the gitlab-ci-local command line bypasses `rules`: `mr_only` (`CI_PIPELINE_SOURCE == "merge_request_event"`) ran on a push when named, and was skipped in the unnamed run.
- Local component testing works without a push: `include: component: gitlab.com/<group>/<project>/<name>@$CI_COMMIT_SHA` with the git remote set to `<group>/<project>` resolves to the working tree ([parser-includes.ts:276-283](https://github.com/firecow/gitlab-ci-local/blob/ee59143a698245ac96614579ddafd8c96da9c618/src/parser-includes.ts#L276-L283)).
- Untracked files are not synced into gitlab-ci-local isolated jobs ([README Quirks](https://github.com/firecow/gitlab-ci-local/blob/master/README.md)): `git add` the fixture before the run or the job sees nothing.
- Services differ by networking: act host-networks the job, so a service answers on `localhost:<mapped port>` and `http://web:80` fails to resolve; gitlab-ci-local resolves the service alias. Both match their platform's documented mode.
- A job-level `if:` on a missing payload field evaluates silently: `github.event.pull_request.head.repo.fork == false` was true with no event file, because null coerces to 0 and false to 0 ([expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions)). Always pass `-e` with a realistic payload.
- Reproduction ladder for `ci-diagnose`: static lint, then local tool (only for logic faults), then hosted debug re-run of the same SHA, then a hosted scratch branch (any permission, trigger, token, cache-scope, concurrency or runner-image symptom). A fix is verified only by the hosted rung.
- Wall time is not the reason to skip the hosted rung: local full GitHub fixture 84 s of which 75 s was the unenforced sleep; the ladder's rung 1 saves minutes only when the fault is logic.

## Findings

### 1. Versions, images, wall times

Fetched and run 2026-12-11 on Linux 6.8 / Docker 29.10.0, node 26.13.1.

| Item | Observed | Evidence |
|---|---|---|
| act | `act version 0.2.99`, GitHub release published 2026-11-28 | `~/.cache/research-lang/ci-tools/act/act --version`; [releases API](https://api.github.com/repos/nektos/act/releases/latest) |
| gitlab-ci-local | `4.78.0`, published 2026-12-08 | `gitlab-ci-local --version`; [releases API](https://api.github.com/repos/firecow/gitlab-ci-local/releases/latest) |
| act default mapping (no flag, source) | `ubuntu-latest` -> `node:16-buster-slim` (micro) | [cmd/platforms.go:9](https://github.com/nektos/act/blob/9ae6f10002ba61c3af7112d2a2df1458e22d872a/cmd/platforms.go#L9); a first run without `-P` printed `Start image=node:16-buster-slim` (`out/act-a.txt` first attempt) |
| act medium image | `catthehacker/ubuntu:act-latest`, 2.35 GB on disk (583 MB content), created 2026-12-08, digest `sha256:db781e88...`; `/etc/os-release` = Ubuntu 26.04.1 LTS; node 24.23.0 at `/opt/acttoolcache` | `docker images`, `docker image inspect`; `out/act-j-env_probe.txt` |
| GitLab job image | `alpine:3.22` 26.3 MB; `nginx:alpine` 103 MB service; `firecow/gitlab-ci-local-util` 125 MB | `docker images` |
| act wall, one trivial job | 0.7 to 2.4 s warm (image local, `--pull=false`) | `out/act-j-*.txt` last line |
| act wall, jobs that clone an action | 22.7 s (upload/download-artifact), 31.6 s (cache x2) first time | `out/act-j-art_down.txt`, `out/act-j-cache_restore.txt` |
| act wall, whole 18-job workflow | 84.4 s, of which 75 s was the `timeout` job's sleep | `out/act-full.txt` |
| gitlab-ci-local wall, 4-way matrix + services + gates | 17.1 s; each job spends 1 to 5 s "copied to docker volumes" | `out/gcl-full.txt` |
| gitlab-ci-local wall, whole 19-job pipeline | 85.4 s, 75 s the unenforced sleep | `out/gcl-unnamed.txt` |
| act `--pull` default | `true`: pulls the image on every run; use `--pull=false` or `--action-offline-mode` offline | [runners](https://nektosact.com/usage/runners.html) |

GitHub's side of the image gap, fetched 2026-12: the `ubuntu-24.04` image (version 20261129.29.1) lists GitHub CLI 2.106.0, jq 1.7, yq 4.54.3, AWS CLI 2.42.5, Azure CLI 2.93.0, PowerShell 7.6.10, .NET SDKs 8 to 11, Java 8/11/17/21/25, Go, Rust/Cargo, Docker 28.0.4, Node 22.23.5 ([Ubuntu2404-Readme](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md)). `ubuntu-latest` moved to 26.04 in 2026 (scout conflict 13, owned by gha-concurrency-cost); the act image already reports 26.04.1, but its package set is not the runner image's.

### 2. act: what the maintainers say it skips

Quoted from [not_supported](https://nektosact.com/not_supported.html) (read 2026-12-11), list headed "Planned":

- "`concurrency` is ignored", "`run-name` is ignored", "Step summary not processed", "Problem matcher ignored", "Annotations ignored", "Incomplete `github` context"
- "`job.permissions` ignored", "`job.timeout-minutes` ignored", "`job.continue-on-error` ignored"
- "Openid Connect url is not defined"
- "`job.environment` ignored and scoping secrets by deployment environment is not supported"
- "Run steps cancellation not implemented"

Behaviour that matters, from [usage](https://nektosact.com/usage/index.html): "`act` has basic event support"; running without an event "will run with event `push`"; "To partially simulate `pull_request` event, you have to provide at least `head_ref` and `base_ref`"; "If your workflow relies on passed event properties, you will have to provide the required properties in the event file"; "If your workflow depends on this token, you need to create a personal access token and pass it to `act` as a secret"; "Currently the artifacts server is not started automatically with act"; "Not supported v4 features are to download artifacts from a different run, workflow or repository"; `--matrix`: "you can't add new values ... It will simply ignore it"; "Act adds a special environment variable `ACT` ... You cannot use this method in job level if conditions". Images ([runners](https://nektosact.com/usage/runners.html)): "These default images do not contain all the tools that GitHub Actions offers by default in their runners."

### 3. act: measured fidelity table

Fixture `$S/gh/.github/workflows/ci.yml` (+ `reuse.yml`, `svc2.yml`, composite `.github/actions/greet/action.yml`). Each row run with `run-act.sh <tag> <event> -j <job>` (so act also runs the job's `needs`); log `out/act-<tag>.txt`. Faithful: yes = observed equals the documented hosted behaviour; partial = core logic equal, a stated aspect not modelled; no = diverges or absent.

| Feature | Expected on GitHub (doc) | Observed under act 0.2.99 | Faithful |
|---|---|---|---|
| Matrix with `exclude` | 2 jobs for `v:[a,b,c]` minus `c` ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): matrix max 256 jobs) | `matrix-1`, `matrix-2` ran (`Matrix: map[v:a]`, `map[v:b]`), 1.4 s | yes |
| `--matrix v:b` | not an Actions feature | only `v:b` ran; `--matrix v:z` ran zero jobs, `rc=0`, 0.7 s (`out/act-mx2.txt`) | partial: silent empty run |
| `needs` + job outputs | `needs.prod.outputs.val` = 42 | `got 42` | yes |
| Failing job + downstream gate | "If a job fails or is skipped, all jobs that need it are skipped unless the jobs use a conditional expression" ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)) | `gate_default` produced no log line at all (skipped silently), `gate_always` (`if: always()`) ran with `needs.fail.result` = `failure`, process `rc=1` | yes (skip is not announced) |
| Cache save then restore (`actions/cache@v4`) | exact miss, prefix `restore-keys` hit, `cache-hit` false | `Cache not found for input keys: k-1-1, k-`, post step saved `k-1-1`; next job restored via restore-key: `Cache restored from key: k-1-1`, `cache-hit=false`, file present | partial: key logic yes; branch/ref scoping, size cap and eviction not modelled (UNVERIFIED in act source) |
| Artifacts between jobs (`upload/download-artifact@v4`) | file round-trips | works only with `--artifact-server-path <dir>`; `payload` read back, digest verified; artifact URL printed is `github.com/nektos/act/actions/runs/1/...` | partial: yes with flag, no cross-run download |
| Service container | on a runner-direct job: `localhost:<port>` with `ports:` mapping ([service containers](https://docs.github.com/en/actions/using-containerized-services/about-service-containers)) | `localhost:8089` -> `http=200`; `http://web:80` -> `Could not resolve host: web` (job container uses `network="host"`) | yes for runner-direct; job-in-`container:` hostname form UNVERIFIED |
| Local reusable workflow, inputs, outputs, secrets | `needs.reuse_call.outputs.res` = `reuse:x:tok=true` | identical | yes |
| Local composite action, outputs | `hello-[bob]` | identical | yes |
| Composite `required: true` input omitted | "Actions using `required: true` will not automatically return an error if the input is not specified" ([metadata-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax)) | ran, output `hello-[]`, no error (`out/act-j-composite.txt`) | yes (answers scout conflict 14, act side; hosted run not done) |
| Job `if:` on event data | true only for same-repo PR | push: skipped; `-e pr.json` (fork false): ran; `-e pr-fork.json`: skipped; no `-e`: RAN | yes with payload; trap without (section 4) |
| `concurrency` group + `cancel-in-progress` | later run cancels earlier | key accepted, "ignored" per docs; single run only, cancellation NOT exercised | no (docs) |
| Secrets from file | `secrets.MYTOK != ''` true | `--secret-file .secrets` -> `MYTOK set=true`; value masked as `***` in step echo | yes |
| `GITHUB_TOKEN` | per-run token, scoped by `permissions` | absent from `.secrets`: act fills it from `gh` (`len=40`); with `GH_CONFIG_DIR=/nonexistent` `len=0` | no (real broad credential, `permissions` ignored) |
| OIDC (`ACTIONS_ID_TOKEN_REQUEST_URL`) | issuer `https://token.actions.githubusercontent.com` ([OIDC](https://docs.github.com/en/actions/concepts/security/openid-connect)) | `OIDC url=[]` | no, impossible locally |
| `timeout-minutes: 1` | cancels after 1 minute (default 360, [workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)) | `sleep 75` completed, job succeeded, 76.8 s | no |
| Runner tooling | gh, aws, az, pwsh, dotnet, java, go, cargo present | `gh aws az pwsh dotnet java go cargo` MISSING; git, jq, curl, python3, docker, yq, make, zip present | no |
| Runner identity env | github-hosted runner | `GITHUB_ACTOR=nektos/act`, `ACT=true`, `RUNNER_ENVIRONMENT` empty, `CI=true`, `GITHUB_ACTIONS=true` | partial |

Fleet relevance (`.agents/research/ci-audit/fleet-github-shape.md`): `concurrency` is set on 122 of 201 core workflows, `timeout-minutes` is absent on 409 of 522 core jobs, 47 of 48 job-level `uses:` are local reusable workflows, and 16 of 17 `action.yml` are composite. Local reuse and composite wiring is the one area where act is strong and the fleet leans on it; concurrency and timeouts, which the fleet sets heavily, are the two things act cannot confirm.

### 4. act: the three traps that look like success

1. Empty selection is green. `act push -j matrix --matrix v:z`: no job ran, `rc=0` (`out/act-mx2.txt`). A script that checks only the exit code reads this as a pass. Count the `Job succeeded` lines.
2. Missing payload is silently truthy. `github.event.pull_request.head.repo.fork == false` ran the job under `act pull_request` with no `-e` (`out/act-ev3.txt`). GitHub coerces "If the types do not match ... to a number", and the table maps null to `0` and `false` to `0` ([expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions)); the docs also say a nonexistent property "will evaluate to an empty string" ([contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)). On GitHub the payload always carries the field, so the local result is a property of the incomplete fixture.
3. The token is real. With no `GITHUB_TOKEN` secret, act 0.2.99 calls `gh.GetToken` and injects the result ([root.go:434-437](https://github.com/nektos/act/blob/9ae6f10002ba61c3af7112d2a2df1458e22d872a/cmd/root.go#L434-L437)). A workflow that calls the API runs with the developer's scopes, not a least-privilege job token, and a leaked log leaks a credential. Passing `-s GITHUB_TOKEN=local-dummy` (or `GH_CONFIG_DIR=/nonexistent`) removes it; only the second was measured.

Also observed: act leaves the job container and its `-env` volume behind after a failed job (`act-ci-fail-...` stayed `Up`); remove with `docker rm -f` and `docker volume rm` after failure runs.

### 5. gitlab-ci-local: measured fidelity table

Fixture `$S/gl/.gitlab-ci.yml` (+ `templates/greet.yml` component with `spec:inputs`, `include/shared.yml`, `.gitlab-ci-local-variables.yml`), git remote `git@gitlab.com:grp/proj.git`. Runs via `run-gcl.sh <tag> ...`, logs `out/gcl-<tag>.txt`. Default executor for jobs with `image:` is Docker.

| Feature | Expected on GitLab (doc) | Observed under gitlab-ci-local 4.78.0 | Faithful |
|---|---|---|---|
| `parallel:matrix` (2x2) | 4 jobs | `mx: [a,x]` `[a,y]` `[b,x]` `[b,y]` all PASS, 5.5 to 7.4 s each, concurrent | yes |
| `needs` + `artifacts` + `reports:dotenv` | `VAL=42` visible in `cons` | `needs VAL=42`, `payload` read from artifact | yes |
| Failing job + downstream gates | default `on_success` job after a failed stage does not run; `when: on_failure` and `when: always` do (GitLab `when` section not fetched verbatim: UNVERIFIED quote; behaviour is the documented default) | `gate_default` never started, `gate_failure` and `gate_always` ran, pipeline `rc=1` | yes |
| Cache push then pull | `cache:key k1` restored by a later job | `cache created in '.gitlab-ci-local/cache/k1'`; later `imported cache 'k1'`, `cachedir/f` = `hi` | partial: key and paths yes; remote cache backend, protected-branch cache separation not modelled |
| Cache raced by `needs: []` | job starts immediately, may miss | `cache_restore` started with `prod`, printed `no cache` | yes (ordering is faithful) |
| Artifacts between jobs | restored from producer | `exported artifacts`, `imported artifacts`; shell-executor copies into host cwd ([README](https://github.com/firecow/gitlab-ci-local/blob/master/README.md): "Shell executor jobs copies artifacts to host/cwd directory") | yes |
| Service container + alias | `http://web/` reachable | `started service image: nginx:alpine with aliases: web, nginx`, healthcheck passed 3.11 s, `wget http://web/` returned HTML | yes |
| `include: local` + `extends` | merged | `shared before_script` printed in every matrix job | yes |
| `include: component` (own repo) | resolves `templates/greet.yml` | `component: gitlab.com/grp/proj/greet@$CI_COMMIT_SHA` resolved locally: `component greet tone=hello who=bob count=1 ver=<sha>` | yes (local only when project path equals the git remote and ref equals the commit SHA) |
| `include: component` (remote) | semver range resolved | `gitlab.com/components/secret-detection/secret-detection@~latest` -> `downloaded components/secret-detection 2.4.1 ... in 2 s`, job `secret_detection` listed (`$S/glr`) | yes |
| `spec:inputs` validation | options, type enforced | `--input tone=zzz`: "not in the list of allowed options"; `--input count=abc`: "provided value is not a number" (`out/gcl-inputs.txt`); an undeclared `--input typo=1` was accepted silently | partial: hosted rejection of unknown inputs UNVERIFIED |
| `rules:if` on event variables | MR job only for MR pipelines | unnamed run on push: `mr_only` not run; `--variable CI_PIPELINE_SOURCE=merge_request_event --variable CI_MERGE_REQUEST_SOURCE_PROJECT_PATH=grp/proj`: listed; with `...=other/fork`: not listed | yes, with a predefined-variable override warning |
| Naming jobs on the CLI | n/a | `... mr_only protected_only` ran both despite `when: never` per `--list-all` | no (trap, section 6) |
| `workflow:rules` | "When no rules evaluate to true, the pipeline does not run" ([yaml](https://docs.gitlab.com/ci/yaml/)) | on branch `feat` (no rule matches) 15 `on_success` jobs still listed | no ([parser.ts:136-150](https://github.com/firecow/gitlab-ci-local/blob/ee59143a698245ac96614579ddafd8c96da9c618/src/parser.ts#L136-L150) uses only `variables`) |
| Protected-ref rules | `CI_COMMIT_REF_PROTECTED` "`true` if the job is running for a protected reference" ([predefined](https://docs.gitlab.com/ci/variables/predefined_variables/)) | always `false` ([predefined-variables.ts:54](https://github.com/firecow/gitlab-ci-local/blob/ee59143a698245ac96614579ddafd8c96da9c618/src/predefined-variables.ts#L54)); `--variable CI_COMMIT_REF_PROTECTED=true` flips it | partial: simulable, not real |
| `resource_group` | serialises jobs ([resource groups](https://docs.gitlab.com/ci/resource_groups/)) | accepted, no effect in the source (no match in `src/*.ts`); `serial` ran alongside others | no |
| `timeout: 1m` | job cancelled | `sleep 75; echo slept-past-timeout` printed, PASS; no `timeout` handling in `job.ts` | no |
| `id_tokens` / `CI_JOB_TOKEN` | JWT "generated by GitLab CI/CD" ([id_token_authentication](https://docs.gitlab.com/ci/secrets/id_token_authentication/)) | `CI_JOB_TOKEN=[]`, `ID_TOKEN` empty | no, impossible locally |
| Secrets from file | project and group variables | `.gitlab-ci-local-variables.yml` -> `MYTOK=set PLAIN=value`; masked/protected flags have no field in the file format | partial |
| Image tooling | whatever `image:` ships | `alpine:3.22`: `git curl jq bash` MISSING | yes (same as GitLab) |

### 6. gitlab-ci-local: the traps that look like success

1. Job names on the command line bypass `rules` (`out/gcl-full.txt`: `mr_only` and `protected_only` printed `MR_ONLY_RAN` / `PROTECTED_RAN` on a push; the unnamed run `out/gcl-unnamed.txt` skipped both). To test a rule, run unnamed with `--list` and the `--variable` set, never name the job.
2. `workflow:rules` cannot gate locally. A pipeline GitLab would not create appears fully populated. Evaluate workflow rules by reading them against the event, or hosted.
3. Untracked files vanish in isolated jobs: "Untracked and ignored files will not be synced inside isolated jobs, only tracked files are synced. Remember `git add`" ([README](https://github.com/firecow/gitlab-ci-local/blob/master/README.md)).
4. `--list` prints `Unable to retrieve default remote branch` when `refs/remotes/origin/HEAD` is unset; harmless, silence with `git remote set-head origin main`.
5. Included sources are cached: "Includes from external sources are only fetched once and cached. Use `--fetch-includes`" (README); a remote component changed upstream is not seen without it.
6. Overriding a predefined variable prints a `WARN` and needs `--ignore-predefined-vars CI_PIPELINE_SOURCE` to be quiet; the override itself works.

### 7. What a local run may and may not claim (decision table)

"Local" means act or gitlab-ci-local on a fully tracked tree with an explicit event or variable set. "Hosted" means a run on the platform.

| Claim an authoring skill wants to make | Local run is evidence | Needs a hosted run |
|---|---|---|
| Workflow / pipeline YAML parses and the graph is right | yes (plus `actionlint`, `gitlab-ci-local --list`) | no |
| `needs` outputs, job outputs, matrix expansion | yes | no |
| Composite action or component produces its outputs for given inputs | yes | no |
| Reusable workflow input, output and secret passing (local `./` path) | yes | cross-repo call, `secrets: inherit`, permission ceiling: yes |
| Missing-required-input behaviour of a composite | act: not enforced (docs agree) | the component side: yes |
| `if:` / `rules:` select the right jobs for event X | yes, if the event file or `--variable` set is complete and realistic | fork, `pull_request_target`, merge queue, schedule, protected-ref semantics: yes |
| Failure gates (`always()`, `when: on_failure`) | yes | no |
| Cache key and restore-key arithmetic | yes | scope between branches / forks, size, eviction: yes |
| Artifact handoff within one run | yes | cross-run, retention, size: yes |
| Service reachability | yes (use `localhost:<port>` under act; alias under gitlab-ci-local) | job-in-container variants: yes |
| `permissions`, `GITHUB_TOKEN` scope, `CI_JOB_TOKEN` scope | never | yes |
| OIDC / `id_tokens` | never | yes |
| `concurrency` / `resource_group` / cancelled deploys | never | yes |
| `timeout-minutes` / `timeout` | never | yes |
| Runner image tools and versions | never (act images differ; alpine is only what you chose) | yes |
| Secrets scoping by environment, masking | never | yes |
| `workflow:rules` suppresses the pipeline | never (gitlab-ci-local ignores it) | yes |
| Version-reference resolution of a published reuse unit | gitlab-ci-local resolves components (`~latest`, SHA); act resolves `@v4` by git clone | publication to the Catalog or Marketplace: yes |
| Step-runner / Functions | see [gl-functions-run-local](../ci-gitlab-functions/gl-functions-run-local.md) | runner integration: yes |

### 8. The ci-diagnose reproduction ladder

Pick the lowest rung that can show the symptom; stop at the first rung that reproduces. Rung 3 is the only one that can confirm a fix for rows marked hosted-only in section 7.

| Rung | Tool | Use when the symptom is | Cost / risk |
|---|---|---|---|
| 0 Static | `actionlint`; `zizmor`; `gitlab-ci-local --list`; the CI Lint API | a YAML, expression, schema or graph error (`unexpected key`, wrong `needs`) | seconds, no execution; lint can lag (actionlint 1.7.12 rejects newer keys: scout conflict 18) |
| 1 Local | `act` / `gitlab-ci-local` with an explicit event or `--variable` set | a script, expression, `rules`, output, matrix or include fault whose inputs you can fully state | 1 to 30 s per job; needs Docker and the images (2.35 GB for act); secrets on disk |
| 2 Hosted debug re-run | GitHub: re-run the failed job with debug logging ("anyone who has access to run a workflow can enable runner diagnostic logging and step debug logging for a workflow re-run", [debug logging](https://docs.github.com/en/actions/how-tos/monitor-workflows/enable-debug-logging); `ACTIONS_STEP_DEBUG=true`, `ACTIONS_RUNNER_DEBUG=true`). GitLab: retry with `CI_DEBUG_TRACE: "true"` | a failure that reproduces only on the platform and whose cause is in logs: tool version, token, path, network, runner | minutes; GitLab's trace "exposes all variables and secrets available to the job" ([troubleshooting](https://docs.gitlab.com/ci/variables/variables_troubleshooting/)): only where logs are private, delete the log after |
| 3 Hosted scratch branch | push a throwaway branch (GitHub) or a scratch project / MR (GitLab), minimal pipeline that isolates one variable | permissions, token scope, fork or MR event, protected refs, cache or concurrency scope, runner image, OIDC | minutes, a real pipeline run and quota; clean up the branch; never on the default branch |

Symptom to rung: "command not found" on a hosted runner and not locally -> rung 2 first, never trust act's image; 403 from `GITHUB_TOKEN` or `CI_JOB_TOKEN` -> rung 3 (local token is the developer's or empty); job skipped unexpectedly -> rung 1 with a full event file, then rung 3 for fork/protected events; stale cache -> rung 3.

### 9. Exact command lines

GitHub (act 0.2.99; a `.secrets` file with a dummy `GITHUB_TOKEN`):

```bash
# logic run: one event, explicit payload, no developer credential, local image
GH_CONFIG_DIR=/nonexistent act pull_request -W .github/workflows/ci.yml -j <job> \
  -e pr.json -P ubuntu-latest=catthehacker/ubuntu:act-latest --pull=false \
  --secret-file .secrets --artifact-server-path "$(mktemp -d)"
act -l                        # list jobs for the event; act -j <job> also runs its `needs`
# `-n` dry run exists in act's CLI but was not exercised here: UNVERIFIED
```

GitLab (gitlab-ci-local 4.78.0; commit or `git add` first):

```bash
git remote add origin git@gitlab.com:grp/proj.git   # the 'origin/HEAD' warning on --list is harmless
gitlab-ci-local --list --variable CI_PIPELINE_SOURCE=merge_request_event \
  --ignore-predefined-vars CI_PIPELINE_SOURCE          # rules: unnamed, listing only
gitlab-ci-local --needs --pull-policy if-not-present <job>   # run a job and what it needs
gitlab-ci-local --input tone=bye --list                      # component input validation
```

Incorrect and correct:

```bash
# wrong: names the job, so `rules:` is bypassed; proves nothing about the rule
gitlab-ci-local mr_only
# right: unnamed list with the event variables; the job must appear or not appear
gitlab-ci-local --list --variable CI_PIPELINE_SOURCE=merge_request_event
```

```bash
# wrong: no -e, a PR-only `if:` may be silently true; no token control; exit code only
act pull_request
# right: payload and token pinned, and count the jobs that ran
act pull_request -e pr.json -s GITHUB_TOKEN=local-dummy ... | grep -c 'Job succeeded'
```

## Normative guidance candidates

1. Rule: A skill MUST NOT report `permissions`, `GITHUB_TOKEN` scope, OIDC, `concurrency`, `timeout-minutes`, `environment` secrets, `resource_group`, `id_tokens` or `workflow:rules` behaviour as verified from an act or gitlab-ci-local run. Rationale: act documents all of them as ignored; gitlab-ci-local ignores or hard-codes them (sections 3, 5). Verify: read the skill's test step; any such claim must name a hosted run id; `git ls-files -z -- 'skills/*/SKILL.md' | xargs -0 -r grep -nE 'act|gitlab-ci-local'` and inspect each hit for a hosted counterpart.
2. Rule: Every act invocation passes an explicit `GITHUB_TOKEN` (`-s GITHUB_TOKEN=local-dummy` or a secrets-file entry; the dummy forms follow from the source condition, only `GH_CONFIG_DIR` was measured) or runs with `GH_CONFIG_DIR` pointing at an empty directory. Rationale: act 0.2.99 otherwise injects the developer's `gh` token ([root.go:434-437](https://github.com/nektos/act/blob/9ae6f10002ba61c3af7112d2a2df1458e22d872a/cmd/root.go#L434-L437)). Verify: grep the command line for `GITHUB_TOKEN=` or `GH_CONFIG_DIR=`; run `act ... -j secret` style probe printing `${#GH_T}` and require 0 or the dummy length.
3. Rule: Every `act <event>` run for a workflow with an `if:` on `github.event.*` supplies `-e <file>` containing every property the workflow reads. Rationale: a missing property coerces to null/0 and `== false` becomes true ([expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions)). Verify: for each `github.event.` path in the workflow (`grep -o 'github\.event\.[A-Za-z_.]*'`) confirm the same path exists in the event JSON (`jq -e '.pull_request.head.repo.fork'`).
4. Rule: A local run result is read from the per-job result lines, never the exit code alone. Rationale: `--matrix v:z` ran zero jobs with `rc=0`. Verify: the test step asserts the count of `Job succeeded` (act) or ` PASS ` (gitlab-ci-local) lines equals the expected job count.
5. Rule: Test `rules:` with `gitlab-ci-local --list --variable ...` and never by naming the job. Rationale: naming a job runs it despite `when: never`. Verify: grep the skill and CI for `gitlab-ci-local` command lines naming a job after `--needs`/`--list`-free invocation; require `--list` for rule tests.
6. Rule: Treat any local statement about `workflow:rules` as unverified; a skill asserts "pipeline is not created" only after a hosted run on the matching branch or source. Rationale: gitlab-ci-local applies only `workflow:rules:variables` ([parser.ts:136-150](https://github.com/firecow/gitlab-ci-local/blob/ee59143a698245ac96614579ddafd8c96da9c618/src/parser.ts#L136-L150)). Verify: reading heuristic: "does the evidence cite a pipeline id for a non-matching branch?".
7. Rule: `git add` every fixture (including new `templates/*.yml`) before a gitlab-ci-local run. Rationale: untracked files are not synced into isolated jobs. Verify: `git status --porcelain | grep '^??'` is empty for the template and include paths before the run.
8. Rule: Local component tests use `include: component: <host>/<remote-project-path>/<name>@$CI_COMMIT_SHA` with `origin` set to that project path. Rationale: that is the only form gitlab-ci-local resolves to the working tree ([parser-includes.ts:276-283](https://github.com/firecow/gitlab-ci-local/blob/ee59143a698245ac96614579ddafd8c96da9c618/src/parser-includes.ts#L276-L283)). Verify: `git remote get-url origin` path equals the component path prefix; the run output prints the component's `component.version` as the commit SHA.
9. Rule: Pin act's runner image explicitly with `-P ubuntu-latest=<image>` and state the tool gap; never claim a tool exists on GitHub because it exists in the act image, nor that it is missing because act lacks it. Rationale: act's images are not the runner image ([runners](https://nektosact.com/usage/runners.html)). Verify: the invocation contains `-P`; the skill lists any non-act tool as "hosted-only".
10. Rule: Service containers under act are addressed as `localhost:<mapped-port>` and the workflow's `ports:` must map them; the hostname form is tested hosted. Rationale: the act job container is host-networked (measured). Verify: act run of the service job passes with `localhost`, and the workflow under test contains `ports:` for each service used directly on the runner.
11. Rule: Artifact steps are run under act only with `--artifact-server-path <dir>`; cross-run artifact download is hosted-only. Rationale: the artifact server is not started automatically and v4 cross-run download is unsupported ([usage](https://nektosact.com/usage/index.html)). Verify: the command line contains the flag when the workflow uses `actions/upload-artifact`.
12. Rule: The diagnosis order is static -> local -> hosted debug re-run -> hosted scratch branch, and a fix for any hosted-only row of the decision table is closed only by a hosted green run of the same SHA. Rationale: sections 7 and 8. Verify: the diagnosis note names the rung that reproduced and the run id that confirmed the fix.
13. Rule: Hosted debug traces (`CI_DEBUG_TRACE`, `ACTIONS_STEP_DEBUG`) are enabled only for a single re-run and the log is deleted or the variable removed afterwards. Rationale: GitLab warns the output "exposes all variables and secrets available to the job" ([troubleshooting](https://docs.gitlab.com/ci/variables/variables_troubleshooting/)). Verify: `git ls-files -z | xargs -0 -r grep -nE 'CI_DEBUG_TRACE: *.?true|ACTIONS_STEP_DEBUG: *.?true'` returns nothing in committed config.
14. Rule: After a failed act job, remove leftover containers and volumes (`docker rm -f` and `docker volume rm` on `act-<workflow>-<job>-*`). Rationale: act left `act-ci-fail-*` running (measured). Verify: `docker ps -a --format '{{.Names}}' | grep '^act-'` is empty at the end of the session.
15. Rule: `--matrix` selects, never adds; use a workflow `include:` for new combinations. Rationale: act "will simply ignore" unknown values. Verify: the matrix value passed to `--matrix` appears in the workflow's matrix list (`grep` the key and value).

## AI-agent angle

| Mistake an LLM makes | Smallest mechanical check |
|---|---|
| Declares a workflow "tested" because `act` exited 0 | assert the count of `Job succeeded` lines (rule 4) |
| Runs `act push` for a `pull_request`-gated job and reports the skip as a pass | grep the `on:` triggers; require `act <event>` matching and `-e` |
| Claims `timeout-minutes`, `concurrency` or `permissions` were checked locally | rule 1 grep; docs list them as ignored |
| Leaves `GITHUB_TOKEN` unset and lets act pick up the developer's credential | rule 2 probe job printing the token length |
| Assumes `ubuntu-latest` tooling (`gh`, `aws`, `pwsh`) exists in act | `command -v` probe step; compare to the runner-images README |
| Tests a GitLab rule with `gitlab-ci-local <job>` | rule 5: require `--list` + `--variable` |
| Assumes `workflow:rules` blocked the pipeline because the local list shows no jobs, or the reverse | hosted run; local list ignores workflow rules |
| Forgets `git add` and reports "component not found" or an empty job | `git status --porcelain` clean check |
| Invents `act --env-file` or `--event-file` flags | `act --help` is the oracle; the docs list `-e`, `--secret-file`, `--var-file`, `--input-file` |
| Writes `hostname:port` for a service under act | rule 10 probe with curl to `localhost:<port>` |
| Passes `--matrix` with a new value to expand the matrix | rule 15 check |
| Treats `CI_COMMIT_REF_PROTECTED` or `CI_JOB_TOKEN` output as real | local value is hard-coded `false` / empty |

## Contested / evolving

- act's maintenance: version 0.2.99 shipped 2026-11-28 and the repository head is dated 2026-11-27, so it is active; its unsupported list has not changed in what was fetched (as of 2026-12). The `ubuntu-latest` default is still `node:16-buster-slim` in source (`cmd/platforms.go:9`), a Node 16 image long past end of life: a first run without `-P` uses it. Trend: users must choose images; no move toward parity with runner images.
- act's embedded cache server is not documented on the pages fetched; behaviour was measured only (key and restore-key logic). Whether branch scoping is modelled is UNVERIFIED.
- gitlab-ci-local is releasing frequently (4.78.0 on 2026-12-08); `workflow:rules` suppression, `resource_group` and `timeout` are not implemented in the cloned head (2026-12-09). A future release may add them; re-test before relaxing rules 5 and 6.
- Whether GitLab rejects an undeclared component input (versus silently dropping it) is UNVERIFIED here; gitlab-ci-local accepts it. Owned by `gl-inputs-contract`.
- Hosted fidelity for composite `required: true`: the docs sentence is generic metadata-syntax text; a hosted run was not done here (scout conflict 14 owner: `gha-action-authoring`).
- GitLab Functions have their own local runner (`step-runner`); its fidelity is covered by [gl-functions-run-local](../ci-gitlab-functions/gl-functions-run-local.md), not here.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://nektosact.com/not_supported.html | act "Unsupported functionality" list (primary) | read 2026-12-11 | the authoritative ignored-features list |
| https://nektosact.com/usage/index.html | act usage: events, secrets, token, matrix, artifacts, skip (primary) | read 2026-12-11 | exact limits and flags |
| https://nektosact.com/usage/runners.html | act runner images and `-P` (primary) | read 2026-12-11 | default image mapping, pull behaviour |
| https://nektosact.com/introduction.html | act overview (primary) | read 2026-12-11 | design statement |
| https://github.com/nektos/act/blob/9ae6f10002ba61c3af7112d2a2df1458e22d872a/cmd/root.go | act source, token injection (primary) | commit 2026-11-27 | `GITHUB_TOKEN` from `gh` |
| https://github.com/nektos/act/blob/9ae6f10002ba61c3af7112d2a2df1458e22d872a/cmd/platforms.go | act default platform images (primary) | commit 2026-11-27 | micro default |
| https://github.com/nektos/act/blob/master/IMAGES.md | act image list (primary) | 2026-11 head | image families and sizes |
| https://api.github.com/repos/nektos/act/releases/latest | act latest release (primary) | v0.2.99, 2026-11-28 | version pin |
| https://github.com/firecow/gitlab-ci-local/blob/master/README.md | gitlab-ci-local README (primary) | 2026-12 head | quirks: tracked files, artifacts, includes, inputs |
| https://github.com/firecow/gitlab-ci-local/blob/ee59143a698245ac96614579ddafd8c96da9c618/src/parser.ts | gitlab-ci-local source, workflow rules (primary) | commit 2026-12-09 | proves `workflow:rules` is variables-only |
| https://github.com/firecow/gitlab-ci-local/blob/ee59143a698245ac96614579ddafd8c96da9c618/src/parser-includes.ts | gitlab-ci-local source, component resolution (primary) | commit 2026-12-09 | local-component condition |
| https://github.com/firecow/gitlab-ci-local/blob/ee59143a698245ac96614579ddafd8c96da9c618/src/predefined-variables.ts | gitlab-ci-local predefined variables (primary) | commit 2026-12-09 | hard-coded protected flag |
| https://api.github.com/repos/firecow/gitlab-ci-local/releases/latest | gitlab-ci-local latest release (primary) | 4.78.0, 2026-12-08 | version pin |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | GitHub workflow syntax (primary) | read 2026-12-11 | `needs`, `timeout-minutes` default 360, fail-fast, matrix 256 |
| https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax | GitHub action metadata (primary) | read 2026-12-11 | `required` not enforced |
| https://docs.github.com/en/actions/reference/workflows-and-actions/expressions | GitHub expressions, coercion table (primary) | read 2026-12-11 | null == false |
| https://docs.github.com/en/actions/reference/workflows-and-actions/contexts | GitHub contexts (primary) | read 2026-12-11 | missing property is empty string |
| https://docs.github.com/en/actions/using-containerized-services/about-service-containers | GitHub service containers (primary) | read 2026-12-11 | localhost vs hostname |
| https://docs.github.com/en/actions/concepts/security/openid-connect | GitHub OIDC concept (primary) | read 2026-12-11 | issuer is GitHub-hosted |
| https://docs.github.com/en/actions/how-tos/monitor-workflows/enable-debug-logging | GitHub debug logging (primary) | read 2026-12-11 | rung 2 |
| https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md | runner image software list (primary) | image 20261129.29.1 | tooling gap |
| https://docs.gitlab.com/ci/yaml/ | GitLab CI YAML reference (primary) | read 2026-12-11 | `workflow:rules`, `timeout`, `when` |
| https://docs.gitlab.com/ci/resource_groups/ | GitLab resource groups (primary) | read 2026-12-11 | concurrency semantics |
| https://docs.gitlab.com/ci/secrets/id_token_authentication/ | GitLab ID tokens (primary) | read 2026-12-11 | tokens issued by the instance |
| https://docs.gitlab.com/ci/variables/predefined_variables/ | GitLab predefined variables (primary) | read 2026-12-11 | protected flag, job token |
| https://docs.gitlab.com/ci/variables/variables_troubleshooting/ | GitLab `CI_DEBUG_TRACE` (primary) | read 2026-12-11 | rung 2 and its risk |
| .agents/research/ci-audit/fleet-github-shape.md | fleet measurements (internal) | 2026-12 | concurrency, timeout and reuse counts |
| .agents/research/ci-gitlab-functions/gl-functions-run-local.md | step-runner local run dive (internal) | 2026-12 | Functions local fidelity |
