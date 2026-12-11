---
title: GitLab Functions - name, maturity, runner support and the adoption gate
topic: ci-gitlab-functions
agent: gl-functions-status-adoption
model: sonnet
date_researched: 2026-12-11
sources_count: 16
scope: |
  Covers what GitLab Functions (ex "CI/CD Steps") are as of 2026-12-11: name, rename map, maturity, runner support,
  the `run:` keyword, `action:`, Functions vs Components, gaps, and the adoption gate for an agent.
  Does not cover writing or running a full function (see gl-functions-run-local) or the func.yml schema.
---

# GitLab Functions: status and adoption gate (as of 2026-12-11)

## Table of contents
1. Summary
2. Findings (2.1 name and rename map, 2.2 maturity, 2.3 runner support, 2.4 `run:` keyword, 2.5 `action:` trap, 2.6 Functions vs Components, 2.7 gaps, 2.8 local experiment, 2.9 conflicts 19, 20, 22)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Name as of 2026-12: "GitLab Functions", formerly "CI/CD Steps"; `docs.gitlab.com/ci/steps/` answers `301` to `/ci/functions/` (curl, scratch).
- Maturity as of 2026-12-11: **Experiment**, "subject to breaking changes"; no Beta yet. The epic targets Beta in FY27 Q3.
- Never present Functions as production-ready; the `run` keyword entry says "not ready for production use".
- `run:` job cannot also hold `script`, `before_script`, `after_script`.
- New names: `func:`, `func.yml`, `${{ func_dir }}`, `${{ vars.X }}`. Old `step:`, `step.yml`, `${{ step_dir }}`, `${{ job.X }}` are deprecated.
- Runner: "Introduced in GitLab Runner 18.9" (OCI loading and the Functions page). Latest runner image pulled 2026-12-11 is 19.6.2.
- Executors: step-runner needs manual install on Shell, SSH, Kubernetes, VirtualBox, Parallels, Custom, Instance, and on Docker/Docker Autoscaler/Docker Machine only on Windows.
- `FF_USE_NATIVE_STEPS` is README-only: absent from the runner feature-flag table and from runner `flags.go` on `main`. Do not tell users to set it.
- Latest released step-runner: v0.46.0 (2026-11-27). CHANGELOG top v0.47.0 is unreleased.
- `gitlab-runner exec` no longer exists (19.6.2: "Command exec not found"); local test is `step-runner ci`/`run`.
- `action:` (GitHub Actions bridge) is deprecated and always fetches `components/action-runner@main`: never write it.
- Components (`$[[ ]]`, pipeline creation) decide which jobs exist; Functions (`${{ }}`, job runtime) replace a job's `script`.
- Git-loaded functions are deprecated; use OCI references with a version tag.
- Missing today: conditionals, `setup:`/`teardown:`, always-run cleanup (epic phase 3 "Not started").
- Use the Functions page as the authority for syntax; the `ci/yaml/#run` entry is stale (`step:`, "Requires GitLab Runner 17.1").

## Findings

### 2.1 Name and rename map
Quote ([functions page](https://docs.gitlab.com/ci/functions/)): "GitLab Functions was previously called CI/CD Steps. The feature and its syntax have been renamed."

| Old (deprecated) | New |
|---|---|
| CI/CD Steps | GitLab Functions |
| `step:` | `func:` |
| `step.yml` | `func.yml` |
| `${{ step_dir }}` | `${{ func_dir }}` |
| `${{ job.<variable_name> }}` | `${{ vars.<variable_name> }}` |

Source markdown confirms the same table ([doc_ci_functions__index.md](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/functions/_index.md), saved in scratch). Rename issues [step-runner#334](https://gitlab.com/gitlab-org/step-runner/-/issues/334) and [#335](https://gitlab.com/gitlab-org/step-runner/-/issues/335) (both opened 2025-12-11, closed 2025-12-19) require "both `step.yml` and `func.yml` should be supported" and "`step:` syntax continues to work". So old names still work but are deprecated; the parent epic is [gitlab-org epic 18000](https://gitlab.com/groups/gitlab-org/-/epics/18000) (named in #334). The step-runner repo itself still mixes names (exemplar audit: `dist/steps/script/func.yml` still uses `${{step_dir}}`, see `.agents/research/ci-audit/gitlab-exemplars.md` section 7).

### 2.2 Maturity
- Functions page banner: "Status: Experiment" and "GitLab Functions is an experimental feature in active development and is subject to breaking changes." ([functions](https://docs.gitlab.com/ci/functions/), same on [create](https://docs.gitlab.com/ci/functions/create/) and the [tutorial](https://docs.gitlab.com/tutorials/set_up_cicd_functions/)).
- step-runner README: "should not be used for production workloads yet" ([README](https://gitlab.com/gitlab-org/step-runner/-/raw/main/README.md)); `v0` image tag tracks `main` and "behavior could change at any time".
- Epic [11535](https://gitlab.com/groups/gitlab-org/-/epics/11535): phase 1 and 2 Complete, 2b (transition from before_script/script/after_script) In Progress, phase 3 (`setup`/`teardown`) Not started; Experiment stage FY26 Q3 to FY27 Q2, Beta FY27 Q3 ("timeline for implementation is not final"). Fetched via WebFetch summary (page is JS-heavy): treat exact quarters as UNVERIFIED verbatim.

Dated status sentence a rule prints: **"As of 2026-12, GitLab Functions (formerly CI/CD Steps) is an Experiment: subject to breaking changes, introduced in GitLab Runner 18.9, not for production."**

### 2.3 Runner support (conflict 20)
- [Install page](https://docs.gitlab.com/runner/install/step-runner/): Shell, SSH, Kubernetes, VirtualBox, Parallels, Custom and Instance executors need manual install; Docker, Docker Autoscaler and Docker Machine only on Windows; other executors use `gitlab-runner-helper` as step runner. No step-runner version is named. Download needs GPG key fingerprint check (`0FCD 59B1 6F4A 62D0 3839 27A5 42FF CA71 62A5 35F5`, expires 2029-01-05) plus `sha256sum -c`. Caveat: WebFetch summarised this page, not verbatim.
- [Functions page](https://docs.gitlab.com/ci/functions/): "To use functions, you might have to install a step runner on the runner executor you use." Variable limits: `${{ vars.X }}` reads only job variables prefixed `CI_`, `DOCKER_`, `GITLAB_`.
- Tutorial: "Introduced in GitLab Runner 18.9", no flag, private OCI via `DOCKER_AUTH_CONFIG`.
- README says "Requires `FF_USE_NATIVE_STEPS` ... currently only `docker` and `docker-autoscaler`". Counter-evidence: [runner feature-flag docs](https://docs.gitlab.com/runner/configuration/feature-flags/) have no such row (only `FF_SCRIPT_TO_STEP_MIGRATION` default `false`: "user scripts are migrated to steps and executed with the step-runner", and `FF_CONCRETE` default `false`), and [runner flags.go on main](https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/helpers/featureflags/flags.go) defines neither `FF_USE_NATIVE_STEPS` nor anything like it (grep, scratch `flags.go`).
- **Settlement:** the install page and tutorial are authoritative; the README line is stale. A rule cites the install page for executors and the Functions page for the 18.9 floor.
- Not settled: whether `docker` executor on 18.9+ runs `run:` with no manual step is only implied by "other executors use gitlab-runner-helper". Full run: gl-functions-run-local.

### 2.4 The `run:` keyword (conflict 22)
- Functions page: "You cannot use `before_script`, `after_script`, or `script` in a job when you run functions." Each step has "a `name`, either `func` or `script`, and optionally, `inputs` and `env`"; name is alphanumerics and underscores, not leading digit. Steps run in order.
- Incremental migration: a `script:` step inside `run:` is allowed ("Internally, functions converts the script to a function invocation"), so migrate by moving the old `script` lines into `run: [{name, script}]` first, then replace steps with `func:` one at a time.
- Conflict 22: the [`ci/yaml#run` entry](https://docs.gitlab.com/ci/yaml/#run) (source `doc/ci/yaml/_index.md` line 6031) says "Introduced in GitLab 17.3 with a feature flag named `pipeline_run_keyword` ... Requires GitLab Runner 17.1", flag "removed in GitLab 17.5", "ready for ... testing, but not ready for production", and still documents `step:` plus `step: ...echo-step@main`. It links to the Functions page. **Settlement:** the Functions page is authoritative for syntax and names; the yaml entry is cited only for the history (17.3 introduced, flag removed 17.5), and its Runner 17.1 requirement and `step:` examples are stale. Rule text: "`run:` arrived in GitLab 17.3 (flag removed 17.5); `func:` and OCI loading need Runner 18.9."

Correct vs incorrect:
```yaml
# correct (2026-12 names)
job:
  run:
    - name: say_hi
      func: registry.gitlab.com/gitlab-org/ci-cd/runner-tools/gitlab-functions-examples/echo:1
      inputs: {message: "Hi ${{ vars.CI_COMMIT_REF_NAME }}"}
# incorrect: mixes script and run; deprecated names (fixtures in scratch/.../fix/)
job:
  script: [echo hi]
  run:
    - name: a
      step: registry.example.com/x:1
      inputs: {m: "${{ job.FOO }} ${{ step_dir }}"}
```
Fixtures `fix/mixed.yml`, `fix/old-names.yml`, `fix/action.yml` are planted evidence; no GitLab lint was available offline, so rejection of the mixed job is from the documentation, not a run (UNVERIFIED by execution).

### 2.5 The `action:` bridge is a trap
[step-runner docs/spec/builtins/action.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/action.md) (clone `~/.cache/research-lang/exemplars/ci/gl-step-runner`, HEAD 5404b74e, 2026-12-10): "This feature is deprecated and will be removed." The compiler rewrites `action: owner/repo@ref` into `func` = git `https://gitlab.com/components/action-runner` at `main`; "There is no mechanism to pin to a specific version." The user-facing Functions page never mentions `action:`. Risk: the action runs third-party GitHub Action code through an unpinned `main` ref of a GitLab-hosted shim. Never write it; replace with a function or `script` step.

### 2.6 Functions vs Components
Quote ([functions page](https://docs.gitlab.com/ci/functions/)): "Components describe what jobs exist in a pipeline"; "GitLab Functions are reusable at the job level. They run inside a job and replace the `script`"; "A component can define a job and use functions internally".

| Question | Component | Function |
|---|---|---|
| Unit of reuse | pipeline fragment (jobs, stages) | steps inside one job |
| Expression | `$[[ inputs.x ]]` at pipeline creation | `${{ steps.id.outputs.x }}` at job runtime |
| Declared in | `templates/*.yml`, `spec:inputs` | `func.yml` (spec, then `---`, then definition) |
| Published as | CI/CD Catalog release | OCI image, semver tags |
| Maturity 2026-12 | GA | Experiment |
| Pick when | you need jobs, rules, stages, images | you need typed, versioned job logic reused across jobs |

A component may ship a `run:` job and mix both syntaxes (functions page example uses `version: $[[ inputs.go_version ]]` and `go_binary: ${{ steps.install_go.outputs.go_binary }}`). Rule: a component that ships `run:` inherits the Experiment label and the runner floor for every consumer; default to `script:` in components published to others.

### 2.7 What is missing today
Epic 11535: conditional execution of steps ("Support conditional execution of steps based on the outputs of previous steps") is a goal, not shipped; `setup`/`teardown` Not started (they "will replace the implicit functions provided by GitLab Runner"). Always-run cleanup is not mentioned by the epic; the functions page says a failed step stops the list ("stops if the step failed"). So no `after_script` equivalent exists inside `run:`. Git loading is "deprecated"; git repos "contain source, not compiled code".

### 2.8 Local experiment (2026-12-11, scratch dir)
```
docker pull registry.gitlab.com/gitlab-org/step-runner:v0   # created 2026-11-27T07:08Z, digest sha256:d0e452e6...
docker run --rm --entrypoint step-runner ...:v0 --version   -> step-runner version 0.46.0
docker run --rm gitlab/gitlab-runner:latest --version       -> Version: 19.6.2, Git revision ea3e7b9e, 19-6-stable, go1.26.11, built 2026-12-02
docker run --rm gitlab/gitlab-runner:latest exec --help     -> FATAL: Command exec not found.
docker run --rm -e CI_PROJECT_DIR=/tmp -e 'STEPS=[{"name":"hi","script":"echo hello-from-script-step"}]' --entrypoint step-runner ...:v0 ci
                                                            -> Running step name=hi / hello-from-script-step
```
Results: `gitlab-runner exec` was removed (it is gone in 19.6.2); `gitlab-runner-helper` is not in the runner image, so the runner cannot run a `run:` job without a GitLab server and a registered runner. Local loop is `step-runner ci` (STEPS JSON) and `step-runner run`. Files: `sr-version.txt`, `runner-version.txt`, `ci-run.txt`, `sr-help.txt`. Full function run is handed to gl-functions-run-local.

### 2.9 Conflict 19 (latest step-runner)
[Releases API](https://gitlab.com/api/v4/projects/52469398/releases): v0.46.0 released 2026-11-27T07:18Z, then v0.45.0 2026-09-17, v0.44.0 2026-08-07. [CHANGELOG](https://gitlab.com/gitlab-org/step-runner/-/blob/main/CHANGELOG.md) at HEAD 5404b74e (2026-12-10) tops with `v0.47.0` (DOCKER_AUTH_CONFIG job-variable fallback, !617) and there is no v0.47.0 tag or release as of 2026-12-11. **Settlement:** latest released = v0.46.0; v0.47.0 = unreleased. Both sides were right at different fetch times. A rule must name a release only from the Releases API, never the CHANGELOG head.

## Normative guidance candidates

1. **Print the dated status.** When writing about Functions, state "As of 2026-12, GitLab Functions (formerly CI/CD Steps) is an Experiment, introduced in GitLab Runner 18.9, subject to breaking changes." Rationale: agents recall Steps as Beta/GA. Verify: the string `Experiment` and a date appear in any Functions answer or comment.
2. **Adoption gate.** Write `run:` with `func:` only if all hold: (a) the user asked for Functions or consented after being told "Experiment"; (b) runner is 18.9 or newer; (c) the executor is Docker-family on Linux, or step-runner is manually installed on it; (d) the pipeline is non-production or a branch/pilot. Otherwise write `script:`. Verify: the reviewer finds the consent and runner version in the task or MR text; `git ls-files -z '*.yml' | xargs -0 -r grep -n -E '^\s+func:'` hits only in files tied to a documented pilot.
3. **Cite the Functions page, not the yaml page,** for names and syntax; cite `ci/yaml#run` only for 17.3/17.5 history. Verify: no `step:` key in the output (rule 6).
4. **No mixing.** A job with `run:` must not hold `script`, `before_script`, `after_script`. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -n -E '^\s+(before_script|after_script|script):'` and inspect jobs that also have `run:`; use `gitlab-ci-lint` (or `glab ci lint`) on the file.
5. **Migrate incrementally.** Move `script` lines to `run: [{name, script}]` first, replace with `func:` per step later. Verify: diff shows only one concern per commit.
6. **Use new names only.** Never emit `step:`, `step.yml`, `${{ step_dir }}`, `${{ job.X }}`. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'step\.yml|\$\{\{ ?step_dir|\$\{\{ ?job\.|^\s+step:|[ -]step: '`.
7. **Never write `action:`.** Rationale: deprecated, fetches `components/action-runner@main`, unpinnable. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -n -E '^\s+(-\s+)?action:|action-runner'`.
8. **OCI, tagged, not Git.** `func:` references use `registry/path:<semver tag>`, never a git URL or `@main`. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -n -E 'func:.*(gitlab\.com/.+@|\.git|:latest|:main)'` returns nothing.
9. **Functions vs Components.** Use a Component to add jobs/stages; use a Function for job-level logic. Do not ship `run:` jobs in a component published to other teams while Functions is Experiment unless the README states the runner floor. Verify: component `templates/*.yml` grep for `^\s+run:` plus README mention of "18.9".
10. **Do not name `FF_USE_NATIVE_STEPS`.** Verify: `git ls-files -z | xargs -0 -r grep -n 'FF_USE_NATIVE_STEPS'` returns nothing; flags allowed to mention are those in the runner flags table.
11. **Expression syntax by time.** `$[[ ]]` only for pipeline-creation values; `${{ }}` only inside `run:` values. `vars.` reads only `CI_`/`DOCKER_`/`GITLAB_` job variables. Verify: grep `\$\{\{ vars\.` names and check the prefix.
12. **Version printing.** When quoting step-runner, take the version from the Releases API (`https://gitlab.com/api/v4/projects/52469398/releases`), never from CHANGELOG head. Verify: cited tag exists in the API output.
13. **No always-run cleanup inside `run:`.** If a job needs guaranteed cleanup, keep it in a classic `script`/`after_script` job. Verify: jobs with `run:` contain no cleanup step relied on after failure.

## AI-agent angle

| Typical mistake | Mechanical check |
|---|---|
| Calls it "CI/CD Steps", writes `step:` / `step.yml` / `${{ step_dir }}` / `${{ job.X }}` | rule 6 grep |
| Calls it Beta/GA or "production ready" | grep `Experiment` present, no `production-ready` near Functions |
| Writes `run:` plus `script:` in the same job | rule 4 lint |
| Recommends `FF_USE_NATIVE_STEPS` (README text) | rule 10 grep |
| Suggests `gitlab-runner exec` for local tests | grep `gitlab-runner exec` returns nothing |
| Uses `action: actions/checkout@v4` as if GitHub Actions ran natively | rule 7 grep |
| Confuses `$[[ ]]` and `${{ }}` | rule 11 |
| Uses git `func:` refs or `@main` | rule 8 grep |
| Takes v0.47.0 from CHANGELOG as released | rule 12 |

## Contested / evolving

- Beta: epic targets FY27 Q3; not final; re-fetch before asserting. Trend: renamed, OCI-first, git loading to be removed, `script` migration flags (`FF_SCRIPT_TO_STEP_MIGRATION`, `FF_CONCRETE`) growing.
- Docs drift: README, `ci/yaml` entry and step-runner repo files still carry old names/flags. Trend: converge on Functions page names.
- Whether Functions will replace `script` globally (epic phase 2b) is a stated direction, not a commitment.

## Sources

| URL | What | Date/era | Why |
|---|---|---|---|
| https://docs.gitlab.com/ci/functions/ | Functions page (primary) | 2026-12, Runner 18.9 | status, rename map, Components section, run rules |
| https://docs.gitlab.com/ci/steps/ | old URL, 301 to functions | 2026-12 | proves rename |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/functions/_index.md | docs source (primary) | 2026-12 | verbatim text |
| https://docs.gitlab.com/ci/functions/create/ | create/publish page (primary) | 2026-12 | Experiment, OCI semver |
| https://docs.gitlab.com/tutorials/set_up_cicd_functions/ | tutorial (primary) | 2026-12 | 18.9, DOCKER_AUTH_CONFIG |
| https://docs.gitlab.com/runner/install/step-runner/ | manual install (primary) | 2026-12 | executors needing install |
| https://docs.gitlab.com/runner/configuration/feature-flags/ | runner feature flags (primary) | 2026-12 | no NATIVE_STEPS row |
| https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/helpers/featureflags/flags.go | runner source (primary) | 2026-12 | flag absent |
| https://docs.gitlab.com/ci/yaml/#run | yaml `run` entry (primary, stale) | 17.3 era | conflict 22 |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md | docs source line 6031 | 2026-12 | verbatim history |
| https://gitlab.com/groups/gitlab-org/-/epics/11535 | CI steps epic (primary) | 2026-12 | phases, Beta target |
| https://gitlab.com/api/v4/projects/52469398/releases | releases API (primary) | 2026-12-11 | v0.46.0 |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/CHANGELOG.md | CHANGELOG (primary) | HEAD 2026-12-10 | v0.47.0 unreleased |
| https://gitlab.com/gitlab-org/step-runner/-/raw/main/README.md | README (primary, stale flag) | 2026-12 | not for production |
| https://gitlab.com/gitlab-org/step-runner/-/issues/334 and /335 | rename issues | 2025-12 | rename compat |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/action.md | action spec | 2026-12 | action trap |
