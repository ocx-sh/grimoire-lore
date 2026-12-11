---
title: A real `run:` job on gitlab-runner 19.6.2 with the docker executor (GitLab CE 19.6.3)
topic: GitLab Functions on a real runner, as of 2026-12
agent: glf-runner
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 14
scope: |
  Covers one measured stack: GitLab CE 19.6.3, gitlab-runner 19.6.2 (docker executor, `registry.gitlab.com/.../gitlab-runner-helper:x86_64-v19.6.2`),
  local `registry:2` (open and htpasswd). Answers the seven runner questions plus the generic/generic fallback, and decides GL-FUNC-04, -05, -06, -09, -10, -14.
  Does not cover Kubernetes, Windows or Shell executors, gitlab.com (19.7) behaviour, `cache:`/`artifacts:`/`services:` interplay (deferred), or step-runner v0.47.0 (unreleased).
---

# `run:` on a real gitlab-runner 19.6.2

## Table of contents

- [Summary](#summary)
- [Findings](#findings)
  1. [Stack, versions, digests](#1-stack-versions-digests)
  2. [Docs re-fetched (authority and conflicts)](#2-docs-re-fetched)
  3. [Q1 no install, no feature flag](#3-q1-no-install-no-feature-flag)
  4. [Q2 `vars` sees non-prefixed variables](#4-q2-vars-sees-non-prefixed-variables)
  5. [Q3 `DOCKER_AUTH_CONFIG` is not read for a `func:` pull](#5-q3-docker_auth_config-is-not-read)
  6. [Q4 masking on the runner path](#6-q4-masking)
  7. [Q5 `func_dir`](#7-q5-func_dir)
  8. [Q6 server validation of `run` with scripts](#8-q6-server-validation)
  9. [Q7 injection through `CI_COMMIT_MESSAGE`](#9-q7-injection)
  10. [Multi-arch fallback](#10-multi-arch-fallback)
  11. [Decisions on the GL-FUNC rules](#11-decisions)
  12. [Gaps and NOT MEASURED](#12-gaps)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

- On a docker-executor runner 19.6.2 a `run:` job works with no step-runner install and no feature flag: the helper image embeds step-runner v0.46.0.
- `${{ vars.X }}` reads every job variable, prefixed or not (project variable, `variables:` key, `CI_*`). The `CI_`/`GITLAB_`/`DOCKER_` filter is only for manually installed step-runner.
- Shell `$X` inside a `run:` script step is empty for job variables. Map with `env:` from `${{ vars.X }}`.
- A `DOCKER_AUTH_CONFIG` CI/CD variable is NOT read for a private `func:` pull on runner 19.6.2: 401 `no credentials were found`. Use a `builtin://docker/auth` step.
- `sensitive: true` on an input or output does not hide anything in the job log. Only a masked CI/CD variable value is replaced by `[MASKED]`.
- A masked variable's value is masked wherever it appears (function stdout, step output, base64 form). A value derived from it (reversed string) is not masked.
- `${{ func_dir }}` is absolute (`/builds/root/fx/fn/dir`). Outside a function (job level) it is the project directory.
- The server rejects `script`, `before_script` or `after_script` at job level together with `run` (lint and pipeline creation).
- The server accepts a top-level or `default:` `before_script`/`after_script` with a `run:` job, and the runner silently does not run it.
- `${{ vars.CI_COMMIT_MESSAGE }}` pasted into a `script:` body executes `$(...)` on the runner. Single-quote breakout stays inside double quotes. `env:` mapping is inert.
- The old `step:` key is still accepted by the server and the runner on 19.6.x (it reached OCI loading).
- A function image built for `generic/generic` only runs on a linux/amd64 runner. A `linux/arm64`-only image fails with `no image matching platform linux/amd64 or generic/generic`. `resource-resolution.md` is right, the Functions page sentence is incomplete.
- step-runner v0.47.0 is in the CHANGELOG but is not released (latest tag v0.46.0, 2026-11-27). No gitlab-runner version bundles it.
- Decide: promote GL-FUNC-10 and GL-FUNC-14 to MUST (with changed text); confirm GL-FUNC-04, -05, -06, -09; print "GitLab Runner 18.9+ and GitLab 17.5+" as the only version floor, and "19.6.2 measured".

## Findings

### 1. Stack, versions, digests

| Component | Value | Evidence |
|---|---|---|
| GitLab CE | 19.6.3-ce.0, revision 63db1938977, `gitlab/gitlab-ce@sha256:e77539eb7fdda954ae9abee29c893656b3e9978e123765bab4c409e742a1bc1e` | `GET /api/v4/version`; `scratch/glf-runner/digests.txt` |
| gitlab-runner | 19.6.2 (ea3e7b9e), go1.26.11, built 2026-12-02; `gitlab/gitlab-runner@sha256:0fa41ece...c2de` (image `v19.6.2`) | `scratch/glf-runner/runner-version.txt` |
| Helper image | `registry.gitlab.com/gitlab-org/gitlab-runner/gitlab-runner-helper:x86_64-v19.6.2`, digest `sha256:43fe0297f6289a77e2e7b5e941e4d67f0b8b993d90bc380750598d2889b1fec1` | job log line "Using helper image" |
| step-runner inside helper | **v0.46.0** (`dep gitlab.com/gitlab-org/step-runner v0.46.0`) | `docker run --entrypoint '' $H sh -c 'strings $(which gitlab-runner-helper) \| grep step-runner'` |
| Job image | `alpine:3.22` `sha256:49340b34...e898f` (no bash, `/bin/sh` busybox) | job logs |
| Registries | `registry:2` `sha256:a3d8aaa6...415373`; open (172.28.0.2:5000) and htpasswd (172.28.0.3:5000) | `digests.txt`, `ips.txt` |
| Host step-runner (to seed the private image) | `registry.gitlab.com/gitlab-org/step-runner:v0` = 0.46.0, `sha256:d0e452e6...bbce74` | `step-runner --version` |
| Latest step-runner release | v0.46.0 (2026-11-27); v0.47.0 NOT released ([releases API](https://gitlab.com/api/v4/projects/52469398/releases) fetched 2026-12-11, first entries v0.46.0, v0.45.0, v0.44.0) | `src/rel.json` |

Setup deviations from the brief: no host port (the 18929 bind was taken, and the API is reached with `docker exec ... curl http://localhost`, script `scratch/glf-runner/api.sh`). The brief's "same minor" holds (CE 19.6, runner 19.6). Runner mounts `/var/run/docker.sock`, `network_mode = "ci-w2-glf-runner"`, `pull_policy = ["if-not-present"]` (`runner-config.toml`). CE was healthy about 6 minutes after start (well under the 30-minute budget). Containers `ci-research-glf-runner-{gl,runner,reg-open,reg-auth}`, four volumes and the network were removed afterwards (`docker ps -a`, `docker volume ls`, `docker network ls` filter `glf`: 0).

Registry hostnames: this go-containerregistry era treats `priv.local:5000` as HTTPS (`server gave HTTP response to HTTPS client`). RFC1918 IPs (172.28.0.x) went over plain HTTP. The consolidation's `localhost:5055` also works. Use an IP or `localhost` for a local registry.

Gap to gitlab.com: gitlab.com runs 19.7 as of 2026-12 (brief). Server-side behaviour (Q6) is from 19.6.3 and not re-measured on 19.7. The runner and step-runner behaviour does not depend on the server version here.

### 2. Docs re-fetched

All fetched 2026-12-11 (raw doc sources, `scratch/glf-runner/src/`).

- [Functions page](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/functions/_index.md) (rendered at https://docs.gitlab.com/ci/functions/): "Status: Experiment" and "experimental feature in active development and is subject to breaking changes" (lines 12, 19). The Experiment banner (GL-FUNC-01) stays. "You cannot use `before_script`, `after_script`, or `script` in a job when you run functions" (line 209). OCI loading "Introduced in GitLab Runner 18.9" (line 270). "To authenticate to private OCI repositories, set the `DOCKER_AUTH_CONFIG` environment variable" (line 302). "If no match is found, the step fails" (line 278).
- [Runner install page](https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/docs/install/step-runner.md) (https://docs.gitlab.com/runner/install/step-runner/): Docker, Docker Autoscaler and Docker Machine need a manual install "Only on Windows"; Shell, SSH, Kubernetes, VirtualBox, Parallels, Custom, Instance always. "For executors that don't require manual installation, `gitlab-runner-helper` acts as the step runner." The `CI_`/`DOCKER_`/`GITLAB_` filter is under "On executors where you install step runner manually".
- [Feature flags page](https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/docs/configuration/feature-flags.md): no `FF_USE_NATIVE_STEPS`. Related rows: `FF_SCRIPT_TO_STEP_MIGRATION` ("user scripts are migrated to steps and executed with the step-runner") and `FF_CONCRETE`, both `false`, neither needed for `run:` (Q1).
- [step-runner README](https://gitlab.com/gitlab-org/step-runner/-/raw/main/README.md) line 37 still says "Requires `FF_USE_NATIVE_STEPS` ... (currently only `docker` and `docker-autoscaler`)". Measured false: Q1 ran with no flag. The README is stale, as the consolidation said.
- [`ci/yaml#run`](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md) (line 6031 onward): still "Introduced in GitLab 17.3 ... Requires GitLab Runner 17.1", entry text says "script or step (but not both)". Stale for names; its one correct line is "A `run` configuration cannot be used together with existing `script`, `after_script` or `before_script` keywords".
- [resource-resolution.md](https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/resource-resolution.md): "The platform search order is: the host platform first, then `generic/generic` as a fallback" (line 34), "no image manifest matches the host platform or the `generic/generic` fallback, resolution fails" (line 83).
- [CHANGELOG](https://gitlab.com/gitlab-org/step-runner/-/raw/main/CHANGELOG.md): `## v0.47.0` is on top (the `DOCKER_AUTH_CONFIG` job-variable fallback, !617) while the latest tag is v0.46.0. A CHANGELOG head is not a release (GL-FUNC-16 stands).

### 3. Q1 no install, no feature flag

Job `q1-basic` (`.gitlab-ci.yml`: `run: [{name: hi, script: ...}]`, no `variables:` flag, runner `config.toml` has no `[runners.feature_flags]`). Log `scratch/glf-runner/logs/pipe1-job1.log`:

```
Executing "step_run" stage of the job script
02E Running step name=hi
01O Q1 hello from run: job; user=0 shell=/bin/sh
01O Q1 step-runner? none
Job succeeded
```

`command -v step-runner` is `none` in the job container, because `gitlab-runner-helper` is the step runner. Verdict: YES, docker executor on Linux needs neither install nor flag. A new log section `step_run` replaces `step_script`. Step lines show as `02E Running step name=...` (stderr stream), script output as `01O`. The shell for a `script` step is `/bin/sh` here (alpine has no bash).

### 4. Q2 `vars` sees non-prefixed variables

Job `q2-vars` sets `variables: PLAINVAR: plain-value-123` and the project has `PROJVAR` (CI/CD setting, not prefixed). Log `pipe1-job2.log`:

```
Q2 vars.PLAINVAR=plain-value-123
Q2 vars.PROJVAR=proj-var-xyz
Q2 vars.CI_COMMIT_SHA=9b6fbb97491176a1a20c5808137b860ee853690e
Q2 shell PLAINVAR=[] CI_COMMIT_SHA=[]
Q2 mapped PV=[plain-value-123]            # env: PV: ${{ vars.PLAINVAR }}
```

Job `q2b-envctx` (`${{ env.PLAINVAR }}`) fails: `ERROR: Job failed: step "e": failed to load: expand input "script": [30:39] evaluating expression failed at ".PLAINVAR": attribute not found` (`pipe1-job3.log`). Verdict for GL-FUNC-06: confirmed. `vars` has everything; job variables never reach shell env; `env.<job var>` fails. The prefix filter in `step-runner ci` local mode (run-local dive) does not apply on the runner path. This matches the Functions page example `${{ vars.FRIEND }}`.

### 5. Q3 `DOCKER_AUTH_CONFIG` is not read

Private function `172.28.0.3:5000/acme/hello:1.0.0` was seeded with host step-runner 0.46.0 (`builtin://function/oci/build`, then `docker/auth` and `function/oci/publish`; `publish-priv-hello.txt`). The project CI/CD variable `DOCKER_AUTH_CONFIG` (type Variable, `{"auths":{"172.28.0.3:5000":{"auth":"Y2k6czNjcmV0cHc="}}}`) was defined. A plain `func:` pull failed (`pipe1-job4.log`):

```
ERROR: Job failed: step "h": failed to load: fetching oci func: fetching index: the repository may not exist, or it is private and no credentials were found for 172.28.0.3:5000: GET http://172.28.0.3:5000/v2/acme/hello/manifests/1.0.0: UNAUTHORIZED: authentication required
```

Control `q3c-auth-step` (a `builtin://docker/auth` step with `password: ${{ vars.PRIVPW }}`, then the same `func:`) succeeded: `hello world from private-registry function` (`pipe1-job6.log`). `q3b` (variable emptied) is not a clean control and is only a second failure; ignore it.

Verdict: on runner 19.6.2 (step-runner 0.46.0) the CI/CD variable is not consulted, the CHANGELOG v0.47.0 entry is the fix, and v0.47.0 is unreleased and not in any runner. The Functions page sentence (line 302, "set the `DOCKER_AUTH_CONFIG` environment variable") describes an environment variable, and a CI/CD variable is a job variable, not an environment variable, in a function. A `docker/auth` step exports to the environment and works.

### 6. Q4 masking

Job `q4-sensitive` (`pipe1-job7.log`). Function `fn/sens` has `token` input and `echoed` output both `sensitive: true`, prints the token itself, and returns `derived` (reversed). `PLAINSECRET` is a normal variable, `MASKEDSECRET` a masked one (`Mask3dSecretVal99`).

```
Running step name=s    (token = vars.PLAINSECRET, sensitive: true)
fn-log token=plainsecret-AAA111 plain=visible
Running step name=ms   (token and plain = vars.MASKEDSECRET)
fn-log token=[MASKED] plain=[MASKED]
Q4 steps.s.outputs.echoed=plainsecret-AAA111          # sensitive output printed
Q4 steps.s.outputs.derived=111AAA-tercesnialp
Q4 steps.ms.outputs.echoed=[MASKED]
Q4 steps.ms.outputs.derived=99laVterceSd3ksaM          # reversed masked value NOT masked
Q4 reversed-in-shell=99laVterceSd3ksaM
Q4 b64=[MASKED]                                        # base64 form masked
```

Verdict for GL-FUNC-14: on the gRPC runner path `sensitive: true` has no effect on the job log, for inputs and outputs. The only redaction is the runner's masking of a masked CI/CD variable, which covers the value and its base64 form wherever it is printed (also inside function stdout and expanded step outputs). A transformed value escapes. Not measured: the results file on the runner path (needs `--write-steps-results`, which the runner does not pass); the local CLI result stands (run-local section 12).

### 7. Q5 `func_dir`

Log `pipe1-job8.log`:

```
FUNC_DIR=/builds/root/fx/fn/dir      # inside ./fn/dir
WORK_DIR=/builds/root/fx
Q5 job-level func_dir=/builds/root/fx work_dir=/builds/root/fx
```

Verdict: absolute in a function; at job level it is the project directory, so `${{ func_dir }}` in a bare job step does not point at a function. The local-reference rule (`./fn/dir` from `CI_PROJECT_DIR`) held on the runner.

### 8. Q6 server validation

CI Lint API (`POST /projects/1/ci/lint`, 19.6.3; `scratch/glf-runner/lint-q6.txt`, fixtures `q6/*.yml`):

| Fixture | Result |
|---|---|
| job `script` + `run` | `valid=False`: `jobs:both config these keys cannot be used together: script, run` |
| job `before_script` + `run` | `valid=False`: `jobs:j config these keys cannot be used together: before_script, run` |
| job `after_script` + `run` | `valid=False`: `... after_script, run` |
| `default: before_script` + job with `run` | **valid** |
| top-level `before_script:` + job with `run` | **valid** |
| `inherit: default: false` / `[image]` + `run` | valid |
| `step:` key in a `run` entry | valid |

Real pipeline creation (branch `q6-both`): `POST /projects/1/pipeline?ref=q6-both` returned `{"message":{"base":["jobs:both config these keys cannot be used together: script, run"]}}` (`q6/create-both.json`). A push created a failed pipeline with no jobs.

Real execution of the valid-but-risky case, pipeline on `q6-default` (`default: before_script: [echo "BEFORE_SCRIPT_RAN"]`, `after_script: [echo "AFTER_SCRIPT_RAN"]`): the job log contains `step a ran` and neither marker (`logs/q6-p2-job10.log`, `-job11.log`). So the inherited `default:` scripts are silently dropped: no error, no warning. This corrects the consolidation's wording for GL-FUNC-04, "an inherited `default: before_script`" is not rejected, it is ignored. Planted checker `q6-check.sh` flags the five `default:`/top-level fixtures and stays silent on `ok.yml`, `both.yml`, `job-before.yml`, `run-oldstep.yml` (`q6-check.out`).

`step:` still works on 19.6.x: `run-oldstep.yml` reached OCI loading and failed only on auth (`logs/q6-p3-job12.log`). The rename is a deprecation, not a removal, as of this stack.

### 9. Q7 injection

Commit message: `test'; touch /tmp/pwned-q7; echo 'x $(touch /tmp/pwned-q7b)`. Step `inj` had `script: echo "Q7 msg='${{ vars.CI_COMMIT_MESSAGE }}'"` (`pipe1-job9.log`):

```
Q7 msg='test'; touch /tmp/pwned-q7; echo 'x '
-rw-r--r-- 1 root root 0 Dec 11 11:56 /tmp/pwned-q7b        # $(touch ...) ran
Q7 safe via env: [test'; touch /tmp/pwned-q7; echo 'x $(touch /tmp/pwned-q7b)]
```

The `$(...)` executed under the runner (file created, command substitution output vanished from the echo). The single-quote breakout did not execute only because the substitution sat inside double quotes; in an unquoted or single-quoted context it would. The `env:` mapped step printed the payload verbatim, inert. Verdict for GL-FUNC-05: confirmed on the runner. The official docs example `script: echo 'Hi ${{ vars.FRIEND }}!'` is unsafe for user-controlled variables (`CI_COMMIT_MESSAGE`, `CI_COMMIT_TITLE`, `CI_COMMIT_BRANCH`, MR titles).

### 10. Multi-arch fallback

Pipeline on branch `q9-multi`: `build-generic` (`builtin://function/oci/build`, `platforms: {generic/generic: {files: {fn/multi/func.yml: func.yml}}}`, artifact `function-image.tar`), `publish-generic` (`builtin://function/oci/publish`, `to_repository: 172.28.0.2:5000/acme/multi`), `consume-generic` (`func: 172.28.0.2:5000/acme/multi:1.0.0`). All three jobs passed (`logs/q9-job13..15.log`): `building image platform=generic/generic`, `pushed image index ref=.../multi:1.0.0` (and `:1.0`, `:1`, `:latest`), `hello world from generic-only function`. Two jobs and an artifact worked on the runner: GL-FUNC-09's shape is confirmed on a real runner.

Negative control, branch `q10-arm` (`linux/arm64` only, runner host is linux/amd64): `ERROR: Job failed: step "m": failed to load: fetching oci func: no image matching platform linux/amd64 or generic/generic` (`logs/q10-job18.log`).

Settled: `resource-resolution.md` is correct (host platform first, then `generic/generic`). The Functions page's "If no match is found, the step fails" is true but omits the fallback. A platform-independent function (a `func.yml` with `run:` script steps, or shell-only `exec`) should be published once as `generic/generic`.

### 11. Decisions

| Rule | Decision | Basis |
|---|---|---|
| GL-FUNC-01 | Keep banner unchanged | Docs still "Experiment ... subject to breaking changes" (fetched 2026-12-11) |
| GL-FUNC-04 | Confirm MUST, extend | Server rejects job-level `script`/`before_script`/`after_script`+`run`. Correct the text: `default:` and top-level scripts are accepted and silently skipped |
| GL-FUNC-05 | Confirm MUST | `$(...)` in `${{ vars.CI_COMMIT_MESSAGE }}` executed on the runner |
| GL-FUNC-06 | Confirm MUST | Non-prefixed variables visible in `vars`; `env.X` fails; shell `$X` empty |
| GL-FUNC-09 | Confirm MUST; add generic/generic note | build, publish, consume passed on the runner; no-overwrite rule from the earlier dive unchanged |
| GL-FUNC-10 | **Promote to MUST** and reword | Measured 401 on 19.6.2. v0.47.0 unreleased. `docker/auth` step is the only working path |
| GL-FUNC-14 | **Promote to MUST** and reword | `sensitive: true` measured useless on the runner path. Masked CI/CD variables are the only redaction and transforms escape it |

Version statements a rule may print (as of 2026-12-11):

- "GitLab Runner 18.9 or newer" for OCI `func:` (Functions page). Keep as the floor.
- "Measured on GitLab 19.6.3 and Runner 19.6.2 (docker executor, Linux)". Do not claim older runners behave the same: the helper-as-step-runner path for the docker executor is documented on the install page, but no 18.9 to 19.5 run was done (NOT MEASURED).
- "step-runner 0.46.0 is bundled in runner 19.6.2". Never print "0.47.0" as available.
- `run:` itself: GitLab 17.5 (flag removed) per the yaml page. Not re-measured.

### 12. Gaps

- NOT MEASURED: gitlab.com 19.7 behaviour. Experiment: copy `scratch/glf-runner/proj/` to a gitlab.com test project and run the same jobs (needs hosted tokens, forbidden here).
- NOT MEASURED: runner 18.9 to 19.5, or the Kubernetes, Windows Docker and Shell executors. Experiment: repeat this stack with `gitlab/gitlab-runner:v18.9.x` and `v19.5.5` images against the same CE.
- NOT MEASURED: the results file (`--write-steps-results`) on a runner path, and `artifacts:` interplay with `run:` (the publish pipeline only proved `function-image.tar` passes between jobs).
- NOT MEASURED: `DOCKER_AUTH_CONFIG` for `builtin://function/oci/publish` on the runner (consume path measured only). The v0.47.0 CHANGELOG text says publish is also affected, so assume the same 401.
- NOT MEASURED: injection in an unquoted or single-quoted context. The double-quote result is sufficient for the rule.
- The first `step: ... (not both)` yaml-page sentence and the README `FF_USE_NATIVE_STEPS` line are stale. Not escalated upstream (read-only program).

## Normative guidance candidates

1. **GL-FUNC-10 (MUST).** Before a private `func:` (or a publish to a private registry), add a `builtin://docker/auth` step with `registry`, `username` and `password: ${{ vars.X }}` from a masked CI/CD variable. Do not rely on a `DOCKER_AUTH_CONFIG` CI/CD variable until the job log shows the helper bundles step-runner 0.47.0 or newer. Rationale: runner 19.6.2 with step-runner 0.46.0 returned `UNAUTHORIZED ... no credentials were found` while the variable was set; the auth step worked. Verify: for each `func:` whose registry host is not public, the same job has a `docker/auth` step before it (reading); `git ls-files -z -- '*.yml' '*.yaml' | xargs -0 -r grep -n -E 'DOCKER_AUTH_CONFIG'` hits are each followed by a reading for a preceding auth step.
2. **GL-FUNC-14 (MUST).** Never pass a secret to a function as a plain input and expect `sensitive: true` to hide it. Store the secret as a masked CI/CD variable, pass it by `${{ vars.X }}`, and never print a transformed form (reversed, split, hashed-prefix, case-changed). Rationale: measured: sensitive input and output printed in clear, a masked variable became `[MASKED]`, its reversal did not. Verify: `git ls-files -z -- '*func.yml' '*/func.yml' | xargs -0 -r grep -n -E 'sensitive:[[:space:]]*true'` hits are paired with a reading that the caller's value is a masked variable; `git ls-files -z -- '*.yml' '*.yaml' | xargs -0 -r grep -n -E 'write-steps-results|step-results-file'` hits keep the existing `artifacts:access`/`expire_in` reading.
3. **GL-FUNC-04 (MUST, extended).** A job with `run:` has no job-level `script`, `before_script` or `after_script`, and no top-level or `default:` `before_script`/`after_script` that the author expects to run. Put setup in a `run:` step. Rationale: the server rejects the job-level mix, and silently accepts then ignores the `default:` form (measured, no marker printed). Verify: the existing awk, plus planted-tested `sh scratch/glf-runner/q6-check.sh $(git ls-files '*.yml')`, which flags a file with a `run:` line and a top-level/`default:` `before_script`/`after_script` (reading decides; it also flags `inherit: default: false`, which is harmless).
4. **GL-FUNC-05 (MUST).** Pass `CI_COMMIT_MESSAGE`, `CI_COMMIT_TITLE`, `CI_COMMIT_BRANCH`, MR titles and every input from a caller through `env:`, never inside a `script:` body. Rationale: `$(touch ...)` in `${{ vars.CI_COMMIT_MESSAGE }}` ran on the runner. Verify: existing GL-FUNC-05 awk and grep; reading for `${{ vars.CI_` between quotes in `script:`.
5. **GL-FUNC-06 (MUST).** Read job variables only as `${{ vars.NAME }}`, mapped to `env:` when a shell needs them. Verify: `git ls-files -z -- '*.yml' '*.yaml' | xargs -0 -r grep -n -E '\$\{\{[[:space:]]*env\.[A-Z_]+'` hits are checked against the allowlist (proxy, `PATH`, `HOME`, `USER`, `TERM`, `TZ`, `LANG`...); anything else is a job variable (`attribute not found`).
6. **GL-FUNC-09 (MUST).** Publish a platform-independent function (scripts only) as `generic/generic`; publish a binary function per `os/arch` and never assume `generic/generic` covers a missing arch. Rationale: generic-only ran on amd64, arm64-only failed on amd64. Verify: `git ls-files -z -- '*.yml' '*.yaml' | xargs -0 -r grep -n -E '^[[:space:]]+(linux|darwin|windows|generic)/[a-z0-9]+:'` and read the `platforms:` block against the function's contents.
7. **New (SHOULD).** Keep `run:` jobs' image shell-aware: a `script` step runs `/bin/sh` on alpine and bash only where the image has it. Rationale: `shell=/bin/sh` measured on alpine. Verify: reading each `script:` for bashisms (`[[`, arrays, `pipefail`) when the job `image:` is alpine or busybox.
8. **New (MUST for printed versions).** A rule or skill that prints a version states "GitLab Runner 18.9 or newer; measured on 19.6.2 with GitLab 19.6.3; step-runner bundled 0.46.0" and never states v0.47.0 as available. Verify: `git ls-files -z | xargs -0 -r grep -I -n -E 'v?0\.47\.0'` hits say "unreleased".
9. **New (SHOULD).** A local registry for function tests uses `localhost` or an RFC1918 IP, not `name.local`. Rationale: `priv.local:5000` was refused over HTTPS. Verify: reading registry hosts in test fixtures.

## AI-agent angle

- **Believes a CI/CD variable called `DOCKER_AUTH_CONFIG` authenticates `func:`.** The Functions page and the CHANGELOG head suggest it. Measured 401. Check: any `func:` from a non-public registry with no `docker/auth` step in the job (reading, candidate 1).
- **Trusts `sensitive: true`.** Looks like redaction; measured inert in the log. Check: candidate 2 grep.
- **Assumes `$CI_*` or `$MY_VAR` exists in the step shell** (as in classic `script:`). Measured empty. Check: GL-FUNC-06 grep and reading for bare `$` of job variables in `run:` scripts.
- **Reads `${{ vars.* }}` as a data channel** (GitHub habit). Executes. Check: GL-FUNC-05 awk.
- **Adds `before_script:` under `default:` and expects it to run.** No error, no run. Check: `q6-check.sh`.
- **Installs step-runner or sets `FF_USE_NATIVE_STEPS` on a docker executor.** Unneeded and the flag does not exist in the flag table. Check: GL-FUNC-16 grep.
- **Cites the Functions page claim "if no match is found, the step fails" and publishes one image per arch for a shell-only function.** Harmless, but 2x the matrix. Check: candidate 6.
- **Assumes `step:` is removed and breaks working pipelines in a rename sweep, or keeps writing it.** Both exist: `step:` still works on 19.6.x. Check: GL-FUNC-02 grep.

## Contested / evolving

- **`DOCKER_AUTH_CONFIG` job-variable fallback.** In the CHANGELOG as v0.47.0 (!617), unreleased as of 2026-12-11. When a runner bundles it, candidate 1 relaxes from "MUST use docker/auth" to "SHOULD". Trend: toward automatic.
- **`sensitive`.** The field exists in the schema (`type`, `default`, `sensitive`) but nothing in the measured path acts on it. Trend unknown; the Functions pages say nothing about redaction (grep of `sensitive|mask` in the Functions pages finds none).
- **Docs conflicts.** README (`FF_USE_NATIVE_STEPS`, "only docker and docker-autoscaler"), `ci/yaml#run` (Runner 17.1, `step`) and the Functions page (Runner 18.9, `func`) disagree. The Functions page and the install page match what ran.
- **`default:` scripts with `run:`.** Server accepts, runner drops. Plausible future server rejection; re-lint after each GitLab minor.
- **Beta timing.** Unchanged from the consolidation (FY27 Q3 row "Support additional executors"; timeline "not final").

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.gitlab.com/ci/functions/ (raw: https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/functions/_index.md) | Functions page, authority (primary) | fetched 2026-12-11, Experiment | Banner, `run` rules, OCI 18.9, auth sentence |
| https://docs.gitlab.com/runner/install/step-runner/ (raw: https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/docs/install/step-runner.md) | Executor table, helper acts as step runner (primary) | 2026-12-11 | Settles Q1 on paper |
| https://docs.gitlab.com/runner/configuration/feature-flags/ (raw .../docs/configuration/feature-flags.md) | Runner flag table (primary) | 2026-12-11 | No `FF_USE_NATIVE_STEPS` |
| https://docs.gitlab.com/ci/yaml/#run (raw .../doc/ci/yaml/_index.md line 6031) | `run` keyword entry (primary) | 2026-12-11, stale text | One valid sentence, rest stale |
| https://gitlab.com/gitlab-org/step-runner/-/raw/main/README.md | step-runner README (primary) | 2026-12-11 | Stale flag line 37 |
| https://gitlab.com/gitlab-org/step-runner/-/raw/main/CHANGELOG.md | CHANGELOG (primary) | head v0.47.0, 2026-12 | Auth fallback, v0.46.0 limits, builtin renames |
| https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/resource-resolution.md | OCI resolution spec (primary) | 2026-12-11 | `generic/generic` fallback |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/functions/create.md | Build and publish docs (primary) | 2026-12-11 | `platforms`, `common.files` |
| https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/builtins/oci-build.md | `function/oci/build` spec (primary) | 2026-12-11 | Platform name rules |
| https://gitlab.com/api/v4/projects/52469398/releases | Releases API (primary) | 2026-12-11 | Latest tag v0.46.0 |
| `scratch/glf-runner/logs/*.log` | Raw job logs from runner 19.6.2 (local experiment) | 2026-12-11 | The measured answers |
| `scratch/glf-runner/lint-q6.txt`, `q6/` | CI Lint API results on GitLab CE 19.6.3 | 2026-12-11 | Q6 table |
| `docker run ... gitlab-runner-helper:x86_64-v19.6.2 ... strings` (`digests.txt`) | Embedded step-runner version | 2026-12-02 build | Proves 0.46.0 in runner 19.6.2 |
| https://hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?name=19. and .../gitlab-runner/tags?name=v19 | Image tag lists | 2026-12-11 | Latest CE 19.6.3, runner v19.6.2 |
