---
title: What GitLab lint, schema and gitlab-ci-local catch (calibration, as of 2026-12)
topic: gl-lint-calibration
agent: gl-lint-calibration (ci-testing, wave 1)
model: sonnet
date_researched: 2026-12-11
sources_count: 21
scope: |
  Covers every local or API validator for `.gitlab-ci.yml`, component templates and Functions as of 2026-12-11: CI Lint and its simulation, the lint API, `glab ci lint`, the GitLab CI JSON schema via check-jsonschema, gitlab-ci-local, yamllint, Checkov, KICS. Calibrated on a planted corpus of 45 defects plus 1 false-positive probe (46 cases, each with a clean twin) and on 5 exemplar repos. Decides the `GL-GATE` command lines and lists the defect classes only a reading rule catches.
  NOT covered: the server layer (CI Lint simulation, `glab ci lint`, the lint API all need a GitLab token; `did not run`, see 1.3), GitLab Runner behaviour, shell inside `script:` (route to `skills/shell-quality-reference/checks/ci-gl-extract.py`), secret scanners.
---

# What GitLab lint, schema and gitlab-ci-local catch

## Contents

1. Summary
2. Findings
   1. The server layer: CI Lint, simulation, lint API, glab
   2. Tool inventory and pinned versions
   3. Corpus and method
   4. The matrix
   5. check-jsonschema and the GitLab schema
   6. gitlab-ci-local
   7. yamllint
   8. Checkov
   9. KICS
   10. Exemplar noise
   11. Does any local tool validate `spec:inputs`?
   12. The GL-GATE decision
   13. Defect classes only a reading rule catches
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- No local tool replaces the server. Of 45 planted defects the offline gate (yamllint + check-jsonschema + gitlab-ci-local) catches 24 with 0 hard false positives on the clean twins; 4 more are skipped with a printed reason; 17 are left to the server or to a reading rule.
- gitlab-ci-local 4.78.0 is the only local tool that reads components: it validates input type, options, regex, required and undeclared inputs against a consumer pipeline, and caught 9 of the 13 component/input defects.
- check-jsonschema against the GitLab schema caught 8 of 45, all shape errors in a plain pipeline file (colon in `script`, `id_tokens` without `aud`, empty `script`, wrong `when`, `allow_failure` as a string). It sees nothing inside a component, because the consumer file only contains `include: component`.
- Never run check-jsonschema on a component template body: 17 of 33 template files in the exemplar repos fail on `$[[ inputs.x ]]` standing where the schema wants a boolean, array or enum. That is pure noise.
- Never run check-jsonschema on a file that starts with a `spec:` header plus `---`: it reads one YAML document and aborts with `expected a single document in the stream`.
- `gitlab-ci-local --validate-dependency-chain` run alone catches a `needs` on a job removed by `rules` (`build is when:never, but its needed by test`); combined with `--list` it silently passes. On a `needs` cycle it hangs, so wrap it in `timeout -s KILL 30` with stdin closed.
- gitlab-ci-local does not support `run:` (Functions): a valid `run:` job fails with `job must have script specified`. Skip it for any file with `run:` and say so.
- gitlab-ci-local exits 0 on `WARN` lines, including duplicate keys; it parses YAML 1.2 (`yes` stays the string `yes`, `0755` prints as `755`), so add yamllint (YAML 1.1 via PyYAML) for key-duplicates, truthy and octal.
- gitlab-ci-local silently accepts a consumer input the spec never declared (typo `mdoe: fast`); only the server or a reading rule catches it.
- Checkov 3.4.14 ships three GitLab checks: CKV_GITLABCI_3 returns PASSED unconditionally, CKV_GITLABCI_2 matches two literal strings and also flags a guarded workflow, CKV_GITLABCI_1 flags every `curl` line containing `$CI` including the documented `JOB-TOKEN` header call. Do not gate on Checkov.
- KICS has no GitLab CI queries (its CICD queries are GitHub Actions only), and its GitHub Action and Docker tags were compromised in March and April 2026. Do not run it; do not list it in the gate.
- `POST /projects/:id/ci/lint` and `glab ci lint` return `403 Forbidden` without a token; `GET /projects/:id/ci/lint` on a public project works anonymously but only lints the project's own file. The global `POST /api/v4/ci/lint` returns 404.
- `GL-GATE` has an offline layer and a server layer. The offline layer exits 0 (clean), 1 (failure) or 3 (clean but a layer was skipped); the server layer prints `NOT RUN` unless a token exists. A skipped layer is never printed as a pass.
- When a job looks surprising run `gitlab-ci-local --preview` and read it: it shows the merged result where arrays were replaced, `default:` leaked into a job, and an array input became a JSON string.
- 21 of 45 defect classes have no offline detector in the gate (17 silent, 4 skipped); section 2.13 lists them and the rule text must carry them as reading rules.

## Findings

### 1. The server layer: CI Lint, simulation, lint API, glab

**1.1 What the docs promise.** The CI Lint tool "checks the syntax of GitLab CI/CD configuration, including configuration added with the `includes` keyword", and a simulation "runs as a Git `push` event on the default branch" and can surface problems with `needs` and `rules`; a simulation needs "permissions to create pipelines on this branch" ([CI Lint docs](https://docs.gitlab.com/ci/yaml/lint/), fetched 2026-12-11). The page lists the VS Code extension, the `glab` CLI and the CI lint API as the other ways in, and states no limitations. Consequence: a default-branch push simulation says nothing about merge-request, tag or schedule pipelines; run it per pipeline source if the YAML branches on `$CI_PIPELINE_SOURCE`.

**1.2 The lint API.** `POST /projects/:id/ci/lint` validates submitted `content` in the project's context (params `dry_run`, `include_jobs`, `ref`); `GET /projects/:id/ci/lint` validates the existing `.gitlab-ci.yml` (params `content_ref`, `dry_run`, `dry_run_ref`, `include_jobs`; `ref` and `sha` deprecated). If an administrator requires authentication, GET requires it "including for public projects"; `CI_JOB_TOKEN` returns 401; the setting `ci_lint_api_require_authentication` was introduced in 19.6 ([lint API docs](https://docs.gitlab.com/api/lint/), fetched 2026-12-11). The response has `valid`, `errors`, `warnings`, `merged_yaml`, `includes`, `jobs`.

**1.3 What I ran against gitlab.com (no token available; the simulation `did not run`).**

```text
$ curl -s -w "\nHTTP %{http_code}\n" -X POST -H 'Content-Type: application/json' -d '{"content":"x: 1"}' https://gitlab.com/api/v4/projects/gitlab-org%2Fcli/ci/lint
{"message":"403 Forbidden"}  HTTP 403
$ curl -s https://gitlab.com/api/v4/projects/gitlab-org%2Fcli/ci/lint        # GET, public project
{"valid":true,"errors":[],"warnings":[],"merged_yaml":"---\nvariables:\n ...   HTTP 200
$ curl -s -X POST ... https://gitlab.com/api/v4/ci/lint                     # old global endpoint
{"error":"404 Not Found"}  HTTP 404
$ glab ci lint -R gitlab-org/cli x.yml        # glab 1.138.0, no GITLAB_TOKEN, empty HOME
POST https://gitlab.com/api/v4/projects/34675721/ci/lint: 403 {message: 403 Forbidden}.
```

So the simulation, `glab ci lint` and POST lint did not run; reason: no token with `api` scope existed in this environment. Anonymous GET only lints a file that already sits in a public project, so it cannot check planted content. A self-managed GitLab CE in docker was not started (multi-GB image plus a manual admin-token step; effort not measured). A team with a token runs the server layer instead.

**1.4 glab.** `glab ci lint [flags]` "Defaults to the `.gitlab-ci.yml` file in the current directory", accepts a URL, `--dry-run` ("Run pipeline creation simulation"), `--include-jobs`, `--ref` ("When '--dry-run' is true, sets the branch or tag context"); the page documents no exit codes and no auth requirement ([glab lint docs](https://gitlab.com/gitlab-org/cli/-/raw/main/docs/source/ci/lint.md), fetched 2026-12-11). Observed: glab 1.138.0 (released 2026-12-09, [release feed](https://gitlab.com/api/v4/projects/gitlab-org%2Fcli/releases)) needs a git repository or `-R group/project`, and it POSTs, so it needs a token.

### 2. Tool inventory and pinned versions

Versions installed and checked 2026-12-11:

| Tool | Version | Install line (verified) | Role |
|---|---|---|---|
| yamllint | 1.38.0 | `python3 -m pip install --target DIR yamllint==1.38.0` | YAML 1.1 hygiene |
| check-jsonschema | 0.40.0 (vendored GitLab schema refreshed 2026-11-27) | `python3 -m pip install --target DIR check-jsonschema==0.40.0` | JSON-schema shape |
| gitlab-ci-local | 4.78.0 (npm, published 2026-12-08) | `npm install gitlab-ci-local@4.78.0` | merge, rules, inputs, needs |
| Checkov | 3.4.14 | `pip install checkov==3.4.14` (installed earlier by the harness) | evaluated, rejected |
| glab | 1.138.0 | release tarball `glab_1.138.0_linux_amd64.tar.gz` | server layer only |
| KICS | not run | n/a | rejected, see 2.9 |

The check-jsonschema changelog records vendored-schema refreshes on 2026-06-12, 06-29, 08-08, 09-20, 10-25 and 11-27; `gitlab-ci` is in most ([changelog](https://github.com/python-jsonschema/check-jsonschema/blob/main/CHANGELOG.rst)). Its pre-commit hook for GitLab passes `--data-transform gitlab-ci --regex-variant nonunicode` (read in the installed `check_jsonschema/catalog.py`, lines 243-257); the gate copies both flags.

### 3. Corpus and method

45 planted defects plus 1 false-positive probe, each with a clean twin: 13 component cases (`c01`-`c13`: `templates/t.yml` plus a consumer `.gitlab-ci.yml` that does `include: component: $CI_SERVER_FQDN/$CI_PROJECT_PATH/t@$CI_COMMIT_SHA`) and 33 pipeline cases (`p01`-`p33`). Fixtures: `.agents/research/ci-testing/scratch/gl-lint-calibration/fixtures/<id>/{bad,good}/` (generator `gen.py`). Runner `run.sh` git-inits each case with remote `git@gitlab.com:fx/proj.git`, runs each tool and stores `results/<id>.<side>.<tool>.{out,rc}`; matrix `mdmatrix.py`; gate `gl-gate.sh` and `rungate.sh`, results in `gate-out/`. A tool "catches" a case if it exits non-zero on `bad`; it has a false positive if it exits non-zero on `good`. A case where both twins fail is "caught+FP", which is not a real catch.

Commands run (from each fixture working copy):

```text
yamllint -s -d '{extends: default, rules: {line-length: disable, document-start: disable, comments: disable, comments-indentation: disable, octal-values: {forbid-implicit-octal: true, forbid-explicit-octal: true}, truthy: {check-keys: false}}}' .
check-jsonschema --builtin-schema vendor.gitlab-ci --data-transform gitlab-ci .gitlab-ci.yml
check-jsonschema --schemafile fetched/schema.json --data-transform gitlab-ci .gitlab-ci.yml     # GitLab master ci.json
gitlab-ci-local --list | --preview | --validate-dependency-chain   (3 separate invocations)
checkov -f .gitlab-ci.yml --framework gitlab_ci --compact --quiet
split_cjs.py templates/t.yml schema.json   # splits at '---', validates spec header and body separately
```

### 4. The matrix

`caught` = non-zero on the bad file and the clean twin passes. `caught+FP` = both twins fail (not a real catch). `FP` = only the clean twin fails. `-` = silent. `skip` = gate exit 3. Raw table: `scratch/gl-lint-calibration/matrix.md`.

| id | defect class | yamllint | check-jsonschema | cjs split spec/body | gitlab-ci-local | gcl dep-chain | Checkov | GL-GATE |
|---|---|---|---|---|---|---|---|---|
| c01 | untyped boolean input in rules:if | - | - | caught | caught | caught | - | caught |
| c02 | required input with no default, consumer omits it | - | - | - | caught | caught | - | caught |
| c03 | regex wrapped in slashes | - | - | - | caught | caught | - | caught |
| c04 | empty spec:inputs section | - | - | caught+FP | - | - | - | - |
| c05 | spec header without --- separator | - | - | - | caught | caught | - | caught |
| c06 | global default: in a component template | - | - | - | - | - | - | - |
| c07 | interpolating an input the spec does not declare | - | - | - | caught | caught | - | caught |
| c08 | input default does not match declared type | - | - | caught | caught | caught | - | caught |
| c09 | default outside options | - | - | - | caught | caught | - | caught |
| c10 | consumer passes a value outside options | - | - | - | caught | caught | - | caught |
| c11 | consumer passes an input the spec lacks (typo) | - | - | - | - | - | - | - |
| c12 | consumer passes a string to a boolean input | - | - | caught+FP | caught | caught | - | caught |
| c13 | array input interpolated inside a larger string | - | - | - | - | - | - | - |
| p01 | only mixed with rules | - | - | n/a | - | - | - | - |
| p02 | branch + MR rules without workflow guard | - | - | n/a | - | - | - | - |
| p03 | rules:changes without compare_to | - | - | n/a | - | - | - | - |
| p04 | array replaced (not merged) by an overriding job | - | - | n/a | - | - | - | - |
| p05 | needs on a job removed by rules | - | - | n/a | - | caught | - | caught |
| p06 | needs cycle | - | - | n/a | - | caught (hang) | - | caught |
| p07 | octal-looking unquoted variable | caught | - | n/a | - | - | - | caught |
| p08 | colon-space in an unquoted script line | - | caught | n/a | caught | caught | - | caught |
| p09 | image `:latest` | - | - | n/a | - | - | - | - |
| p10 | removed `CI_JOB_JWT_V2` | - | - | n/a | - | - | - | - |
| p11 | id_tokens entry without aud | - | caught | n/a | caught | caught | - | caught |
| p12 | `run:` together with `script:` | - | - | n/a | FP | FP | - | skip |
| p13 | deprecated `step:` key inside `run:` | - | - | n/a | caught+FP | caught+FP | - | skip |
| p14 | Git-repository function reference | - | - | n/a | caught+FP | caught+FP | - | skip |
| p15 | duplicate mapping key | caught | caught | n/a | - (WARN only) | - | - | caught |
| p16 | unquoted `yes` in variables | caught | - | n/a | - | - | - | caught |
| p17 | job typo `scrpt` (no script) | - | caught | n/a | caught | caught | - | caught |
| p18 | stage not in stages | - | - | n/a | caught | caught | - | caught |
| p19 | extends a job that does not exist | - | - | n/a | caught | caught | - | caught |
| p20 | invalid rules:if expression (`=`) | - | - | n/a | caught | caught | - | caught |
| p21 | CI secret variable sent via curl | - | - | n/a | - | - | caught+FP | - |
| p22 | include: component pinned to `@main` | - | - | n/a | caught+FP (network) | caught+FP | - | skip |
| p23 | script: empty list | - | caught | n/a | caught | caught | - | caught |
| p24 | variables as a list | - | caught | n/a | caught | caught | - | caught |
| p25 | artifacts:expire_in not a duration | - | - | n/a | - | - | - | - |
| p26 | invalid `when:` value | - | caught | n/a | caught | caught | - | caught |
| p27 | trigger together with script | - | - | n/a | - (WARN) | - | - | - |
| p28 | allow_failure as a string | - | caught | n/a | caught | caught | - | caught |
| p29 | push + merge_request_event rules, no workflow | - | - | n/a | - | - | caught | - |
| p30 | same rules with a workflow guard (FP probe) | - | - | n/a | - | - | FP | - |
| p31 | secret sent via curl in a block scalar | - | - | n/a | - | - | caught+FP | - |
| p32 | image without a tag | - | - | n/a | - | - | - | - |
| p33 | literal token in `variables:` | - | - | n/a | - | - | - | - |

Per-tool totals over 46 cases (`matrix.tsv`): yamllint 3 caught / 0 FP; check-jsonschema 8 / 0 (the vendored and the GitLab-master schema give identical verdicts on all 46); cjs split 4 flagged of which 2 real (c01, c08) and 2 FP (c04, c12 clean twins); gitlab-ci-local `--list` 22 flagged of which 19 real, 4 FP (p12 to p14, p22); with the dependency-chain run 24 flagged, 21 real; Checkov 4 flagged of which 1 real (p29), 3 FP; GL-GATE 24 real catches, 0 hard FPs, 4 skips (exit 3). Wall time on a one-job file: yamllint 0.09 s, check-jsonschema 0.19 s, gitlab-ci-local 0.44 s, Checkov 2.5 s.

### 5. check-jsonschema and the GitLab schema

Invocation: `check-jsonschema --builtin-schema vendor.gitlab-ci --data-transform gitlab-ci --regex-variant nonunicode FILE`. `vendor.gitlab-ci` is one of the vendored schema copies ([usage docs](https://check-jsonschema.readthedocs.io/en/latest/usage.html)); `--data-transform gitlab-ci` expands `!reference` ([changelog 0.17.0](https://github.com/python-jsonschema/check-jsonschema/blob/main/CHANGELOG.rst)). The schema is GitLab's own `ci.json` ([source](https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/assets/javascripts/editor/schema/ci.json), 130 KB fetched 2026-12-11). The vendored copy lags master slightly (cache `anyOf` with `!reference`, one deprecation note); all 46 verdicts were identical.

What the schema knows: top-level `spec`, `run` (Functions steps) accepting both `step` and `func` keys (`oneOf` on `required: [step]` and `required: [func]`), `id_tokens` with required `aud`, `rules:changes:compare_to`. Consequences:

- It catches shape errors in a plain pipeline (8 of 45).
- It cannot tell `step:` (deprecated) from `func:`: both pass (p13).
- It cannot see components: the consumer file holds only `include: component`.
- Component body files carry `$[[ inputs.x ]]` where a boolean, array or enum is required. Observed on the exemplars:

```text
gl-c-opentofu templates/plan.yml:  $['$[[ inputs.as ]]'].rules: '$[[ inputs.rules ]]' is not of type 'array', 'null'
gl-c-opentofu templates/detect-drift.yml: ...artifacts.access: '$[[ inputs.artifacts_access ]]' is not one of ['none','developer','maintainer','all']
gl-c-markdownlint templates/markdownlint.yml: ...allow_failure: '$[[ inputs.allow_failure ]]' is not valid under any of the given schemas
```

  17 of 33 template files fail this way, and `spec:` with a null value (the documented fix for an empty `spec:inputs`) fails with `None is not of type 'object'` (c04 clean twin). Never run it on component bodies.
- A file with `spec:` + `---` is two documents: `ComposerError: expected a single document in the stream` (opentofu root pipeline, which uses pipeline-level inputs, and `.gitlab/ci/container-scanning.gitlab-ci.yml`).

Wrong and right for the one component class the schema does catch (c08):

```yaml
# wrong: type number, default is text -> schema and gitlab-ci-local both fail
spec:
  inputs:
    retries:
      type: number
      default: many
---
# right
spec:
  inputs:
    retries:
      type: number
      default: 2
---
```

### 6. gitlab-ci-local

gitlab-ci-local runs pipelines "as shell executor or docker executor"; its README documents `--list`, `--list-all`, `--list-csv`, that "Input types, options, and regular expressions are validated by default", `--skip-input-validation` ("Required inputs and interpolation keys are still validated"), and that external includes "are only fetched once and cached" with `--fetch-includes` to refresh ([README](https://github.com/firecow/gitlab-ci-local/blob/master/README.md), fetched 2026-12-11). The README says nothing about `--preview`, `run:` or component resolution; I took those from `--help` and from running 4.78.0. Release notes: 4.77.0 "evaluate spec:inputs:regex with RE2 like GitLab", 4.76.0 "add option to skip CI/CD input validation", 4.75.0 "refresh the bundled gitlab ci schema" and "reject non-string rules:if" ([releases](https://github.com/firecow/gitlab-ci-local/releases)).

Observed behaviour (4.78.0; every claim from `results/` unless noted):

- **Local components work.** `include: component: $CI_SERVER_FQDN/$CI_PROJECT_PATH/t@$CI_COMMIT_SHA` resolves to `templates/t.yml` (or `templates/t/template.yml`) of the current git repository. This is the self-test shape the official components use ([audit](../ci-audit/gitlab-exemplars.md) section 5). A remote component is fetched with `git archive --remote=ssh://...` and fails offline: `Component include could not be fetched ... Host key verification failed` (p22).
- **Input validation catches** a missing required input (`env_name input: required value has not been provided`), wrong type, value outside `options`, regex mismatch, undeclared `inputs.x` interpolation and a missing `---` (c01-c03, c05, c07-c10, c12).
- **Input blind spots:** a consumer passing an input the spec never declared (`mdoe: fast`) is silently dropped (c11); an empty `spec:inputs:` passes (c04); `$[[ inputs.x[0] ]]` array indexing and `|` functions print ` WARN  interpolation functions is currently not supported via gitlab-ci-local. Functions will just be a no-op.` and the opentofu pipeline then fails with `latest_opentofu_version input: provided value is not a string`; the same pipeline passes with `--skip-input-validation`. Array index notation is documented GA in 18.11 ([inputs docs](https://docs.gitlab.com/ci/inputs/)), so gitlab-ci-local lags the server here.
- **Merge, `extends`, `stage` and `rules:if` are checked:** unknown `extends`, stage not in `stages`, job without script, invalid `rules:if` expression (evaluated as JavaScript: `"main" = "main"` fails; p20).
- **`--list` and `--preview` run the same validation** (identical verdicts on all 46 cases); `--preview` also prints the merged YAML, which is how reading rules are checked: p04 shows `script: [make extra]` replacing the included `[make deps, make build]`; c06 shows a global `default: image` merged into the job; c13 shows `script: - ls "["a","b"]"`.
- **`--validate-dependency-chain`** catches p05 only when run without `--list`: `build is when:never, but its needed by test` (rc 1); with `--list` it silently passes. On a `needs` cycle (p06) it never returns (killed after 15 s, rc 137). `gitlab-ci-local a` on that cycle runs job `a` and ignores `needs`. Always wrap in `timeout -s KILL` with `</dev/null`.
- **Warnings do not fail.** Duplicate key: ` WARN  duplicated mapping key detected! Values will be overwritten!` with rc 0 (p15). A valid `trigger:` job prints ` WARN  The job: ... will be no-op. Multi-project pipeline is not supported by gitlab-ci-local`. A gate that greps for `WARN` produces a false positive on every `trigger:project`; leave duplicates to yamllint.
- **YAML 1.2.** `--preview` prints `FILE_MODE: '755'` for `0755` and `DEBUG: 'yes'` for `yes`. GitLab's server parser is a different implementation; octal and `yes` are hazards that yamllint (YAML 1.1) catches, and I could not check what the server does with them (UNVERIFIED, no token).
- **No `run:` support.** The p12 clean twin (`job: run: [ {name, func} ]`) fails with `job must have script specified`; every Functions job is a false positive (p12 to p14).
- **Network.** A run on the opentofu exemplar downloaded `components/container-scanning 5.2.0` (4.8 s total); on a clean runner a remote include needs outbound access.

### 7. yamllint

yamllint 1.38.0 (PyYAML, YAML 1.1) with `-s` (warnings fail) and an explicit config catches duplicate keys (p15), implicit octal `0755` (p07; `octal-values` is off in `default`), and `yes` as a boolean (p16; a warning by default, so `-s` is required). Zero false positives on the 46 clean twins. The full default ruleset is noisy on real repos (indentation, final newline: 4 of 5 exemplars fail it with the strict custom config shown in 2.3), so the gate enables three rules only.

### 8. Checkov

Checkov 3.4.14 ships three GitLab CI checks ([policy index](https://www.checkov.io/5.Policy%20Index/gitlab_ci.html); behaviour read in the installed source `checkov/gitlab_ci/checks/job/`):

- `CKV_GITLABCI_1` "Suspicious use of curl with CI environment variables in script": fails when a script line `startswith("curl")` and contains `$CI`. It flags the documented safe call `curl --header "JOB-TOKEN: $CI_JOB_TOKEN" "$CI_API_V4_URL/..."` (p21 and p31 clean twins) and misses `wget`, `sudo curl` and block scalars that start with another command.
- `CKV_GITLABCI_2` "Avoid creating rules that generate double pipelines": fails when two `if:` rules start with the literal `$CI_PIPELINE_SOURCE == "merge_request_event"` or `== "push"`. It missed the common `$CI_COMMIT_BRANCH` idiom (p02) and flags a pipeline whose `workflow:rules` already prevents duplicates (p30).
- `CKV_GITLABCI_3` "Detecting image usages": `scan_conf` returns `CheckResult.PASSED` unconditionally; `:latest` and untagged images pass (p09, p32).

It only scans files named `.gitlab-ci.yml`; `templates/t.yml` produced no output. It took 2.5 s per file. Verdict: 1 real catch of 46 (p29), 3 false positives; not a gate. Its two useful ideas (curl with CI secrets, duplicate pipelines) become reading rules.

### 9. KICS

KICS has no GitLab CI queries: its CICD query page lists four queries, all under GITHUB (Run Block Injection, Script Block Injection, Unsecured Commands, Unpinned Actions Full Length Commit SHA) ([KICS CICD queries](https://docs.kics.io/latest/queries/cicd-queries/)). It was not run. Separately: on 2026-03-23 the `ast-github-action` and `kics-github-action` were compromised ([GitLab blog](https://about.gitlab.com/blog/pipeline-security-lessons-from-march-supply-chain-incidents/)); on 2026-04-22 `checkmarx/kics` Docker tags `latest`, `v2.1.20`, `v2.1.20-debian`, `alpine`, `debian` were overwritten and `v2.1.21`, `v2.1.21-debian` created, then restored to the 2026-03-03 image; Docker advises re-pulling by digest and pinning to it ([Docker blog](https://www.docker.com/blog/trivy-kics-and-the-shape-of-supply-chain-attacks-so-far-in-2026/)). Rule: no KICS in the GitLab gate; if an owner adds it, digest-pin the image to a digest the owner verified clean.

### 10. Exemplar noise

Run on clean, published code (clones from the `ci-audit` run; every hit is a candidate false positive). Commits: markdownlint 989985c (2026-11-10), opentofu 62da55c (2026-12-11), ruby 4f6db2f (2026-10-12), secret-detection 9a58299 (2026-11-26), to-be-continuous python 575e729 (2026-12-04). Raw output: `scratch/gl-lint-calibration/exemplar-results/` and `exemplar-gate/`.

| Tool | markdownlint | opentofu | ruby | secret-detection | tbc python |
|---|---|---|---|---|---|
| check-jsonschema on template bodies | 1 of 1 files fail | 15 of 22 fail | 1 of 4 fail | 0 of 1 | 0 of 5 |
| check-jsonschema on root `.gitlab-ci.yml` | ok | parse abort (spec header) | ok | ok | ok |
| gitlab-ci-local `--list` | rc 0 | rc 1 (array index) | rc 0 | rc 0 | rc 0 |
| Checkov | 3 pass 0 fail | 3 pass 0 fail | 3 pass 0 fail | 3 pass 0 fail | 10 pass 0 fail |
| yamllint strict, 3-rule-plus-default set from 2.3, whole repo | fail | fail | fail | fail | pass |
| **GL-GATE (final)** | rc 0 | rc 3 (3 SKIP lines) | rc 0 | rc 0 | rc 0 |

The final gate has zero hard failures on all five exemplars; opentofu returns exit 3 with three printed SKIP lines (two multi-document pipeline files, one array-index input validation). Checkov never fires on this clean code, but it also never fires on `:latest`, 19 of which the audit counted in the official templates ([audit](../ci-audit/gitlab-exemplars.md) section 2).

### 11. Does any local tool validate `spec:inputs`?

Settled for the inputs dive: yes, one, and partially. gitlab-ci-local validates input type, `options`, `regex` (RE2 since 4.77.0), required-ness and undeclared interpolation keys, but only when a consumer pipeline in a git repo includes the component; it misses unknown consumer inputs (c11), empty `spec:inputs` (c04) and array-index or function interpolation. check-jsonschema validates the shape of the `spec` header (default type mismatch c08; a null `spec:` is a false positive). Regex wrapped in slashes (c03) is caught by gitlab-ci-local; GitLab's inputs docs show `regex: ^v\d\.\d+(\.\d+)$` without slashes ([inputs docs](https://docs.gitlab.com/ci/inputs/)). The documented limits (20 inputs per pipeline, 1 KB per interpolation block, 3 functions per block) are server rules; I did not test them (no token; gitlab-ci-local does not model them).

### 12. The GL-GATE decision

`GL-GATE` is two layers. Install lines are verified (2.2). The script below ran on all 46 cases and 5 exemplars (`scratch/gl-lint-calibration/gl-gate.sh`):

```bash
#!/bin/bash
# GL-GATE offline layer. Exit 0 clean, 1 failure, 3 clean-but-skipped (SKIP lines printed).
cd "${1:-.}" || exit 64; fail=0; skip=0
files=$(git ls-files -z '*.yml' '*.yaml' | tr '\0' ' ')
yamllint -s -d '{rules: {key-duplicates: enable, octal-values: {forbid-implicit-octal: true, forbid-explicit-octal: true}, truthy: {check-keys: false}}}' $files || fail=1
pipes=$(git ls-files -z '.gitlab-ci.yml' '.gitlab-ci.yaml' '.gitlab/ci/*.yml' | tr '\0' ' ')
single=""; for f in $pipes; do if grep -qE '^---[[:space:]]*$' "$f"; then echo "SKIP check-jsonschema $f: two YAML documents (spec header)"; skip=1; else single="$single $f"; fi; done
[ -n "$single" ] && { check-jsonschema --builtin-schema vendor.gitlab-ci --data-transform gitlab-ci --regex-variant nonunicode $single || fail=1; }
if [ -f .gitlab-ci.yml ]; then
  if grep -qE '^[[:space:]]+run:' $files; then echo "SKIP gitlab-ci-local: a job uses run: (Functions)"; skip=1
  else
    out=$(timeout -s KILL 30 gitlab-ci-local --preview </dev/null 2>&1); rc=$?
    if echo "$out" | grep -q 'could not be fetched'; then echo "SKIP gitlab-ci-local: remote include needs SSH access to its host"; skip=1
    elif [ $rc -ne 0 ] && grep -qE 'inputs\.[A-Za-z0-9_-]+\[|inputs\.[A-Za-z0-9_-]+ *\|' $files; then
      echo "SKIP gitlab-ci-local input validation: array-index or function interpolation unsupported by 4.78.0"; skip=1
      out=$(timeout -s KILL 30 gitlab-ci-local --preview --skip-input-validation </dev/null 2>&1) || { echo "$out"; fail=1; }
    elif [ $rc -ne 0 ]; then echo "$out"; fail=1
    else out=$(timeout -s KILL 30 gitlab-ci-local --validate-dependency-chain </dev/null 2>&1) || { echo "$out"; fail=1; }
    fi
  fi
fi
echo "NOT RUN (needs a GitLab token): CI Lint simulation of needs/rules, only+rules, trigger+script, empty spec:inputs, unknown consumer input"
[ $fail -ne 0 ] && exit 1; [ $skip -ne 0 ] && exit 3; exit 0
```

Server layer (UNVERIFIED end to end: no token was available; flags are from the docs fetched in 2.1): with a project or personal access token with `api` scope in `GITLAB_TOKEN`, run `glab ci lint --dry-run --include-jobs --ref "$CI_DEFAULT_BRANCH" .gitlab-ci.yml` (pin glab 1.138.0), or `POST /projects/:id/ci/lint` with `dry_run=true` and the same token. `CI_JOB_TOKEN` cannot call the lint API (401).

How the gate reports the server layer when absent: the last line `NOT RUN (needs a GitLab token): ...` names the defect classes the server layer would cover; a missing server layer is a reported gap, never a pass. Exit 3 marks skipped offline layers; in GitLab CI a team may set `allow_failure: {exit_codes: 3}` on the gate job, never `allow_failure: true`.

### 13. Defect classes only a reading rule catches

The gate flagged none of these 21 of 45 planted classes (17 silent, 4 skipped). Each needs a reading rule; (S) marks a case where the GitLab docs say the server rejects it:

- c04 empty `spec:inputs` (S: components docs "This error can be caused by an empty `spec:inputs` section"; the fix is an empty `spec:`) ([components docs](https://docs.gitlab.com/ci/components/)).
- c06 global `default:` in a component (components docs: "Avoid using global keywords in a component").
- c11 consumer passes an undeclared input (inputs docs: "Unexpected inputs are rejected", for pipeline inputs; behaviour for component includes UNVERIFIED).
- c13 array input inside a larger string (inputs docs: "the input is always interpolated as a string").
- p01 `only` with `rules` (docs: "do not mix"; "It may not cause YAML errors", so not S) ([job rules](https://docs.gitlab.com/ci/jobs/job_rules/)).
- p02, p29 duplicate pipelines (the job rules docs show `$CI_PIPELINE_SOURCE == "push"` plus `merge_request_event` as the example to avoid).
- p03 `rules:changes` without `compare_to`: "always evaluates to true" on new-branch and tag pipelines ([YAML reference](https://docs.gitlab.com/ci/yaml/)).
- p04 arrays replaced, not merged, by an overriding job (visible in `--preview`).
- p09, p32 unpinned images.
- p10 `CI_JOB_JWT_V2` (the token dive owns the removal facts; no local tool flags it).
- p12 `run:` with `script:` (the schema's own description: "otherwise the pipeline will error out"; S). Skipped by the gate.
- p13, p14 `step:` and Git references in Functions (deprecated forms; schema and gitlab-ci-local accept them). Skipped by the gate.
- p21, p31 secret sent to an outside host through curl.
- p22 unpinned `include: component` (`@main`). Skipped by the gate on a clean runner.
- p25 invalid `expire_in` (server, UNVERIFIED).
- p27 `trigger` with `script` (server, UNVERIFIED).
- p33 literal token in `variables:` (a secret scanner's job).

This list feeds every other GitLab dive.

## Normative guidance candidates

1. **Run the `GL-GATE` offline layer before every push to a GitLab repo and fail the job on exit 1.** Rationale: 24 of 45 planted defects are caught in about 2 s with 0 hard false positives. Verify: `git ls-files -z '.gitlab-ci.yml' | xargs -0 -r grep -E 'yamllint|check-jsonschema|gitlab-ci-local'` finds all three commands in the repo's gate job.
2. **Pin yamllint, check-jsonschema and gitlab-ci-local to exact versions (reference: 1.38.0, 0.40.0, 4.78.0); a newer pin is allowed only after the corpus matrix is re-run.** Rationale: vendored schemas refresh every 1 to 2 months and verdicts change. Verify: `git ls-files -z '*.yml' '*.sh' | xargs -0 -r grep -E 'yamllint|check-jsonschema|gitlab-ci-local'` shows `==X.Y.Z` or `@X.Y.Z` on every install line.
3. **Run `gitlab-ci-local --validate-dependency-chain` as its own invocation, wrapped in `timeout -s KILL 30 ... </dev/null`.** Rationale: with `--list` it silently passes a `needs` on a removed job; on a `needs` cycle it never exits. Verify: `grep -E 'timeout -s KILL [0-9]+ gitlab-ci-local --validate-dependency-chain'` hits, and `grep -E 'list.*validate-dependency-chain|validate-dependency-chain.*--list'` finds nothing.
4. **Read `gitlab-ci-local --preview` output when changing includes, `extends`, `default:` or array keys.** Rationale: it is the only local view of the merged result (arrays replaced, `default:` leaking, JSON-stringified arrays). Verify: reading heuristic: for any job whose `script`, `rules` or `needs` is defined in more than one file, the reviewer finds the merged job in the PR or log.
5. **Never run check-jsonschema on component template bodies, nor on a file that starts with a `spec:` header plus `---`.** Rationale: 17 of 33 exemplar templates fail on `$[[ inputs.x ]]`; a two-document file aborts the parser. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -l '^---'` lists the two-document files, and the gate's check-jsonschema line takes only `.gitlab-ci.yml`, `.gitlab-ci.yaml` and `.gitlab/ci/*.yml`.
6. **Report a missing server layer as `NOT RUN` with the uncovered classes; never print it as passed.** Rationale: needs/rules simulation, `only`+`rules`, `trigger`+`script` and unknown-input errors exist only there. Verify: the gate log ends with the `NOT RUN` line when no token is set (`grep -c 'NOT RUN' gate.log` is 1).
7. **Exit 3, not 0, when an offline layer is skipped, and print `SKIP <tool>: <reason>` for each skip.** Rationale: a silent skip weakens the gate invisibly. Verify: every `skip=1` in the gate script is preceded by an `echo "SKIP`; `grep -B1 'skip=1' gl-gate.sh`.
8. **Skip gitlab-ci-local for any pipeline with a `run:` job and review Functions jobs by reading.** Rationale: gitlab-ci-local 4.78.0 fails every valid `run:` job (`job must have script specified`). Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -lE '^[[:space:]]+run:'` lists the files, and the gate prints the SKIP line for that repo.
9. **Do not use `--skip-input-validation` by default; allow it only after a printed SKIP line, for array-index or function interpolation.** Rationale: it removes the only local check of input type, options and regex. Verify: `git ls-files -z '*.yml' '*.sh' | xargs -0 -r grep -n 'skip-input-validation'` hits only the guarded branch.
10. **Enable yamllint `key-duplicates`, both octal forbids and `truthy`, and run it with `-s`.** Rationale: gitlab-ci-local parses YAML 1.2 and only warns on duplicates; `0755` and `yes` change meaning under YAML 1.1. Verify: `yamllint -s -d '{rules: {key-duplicates: enable, octal-values: {forbid-implicit-octal: true, forbid-explicit-octal: true}, truthy: {check-keys: false}}}' $(git ls-files '*.yml')` exits 0.
11. **Do not gate GitLab pipelines on Checkov or KICS.** Rationale: Checkov: 1 real catch, 3 false positives, one check that can never fail; KICS has no GitLab queries and was compromised in March and April 2026. Verify: `git ls-files -z '.gitlab-ci.yml' '.gitlab/ci/*.yml' | xargs -0 -r grep -nEi 'checkov|kics'` finds nothing.
12. **Component self-tests include the component at `@$CI_COMMIT_SHA` so gitlab-ci-local resolves it from the repo.** Rationale: only a local include of the current project resolves offline; remote refs need SSH. Verify: `git ls-files -z '.gitlab-ci.yml' | xargs -0 -r grep -E 'component:.*@\$CI_COMMIT_SHA'` has a hit per template.
13. **Quote a `script:` line that contains `: ` (colon-space).** Rationale: `- echo Result: ok` parses as a mapping and the job fails (p08). Verify: the gate (check-jsonschema on pipeline files) fails; reading heuristic for template bodies the schema does not see: any unquoted list item containing `: ` in `script:`.
14. **Give every component input an explicit `type:`; a boolean input has `type: boolean` and a `true`/`false` default, compared with `== true` or `== false` in `rules:if`.** Rationale: an untyped input with a boolean default fails (`provided value is not a string`, c01). Verify: gitlab-ci-local on the self-test pipeline, plus `git ls-files -z 'templates/*.yml' 'templates/*/template.yml' | xargs -0 -r grep -nE -B2 'default: (true|false)'` where every hit shows `type: boolean`.
15. **Write `regex:` without surrounding slashes.** Rationale: c03; the docs example has none. Verify: `git ls-files -z 'templates/*.yml' 'templates/*/template.yml' | xargs -0 -r grep -nE 'regex: */'` finds nothing.
16. **Reading rule (no tool catches it): in a component template no top-level `default:` or `variables:`, no `only:`/`except:` beside `rules:`, no `rules:changes` without `compare_to`, no push-plus-merge-request rule pair without a `workflow:rules` guard.** Rationale: c06, p01, p03, p02 are silent in every local tool. Verify: `git ls-files -z 'templates/*.yml' 'templates/*/template.yml' | xargs -0 -r grep -nE '^(default|variables):|^[[:space:]]+(only|except):'` finds nothing; for `changes:` the reviewer confirms `compare_to:` follows.
17. **Pin images to a version tag at least (digest when the registry is not your own); no `:latest`, no tagless image.** Rationale: p09 and p32 pass every tool, and the 2026-04-22 `checkmarx/kics` overwrite shows tags move. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE 'image:[[:space:]]*"?[^[:space:]:$"]+"?[[:space:]]*$|:latest'` finds nothing.
18. **When a token exists run `glab ci lint --dry-run --include-jobs` (glab 1.138.0) in the merge-request pipeline and fail on non-zero.** Rationale: only simulation proves `needs` and `rules` for a real pipeline source. Verify: `git ls-files -z '.gitlab-ci.yml' '.gitlab/ci/*.yml' | xargs -0 -r grep -E 'glab ci lint .*--dry-run'`. UNVERIFIED: not run in this study (no token).

## AI-agent angle

- Reading `gitlab-ci-local --list` exit 0 as "needs are valid". It is not: `--list` skips the chain check. Check: gate runs `--validate-dependency-chain` separately (rule 3).
- Writing `regex: /^v\d+$/` (JavaScript style). Caught by gitlab-ci-local, silent in the schema. Check: rule 15 grep.
- Using `step:`, `step.yml` and `${{ step_dir }}` from training data instead of `func:`, `func.yml`, `${{ func_dir }}`; schema and gitlab-ci-local accept both. Check: `git ls-files -z '*.yml' | xargs -0 -r grep -nE 'step:|step\.yml|step_dir'`.
- Adding `default:` or `variables:` at the top of a component template to "share" an image; passes every local tool. Check: rule 16 grep.
- Using `only:`/`except:` (older tutorials), alone or mixed with `rules:`; passes the schema and gitlab-ci-local. Check: rule 16 grep.
- Writing `- echo Result: ok`; the gate catches it. The common wrong fix is to quote a fragment instead of the whole line. Check: re-run the gate.
- Passing an array input inside a string (`"$[[ inputs.paths ]]"`), producing a JSON-looking string. Check: `--preview` shows `ls "["a","b"]"`.
- Running Checkov or KICS "for security" on a GitLab repo and reading a clean result as safe. Check: rule 11 grep.
- Running check-jsonschema on a component template and reading the errors as real. Check: the gate takes only pipeline files.
- Inventing `glab ci lint --file` or token-free use. The documented flags are `--dry-run`, `--include-jobs`, `--ref`, and the call needs auth. Check: rule 18 grep for the exact flags.

## Contested / evolving

- **Local versus server truth.** gitlab-ci-local is community-maintained and lags the server (array-index notation, GA in 18.11, is unsupported in 4.78.0; Functions unsupported). As of 2026-12 releases come roughly monthly (4.75.0 schema refresh, 4.77.0 RE2 regex), so the input gap is closing and the Functions gap is not. Re-check at each minor.
- **Schema versus components.** GitLab's schema describes a plain pipeline file; I found no official schema for component bodies. A custom schema tolerant of `$[[ ]]` was not built; it would turn the 17-of-33 noise into signal.
- **Digest pinning of CI images.** GitLab's March 2026 post recommends SHA or digest pins for tools and images; the official components still default to major tags (audit: 0 digest defaults). Trend: digest pinning rising after the 2026 incidents.
- **Functions maturity.** The audit labels GitLab Functions "Experiment"; no local linter covers them beyond the permissive schema. Expect gitlab-ci-local or step-runner tooling to add support; re-check at each release.
- **Is `only` with `rules` a server error?** Docs say "may not cause YAML errors"; the planted case passes every local tool; server behaviour UNVERIFIED.
- **Checkov GitLab checks.** Three checks in 3.4.14, none improved by what I could observe; trend: stagnant.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.gitlab.com/ci/yaml/lint/ | CI Lint docs, simulation | fetched 2026-12-11 | Simulation as default-branch push, permission needed |
| https://docs.gitlab.com/api/lint/ | Lint API reference | fetched 2026-12-11 | Endpoints, auth, `ci_lint_api_require_authentication` (19.6) |
| https://gitlab.com/gitlab-org/cli/-/raw/main/docs/source/ci/lint.md | `glab ci lint` reference | fetched 2026-12-11 | `--dry-run`, `--include-jobs`, `--ref` |
| https://gitlab.com/api/v4/projects/gitlab-org%2Fcli/releases | glab release feed | v1.138.0, 2026-12-09 | Pin source |
| https://github.com/firecow/gitlab-ci-local/blob/master/README.md | gitlab-ci-local README | fetched 2026-12-11 | List flags, input validation, include cache |
| https://github.com/firecow/gitlab-ci-local/releases | gitlab-ci-local releases | to 4.78.0, 2026-12-08 | Schema refresh, RE2 regex, skip flag |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/assets/javascripts/editor/schema/ci.json | GitLab CI JSON schema | fetched 2026-12-11, 130 KB | `run`, `step`/`func`, `id_tokens`, `spec` |
| https://check-jsonschema.readthedocs.io/en/latest/usage.html | check-jsonschema usage | 0.40.0 era | `--builtin-schema`, `--regex-variant`, `--data-transform` |
| https://github.com/python-jsonschema/check-jsonschema/blob/main/CHANGELOG.rst | check-jsonschema changelog | 0.40.0, refresh 2026-11-27 | Refresh cadence, `!reference` transform |
| https://www.checkov.io/5.Policy%20Index/gitlab_ci.html | Checkov GitLab CI policy index | 3.4.x era | The three check IDs |
| https://docs.kics.io/latest/queries/cicd-queries/ | KICS CICD queries | fetched 2026-12-11 | Four queries, all GitHub |
| https://about.gitlab.com/blog/pipeline-security-lessons-from-march-supply-chain-incidents/ | GitLab blog on 2026 incidents | March 2026 | KICS Action compromise window, SHA pinning advice |
| https://www.docker.com/blog/trivy-kics-and-the-shape-of-supply-chain-attacks-so-far-in-2026/ | Docker on Trivy and KICS | 2026-04-22 event | Overwritten tags, digest pinning |
| https://docs.gitlab.com/ci/inputs/ | CI/CD inputs docs | fetched 2026-12-11 | Types, regex form, limits, version notes |
| https://docs.gitlab.com/ci/components/ | Components docs | fetched 2026-12-11 | Global keywords, empty `spec:inputs`, testing |
| https://docs.gitlab.com/ci/jobs/job_rules/ | Job rules docs | fetched 2026-12-11 | Duplicate pipelines, `only` plus `rules` |
| https://docs.gitlab.com/ci/yaml/ | CI/CD YAML reference | fetched 2026-12-11 (partial) | `rules:changes` without `compare_to`, `id_tokens` |
| `npm view gitlab-ci-local version time.modified` | npm registry record | 4.78.0, 2026-12-08 | Version pin |
| `pip index versions check-jsonschema` and `checkov` | PyPI records | 0.40.0 and 3.4.14, 2026-12-11 | Version pins |
| `.agents/research/ci-audit/gitlab-exemplars.md` | grounding audit of 19+7 component repos | 2026-12-11 | Exemplar facts reused, not repeated |
| `skills/shell-quality-reference/checks/ci-gl-extract.py` | existing shell extractor for `script:` | repo | Reuse for the shell layer; run once on the p31 clean twin, wrote `01-job.sh` correctly |

Scratch and evidence: `.agents/research/ci-testing/scratch/gl-lint-calibration/` (fixtures, `gen.py`, `run.sh`, `results/`, `matrix.md`, `gl-gate.sh`, `gate-out/`, `exemplar-results/`, `exemplar-gate/`). One environment note: a disk-cleanup job removed `~/.cache/research-lang/ci-tools` and the exemplar clones during the work; yamllint, check-jsonschema and gitlab-ci-local were reinstalled with the pinned lines above and the gate re-run on all 46 cases gave the same totals (24 real catches, 0 hard FPs, 4 skips). The tool-by-tool `results/` and `exemplar-results/` predate the deletion.
