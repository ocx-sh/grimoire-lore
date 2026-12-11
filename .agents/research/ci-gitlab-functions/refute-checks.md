# Refute checks (verification lens): GL-FUNC ruleset

Scratch: `ci-gitlab-functions/scratch/refute-checks/` (planted `w*` wrong, `r*` right dirs, each a git repo; `awk4.txt`, `awk5.txt`, `lint7.py`). The table writes `\|`; I ran the commands with the unescaped `|`.

## Refuted

### GL-FUNC-08 (MUST): grep false negative, false positive, and a MUST upstream breaks
1. Problem A, registry-less reference passes. The host class `[A-Za-z0-9.-]+` accepts a bare group name, so `my-group/proj:1.2.3` (no registry host, falls through to Git) is not flagged.
2. Problem B, a right reference goes red. A quoted value `func: "registry.gitlab.com/g/p:1.2.3"` is flagged.
3. Problem C, valid local references go red. `func: ../greeting` and `func: .` are flagged, because the allow-list only knows `./` and `/`. The spec says "If the string starts with `.`, `/`, or is an absolute filesystem path, the protocol is `local`" (`gl-step-runner/docs/spec/func_ref/file.md`). Upstream uses `func: ../greeting` (`integration_test/steps/greeting_name_from_env/func.yml:8`).
4. Problem D, an exemplar visibly breaks "never `func: ${{ ... }}`". Step-runner's own CI uses `${{ vars.CHANGELOG_FUNC_IMG }}` in 6 places, single-sourced as a pinned semver in `deploy.gitlab-ci.yml:2` (`...changelog:0.0.16`). That is reasonable practice and no diff is hidden.
- Evidence: planted `w8/a.yml` (12 refs), command exactly as in the rule, output lacked `g/p:1.2.3` (line 20) and listed line 26 (the quoted right ref). `w8b` (`../greeting`, `.`) flagged both lines.
- Fix: require a host with a dot, a colon, or `localhost` (`[A-Za-z0-9-]+(\.[A-Za-z0-9.-]+|:[0-9]+)|localhost`), allow an optional quote (`["']?`), allow `\.{1,2}/` and a lone `.` as local, and permit `func: ${{ vars.X }}` when `X` is defined in the same repo as a pinned semver or digest (read the `variables:` line). Also fix the GL-FUNC-13 text "Local references need `./` or `/`" to "start with `.` or `/`".

### GL-FUNC-02 (MUST): grep goes red on right files
- Problem: `\$\{\{[[:space:]]*job\.` runs over every `*.yml`. `${{ job.status }}` is a valid GitHub Actions context, so any repo with a GitHub workflow is red.
- Evidence: `r2b/.github/workflows/a.yml` (`if: ${{ job.status == 'failure' }}`) is flagged. Exemplar `gh-harden-runner/action.yml:66` (`default: ${{ job.check_run_id }}`) also hits.
- Fix: scope the pathspec to GitLab files (`'*.gitlab-ci.yml' '.gitlab/*' '*func.yml' '*step.yml' 'templates/*'`) and exclude `.github/`.

### GL-FUNC-05 (MUST): awk goes red on right files and misses wrong ones
- Problem A, false positive: the awk keys on any `script:` key, so GitHub `actions/github-script` (`with: script: |` containing `${{ github.sha }}`) is flagged. That is not a Functions defect.
- Problem B, false negatives in the `exec` check. The grep needs `sh`, `-c` on one line. These wrong forms are not caught: block-list `command:` with `- bash`, `- -c`, `- echo ${{ inputs.y }}` on separate lines (nothing printed), and `"-ec"` (`["bash", "-ec", "echo ${{ inputs.y }}"]`). The `["/bin/sh","-c",...]` form is caught.
- Evidence: `w5b/a.yml` and `w5b/gh.yml`. The awk printed only `gh.yml:7`. The grep printed only line 14 (`/bin/sh`).
- Fix: limit the pathspec as for GL-FUNC-02. For `exec`, say the grep covers the flow form only and add an awk that flags `${{` inside any `command:` block whose block contains `-c`/`-ec`/`-lc`, or ban `sh -c`/`bash -c` outright under `run:`.

### GL-FUNC-07 (MUST): verification depends on an unshipped script
- Problem: "split per run-local `lint.py`" points at a scratch script (`scratch/gl-functions-run-local/lint.py`) that hard-codes `fn/*/func.yml`, so it cannot run in an agent's repository as written. The `check-jsonschema` run is the only check that catches hyphenated names. The grep catches only `description|options|regex`.
- Evidence: the grep on `w7` (hyphenated `my-name`) is silent for the hyphen. Self-contained `lint7.py` (checked in scratch, ~12 lines: split two documents, validate against `spec.json` then `step.json`) printed `w7/func.yml spec.json FAIL` and `r7/func.yml ... OK OK`, so it works.
- Fix: inline that script in the reference file, or give the command `python -m check_jsonschema --schemafile .../spec.json <(yq 'select(documentIndex==0)' func.yml)`, with the schema URL (`gitlab.com/gitlab-org/step-runner/-/raw/main/schema/v1/spec.json`).

### GL-FUNC-16 (SHOULD): "is empty" is false in any repo that carries the ruleset
- Problem: `git ls-files -z | xargs ... grep` has no pathspec. It matches the rules and docs that name the banned terms, so the check is red on a correct repo (the catalog itself). Without `-I` it also hits binaries.
- Evidence: in this repository the grep (as written) listed `.agents/research/ci-topic-map.md`, `.agents/research/ci-topic-map/gitlab-functions.md` and `.agents/research/ci-topic-map/scratch/wave1.json`. It also printed `Is a directory` for a symlink.
- Fix: pathspec `'*.yml' '*.yaml' '*.sh'` and `grep -I`; exclude docs, or say "hits in prose that name the term as forbidden are expected".

### GL-FUNC-09 (MUST): grep misses common wrong forms
- Problem: `docker  push` (two spaces), `podman push`, `skopeo copy`, `oras push` and `regctl image copy` are not flagged. `podman` is the usual docker replacement on GitLab runners.
- Evidence: `w9/.gitlab-ci.yml`: only lines 3-7 (`docker push/tag`, `crane copy/push`, `skopeo delete`) were flagged. `docker  push`, `podman push`, `skopeo copy`, `oras push` were silent.
- Fix: `(docker|podman)[[:space:]]+(push|tag)|crane[[:space:]]+(push|copy|tag|delete)|skopeo[[:space:]]+(copy|delete)|oras[[:space:]]+(push|copy|tag)|regctl[[:space:]]+image[[:space:]]+copy`.

## Checked and could NOT refute

- GL-FUNC-01: grep is portable and runs (reading rule; consent text is the real check).
- GL-FUNC-03: red on `action:`/`action-runner`, silent on the right twin (`w`/`r` dirs).
- GL-FUNC-04: awk flagged bad1-bad4 (`script`, `after_script`, `before_script`, `.gitlab/ci/*` file) and was silent on the right file. Same output under gawk and mawk. Caveat noted in the rule (2-space indent).
- GL-FUNC-06: red on `env.CI_*` and `env.GITLAB_*` (with and without spaces), silent on `vars.CI_*`.
- GL-FUNC-10, -11, -12, -13, -14, -15: reading checks or greps with no false results found in the planted files. GL-FUNC-14 flag names `--write-steps-results` and `--step-results-file` both exist (`gl-step-runner/cmd/run/run.go:73-74`).

Could not verify: whether `xargs -r` runs on BSD xargs (macOS accepts `-r`, not tested here); GL-FUNC-09 "never overwrite" and GL-FUNC-10 "401" runtime claims (no registry run in this pass).

Note: GL-FUNC-05 and GL-FUNC-02 are broken by upstream's own CI (`${{job.X}}` in `script:`, `step:` keyword in `gl-step-runner/.gitlab/ci/*.yml`). That reflects the pre-rename era and measured injection, so I did not refute the rules on it.
