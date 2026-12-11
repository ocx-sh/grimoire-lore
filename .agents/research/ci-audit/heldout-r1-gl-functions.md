---
title: Held-out validation round 1, GitLab Functions and security-sensitive pipelines
round: 1
slice: gl-functions
repos:
  - gitlab.com/josephburnett/hello-step-runner @ 8ea584aefc7f0746ce50953624541d420c97b855
  - gitlab.com/gl-demo-ultimate-fsieverding/til/game-of-life-gitlab-steps @ 3ac7aca927adf3b34006f1b062e6c571dd3bb2fd
  - gitlab.com/yoni-gofman/components/step-job @ 5fccd39913c1622b9dee9b90c45c6c2514c30700
  - gitlab.com/davidbn85/gitlab-ci-step-project @ cb83d0fa7886a68aa187a9ef95e4db8fba404a17
  - gitlab.com/guided-explorations/aws/configure-openid-connect-in-aws @ a23b633d03936d21be1276a86a19d3748ebdfd44
date: 2026-12-11
---

# Held-out round 1: gl-functions

No earlier `heldout-r*` report existed. No chosen repository appears in `github-exemplars.md` or `gitlab-exemplars.md`. Tools: yamllint 1.38.0, check-jsonschema 0.40.0, gitlab-ci-local 4.78.0, python 3.14, from `~/.cache/research-lang/ci-tools`. No token, so Gate step 9 printed SKIP. Nothing was started that needs stopping. A foreign run wrote `.act`, `.s7` and `.s8` into one clone because the shared scratchpad `gate.sh` was overwritten by another session. I removed them and re-ran from a private directory.

Public GitLab search needs a login (the `search?scope=blobs` call returns 401), so I found repositories through the projects API and the tree API. Few public `func.yml` repositories exist; the public corpus is almost all pre-rename `step.yml` and `step:`, which is itself a finding for GL-FUNC-02 (agents copy those).

## Repositories

| Repo | Why chosen | CI shape |
|---|---|---|
| josephburnett/hello-step-runner | four `steps/*/step.yml`, `step-runner ci` jobs, DinD | 4 jobs, `STEPS` variable holds a step program, `docker:24.0.5-dind`, `DOCKER_HOST tcp://docker:2375` |
| gl-demo-ultimate-fsieverding/.../game-of-life-gitlab-steps | a real `run:` job and a function file | 1 job `run:` and `steps/game-of-life.yml` (a file not named step.yml or func.yml) |
| yoni-gofman/components/step-job | component that wraps `step-runner ci` | `templates/step-job.yml`, 17 inputs, array inputs rendered into script, `func:` at `@main`, catch-all `workflow` |
| davidbn85/gitlab-ci-step-project | security-sensitive: DinD, registry credentials, `only:` | `docker:latest` plus `docker:dind` with `--tls=false`, `docker login` from variables, `:latest` push |
| guided-explorations/aws/configure-openid-connect-in-aws | `id_tokens`, OIDC trust, AWS | one job with `id_tokens`, Terraform trust policy and README beside it |

## Runs

Gate = the nine fenced lines of `rules/gitlab-ci-quality.md`, copied verbatim and run from each clone root. Blocks = all 57 `sh` fences of the 11 depth files, run literally with `curl`, `glab` and `docker` shimmed to a stub (no network). Checks = every `checks/*.awk`, `gl_lint.py` sub-command and `func_yml.sh`, plus `selftest.sh` (`selftest ok: 13 checks`).

### hello-step-runner
- Gate: steps 1 to 8 exit 0 (step 8 is silent). Step 9 SKIP, exit 3. Silent is wrong: see D1.
- Blocks: GL-FUNC-02 block hit 6 `step:` lines in `.gitlab-ci.yml` (TRUE, old name; also `https+git://` Git reference). GL-FUNC-06 block hit `steps/docker-run/step.yml:14 ${{ env.CI_PROJECT_DIR }}` (TRUE). GL-FLOW-09 block hit `.gitlab-ci.yml:83 when: manual` with no `allow_failure` (TRUE, SHOULD). GL-SEC-18 block hit bare `image: registry.gitlab.com/.../steps/cat` (TRUE) and `docker:24.0.5-dind` lines (read: tagged, skip).
- Checks: `func_exec_inject.awk steps/bash/step.yml:8` TRUE (`bash -c "${{ inputs.script }}"`, the textbook GL-FUNC-05 shape). `func_script_inject.awk` silent (correct, no `script:` body). `gl_lint.py spec` printed NODESC and BADTYPE on the four step specs: FALSE (D5). `gl_lint.py vars|trig|tags|semver` printed `did not run: ... multi-line flow collection` for 2 step files and `tags: exec: no tags` for `steps/bash/step.yml:7`: FALSE (D6).
- `func_yml.sh` on copies renamed to `func.yml`: all three fail with `definition document fails step.json` and no reason (D7). Cause, found with check-jsonschema by hand: the old `type: exec` key. TRUE hit, unusable message.

### game-of-life
- Gate: step 3 `game-of-life must have script specified`, exit 1. Step 4 same, exit 1. All other steps 0. Step 9 SKIP. The Gate line says "print SKIP instead when any job uses run:" but the line has no condition (D2).
- Blocks: the GL-GATE-03 document-separator block listed `steps/game-of-life.yml` and `.gitlab-ci.yml` (read: the first is a function file, correctly kept away from check-jsonschema). GL-FUNC-02 hit `.gitlab-ci.yml:5 step: ./steps/game-of-life.yml` (TRUE).
- Checks, run by hand on the function file: `func_script_inject.awk` hit 4 lines (`echo ${{ steps.simulation.outputs.frame_files }}` etc., TRUE: outputs of third-party `cgolGo@v1` and `hello-gif@v1` land in shell source). The Gate step 8 file list does not reach `steps/game-of-life.yml`, so the Gate stays silent on a real GL-FUNC-05 MUST (D1). `gl_lint.py tags .gitlab-ci.yml:1 game-of-life: no tags` TRUE (SHOULD).

### step-job
- Gate: steps 1 to 4 and 6 to 8 clean. Step 5 printed 16 `NODESC` lines and exited 123 (D3, D4). Step 3 and 4 warn `interpolation functions is currently not supported ... no-op`.
- Blocks: GL-INPUT-04 block printed 11 lines, 1 TRUE (`templates/step-job.yml:72 - export STEPS=$(echo '$[[ inputs.steps ]]' | r2j -y)`, array input in a single-quoted shell string), 10 FALSE (every YAML list item with an interpolation: `extends:`, `needs:`, `rules:`, `tags:`, `services:`, `matrix:`) (D8). GL-COMP-04 block printed `templates/step-job.yml` as a file with no stage input: FALSE, the file has `stage: "$[[ inputs.stage ]]"` and the pattern cannot match the quote (D9). GL-COMP-05 block hit the `STEP_RUNNER_BINARY_URL` literal `https://gitlab.com/api/v4/projects/52469398/...` : misfire, it names a third-party project that only exists on gitlab.com, not the running instance (D10). GL-SEC-22 block hit `curl -L $STEP_RUNNER_BINARY_URL -o /step-runner; chmod +x` (TRUE: no checksum, no fail flag, `curl -L` without `-f`). GL-FUNC-08 block hit `.gitlab-ci.yml:19 func: gitlab.com/.../echo-step@main` (TRUE). GL-SEC-18 hit `release-cli:latest` (TRUE).
- Checks: `workflow_rules.awk` printed `tag jobs but workflow admits no tag pipeline`: FALSE, the last rule is `- when: always`, which admits tags (D11).

### davidbn85
- Gate: steps 1 to 8 exit 0, step 9 SKIP exit 3. `only: - main` on line 36 is silent in steps 1 to 8: the Gate has no `only:` detector, it relies on CI Lint (`NOT RUN` line names `only with rules`, which here is wrong: this file has `only` with no `rules`, so even the server-only class does not describe it) (D12).
- Blocks: GL-FLOW-01 listing found `only:` (TRUE, MUST). GL-SEC-18 found `image: docker:latest`, `docker:dind` (TRUE). GL-FUNC-09 block hit `docker push` at line 34: FALSE, not a function repo (D13). GL-SEC-22 and GL-SEC-16 reads: `echo "$DOCKER_PASSWORD" | docker login --password-stdin` is the compliant form. GL-SEC-05: the publish job holds a registry credential; `only: - main` limits it to the branch, but the Gate has no check that the branch is protected, and `only:` is itself a MUST violation.

### oidc_aws
- Gate: all 0, step 9 SKIP exit 3.
- Blocks: GL-SEC-18 hit `amazon/aws-cli:latest` (TRUE, MUST in a credential job). `gl_lint.py tags` hit TRUE. GL-SEC-01 block hit `id_tokens:` listing; `aud: https://service-url.example.com` against the AWS provider created in `main.tf` with `aud_value` default `https://gitlab.com`: the aud in the YAML and the audience in the trust policy differ, a 401 at run time. The block says "compare each aud: value with the relying party's configured audience": a literal reader has no file to compare against (the relying party is in `main.tf`, which no glob lists). GL-SEC-05: credential job with no `rules:` and no `cache: []` (TRUE, MUST for a consumer pipeline; not detectable by any shipped command).

### ci-review, run literally on oidc_aws and game-of-life
Steps 0 to 7 of `skills/ci-review/SKILL.md` followed. `SCRATCH` made, selftest `ok: 13 checks`, Gate run as written.

```text
# CI review: oidc_aws
scope: 1 file (GitLab 1), 1 unit
read: L1 clean, L6 findings, L7 findings, L8 not touched, L9 not graded (no token)

| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
| 1 | MUST | GL-SEC-18 | .gitlab-ci.yml:7 | amazon/aws-cli:latest changes under a job that holds an AWS web identity | grep: `name: amazon/aws-cli:latest` | pin a tag and digest |
| 2 | MUST | GL-SEC-05 | .gitlab-ci.yml:5 | an MR pipeline from an unprotected branch gets MY_OIDC_TOKEN | read: `id_tokens:` with no `rules:` and no `cache: []` | add protected-ref rules and `cache: []` |
| 3 | MUST (PLAUSIBLE) | GL-SEC-03 | README.md:24 | trust condition `project_path:mygroup/*:ref_type:branch:ref:main` under StringEquals matches no wildcard and carries no project_id or ref_protected | read: README sample (file outside scope, step 1 lists no .tf or README) | match exact `project_id:ID:ref_type:branch:ref:main:ref_protected:true` |
| 4 | SHOULD | GL-SEC-20 | .gitlab-ci.yml:5 | no tags: runs on whichever runner takes untagged jobs | check: `assume-role-example: no tags: and default: has none` | set tags |
ran: yamllint 1.38.0, check-jsonschema 0.40.0, gitlab-ci-local 4.78.0, selftest 13 checks, gl_lint.py spec|vars|trig|tags
did not run: settings (no token); server lint (GL_LINT_TOKEN); L1 matrix (no token)
green does not cover: GL-SEC-05, GL-SEC-03, GL-SEC-07, GL-SEC-10, GL-SEC-11
Verdict: block
```

```text
# CI review: game-of-life
scope: 1 file listed (GitLab 1); steps/game-of-life.yml is not listed by step 1 and was added by hand
read: L1 clean, L6 not touched, L7 findings, L8 findings
| 1 | MUST | GL-FUNC-05 | steps/game-of-life.yml:30 | frame_files output from github.com/josephburnett/cgolGo@v1 becomes shell source | check: `files_str="${{ steps.simulation.outputs.frame_files }}"` | map to env: |
| 2 | MUST | GL-FUNC-02 | .gitlab-ci.yml:5 | old key step: still runs, nothing warns | grep: `step: ./steps/game-of-life.yml` | func: |
| 3 | MUST | GL-FUNC-08 | steps/game-of-life.yml:15 | `step: github.com/josephburnett/cgolGo@v1` is a moving Git tag | read | OCI digest |
| 4 | SHOULD | GL-SEC-20 | .gitlab-ci.yml:1 | no tags, no image: default ruby:3.1 on SaaS | check: gl_lint tags | set both |
ran: Gate steps 1,2,5 to 8; selftest
did not run: gitlab-ci-local steps 3 and 4 (a run: job, GL-GATE-06; the fence has no automatic SKIP); server lint
green does not cover: GL-FUNC-01, GL-FUNC-05 in non-listed files
Verdict: block
```

Claim scan on both reports printed nothing.

### gitlab-function-author checklist, one unit (hello-step-runner `steps/bash`)
Step 0 consent: assumed given. Step 1 names: GL-FUNC-02 hit the whole tree (`step.yml`, `step:`). Step 2 `sh func_yml.sh` on the renamed copy fails with no reason (D7). Step 3: `func_exec_inject.awk` hit (TRUE), `func_script_inject.awk` silent. Step 4: `sh test.sh --self-test` prints `selftest ok: 4 cases`; `sh test.sh` prints `did not run: step-runner is not installed`, exit 2, and the checklist handles it as written. Step 5 not asked. The checklist ran to the end with no dead end; the one gap is the migration path from the old `type: exec` document (D7).

## Artifact defects

| id | file:line | defect | evidence | proposed fix | kind |
|---|---|---|---|---|---|
| D1 | rules/gitlab-ci-quality.md:42 (Gate step 8) and ci-review/SKILL.md step 1 | The Gate and the scope list name `func.yml` (and step 1 adds `step.yml`) only. A function file referenced by path (`step: ./steps/game-of-life.yml`) with any other name, and every `step.yml` in the Gate, are never listed. Step 8 and `func_exec_inject.awk` do not run in the Gate at all. | game-of-life: steps/game-of-life.yml has 4 `${{ steps.*.outputs }}` in `script:`, Gate step 8 exits 0 silent, hand run of the awk prints 4 hits. hello-step-runner: `bash -c "${{ inputs.script }}"` caught only by `func_exec_inject.awk`, which is not in the Gate | add `step.yml` to step 8 and add `func_exec_inject.awk` as Gate line 8b; add to ci-review step 1 a command that lists the files named by `step:`/`func:` local references (`./` or `/`) and treat them as in scope; add `steps/**/*.yml` pathspec to the rule's `paths:` | missing-rule |
| D2 | rules/gitlab-ci-quality.md:37-38 | Steps 3 and 4 say "print SKIP instead when any job uses run:" in a trailing comment. The command has no condition, so a literal runner fails: `game-of-life must have script specified`, exit 1 on both. The gate then exits 1 for a valid `run:` pipeline. | game-of-life Gate run: step 3 exit 1, step 4 exit 1 | write the guard: `if git ls-files ... | xargs -0 -r grep -q -E '^  run:'; then echo 'SKIP gitlab-ci-local: run: job (GL-GATE-06)'; else gitlab-ci-local --preview >/dev/null; fi`, same for step 4 | procedure |
| D3 | rules/gitlab-ci-quality.md:46 | "The gate exits 0 clean, 1 on a failure" is false for the fence as written. Every `xargs ... python3`/`awk` line returns 123 when the child exits 1 to 125; a hit that only prints (awk, `gl_lint.py` NODESC) can also exit 0. The fence has no accumulated status. | step 5 on step-job printed 16 NODESC lines, exit 123; step 8 on game-of-life with hits would exit 0 | wrap in a `gate()` helper that collects `$?` and maps 123 to 1, or state the real contract: "judge by output; xargs maps 1 to 123" | procedure |
| D4 | skills/gitlab-ci-quality-reference/checks/gl_lint.py:397 | NODESC (GL-INPUT-03, SHOULD) makes `gl_lint.py spec` fail, so Gate step 5 blocks on a Warn-class row. Yoni's component fails the gate on 16 SHOULD hits | step 5 exit 123 with NODESC only | print NODESC as `WARN` with exit 0, or exit 4 for SHOULD-only; rule text says the gate's failure is MUST | severity |
| D5 | skills/gitlab-ci-quality-reference/checks/gl_lint.py (spec) and ci-review/SKILL.md step 1 file list | `gl_lint.py spec` run on function specs (`func.yml`, `step.yml`, which ci-review step 1 lists as GitLab files) reports NODESC and BADTYPE (`struct`). GL-FUNC-07 forbids `description` there and the runtime rejects it, so the fix the check implies breaks the function. | `steps/bash/step.yml:3: NODESC script`, `steps/cat/step.yml:5: BADTYPE inputs` (`type: struct`) | `gl_lint.py spec` skips files named func.yml/step.yml, or ci-review L4 says "never run `spec` on a function spec"; add one line to GL-INPUT-03 and GL-FUNC-07 | false-positive |
| D6 | skills/gitlab-ci-quality-reference/checks/gl_lint.py (tags, vars, trig, semver) | Run on `step.yml`/`func.yml`, `tags` treats `exec:` as a job (`steps/bash/step.yml:7: exec: no tags`) and the others exit with `did not run: multi-line flow collection` for ordinary multi-line `command: [ ... ]` lists, which are the normal func.yml exec shape | hello-step-runner `steps/cat/step.yml`, `steps/docker-run/step.yml` | same scope exclusion as D5; teach the reader the multi-line flow list | false-positive |
| D7 | skills/gitlab-ci-quality-reference/checks/func_yml.sh:43-46 | Both `check-jsonschema` calls discard output (`>/dev/null 2>&1`), so a failing file prints only `definition document fails step.json`. The common real cause, the pre-rename `type: exec` (or `type: steps`) key, is not named; an agent has nothing to fix from. Gitlab-function-author step 2 gives no migration line either | three step.yml copies, each `fails step.json`; manual run shows `Additional properties are not allowed ('exec', 'type' were unexpected)` | print the first `Best Match` line; add to functions.md GL-FUNC-02/07 "drop `type: exec`/`type: steps` and keep `exec:`/`run:` as the single document key" | procedure |
| D8 | skills/gitlab-ci-quality-reference/inputs.md:64 (GL-INPUT-04 block) | Pattern `(script:|^[[:space:]]+-).*\$\[\[ *inputs\.` matches every YAML list item, not script lines. 10 of 11 hits were `extends:`, `needs:`, `rules:`, `tags:`, `services:`, `matrix:` interpolations | step-job: lines 55-58, 65, 67, 69, 81, 99, 108 are FALSE; only line 72 is TRUE | scope to script keys with an awk like `func_script_inject.awk` (state machine on `script:`, `before_script:`, `after_script:`) | false-positive |
| D9 | skills/gitlab-ci-quality-reference/components.md:77 (GL-COMP-04 block) | `grep -L 'stage: *\$\[\[ *inputs\.[a-z_-]*stage'` fails on the quoted form `stage: "$[[ inputs.stage ]]"`, which is what a template writes whenever a function or default follows | step-job prints as having no stage input although line 53 has it | `stage: *["']?\$\[\[ *inputs\.` | false-positive |
| D10 | skills/gitlab-ci-quality-reference/components.md:92 (GL-COMP-05 block) and GL-COMP-05 text | The API-URL half flags any literal `gitlab.com/api/...`, including a download from a third-party project that lives only on gitlab.com. The rule's reason (components resolve only on the running instance) does not hold for that URL | `STEP_RUNNER_BINARY_URL: "https://gitlab.com/api/v4/projects/52469398/packages/generic/step-runner/v0.32.0/..."` | add "a literal host is allowed for a third-party project that exists on one host, with a pinned checksum (GL-SEC-22)"; make the grep SHOULD for API URLs | severity |
| D11 | skills/gitlab-ci-quality-reference/checks/workflow_rules.awk:23 | `tag jobs but workflow admits no tag pipeline` misfires when the workflow ends in a catch-all `- when: always`, which admits tags and branches and gives exactly one pipeline per push once the guard exists. GL-FLOW-03 (MUST) as written demands explicit rules 3 and 4 | yoni `.gitlab-ci.yml:1-6`, `create-release` with `if: $CI_COMMIT_TAG` | treat a final bare `when: always` as admitting tag, or amend GL-FLOW-03 to state the catch-all as an allowed alternative; downgrade the message | false-positive |
| D12 | rules/gitlab-ci-quality.md:46 (`NOT RUN` text) and gitlab-ci-quality-reference/lint-and-local.md GL-GATE-05 | The server-only class is worded "only with rules", but the shipped Gate has no `only:`/`except:` file check at all (GL-FLOW-01 is a MUST on the top Non-Negotiables row). A file with `only:` and no `rules:` exits 0 on steps 1 to 8 | davidbn85 `.gitlab-ci.yml:36 only: - main`: Gate steps 1 to 8 silent, only the GL-FLOW-01 listing block caught it | add Gate line `grep -n -E '^[[:space:]]+(only|except):'` (the JSON schema accepts it) | missing-rule |
| D13 | skills/gitlab-ci-quality-reference/functions.md:126 (GL-FUNC-09 block) | Scans every GitLab file for `docker push`/`crane`/`skopeo`, though GL-FUNC rows apply only where `run:` or `func.yml` exist. A classic image pipeline always hits | davidbn85 `.gitlab-ci.yml:34 docker push` | add "print only when a `func.yml` or `run:` exists" (`file_gate.awk` with HAS/ALSO) | false-positive |
| D14 | rules/gitlab-ci-quality.md (Non-Negotiables, no row) and supply-chain.md GL-SEC-21 | No rule covers a Docker-in-Docker daemon on plain TCP. Two of five trees run `DOCKER_HOST: tcp://docker:2375` (hello-step-runner, four jobs; davidbn85 adds `DOCKER_TLS_CERTDIR: ""` and `command: ["--tls=false"]` beside a job that runs `docker login` with a registry password). GL-SEC-21 only limits privileged runners | see Uncovered mechanisms 1 | new GL-SEC row, SHOULD (MUST in a credential job), check: `grep -E "tcp://docker:2375|DOCKER_TLS_CERTDIR: *\"\"|--tls=false"` | missing-rule |
| D15 | skills/ci-review/SKILL.md step 1 and references/gitlab.md L6 prompt | The trust-policy prompt ("a path-only `sub`") cannot be followed: the policy sits in Terraform or cloud console, and step 1 lists no `.tf`, `README` or IaC file. A literal reader reports L6 clean | oidc_aws `README.md:24 match_value = ["project_path:mygroup/*:ref_type:branch:ref:main"]`, `variables.tf match_field default "aud"` (audience-only trust) | add to step 1 "search the repository for `sts:AssumeRoleWithWebIdentity`, `workload_identity`, `oidc` and read each trust policy"; name `.tf` and `README.md` in the L6 file list | procedure |
| D16 | skills/gitlab-ci-quality-reference/tokens-and-secrets.md GL-SEC-01 verification cell | "compare each `aud:` value with the relying party's configured audience" gives the reader no source for the relying party. In oidc_aws the YAML says `https://service-url.example.com` and the Terraform default says `https://gitlab.com` | oidc_aws `.gitlab-ci.yml:11`, `variables.tf aud_value` | add "when the repository holds the IaC, grep `aud` in `*.tf`; otherwise ask the owner and record `did not run`" | procedure |
| D17 | many blocks, for example lint-and-local.md:31-36 and consuming-components.md GL-CAT-12, GL-SEC blocks | A fence mixes live greps with placeholder commands (`openssl dgst "$FILE"`, `python3 -I ... --merged "$LINT_JSON"`, `curl -H "PRIVATE-TOKEN: $T" "$GL/api/v4/projects/$ID"`). Run as written, each prints a tool error; `gl_lint.py vars --merged ""` prints `did not run: : [Errno 21] Is a directory: '.'` | blk12, blk33, blk44 to blk56 | split placeholder lines into their own fence tagged `text`, or guard with `: "${T:?GET calls need T}"` | procedure |
| D18 | skills/gitlab-ci-quality-reference/functions.md:51-54 (canary) and components.md canaries | Canaries print `canary: no component templates listed` on every non-component project, so the instruction "any output means the scope is empty" reads as a failure on 4 of 5 trees | blk01, blk06, blk25 on davidbn85 and oidc_aws | say "an expected line for a repository with no components" or gate each canary on the project kind | procedure |

## Uncovered mechanisms

1. **DinD over plain TCP with a credential** (hello-step-runner, davidbn85). A job runs `docker:dind` with `DOCKER_HOST: tcp://docker:2375` and TLS off, in the same job that logs in to a registry or runs third-party actions (`cat` step runs GitHub actions with the Docker socket). Anyone on the job network reaches the daemon and its credentials. **New class** (D14). Proposed: GL-SEC-27 SHOULD, MUST in a credential job; detection by grep above.
2. **Program text carried in a CI/CD variable** (hello-step-runner, `STEPS` with `expand: false`, executed by `/step-runner ci`). A pipeline variable of the same name overrides the YAML one for anyone allowed to set pipeline variables, and the value is a whole program. GL-FUNC-08 states the override risk only for `func: ${{ vars.X }}`; nothing covers a variable whose value is code. **New class**, near GL-FLOW-12/GL-SEC-10 (variable override role). Candidate SHOULD: "never run a variable as code unless `ci_pipeline_variables_minimum_override_role` is `maintainer` or `no_one_allowed`".
3. **Function file not named func.yml or step.yml** (game-of-life `steps/game-of-life.yml`). The rule's `paths:`, the Gate and ci-review step 1 miss it: **instance of GL-FUNC-05, GL-FUNC-08, GL-FUNC-02 with a scope gap** (D1).
4. **Array input rendered into a single-quoted shell string** (step-job line 72: `echo '$[[ inputs.steps ]]' | r2j -y`). GL-INPUT-04 allows only `type: number|boolean`, `options` or an anchored `regex`. `regex` and `options` do not exist for `array`, and the stated fallback (a job variable with `expand: false`) cannot receive a structured array that the component renders. **Instance of GL-INPUT-04 with no workable fix for arrays**; a remedy is needed (`spec:inputs` array, render into a `variables:` entry with `expand: false` and read with `jq`).
5. **Unpinned third-party binary in a component, `curl -L` without `-f`** (step-job line 64): instance of GL-SEC-22 (already hit). `curl -L` without `-f` writes an HTML error page over `/step-runner` and `chmod +x`; the shipped verification regex for the pipe-to-shell only sees `-o` downloads, not the missing `--fail`. Instance of GL-SEC-22 (the rule's "failing verify" covers it in prose, no grep).
6. **Moving Git references in the old `step:` form** (game-of-life `github.com/josephburnett/cgolGo@v1`, hello-step-runner `https+git://...`, `action: ...@main` through the `cat` step). GL-FUNC-08's grep scans only `func:` lines, so the old key hides a GL-FUNC-08 violation until someone renames it. **Instance of GL-FUNC-08**, grep gap: widen to `(func|step):`.
7. **Audience-only OIDC trust** (oidc_aws Terraform default `match_field = "aud"`): any GitLab.com project that mints a token with that audience can assume the role. **Instance of GL-SEC-03/GL-SEC-04**, outside the glob scope (D15).

## What held

- `selftest.sh` printed `selftest ok: 13 checks` and `test.sh --self-test` printed `selftest ok: 4 cases`.
- Gate steps 1, 2 and 6 to 8 were silent on clean files and gave no false hit on any of the five trees. Step 2's schema accepted `run:` and the deprecated `step:` (as the facts say), so GL-FUNC-02 relying on grep rather than the schema is correct.
- GL-FUNC-02, GL-FUNC-06, GL-FUNC-08 and `func_exec_inject.awk` produced only TRUE hits on real code (`step:` x8, `env.CI_PROJECT_DIR`, `@main`, `bash -c "${{ inputs.script }}"`). `func_script_inject.awk` found all four real injections in game-of-life.
- GL-SEC-18, GL-SEC-22, GL-FLOW-09 and GL-FLOW-01 listings caught `:latest`, an unchecked `curl -o`, a manual job with no `allow_failure` and `only:` on real files.
- GL-GATE-06's statement that gitlab-ci-local 4.78.0 fails every valid `run:` job reproduced exactly (`game-of-life must have script specified`).
- The step 9 text `NOT RUN (needs a GitLab token):` printed as documented and exit 3 held. `gl_lint.py` reported `did not run:` rather than a pass on unreadable files, as the SKILL.md table promises.
- ci-review steps 0 to 7 were followable to a report with the five required parts on both trees; the claim scan printed nothing.
