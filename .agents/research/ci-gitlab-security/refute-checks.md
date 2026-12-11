# Refute (verification lens): ci-gitlab-security.md

Scratch: `scratch/refute-checks/{w,r,w2,r2,w3,r3}/` (WRONG and RIGHT twins). `git ls-files` replaced by `find ... -print0` (no git state changes); the `xargs -0 -r grep -E ...` tails run exactly as written. Not run: GL-SEC-07/10/11(API)/14/21 (live GitLab API or runner config; no test bed).

## GL-SEC-22 (verification misses the common forms)
- Problem: the `curl | sh` grep goes green on three wrong lines.
- Evidence: `w/a.yml` has `sh -c "$(curl -fsSL https://x.example/install.sh)"`, `bash <(curl -fsSL ...)`, `curl -fsSL https://x/i.sh | sudo -E bash`. The rule's grep printed nothing for all of them (S22 section of the run).
- Fix: add `[$][(]curl`, `<[(](curl|wget)`, and `[|][[:space:]]*sudo[[:space:]]+(-[A-Za-z]+[[:space:]]+)*(ba|z)?sh`; or state "reading check" for the rest.

## GL-SEC-22 (MUST broken by an exemplar; "satisfied" claim wrong)
- Problem: the rule demands a committed checksum for every download. The official GitLab OpenTofu component downloads binaries with no check, and "Applied" marks GL-SEC-22 "satisfied (0 `curl | sh`)", which only tests the narrow grep.
- Evidence: `gl-c-opentofu/templates/module-release.yml:176`, `publish-policy-bundle.yml:165,178`, `provider-release.yml:182`, `policy-enforcement.yml:247` run `wget "...oras...tar.gz" -O ./oras.tar.gz` then `tar xvfz`; `grep -n 'sha256\|checksum'` in those files finds only image-digest input descriptions. The jobs also hold registry credentials (`oras login -p "$GITLAB_TOFU_OCI_REGISTRY_PASSWORD"`).
- Fix: fix the Applied row (violated by 5 wget sites). Keep MUST only for credential-holding jobs, or admit the MUST is aspirational for pinned-version URLs; keep "no `curl | sh`" as the hard MUST.

## GL-SEC-09 (verification false positives on the rule's own recommended forms)
- Problem: the alternation has no word boundary, so `cat`, `od`, `rev` match inside `location`, `body`, `node`, `code`, `prevent`. The RIGHT file goes red.
- Evidence: `r/a.yml` (all lines correct per SEC-08) hit on lines 6 (`curl --location --fail-with-body --header "JOB-TOKEN: ${CI_JOB_TOKEN}"`) and 10 (`node ./deploy.js --token "$NPM_TOKEN"`). Real exemplar hits: `gl-c-opentofu/templates/module-release.yml:150` (same `--location` header call), `tests/integration-tests/DestroyWithAutoDeleteState.gitlab-ci.yml:42` (`--fail-with-body`). 11 hits on 5 exemplar clones, mostly of this kind.
- Fix: anchor the command words: `(^|[[:space:];|&(`-])(echo|printf|cat|printenv|base64|od|xxd|rev)[[:space:]]`.
- Related contradiction: GL-SEC-09 says never `base64` a token; GL-SEC-08 says encode `CI_JOB_TOKEN` with `base64 -w0`. SEC-09's grep flags that exact line (`echo "$CI_JOB_TOKEN" | base64 --wrap=0 | curl ...` hit, `r/a.yml:8`). Fix: SEC-09 should say "never to stdout/log"; the transform is allowed when piped to a request.

## GL-SEC-08 (verification false positive)
- Problem: `base64 --wrap=0` (long form of `-w0`) is reported as a violation: `[[:space:]]+-[^w]` matches `--`.
- Evidence: `r/a.yml:8` `echo "$CI_JOB_TOKEN" | base64 --wrap=0 | curl -d @- "$U"` flagged. Also missed: `echo $T | tr -d x | base64` (the `[^|#]*` cannot cross a pipe) and `base64 <<<"$CI_JOB_TOKEN"` (wrong file: `w/a.yml:12` multi-pipe form not reported).
- Fix: flag `base64` lines with `TOKEN` that lack `-w0|-w 0|--wrap=0|tr -d`; or drop to reading check.

## GL-SEC-18 (verification misses; MUST broken by exemplars)
- Problem 1: the tag filter `[A-Za-z0-9]:[0-9]` is satisfied by a registry port, so an untagged image on a port registry is not listed; bare names under `services:` (`- postgres`) are never matched.
- Evidence: `w/a.yml` line 1 `image: registry.example.com:5000/app` and line 3 `  - postgres` are absent from the output (only lines 4 `name: redis` and 6 `image: alpine` were listed). Wrong file not fully red.
- Problem 2: the MUST is broken by official GitLab components in test fixtures and release helpers (19 `:latest`, per the doc's own count; `gl-c-secret-detection/.gitlab-ci.yml:13`, `gl-c-opentofu/tests/integration-tests/DestroyWithAutoDeleteState.gitlab-ci.yml:36`). Test-only fixtures are a reasonable exception, and the grep reports them without separating them.
- Fix: filter on `:[0-9]+/` ports (`image:[^#]*/[^:/]*$` style) and add `^[[:space:]]*-[[:space:]]+[a-z][a-z0-9./_-]*[[:space:]]*$` under `services:` as a reading check; scope MUST to non-test jobs, or exclude `tests/`.

## GL-SEC-20 (verification does not go red on the wrong case)
- Problem: the rule says every job; the check is per file, so one tagged job hides untagged ones. It also reads only `.gitlab-ci.yml` and `*.gitlab-ci.yml`, so `templates/*.yml` and `.gitlab/ci/*.yml` are skipped. The check has no `image:` half either.
- Evidence: `w/a.yml` has `job1` (no tags), `job3` (no tags), `job2` (tags). `grep -L -E '^[[:space:]]+tags:'` printed nothing.
- Fix: say "reading check" only, or compare per-job counts with a YAML tool (`python -c` over `yaml.safe_load`; jobs lacking `tags` and no `default.tags`). Note component templates leave tags to the consumer, so scope the rule to project pipelines.

## GL-SEC-11 (verification false positive)
- Problem: the "secret in variables:" grep flags non-secret names ending in `KEY`.
- Evidence: `r2/a.yml` `CACHE_KEY: "node-modules-cache-version-1"` listed (RIGHT file red). WRONG file lines 2-4 correctly red.
- Fix: drop bare `KEY` (use `API_KEY|PRIVATE_KEY|SECRET_KEY|ACCESS_KEY`) or require a high-entropy shape (no `-` words), and say "read each hit".

## GL-SEC-05 (MUST broken by an exemplar as written)
- Problem: the rule has no component carve-out. The official OpenTofu component `module-release.yml` job holds credentials (`oras login -p "$GITLAB_TOFU_OCI_REGISTRY_PASSWORD"`, `JOB-TOKEN` upload at line 150) and takes `rules` as a consumer input defaulting to `[{when: on_success}]` (`module-release.yml:88-94,194`). A component cannot itself pick the protected-ref rule. `grep -rn CI_COMMIT_REF_PROTECTED` over the gl-c-* and gl-tbc-python clones finds 1 hit in total.
- Fix: split "project pipeline: MUST" from "component: expose `rules` input and document the protected-ref default for credential jobs".

## Checked, could NOT refute (verification ran green on right, red on wrong)
GL-SEC-01 (grep `CI_JOB_JWT`: red `w2`, clean `r2`), GL-SEC-15 (`unprotect: true`: red `w2`, clean `r2`), GL-SEC-16 (red `w/a.yml:20` and `w2` BRANCH key; clean `r`), GL-SEC-19 grep (red `${IMG}` in `w2`; clean `$[[ inputs.image ]]` in `r2`; digest presence itself is not checked, only an updater reading check), GL-SEC-03 (second grep red on `ref:release/*` tf via the `project_path` branch and clean on a project_id/ref_protected JSON; note first grep misses `${var.host}:sub` without the word gitlab), GL-SEC-06 (grep is a list-only reading check; not run red/green, trivially portable).

## Could not verify (no live server or runner)
GL-SEC-02 (`gitlab-ci-local` not installed; grep is a listing), GL-SEC-04, GL-SEC-07, GL-SEC-10, GL-SEC-12, GL-SEC-13, GL-SEC-14, GL-SEC-17 (constant-key grep not run), GL-SEC-21. All are listing greps plus reading checks or API calls.
