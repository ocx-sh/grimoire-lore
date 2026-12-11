---
title: "GitLab CI Lint on a live CE 19.6.3: what the server accepts, rejects and misses, and the GL-GATE-09 server layer"
topic: ci-testing
agent: gl-lint-live (wave 2 deep dive)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 12
scope: >
  Measured on a throwaway GitLab CE 19.6.3 (local, 127.0.0.1 only, removed afterwards) through POST lint, GET lint
  (static and dry_run), glab 1.138.0 and a real CI_JOB_TOKEN from a runner job. Covers the queued questions of the
  components, pipelines, functions and testing groups, the 45-case gl-lint-calibration corpus (server column) and the
  token, scope and exit-code contract. Does NOT cover gitlab.com 19.7 behaviour (no hosted access, UNVERIFIED), merge-request
  pipeline simulation (the API cannot do it), catalog publication limits, or real pipeline execution.
extends: ci-testing.md (GL-GATE-05, -09, -11) and ci-testing/gl-lint-calibration.md
---

# GitLab CI Lint, measured on a live server

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Setup, versions and the gap to gitlab.com](#1-setup-versions-and-the-gap-to-gitlabcom)
   2. [The API contract as documented](#2-the-api-contract-as-documented)
   3. [Tokens, roles and CI_JOB_TOKEN, measured](#3-tokens-roles-and-ci_job_token-measured)
   4. [What simulation does and does not simulate](#4-what-simulation-does-and-does-not-simulate)
   5. [glab ci lint: behaviour and exit codes](#5-glab-ci-lint-behaviour-and-exit-codes)
   6. [Verdicts on every queued question](#6-verdicts-on-every-queued-question)
   7. [The server column of the calibration matrix](#7-the-server-column-of-the-calibration-matrix)
   8. [merged_yaml is the oracle for what lint accepts silently](#8-merged_yaml-is-the-oracle-for-what-lint-accepts-silently)
   9. [The server layer script](#9-the-server-layer-script)
   10. [Scout conflicts settled](#10-scout-conflicts-settled)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Run the server layer as two `GET /projects/:id/ci/lint` calls: static (`content_ref`) and dry run (`dry_run=true&dry_run_ref`). Static had 0 false positives and caught 24 of 45 classes; the dry run adds 1 (`needs` on a rule-removed job) and costs 3 false positives on merge-request-only twins.
- The token is a project access token with role Developer and scope `read_api`. `read_repository` gets 403, Reporter gets `valid:false` "Insufficient permissions to create a new pipeline" on a dry run, Guest gets 403. POST needs scope `api`.
- `CI_JOB_TOKEN` never suffices, on GET or POST. The server treats it as anonymous: private project 404, public project with `ci_lint_api_require_authentication` off 200 (the same answer with no token at all, so a green result proves nothing), setting on 401, POST 403 always.
- `glab ci lint` exits 0 or 1 only, and always POSTs, so it needs scope `api`. Invalid YAML, 401, 403, 404, a missing file and an unreachable host all exit 1.
- Plain `glab ci lint` (no `--dry-run --ref`) cannot resolve `component: .../t@$CI_COMMIT_SHA` (it resolves against the default branch, "content not found"). Use `--dry-run --ref <branch>` or the GET endpoint.
- `glab --include-jobs` prints no job list and no merged YAML; use curl and `include_merged_yaml=true`.
- A simulation is a push event: `dry_run_ref` of a tag selects the tag pipeline (`CI_COMMIT_TAG` set); a merge-request ref is refused ("You do not have sufficient permission to run a pipeline on 'refs/merge-requests/1/head'"). Merge-request selection stays unprovable by lint.
- Merge-request-only workflows produce `valid:false` ("The pipeline did not run" or "would have been empty") on a push dry run. That is a correct simulation, not a defect; treat it as advice, not a failure, when the pipeline is merge-request-only by design.
- The server reads YAML 1.1 and says `valid:true`: `0755` becomes 493, `yes` true, `3.10` 3.1, `1:30` 5400, `0x1F` 31, `1_000` 1000, `~` nil, and a duplicate key keeps the last. Only `merged_yaml` shows it; a 12-line check on the `variables:` block catches all of them (finding 8).
- `$[[ component.* ]]` in an input default raises no error on 19.6.3. The literal text reaches `merged_yaml` (issue 601160). GL-INPUT-06's "parse error" wording is wrong; the detector is a grep for `$[[` in `merged_yaml`.
- `required:` in a spec header is rejected (`header:spec:inputs:x config contains unknown keys: required`). A quoted whole-value input keeps its type (`parallel: "$[[ inputs.n ]]"` with a number input merges to `parallel: 3`).
- `$[[ inputs.flag ]] == true` is accepted and evaluates correctly (true default: job present; false default: job removed). GL-INPUT-07 is style, not a defect, on 19.6.3; the docs show the bare literal form.
- RE2 empty matches are accepted after 18.1: default `''` with `^[a-z]*$`, a consumer `''`, and the exact regex of issue 477707 all lint clean. Lookahead `(?=a)` is rejected.
- The pipeline input limit of 20 binds the inputs passed at pipeline creation (API 400 "There cannot be more than 20 inputs"). Declaring 501 and 600 `spec:inputs` lints clean (the docs say the declaration limit sits behind `ci_limit_spec_inputs_count`, off by default). Conflict 23 is two limits on two objects.
- Job-level `script`, `before_script` or `after_script` next to `run:` is rejected; an inherited `default: before_script` next to `run:` is accepted by lint and by the dry run. GL-FUNC-04's "rejects the mix" holds only for job-level keys.
- The server accepts the deprecated `step:` key and a Git `func:` reference with no warning (`warnings` was empty in all 960 API responses), so the schema and the server both leave deprecation to a reading rule.
- Server and offline layers overlap by 20 classes; the server alone adds 5 (c11, p01, p12, p25, p27), offline alone adds 4 (c01, p07, p15, p16), 14 classes are caught by neither.

## Findings

### 1. Setup, versions and the gap to gitlab.com

- Server: `gitlab/gitlab-ce:19.6.3-ce.0`, `sha256:e77539eb7fdda954ae9abee29c893656b3e9978e123765bab4c409e742a1bc1e` (the newest 19.x image present on this machine; the brief named "latest 19.x.y"). `GET /version` and `Gitlab::VERSION`: `19.6.3`, revision `63db1938977`. Run as `ci-w2-gl-lint-live-gl` on network `ci-w2-gl-lint-live`, `--memory 6g --shm-size 256m`, bound to `127.0.0.1:18480`, `puma['worker_processes']=0`, `sidekiq['concurrency']=5`, `prometheus_monitoring['enable']=false`. Healthy about 4 minutes after start (the 30-minute budget was not needed).
- Runner: `gitlab/gitlab-runner:v19.6.2` (`sha256:0fa41ece7e48be5c2d3fc59339c172f85b0096dd7712d286045bf9cde116c2de`, the closest local image of the same minor), docker executor, `--docker-network-mode ci-w2-gl-lint-live`, job image `curlimages/curl@sha256:c1fe1679c34d9784c1b0d1e5f62ac0a79fca01fb6377cdd33e90473c6f9f9a69`. Registered through `POST /api/v4/user/runners` plus `gitlab-runner register --token`. It served one purpose: a real `CI_JOB_TOKEN` (finding 3).
- glab 1.138.0 (`5babdc6de`), tarball sha256 `e05114f037d4d93a80003c410473c271421808c2939163d490fc30d4107d9971`, under `~/.cache/research-lang/ci-tools/glab-lint-live/`. A shared `ci-tools/glab` directory was deleted by another process mid-run; the tarball hash matched on re-download.
- Gap to gitlab.com (19.7 per the brief, UNVERIFIED here, no hosted access allowed): (a) `default()` interpolation is GA in 19.7 and was behind `ci_interpolation_default_function`, "Enabled by default", in 19.6 ([inputs](https://docs.gitlab.com/ci/inputs/)); it worked on 19.6.3 (finding 6, Q4). (b) `ci_lint_api_require_authentication` was introduced in 19.6 ([lint API](https://docs.gitlab.com/api/lint/)); its value here was `false`; gitlab.com's value is NOT MEASURED. (c) Only CE features were used. Experiment that would settle (b): the unauthenticated `curl -s -o /dev/null -w '%{http_code}' https://gitlab.com/api/v4/projects/<public-id>/ci/lint` (200 vs 401). Fixtures, results and scripts: `ci-testing/scratch/gl-lint-live/`.
- Method: 240 fixture sides (92 from the calibration corpus, the rest new queued, limit, component-context and imported component fixtures) each pushed to its own branch of one project through the commits API (the local server only), then linted four ways (`POST` static, `POST` with `dry_run`, `GET` static, `GET` dry run) and with glab twice: 1440 calls. Harness: `scratch/gl-lint-live/lib.py`, `run.py`, `mkfix.py`, `mkfix2.py`; raw results `results-*.json`.

### 2. The API contract as documented

From [the lint API page](https://docs.gitlab.com/api/lint/) (fetched 2026-12-11):
- POST `/projects/:id/ci/lint`: `content` (required), `dry_run`, `include_jobs`, `ref` ("If `dry_run` is `true`, sets the branch or tag context to use to validate the CI/CD YAML configuration").
- GET `/projects/:id/ci/lint`: `content_ref` ("taken from this commit SHA, branch, or tag"), `dry_run` ("Run pipeline creation simulation, or only do static check"), `dry_run_ref` (replaces the deprecated `ref`), `include_jobs`. `ref` and `sha` are deprecated.
- `include_merged_yaml` is in neither parameter table, only in an example URL (`?include_merged_yaml=true`). It works on both verbs (measured; the response carried `merged_yaml`).
- "Requests that use `CI_JOB_TOKEN` also return `401 Unauthorized`" because "this endpoint doesn't accept CI/CD job tokens"; the page names no token scope. The docs' job-token resource table ([CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)) lists no lint endpoint.
- [CI Lint](https://docs.gitlab.com/ci/yaml/lint/): the simulation "runs as a Git `push` event on the default branch"; it needs "permissions to create pipelines on this branch"; the page says nothing about inputs.
- [glab ci lint](https://docs.gitlab.com/cli/ci/lint/): flags `--dry-run`, `--include-jobs`, `--ref string` ("When '--dry-run' is true, sets the branch or tag context"); no exit codes and no defaults documented. The v1.138.0 source ([lint.go](https://gitlab.com/gitlab-org/cli/-/raw/v1.138.0/internal/commands/ci/lint/lint.go)) returns `cmdutils.SilentError` when `!lint.Valid` after printing "<path> is invalid." and numbered errors, prints only `lint.Errors`, and never prints the job list.

### 3. Tokens, roles and CI_JOB_TOKEN, measured

Harness `auth.py`, output `auth-out.txt`. Same fixture, setting `ci_lint_api_require_authentication` false then true (identical results for tokens; only the anonymous rows differ).

| caller | GET static | GET dry run | POST (static or dry) |
|---|---|---|---|
| root, `api` | 200 valid | 200 valid | 200 valid |
| Developer, `api` | 200 valid | 200 valid | 200 valid |
| Developer, `read_api` | 200 valid | 200 valid | 403 `insufficient_scope` |
| Developer, `read_repository` | 403 `insufficient_scope` | 403 | 403 |
| Reporter, `read_api` or `api` | 200 valid | 200 `valid:false` "Insufficient permissions to create a new pipeline" | 403 |
| Guest, any scope | 403 | 403 | 403 |
| no token, private project | 404 "Project Not Found" | 404 | 404 |
| no token, public project, setting off | 200 | 200 | 403 |
| no token, public project, setting on | 401 "requires an API authentication" | 401 | 403 |

`CI_JOB_TOKEN` (a runner job, `jobtoken.py`, `jobtoken-out.txt`), tried as `JOB-TOKEN:` header, `Authorization: Bearer`, `?job_token=` and with no header at all:
- private project: 404 on every verb and header (anonymous);
- public project, setting off: GET static and GET dry run 200 under every header, including the control request with no token; POST 403;
- public project, setting on: GET 401 under every header; POST 403.
So the token is ignored. A job-token request that returns 200 is an anonymous request on a public project; it must never count as a passing gate. This answers the open half of GL-GATE-09 ("POST not tested"): POST fails too.

Decision: token = project access token, role Developer, scope `read_api`, stored as a masked, protected-ref-free CI/CD variable only where the gate runs on trusted pipelines. A scope of `api` is needed only for POST and glab, and it is write-capable; do not hand it to a lint job.

### 4. What simulation does and does not simulate

Commands in `tag-ref-context.txt`, `results-corpus.json`.

```
GET .../ci/lint?content_ref=B                                    static: syntax, includes, inputs, schema
GET .../ci/lint?content_ref=B&dry_run=true&dry_run_ref=B         adds creation chain: workflow:rules, rules, needs
GET .../ci/lint?...&dry_run_ref=v1.0.0                           tag context: CI_COMMIT_TAG set
GET .../ci/lint?...&dry_run_ref=refs/merge-requests/1/head       "You do not have sufficient permission to run a pipeline on ..."
```

- Static is exactly what dry run adds nothing to for 24 of 25 server catches. The one class only the dry run catches is `needs` on a job that `rules` removed (p05, q08, q08b): static `valid:true`, dry run `valid:false` with "'test' job needs 'build' job, but 'build' does not exist in the pipeline. This might be because of the only, except, or rules keywords. To need a job that sometimes does not exist in the pipeline, use needs:optional."
- Tag context works: with `dry_run_ref=v1.0.0` (tag at the branch tip) the same p05 fixture is `valid:true` with jobs `build` and `test`; with the branch ref it is invalid. One dry run proves one ref. The GL-FLOW-19 context matrix therefore has a tag cell lint can fill and a merge-request cell it cannot.
- Workflow drop: `workflow:rules` that admit only `merge_request_event` give static `valid:true` and dry run `valid:false`: "The pipeline did not run. Review the workflow:rules configuration for the pipeline." glab `--dry-run` exits 1 on it.
- Empty simulation: a pipeline whose jobs all have merge-request-only `rules` gives dry run `valid:false` "The resulting pipeline would have been empty. Review the rules configuration." The calibration twins p01, p03, p20 (all merge-request-only) and q12g trip it. These are correct answers to the question "what does a push create", so they are false positives only for pipelines meant to be merge-request-only.
- `dry_run=true` without `dry_run_ref` (or POST without `ref`) simulates the default branch, not the branch under test.
- `warnings` was empty in every call (960 API responses over all result files).

### 5. glab ci lint: behaviour and exit codes

Output of `glab-exit-codes.txt` (glab 1.138.0; two rows marked INVALID there ran with a token still in glab's config and are void; the two replacement rows at the end ran with a token-less config).

| case | rc | message |
|---|---|---|
| valid file | 0 | `✓ CI/CD YAML is valid!` |
| invalid YAML | 1 | `<file> is invalid.` then numbered errors |
| `--dry-run --ref main`, pipeline would not run | 1 | "is invalid. 1 The pipeline did not run. ..." |
| `--dry-run --ref nobranch` | 1 | "is invalid. 1 Reference not found" |
| `--ref main` without `--dry-run` | 0 | silently ignored |
| `--include-jobs` (static or dry) | 0 | no job list printed |
| missing file / default `.gitlab-ci.yml` absent | 1 | `no such file or directory` |
| `-` (stdin) | 1 | `-: no such file or directory` (no stdin support) |
| no `-R` outside a repo | 1 | "you must be in a GitLab project repository" |
| wrong project | 1 | `404 Not Found` |
| bad token | 1 | `401 Unauthorized` |
| no token, private project | 1 | `404 Not Found` |
| `read_api` token | 1 | `POST .../ci/lint: 403 insufficient_scope` |
| Reporter, `--dry-run` | 1 | `POST ...: 403 Forbidden` |
| server unreachable | 1 | `connection refused` |

Contract: 0 = server said valid; 1 = everything else. There is no code that separates "your YAML is wrong" from "the gate could not run", so a wrapper must read the message when it needs that distinction (the script in finding 9 uses curl for that reason). glab always POSTs (the 403 line shows `POST`), so it needs scope `api`. For component test pipelines plain `glab ci lint` fails on every `@$CI_COMMIT_SHA` include (13 of 13 component fixtures, good twins included): the content is sent as a string and the SHA resolves to the default branch. `--dry-run --ref <branch>` resolves it. glab also needs `api_protocol: http` in a 600-permission config for an http host (local only), and the repo through `-R` or the git remote.

### 6. Verdicts on every queued question

Server version 19.6.3. "Static" = GET `content_ref`; "dry" = GET dry run; POST gave the same verdict as GET in every case below except where a local include or `$CI_COMMIT_SHA` is involved (POST static resolves them on the default branch). glab `--dry-run --ref` agreed with GET dry on every case.

| id | question | fixture(s) | server verdict | owner action |
|---|---|---|---|---|
| Q1 | quoted whole-value input keeps its type | q01, q01b, q01c | number input: merged `parallel: 3` (integer), valid. String input, quoted or not: `jobs:job:parallel should be an integer or a hash`. Boolean quoted into `allow_failure`: merged `allow_failure: true`. Type is kept. | GL-INPUT: confirm; type the input to match the key |
| Q2 | `$[[ inputs.flag ]] == true` in `rules:if` (GL-INPUT-07) | q02, q02b, q02c, c01 | accepted by lint and by the dry run; merged text `true == true`; with default true the job `pub` exists, with default false it is removed. `== "true"` also accepted; the quoted idiom `"$[[ inputs.flag ]]" == "true"` merges to `"true" == "true"`. The docs say "Boolean values can be compared using boolean literals" ([inputs](https://docs.gitlab.com/ci/inputs/)). No server error in any form. | GL-INPUT-07: keep SHOULD as style, drop any failure claim; calibration c01 is a gitlab-ci-local verdict the server does not share |
| Q3 | RE2 empty match and empty-string inputs after 18.1 (conflict 24) | q03a-e | default `''` with `^[a-z]*$`: valid. Consumer passes `''`: valid. Issue 477707's regex `^(\/[\w-]+){0,2}$` with default `''`: valid. `^$|^[a-z]+$`: valid. Lookahead `^(?=a)a$`: `input: invalid regular expression`. The "regex rejects the empty string" workaround is stale on 19.6.3; issue 477707 is closed. | GL-INPUT-05: keep; add that the empty default must match and lookahead is RE2-illegal |
| Q4 | `component.*` in an input default (GL-INPUT-06, conflict 25) | q04, q04b, q04d, q04g | NO parse error. `default: $[[ component.version ]]` lints clean and the literal `echo $[[ component.version ]]` is in `merged_yaml`; quoted form the same; `!reference` in the spec header is also accepted silently. Matches [issue 601160](https://gitlab.com/gitlab-org/gitlab/-/work_items/601160) (literal leaks, no fix milestone listed). Undeclared use in the body: `unknown interpolation provided: version in component.version`. `default(component.version) | default(component.sha)` works on 19.6.3 and prints the SHA under a SHA pin; a bare `component.version` under a SHA pin prints empty (`echo v=`). | GL-INPUT-06: replace "parse error" with "silent literal"; add the `merged_yaml` grep |
| Q5 | `required:` in the spec header | q05 | rejected: `header:spec:inputs:x config contains unknown keys: required` | GL-INPUT: add as caught-by-server |
| Q6 | input count limit (conflict 23) | q06, lim-*, `limits-*.txt` | pipeline creation with 21, 500, 501 passed inputs: HTTP 400 `There cannot be more than 20 inputs` (20 passes). Spec declaration of 21, 100, 500, 501 inputs, in a component or in `.gitlab-ci.yml`: lint clean; 600 declared, 501 passed to a component: lint clean. The docs: "A pipeline can take up to 20 inputs" and "A `spec:inputs` section can declare at most 500 inputs ... for pipelines the limit is behind the `ci_limit_spec_inputs_count` feature flag, which is disabled by default" ([YAML](https://docs.gitlab.com/ci/yaml/)). Component publish with more than 500: NOT MEASURED (needs a catalog publish; experiment: tag a release of a 501-input component project). | GL-INPUT: state both limits with their objects |
| Q7 | `workflow:rules` drop | q07, q07b | static valid; dry run invalid "The pipeline did not run. Review the workflow:rules configuration for the pipeline." | GL-FLOW: confirm, dry-run only |
| Q8 | creation failure from `needs` on a rule-removed job (GL-FLOW-15) | p05, q08, q08b | static valid; dry run invalid with the message in finding 4; `needs: [{job: build, optional: true}]` is valid. Real pipeline creation was not run; the dry run is the same creation chain minus the save. | GL-FLOW-15: confirm; the check is the dry run, not static lint |
| Q9 | YAML 1.1 octal and `yes` readings (GL-FLOW-18) | p07, p15, p16, q09a-j | all `valid:true`; `merged_yaml` shows `MODE: 493`, `FLAG: true`, `A: true B: false` (`on`, `no`), `PY: 3.1`, `T: 5400`, `N: 1000`, `H: 31`, `N:` (nil for `~` and `null`). Unquoted date `2026-12-11` is rejected: `Tried to load unspecified class: Date`. A bare `- yes` script item is rejected (`script config should be a string or a nested array of strings`). Duplicate key `job:` keeps the last value, no error. | GL-FLOW-18: confirm the server reads YAML 1.1; add the `merged_yaml` check |
| Q10 | `script` plus `run`, inherited `default: before_script` (GL-FUNC-04) | p12, q10, q10b-e | job-level `script`, `before_script`, `after_script` with `run`: rejected ("these keys cannot be used together: script, run" and the same for `before_script`, `after_script`; the docs: "You cannot use `before_script`, `after_script`, or `script` in a job when you run functions" ([functions](https://docs.gitlab.com/ci/functions/))). `default: before_script` plus a `run:` job: ACCEPTED by static and dry run. A step with only `script:` and no `name:`, or a misspelt `scrpit:`, fails with "run object at /0 is missing required properties: step" (the message names `step`, not `name`; the accepted fixture uses `name` plus `script`). `step:` and a Git `func:` reference: accepted, no warning. | GL-FUNC-04: narrow to job-level keys; add that `default:` inheritance is not caught by the server (execution NOT MEASURED) |
| Q11 | testing group: `only` plus `rules`, `trigger` plus `script`, undeclared consumer input, invalid `expire_in` | p01, p27, c11, p25, q11, q11b-d | all four rejected: `jobs:job config key may not be used with rules: only`; `these keys cannot be used together: script, trigger`; `unknown input arguments: mdoe`; `artifacts expire in should be a duration` (also for `1 monht` and bare `30`). `except` plus `rules` and `trigger` plus `image` rejected too. | GL-GATE-09 rationale: confirmed |

Other first-class server errors seen (all fixtures `q12*`, `p*`): unknown job key (`scrpit`), `timeout: forever`, `interruptible: 'yes'`, `resource_group: true`, `retry: 5`, missing local include (`Local file nofile.yml does not exist!`), bad `rules:if` regex, `image: 123`, unknown stage, unknown `extends`, `needs` cycle ("circular dependencies"), `id_tokens` without `aud`.

### 7. The server column of the calibration matrix

All 45 testable classes of `gl-lint-calibration` (p22, an external gitlab.com component, cannot resolve on a local server and is n/a). Columns: the offline GL-GATE verdict copied from `gl-lint-calibration/matrix.md`, then the server verdict per method ("no-signal" = both twins flagged the same way; "caught+FP" = bad flagged for the right reason and the good twin flagged for another). Generated by `scratch/gl-lint-live/matrix.py` into `server-column.md`. For component fixtures the plain-glab column is n/a because the SHA include cannot resolve.

| id | defect class | offline GL-GATE | GET static | GET dry-run | POST dry-run | glab plain | glab --dry-run --ref | server union (GET static or dry) |
|---|---|---|---|---|---|---|---|---|
| c01 | untyped boolean input in rules:if | caught | missed | no-signal | no-signal | n/a (SHA include unresolved) | no-signal | no-signal |
| c02 | required input with no default, consumer omits it | caught | caught | caught | caught | n/a (SHA include unresolved) | caught | caught |
| c03 | regex wrapped in slashes | caught | caught | caught | caught | n/a (SHA include unresolved) | caught | caught |
| c04 | empty spec:inputs section | - | missed | missed | missed | n/a (SHA include unresolved) | missed | missed |
| c05 | spec header without --- separator | caught | caught | caught | caught | n/a (SHA include unresolved) | caught | caught |
| c06 | global default: in a component template | - | missed | missed | missed | n/a (SHA include unresolved) | missed | missed |
| c07 | interpolating an input the spec does not declare | caught | caught | caught | caught | n/a (SHA include unresolved) | caught | caught |
| c08 | input default does not match declared type | caught | caught | caught | caught | n/a (SHA include unresolved) | caught | caught |
| c09 | default outside options | caught | caught | caught | caught | n/a (SHA include unresolved) | caught | caught |
| c10 | consumer passes a value outside options | caught | caught | caught | caught | n/a (SHA include unresolved) | caught | caught |
| c11 | consumer passes an input the spec lacks (typo) | - | caught | caught | caught | n/a (SHA include unresolved) | caught | caught |
| c12 | consumer passes a string to a boolean input | caught | caught | caught | caught | n/a (SHA include unresolved) | caught | caught |
| c13 | array input interpolated inside a larger string | - | missed | missed | missed | n/a (SHA include unresolved) | missed | missed |
| p01 | only mixed with rules | - | caught | caught+FP | caught+FP | caught | caught+FP | caught |
| p02 | branch + MR rules without workflow guard (duplicate pipelines) | - | missed | missed | missed | missed | missed | missed |
| p03 | rules:changes on branch pipeline without compare_to | - | missed | FP | FP | missed | FP | FP |
| p04 | array replaced (not merged) when a file overrides an included job | - | missed | missed | missed | no-signal | missed | missed |
| p05 | needs on a job removed by rules | caught | missed | caught | caught | missed | caught | caught (dry only) |
| p06 | needs cycle | caught | caught | caught | caught | caught | caught | caught |
| p07 | octal-looking unquoted variable | caught | missed | missed | missed | missed | missed | missed |
| p08 | colon-space in an unquoted script line | caught | caught | caught | caught | caught | caught | caught |
| p09 | image :latest | - | missed | missed | missed | missed | missed | missed |
| p10 | removed CI_JOB_JWT_V2 | - | missed | missed | missed | missed | missed | missed |
| p11 | id_tokens entry without aud | caught | caught | caught | caught | caught | caught | caught |
| p12 | run: together with script: | skip (good skip) | caught | caught | caught | caught | caught | caught |
| p13 | deprecated step: key inside run: | skip (good skip) | missed | missed | missed | missed | missed | missed |
| p14 | Git-repository function reference (deprecated form) | skip (good skip) | missed | missed | missed | missed | missed | missed |
| p15 | duplicate mapping key | caught | missed | missed | missed | missed | missed | missed |
| p16 | unquoted yes in variables | caught | missed | missed | missed | missed | missed | missed |
| p17 | job typo scrpt (no script) | caught | caught | caught | caught | caught | caught | caught |
| p18 | stage not in stages | caught | caught | caught | caught | caught | caught | caught |
| p19 | extends a job that does not exist | caught | caught | caught | caught | caught | caught | caught |
| p20 | invalid rules:if expression | caught | caught | caught+FP | caught+FP | caught | caught+FP | caught |
| p21 | CI secret variable sent via curl | - | missed | missed | missed | missed | missed | missed |
| p22 | include: component pinned to a branch/~latest | skip (good skip) | n/a (external component) | n/a (external component) | n/a (external component) | n/a (external component) | n/a (external component) | n/a (external component) |
| p23 | script: empty list | caught | caught | caught | caught | caught | caught | caught |
| p24 | variables as a list instead of a map | caught | caught | caught | caught | caught | caught | caught |
| p25 | artifacts:expire_in not a duration | - | caught | caught | caught | caught | caught | caught |
| p26 | invalid when: value | caught | caught | caught | caught | caught | caught | caught |
| p27 | trigger together with script | - | caught | caught | caught | caught | caught | caught |
| p28 | allow_failure as string | caught | caught | caught | caught | caught | caught | caught |
| p29 | push + merge_request_event rules (docs shape), no workflow guard | - | missed | missed | missed | missed | missed | missed |
| p30 | same rules but workflow:rules already prevents duplicates (false-positive probe) | - | missed | missed | missed | missed | missed | missed |
| p31 | secret sent via curl inside a block scalar | - | missed | missed | missed | missed | missed | missed |
| p32 | image without any tag | - | missed | missed | missed | missed | missed | missed |
| p33 | literal token committed in variables | - | missed | missed | missed | missed | missed | missed |

Counts (45 classes): GET static caught 24, missed 21, false positives 0. GET dry run caught 25 (24 plus p05), with p01 and p20 as caught+FP, p03 an FP, c01 no-signal. POST dry run matched GET dry on all but the local-include fixture p04. glab plain caught 15 of the 31 testable (the component classes are n/a). glab `--dry-run --ref` matched GET dry.
- Server catches 25; offline catches 24; both 20; server only 5 (c11, p01, p12, p25, p27); offline only 4 (c01, p07, p15, p16); combined 29 of 45.
- Caught by neither (14, reading rules only): c04, c06, c13, p02, p03, p04, p09, p10, p21, p29, p30, p31, p32, p33. Of these the merged view (finding 8) shows c06, c13 and p04 to a reader.
- The offline gate's c01 "catch" is a gitlab-ci-local verdict that the server does not share (Q2); the calibration's unresolved question "does the server reject `== true`" is answered: no.

### 8. merged_yaml is the oracle for what lint accepts silently

`include_merged_yaml=true` returns the server's own view after include merge, interpolation and YAML load. It exposes:
- YAML 1.1 coercions (Q9). A check that flags unquoted scalars in the `variables:` block (Psych quotes real strings that look like numbers or booleans):

```
python3 -I varcheck.py   # scratch/gl-lint-live/varcheck.py; output merged-variables-check.txt
q09a-octal.bad    ['MODE: 493']       q09a-octal.good   []
q09b-yes.bad      ['FLAG: true']      q09d-version-float.bad ['PY: 3.1']
q09e-sexagesimal.bad ['T: 5400']      q09h-0x.bad ['H: 31']     p16-unquoted-yes.bad ['DEBUG: true']
```
  All 10 wrong fixtures flagged, 0 of 10 right twins flagged; the date and the bare `- yes` are errors on their own.
- A leaked literal: `grep -F '$[[' ` on `merged_yaml` is non-empty for q04, q04b, q04d (`echo $[[ component.version ]]`).
- Collisions the calibration found with gitlab-ci-local `--preview` (GL-GATE-10): `cd-plain` bad merges to a top-level `default: image: busybox` and the `lint` job is gone (the `test` name collides); `cd-hidden` bad merges both components into one `.setup` that carries `TOOL_a` and `TOOL_b` and the text of component b only. The server shows both, so `--preview` is not the only merged view.
- A quoted-type check: Q1.

### 9. The server layer script

`scratch/gl-lint-live/gl-gate-server.sh`, run 2026-12-11 against the live instance (`gate-server-run.txt`):

```
#!/bin/sh
# usage: gl-gate-server.sh <api-url> <project-id> <content-ref> <dry-run-ref>
# env GL_LINT_TOKEN: project access token, role Developer, scope read_api. Exit 0 valid, 1 invalid or HTTP error, 3 skipped.
api=$1; pid=$2; cref=$3; dref=$4
[ -n "$GL_LINT_TOKEN" ] || { echo "SKIP gitlab-ci-lint: no GL_LINT_TOKEN"; exit 3; }
rc=0
for mode in static dry; do
  q="content_ref=$cref&include_merged_yaml=true"; [ $mode = dry ] && q="$q&dry_run=true&dry_run_ref=$dref&include_jobs=true"
  out=$(curl -sS --fail-with-body -H "PRIVATE-TOKEN: $GL_LINT_TOKEN" "$api/projects/$pid/ci/lint?$q") || { echo "ERROR $mode: $out"; rc=1; continue; }
  printf '%s' "$out" | jq -e '.valid' >/dev/null || { echo "INVALID ($mode):"; printf '%s' "$out" | jq -r '.errors[]'; rc=1; }
done
exit $rc
```

Observed: a valid ref exits 0; a misspelt job key exits 1 on both legs; the `workflow:rules` drop and the p05 `needs` exit 1 on the dry leg only; no token exits 3 with `SKIP`; a Reporter token exits 1 on the dry leg with the permission message; a bad token exits 1 with `401`. A merge-request-only pipeline needs an expected-empty exemption on the dry leg (not coded; see rule 4).

### 10. Scout conflicts settled

- **Conflict 23 (input limit, 20 versus 500).** Both are true for different objects: 20 inputs per pipeline creation (API 400 measured, [inputs](https://docs.gitlab.com/ci/inputs/)); 500 inputs per `spec:inputs` declaration (docs; not enforced at 501 and 600 on a local lint, flag `ci_limit_spec_inputs_count` default off per [YAML](https://docs.gitlab.com/ci/yaml/); publish-time enforcement NOT MEASURED).
- **Conflict 24 (regex and empty strings).** The empty string and empty-matching patterns are accepted on 19.6.3; the commented-out `regex:` lines in `gl-c-opentofu` cite a closed issue.
- **Conflict 25 (`component.*` in defaults).** Literal pass-through, no error (reproduced); GL-INPUT-06's "parse error" is wrong, [issue 601160](https://gitlab.com/gitlab-org/gitlab/-/work_items/601160)'s account is right.

## Normative guidance candidates

1. **GL-GATE-09 (MUST when a token is provisioned, else SKIP exit 3).** Run the two-call GET layer of finding 9: static `content_ref` and dry run `dry_run_ref`, both with `include_merged_yaml=true`; fail on `valid:false`. Rationale: the static call has 0 false positives and adds 5 classes the offline layer cannot see. Verify: `git ls-files -z '.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' '*.sh' | xargs -0 -r grep -n -E 'ci/lint\?.*content_ref=|glab ci lint .*--dry-run'` finds the call; the gate log without a token contains `SKIP gitlab-ci-lint`.
2. **GL-GATE-09b (MUST).** The token is a project access token, role Developer, scope `read_api`; never `api`, never `CI_JOB_TOKEN`. Rationale: `read_api` reaches both GET modes; `api` is write-capable and glab-only; the job token is anonymous to this endpoint (finding 3). Verify: `git ls-files -z | xargs -0 -r grep -n -E 'JOB-TOKEN.*ci/lint|CI_JOB_TOKEN.*ci/lint|ci/lint.*CI_JOB_TOKEN'` prints nothing.
3. **GL-GATE-09c (MUST).** A gate result of 200 `valid:true` counts only when the request carried a `PRIVATE-TOKEN` and the project is not public with `ci_lint_api_require_authentication` off. Rationale: that combination answers anonymous requests too. Verify: reading heuristic on the script: the `PRIVATE-TOKEN` header is present on every curl call.
4. **GL-GATE-09d (SHOULD).** Treat dry-run errors "The pipeline did not run" and "would have been empty" as failures only for pipelines meant to run on push; for merge-request-only pipelines print them as `NOTE` and rely on static. Rationale: 3 of 3 merge-request-only calibration twins (p01, p03, p20) tripped them. Verify: the script's exemption is a named variable, not a blanket `|| true`; `grep -n 'would have been empty'` finds the handling.
5. **GL-GATE-09e (SHOULD).** Run one extra dry run with `dry_run_ref=<tag>` when any `rules` use `$CI_COMMIT_TAG`. Rationale: a tag ref selects the tag pipeline (p05 flips from invalid to valid). A merge-request context cannot be simulated; GL-FLOW-19 keeps owning it. Verify: `grep -n 'dry_run_ref=' gate.sh` shows the tag leg where `CI_COMMIT_TAG` appears in `rules`.
6. **GL-GATE-05 (amend).** Add the server SKIP to the list: no token prints `SKIP gitlab-ci-lint: no GL_LINT_TOKEN` and the exit code is 3; the line `NOT RUN (needs a GitLab token)` stays only for the classes the server layer would cover. Verify: with the token unset, `grep -c 'SKIP gitlab-ci-lint' gate.log` is 1.
7. **GL-GATE-09f (MUST when glab is used).** Call `glab ci lint --dry-run --ref <branch> <file>` for any pipeline with a `component:` include of the project itself; a plain call fails with "content not found" on `@$CI_COMMIT_SHA`. Read glab's exit code as 0 = valid, 1 = anything else, and never as "the YAML is wrong" without reading the message. Verify: `grep -n -E 'glab ci lint' gate.sh | grep -v -e '--dry-run' ` prints nothing in a component project.
8. **GL-GATE-11 (amend).** Add: "CI Lint verified" never covers merge-request pipeline selection, `workflow:rules` on a merge-request event, `resource_group`, `timeout` enforcement, `id_tokens` content or `CI_JOB_TOKEN` scope; it covers the creation chain for a push or tag ref only. Verify: reading heuristic; each claim names the ref type simulated.
9. **GL-FLOW-18 (amend, add a server check).** After the `glyaml` step, fail when a `variables:` value in `merged_yaml` is an unquoted number, boolean or nil (`scratch/gl-lint-live/varcheck.py`). Rationale: the server loads YAML 1.1 and answers `valid:true`. Verify: `printf '%s' "$out" | jq -r .merged_yaml | python3 -I varcheck.py` prints nothing for a clean pipeline.
10. **GL-INPUT-06 (rewrite the failure mode).** Never put `$[[ component.* ]]` or `!reference` in a `spec:inputs` default; the server accepts it silently and the literal reaches the job. Verify: `printf '%s' "$out" | jq -r .merged_yaml | grep -F '$[['` prints nothing.
11. **GL-INPUT-07 (soften).** Keep the quoted-string comparison as a style choice; do not describe the bare boolean literal as an error. Rationale: measured valid and correct on 19.6.3; the docs show it. Verify: reading heuristic; the rule text has no "fails" or "rejects" for `== true`.
12. **GL-INPUT-05 (extend).** An empty default is legal when the regex matches empty; lookahead and lookbehind are not RE2 and are rejected at lint. Verify: lint a spec with the pattern; `input: invalid regular expression` means rewrite.
13. **GL-FLOW-15 (confirm the detector).** The check for `needs` on a removable job is a dry run, not static lint and not offline `--validate-dependency-chain` alone; the fix is `needs: [{job: x, optional: true}]` or identical rules. Verify: `jq -r '.errors[]'` of the dry call contains no `does not exist in the pipeline`.
14. **GL-FUNC-04 (narrow and extend).** The server rejects job-level `script`, `before_script`, `after_script` next to `run:`; it does not reject an inherited `default: before_script`. Never rely on the server for `default:`; set `inherit: {default: false}` on `run:` jobs or avoid `default:` keywords in pipelines with `run:` jobs (inheritance execution NOT MEASURED). Verify: awk heuristic of GL-FUNC-04 plus `grep -n -E '^default:' -A3 .gitlab-ci.yml | grep -E 'before_script|after_script'` prints nothing when a `run:` job exists.
15. **GL-GATE-12 (extend).** In component projects set `dry_run_ref` and `content_ref` to the commit under test, since include `@$CI_COMMIT_SHA` is resolved relative to the ref. Verify: the gate passes the commit SHA, not `main`.

## AI-agent angle

| mistake an LLM makes | why it compiles or passes | smallest mechanical check |
|---|---|---|
| Treats `glab ci lint` exit 0 as proof the pipeline works | it is static YAML plus includes; merge-request selection, `default:` inheritance and runtime are untouched | rule 8 plus a hosted pipeline id for runtime claims |
| Uses `CI_JOB_TOKEN` to call the lint endpoint from a job | a public project with the setting off answers 200 to anyone | rule 2 grep and rule 3 header check |
| Hands the lint job an `api`-scope token because glab needs it | glab POSTs; curl GET needs only `read_api` | rule 2: scope is `read_api` |
| Calls `glab ci lint` without `--dry-run --ref` on a component test pipeline | "content not found" looks like a bad component, wasting a debugging round | rule 7 grep |
| Writes `required: true` in `spec:inputs` (a GitHub Actions habit) | none; the server rejects it, but only if the gate runs | server leg catches (Q5) |
| Writes `default: $[[ component.version ]]` | valid on the server, literal at runtime | rule 10 `merged_yaml` grep |
| Leaves `0755`, `yes`, `3.10` unquoted | `valid:true` | rule 9 variables check |
| Adds `before_script` next to `run:` "to keep behaviour" | rejected at job level; a global `default:` slips through | rule 14 |
| Reads `valid:false` "would have been empty" as a syntax error and edits `rules:` until it passes | it is a correct simulation of a push on a merge-request-only pipeline | rule 4 (exemption by name) |
| Passes `--ref` without `--dry-run` expecting a ref context | silently ignored, exit 0 | rule 7 grep: `--ref` appears only with `--dry-run` |

## Contested / evolving

- **Static versus dry-run as the gate.** Static is cleaner (0 false positives, 24 catches); the dry run adds one real class and 3 noisy twins. Docs say the simulation finds "more complicated issues, including problems with needs and rules configuration" ([CI Lint](https://docs.gitlab.com/ci/yaml/lint/)). Position: both legs, the dry run advisory for merge-request-only pipelines. Trend: GitLab keeps adding creation-chain checks to the dry run; re-measure when gitlab.com moves past 19.7.
- **Does `ci_lint_api_require_authentication` default to on?** Introduced 19.6; false on this CE. gitlab.com's value NOT MEASURED. The gate must work in both settings, which a `PRIVATE-TOKEN` header does.
- **gitlab.com 19.7 versus CE 19.6.3.** The gaps found in the docs (default() GA, spec include context in 19.7) do not touch the lint verdicts here, but every verdict is as of 19.6.3.
- **Input limits.** The `ci_limit_spec_inputs_count` flag decides whether the 500 declaration limit binds pipelines; trend: likely default-on later, no date found.
- **Issue 601160** (`component.*` literal) is untriaged in the page text; a fix would turn the silent literal into an error or an expansion. Re-measure with the q04d fixture.

## Sources

| URL | what it is | date/era | why worth reading |
|---|---|---|---|
| https://docs.gitlab.com/api/lint/ | lint API reference | fetched 2026-12-11, 19.6+ | parameters, `CI_JOB_TOKEN` 401, setting history |
| https://docs.gitlab.com/ci/yaml/lint/ | CI Lint and simulation page | 2026-12-11 | "runs as a Git push event on the default branch" |
| https://docs.gitlab.com/cli/ci/lint/ | glab ci lint reference | glab 1.138.0 era | flags; no exit codes documented |
| https://gitlab.com/gitlab-org/cli/-/raw/v1.138.0/internal/commands/ci/lint/lint.go | glab lint source | v1.138.0, 2026-12-09 | `SilentError` on invalid, no job output |
| https://gitlab.com/api/v4/projects/gitlab-org%2Fcli/releases | glab releases API | v1.138.0 released 2026-12-09 | version and asset URL |
| https://docs.gitlab.com/ci/inputs/ | inputs reference | 2026-12-11 | 20-input pipeline limit, `default()` history 19.6 to 19.7, boolean literals, component context fields |
| https://docs.gitlab.com/ci/yaml/ | CI/CD YAML reference | 2026-12-11 | 500-input declaration limit and flag, regex RE2 and no slashes, `spec:component` fields (first 100000 characters read) |
| https://docs.gitlab.com/ci/functions/ | CI Functions page | 2026-12-11 | "You cannot use before_script, after_script, or script in a job when you run functions" |
| https://docs.gitlab.com/ci/components/ | components page | 2026-12-11 | components usable by SHA without publishing; `spec` 256 KiB; testing guidance |
| https://docs.gitlab.com/ci/jobs/ci_job_token/ | job token reference | 2026-12-11 | table of endpoints a job token can reach; no lint endpoint |
| https://gitlab.com/gitlab-org/gitlab/-/work_items/601160 | issue: `component.*` literal in input defaults | 18.6/18.7 era, untriaged | explains Q4; no fix milestone |
| https://gitlab.com/gitlab-org/gitlab/-/work_items/477707 | issue: UntrustedRegexp rejects empty-string defaults | closed | the regex used in q03c (read through the components group's saved copy `ci-gitlab-components/scratch/gl-inputs-contract/issue477707.json`) |
| local: GitLab CE 19.6.3 (`sha256:e77539eb...a1bc1e`), runner v19.6.2, glab 1.138.0 | the measurements themselves | 2026-12-11 | primary evidence in `ci-testing/scratch/gl-lint-live/` |
