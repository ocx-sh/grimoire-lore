---
title: GitLab CI/CD Components and GitLab Functions - exemplar audit
agent: gitlab-exemplars (grounding worker)
model: sonnet
scope: 19 official gitlab.com/components clones, 7 to-be-continuous clones, gitlab-org/step-runner; docs fetched 2026-12-11
method: |
  Clones: `git clone --depth 1` into ~/.cache/research-lang/exemplars/ci/gl-c-<name>, gl-tbc-<name>, gl-step-runner
  (paths below are relative to that dir). Template metrics come from
  .agents/research/ci-audit/scratch/gitlab-exemplars/an.py (PyYAML, `!reference` aware; run `python3 -I an.py`,
  output rows.json / perproj.txt). Each command is quoted beside its result. Lint (glab, gitlab-ci-local) NOT run.
  Doc facts are from fetched pages, linked inline. Date: 2026-12-11.
---

# GitLab Components and Functions exemplars (as of 2026-12-11)

## 0. Corpus

- Official group listing: `curl -s "https://gitlab.com/api/v4/groups/components/projects?include_subgroups=true"` -> ~95 projects, ~50 of them under `agents-and-flows/` (AI flows, not CI components).
- Cloned 19 official (autodevops aws code-quality container-scanning dast dependency-scanning enforce-code-coverage fluxcd go markdownlint opentofu package ruby rust sast script secret-detection slsa toolkit), 7 to-be-continuous (docker gitleaks golang maven node python terraform), 1 step-runner. `gitlab-functions-examples` did not clone (`could not read Username`, private or moved).
- `find gl-c-*/templates gl-tbc-*/templates -name '*.yml'` -> **82 template files in 23 projects**. `gl-c-dast` and `gl-c-enforce-code-coverage` are stubs (templates/ holds only `.gitkeep`). `gl-c-script` is a Function (step.yml), not a component.
- Last commit dates (`git log -1 --format=%cs`): aws 2024-01-16, dast 2024-01-15, enforce-code-coverage 2024-01-21, autodevops 2025-05; active: opentofu 2026-12-11, go 2026-11-17, secret-detection 2026-11-26.

## 1. Current names and status (fetched)

- Components: GA since 17.0, 100-component cap since 18.5, component context GA in 18.7 - [components docs](https://docs.gitlab.com/ci/components/) (version notes section).
- **"CI/CD Steps" is now "GitLab Functions"**; status **Experiment** ("subject to breaking changes"); Free/Premium/Ultimate; .com, Self-Managed, Dedicated - [steps/functions docs](https://docs.gitlab.com/ci/steps/) (the old URL still serves it; canonical overview also at https://docs.gitlab.com/ci/functions/).
- Renames: `step:` -> `func:`, `step.yml` -> `func.yml`, `${{ step_dir }}` -> `${{ func_dir }}`, `${{ job.X }}` -> `${{ vars.X }}`. OCI loading introduced in Runner 18.9. Git-repo functions deprecated.

## 2. Components: layout and header

| Metric | Command / source | Result |
|---|---|---|
| Single-file `templates/x.yml` vs `templates/x/template.yml` | `ls gl-*/templates` | 21 of 23 projects single-file; only dependency-scanning (`templates/main/template.yml`) and package (`ecr-migration/`, `signing/`) use directories |
| Files with `spec:` header | `an.py` | 80 of 82 (the 2 without are gl-c-package, 0 inputs) |
| `spec:` keys used | `an.py` | only `inputs` (82/82). `spec:component` 0 files; `$[[ component.* ]]` 0 uses |
| Inputs total | `an.py` | 1260 across 80 files |
| Explicit `type:` | `an.py` | 514 (41%); 746 (59%) rely on implicit string. Types: string 190, boolean 240, array 78, number 6 |
| `default:` | `an.py` | 1225 (97%) |
| `description:` | `an.py` | 1174 (93%); 11 files have inputs but zero descriptions (e.g. gl-c-sast/templates/iac-sast.yml, gl-c-ruby) |
| `options:` | `an.py` | 80 (62 of them in opentofu) |
| `regex:` | `grep -rn "regex:" gl-*/templates` | **1 live use** (gl-c-fluxcd/templates/oci-artifact.yml:21 `^oci:\/\/.+$`). opentofu has 20+ regex lines commented out (e.g. gl-c-opentofu/templates/plan.yml:55-58) citing an upstream bug rejecting empty strings against regex (gitlab-org/gitlab#477707) |
| Naming | `an.py` | official: 754 of 897 names use underscore, 0 hyphen; tbc: 348 of 363 hyphen, 0 underscore. **Split convention** |
| `stage` input | `an.py` | 46 of 82 files |
| `job_name` / `as` input | `an.py` | job_name 17 files, `as` 19 files (42 files grep-match either) (opentofu uses `as`); used as `"$[[ inputs.job_name ]]":` job key (gl-c-go/templates/build.yml:21, gl-c-container-scanning/templates/container-scanning.yml:25) |
| `rules` as array input | `an.py` | 18 files; consumed `rules: $[[ inputs.rules ]]` (gl-c-go/templates/build.yml), default `[{when: on_success}]` with FIXME that `null` default is unsupported (gl-c-opentofu/templates/plan.yml:~105) |
| `enable_mr_pipelines` boolean | `an.py` | 4 files; selects a hidden rules job via `extends: '.secret-detection-rules:$[[ inputs.enable_mr_pipelines ]]'` (gl-c-secret-detection/templates/secret-detection.yml:53) |
| Largest | `wc -l` | opentofu 22 files, 6519 lines, 670 inputs (112 unique) |

Job-keyword counts across the 82 templates (`an.py`): `rules:` 229, `only:/except:` **0**, `needs:` 31, `extends:` 150, `!reference` 149 (almost all tbc). Hidden-job reuse via `extends` is the norm.

### Images and pinning
- Image strings are almost always assembled from inputs: `image: "$[[ inputs.image_prefix ]]/secrets:$[[ inputs.image_tag ]]$[[ inputs.image_suffix ]]"` (gl-c-secret-detection/templates/secret-detection.yml:55); tag defaults are major-only (`'7'`, `'6'`, `:8`).
- `grep -rn ":latest" gl-c-*/templates | wc -l` -> **19** (`golang:latest` in go build/format/test/full-pipeline, `ruby:latest`, aws cloud-deploy images).
- Digest pinning: no default is a digest. Only opentofu offers an opt-in `image_digest` input (default `''`, gl-c-opentofu/templates/plan.yml:54) appended to the image name (gl-c-opentofu/templates/__internal_image_base_job.yml:17).
- `$CI_TEMPLATE_REGISTRY_HOST` used as the registry-base default so self-managed mirrors work.
- opentofu keeps a `version` input that "Has to be the same as the one in the component include entry" (gl-c-opentofu/templates/plan.yml:14-16) because of a pre-GA context gap; `.gitlab/scripts/update-self-version.sh` rewrites it per release. Component context shipped GA in 18.7 ([docs](https://docs.gitlab.com/ci/components/)), yet 0 files use `$[[ component.* ]]`.

### Input interpolation footguns seen
- `dependencies: $[[ inputs.dependencies ]]` with array type (gl-c-container-scanning/templates/container-scanning.yml:46).
- Rules `if:` strings embedding `"$[[ inputs.x ]]" == "true"` (container-scanning.yml, rules section).
- tbc maps inputs onto legacy variables, e.g. `PYTHON_IMAGE: $[[ inputs.image ]]` (gl-tbc-python/templates/gitlab-ci-python.yml:379) so one template serves both `include: component` and `include: project` (gl-tbc-python/README.md:15-33).

## 3. Consumer pinning guidance in READMEs

`grep -rhoE "component: *\S+@\S+" gl-c-*/README.md gl-tbc-*/README.md | sed -E 's/.*@//' | sort | uniq -c`:
- placeholders `<VERSION>` 40, `<version>` 11; exact semver (9.1.0, 9.6.3, 5.7.0 ...) ~45; `~latest` 5; `main` 2; major-only `4` 1; **commit SHA 0** (`grep -rhE 'component:.*@[0-9a-f]{40}' gl-*/README.md | wc -l` -> 0).
- Host form: literal `gitlab.com/components/...` 24 lines vs `$CI_SERVER_FQDN/...` 81 lines. FQDN is portable to self-managed; literal breaks mirrors.
- Docs rank SHA first "preferred for security", then tag, branch, `~latest`/partial semver ([docs](https://docs.gitlab.com/ci/components/) versioning); partial versions never resolve prereleases.
- tbc bumps README version via `bumpversion.sh` per release (gl-tbc-python/bumpversion.sh).

## 4. README vs spec drift

Command: for each project, count input names (from spec) that do not occur literally in README.md.
Result: **136 of 635 unique-per-project input names (21%) absent from README.md**: container-scanning 8/8, go 19/19, dependency-scanning 28/29, opentofu 58/112, fluxcd 6/21, ruby 3/9, markdownlint 5/7; tbc projects 0-1 each (README is generated from the same source). Caveat: docs may live elsewhere (docs/ site pages) - not checked. opentofu generates README from `.gitlab/README.md.template` via `.gitlab/scripts/generate-readme.sh`.

## 5. How components are tested

`grep -c` over each repo's `.gitlab-ci.yml` (24 repos have a CI file: 19+7+step-runner minus dast and enforce-code-coverage, plus gl-c-script):
- Self-include at the commit under test: `include: component: $CI_SERVER_FQDN/$CI_PROJECT_PATH/secret-detection@$CI_COMMIT_SHA` with inputs (gl-c-secret-detection/.gitlab-ci.yml:1-4). `@$CI_COMMIT_SHA` present in 11 repos (autodevops aws code-quality container-scanning dependency-scanning go rust sast secret-detection slsa toolkit).
- Assertion job: query the pipeline jobs API with `CI_JOB_TOKEN`, `jq` count of job named `secret_detection` must equal 1 (gl-c-secret-detection/.gitlab-ci.yml:27-42). Matches docs recommendation ([docs](https://docs.gitlab.com/ci/components/) testing).
- Metadata gates: `check-description` (project description required for catalog) and `check-readme` (gl-c-secret-detection/.gitlab-ci.yml:46-65). These run only when `$CI_SERVER_HOST =~ /gitlab.com/`.
- Child pipelines: ruby and markdownlint use `trigger: include: /example_pipelines/.$PIPELINE_NAME.gitlab-ci.yml` + `strategy: depend` + `parallel: matrix` over example files (gl-c-ruby/.gitlab-ci.yml:1-10). opentofu does 10+ matrix trigger jobs over `tests/integration-tests/$PIPELINE_NAME.gitlab-ci.yml` (gl-c-opentofu/tests/integration.gitlab-ci.yml:21...).
- tbc: no self-include of the component SHA (0 of 7); CI includes shared validation templates and gitleaks/semantic-release components (gl-tbc-python/.gitlab-ci.yml:3-25); kicker validates templates.
- aws, dast, enforce-code-coverage, script (functions): no meaningful tests / stubs.

## 6. Release shape

- `release:` keyword in a tag-gated job: 15 of 24 repos with a CI file (`grep -c '^\s*release:'`). Pattern (gl-c-secret-detection/.gitlab-ci.yml:69-77): `rules: - if: $CI_COMMIT_TAG =~ /\d+/`, `image: registry.gitlab.com/gitlab-org/cli:latest` (comment at :9-13 says `release` now uses the `glab` CLI; older self-managed may need `release-cli`).
- gl-c-ruby/.gitlab-ci.yml:12-27 and markdownlint still use `registry.gitlab.com/gitlab-org/release-cli` (untagged) and build release notes from the changelog API (`/repository/changelog?version=$CI_COMMIT_TAG`).
- opentofu: `check-semantic-version` job on tags (gl-c-opentofu/.gitlab-ci.yml:157-166) plus image build matrix gating release.
- Docs: catalog release requires `release` keyword (Releases API does not qualify), semver tag, README.md, description, at least one template; max 100 components per project ([docs](https://docs.gitlab.com/ci/components/)).

## 7. Functions (step-runner, mapping from `gl-step-runner` at 2026-12-10)

- Repo: `CHANGELOG.md` latest **v0.47.0** (OCI auth via `DOCKER_AUTH_CONFIG`), v0.46.0 etc. - pre-1.0, consistent with Experiment label. CLAUDE.md/AGENTS.md exist in repo (agent-aware).
- **File and name**: `func.yml` (default filename "applied at compile time", docs/spec/func_ref/README.md "Default filename"). Two YAML documents separated by `---`: document 1 `spec:` (inputs/outputs), document 2 the definition (`exec:` or `run:`). See [create docs](https://docs.gitlab.com/ci/functions/create/).
- **Mixed naming in-repo**: `dist/steps/script/func.yml` still uses `${{step_dir}}` (deprecated alias); `integration_test/steps/secret_factory/step.yml` and `.gitlab/steps/sign_files/step.yml` still named step.yml; gl-c-script (published script step) still `step.yml`.
- **Spec fields** (schema/v1/step.json, spec.json): input/output `type` enum `string|number|boolean|struct|array` (spec.json:58-64), `default`, `sensitive`. No `options`, no `regex`, no `description` in the schema (checked: `python3 -I` over spec.json properties) - weaker than component inputs. `outputs: delegate` forwards a sub-step's outputs (docs/spec/inputs-outputs.md).
- **Definition forms** (step.json oneOf): `func:`/`step:` reference with `name`, `inputs`, `env`; `run:` list (nested composition) with `outputs`/`delegate`; `script:` step (inline builtin); `exec:` with `command` + `work_dir`; `action:` (deprecated GitHub-Actions-style, rewritten to action-runner).
- **Expressions**: `${{ }}` evaluated before each function runs; contexts `env`, `vars`, `inputs`, `steps.<name>.outputs.<out>`, `func_dir`, `work_dir`, plus `output_file`, `export_file` ([docs](https://docs.gitlab.com/ci/steps/)). `$[[ ]]` is the separate pipeline-creation-time syntax. Output of one expansion capped at 8 MiB (CHANGELOG v0.46.0).
- **Outputs/exports**: JSON lines `{"name":..,"value":..}` appended to `${{ output_file }}` / `${{ export_file }}`; exports limited to string/number/boolean ([create docs](https://docs.gitlab.com/ci/functions/create/)). Undeclared output key is an error; missing output without default is an error (docs/spec/inputs-outputs.md). Caller inputs not in spec are **silently dropped** (same file) - typo risk.
- **Reference forms** (docs/spec/func_ref/README.md "Short reference resolution order"): dynamic (`${{ }}`), local (`./`, `/`), `builtin://`, OCI `[registry/]repo[:tag] [path/file.yml]`, Git fallback `url[/-/path]@version`; full forms `git: {url, rev, dir, file}` and `oci: {registry, repository, tag, dir, file}` (step.json). OCI short form requires an explicit registry; `myorg/myrepo@v1` falls through to Git. OCI recommended, Git deprecated ([docs](https://docs.gitlab.com/ci/steps/)). OCI partial tag (`1`, `1.2`, `latest`) reads the `org.opencontainers.image.version` annotation then pulls the exact version tag (docs/spec/func_ref/oci.md).
- **Job with `run:`** ([docs](https://docs.gitlab.com/ci/steps/)):
  ```yaml
  my-job:
    variables: { FRIEND: "Sally" }
    run:
      - name: say_hi
        func: registry.gitlab.com/gitlab-org/ci-cd/runner-tools/gitlab-functions-examples/echo:1
        inputs: { message: "Hi ${{ vars.FRIEND }}!" }
  ```
  A job with `run` cannot also have `script`, `before_script`, `after_script`. Step names: alphanumeric + underscore, not starting with a digit. Job variables reach steps only as `${{ vars.* }}`, not env (CHANGELOG v0.46.0 fix: step-runner's own `release` job needed `env:` passthrough on runners that do not copy job variables).
- **Runner requirements**: step-runner binary needed only on executors without native support: manual install on Shell, SSH, Kubernetes, VirtualBox, Parallels, Custom, Instance, and on Windows for Docker executors; other executors use gitlab-runner-helper ([runner docs](https://docs.gitlab.com/runner/install/step-runner/)). Step env limited to allowlist (HOME PATH LANG TZ proxy vars...) and job vars prefixed `CI_`, `GITLAB_`, `DOCKER_` (docs/spec/ci-integration.md "OS environment allowlist"; same runner page). No minimum runner version is stated in the docs fetched, except OCI loading from Runner 18.9.
- **Publishing**: build job yields `function-image.tar`; publish step `func: builtin://function/oci/publish` with `archive` and `to_repository`; semver tags push `major`, `major.minor`, `major.minor.patch`, `latest`; release candidates push only the exact tag; existing versions are never overwritten (docs/spec/builtins/oci-publish.md:10-12, [create docs](https://docs.gitlab.com/ci/functions/create/)). The legacy builtin name is `step/oci/promote`.
- **Testing**: the docs give no testing guidance ("page doesn't cover testing"). In-repo practice: `step-runner run ./<dir> --inputs k=v` in docker (gl-c-script/.gitlab-ci.yml:test-bash/test-sh, asserts via stdout regex); e2e jobs that yq-extract a `run:` from an example `.gitlab-ci.yml`, write a test func.yml, run it, `grep -q "$EXPECT_STDOUT_1"` (gl-step-runner/.gitlab/ci/e2e-examples.gitlab-ci.yml:1-26); Go unit tests over `schema/v1/*_test.go`.
- **Local dev loop**: `step-runner run`, `serve`, `ci`, `bootstrap`, `proxy` (docs/spec/cli/*). The `ci` command is documented as a "temporary workaround" until Runner plumbs steps over gRPC (docs/spec/ci-integration.md Constraints).
- **Maturity label**: Experiment. Real-world exemplars are scarce: only gitlab-org-owned repos found (step-runner, gl-c-script, an examples repo that was not cloneable). No community "functions" catalog exists; no analogue of the CI/CD Catalog for functions was found.

## 8. Shared conventions vs split

Shared across official and tbc (candidates for rules):
1. Single-purpose template file per job group; `spec:` header with `inputs`, `---`, then body; every input has `default` (97%) and nearly all a `description` (93%).
2. `stage` input defaulting to the conventional stage (46/82); job name overridable via `job_name`/`as` (36/82).
3. Hidden `.x` jobs plus `extends`; zero `only/except`, all `rules` (229 vs 0).
4. Image coordinates as inputs (prefix, name, tag), with registry base defaulting to a variable for mirror support.
5. Self-test via `include: component: $CI_SERVER_FQDN/$CI_PROJECT_PATH/<name>@$CI_COMMIT_SHA` + API assertion job; tag-gated `release:` job with semver.
6. Consumers shown `$CI_SERVER_FQDN/<path>/<name>@<version>`.

Split:
- Input naming: underscore (official) vs hyphen (tbc).
- `type:` explicitness: official 514/897 explicit; tbc mostly implicit string.
- Test strategy: official self-include + assertion/child pipelines; tbc relies on shared validation templates and dual-mode (component + legacy `project`) support.
- Documentation: tbc README generated from source (0-1 drift); official READMEs hand-maintained (up to 100% drift).
- Rules strategy: official expose `rules` as an array input; tbc exposes variables and `!reference` hooks.
- Release image: `gitlab-org/cli:latest` vs `release-cli` untagged.

## Smells (ranked)

1. 59% of 1260 inputs have no `type:`; implicit string hides boolean/array intent (`an.py`).
2. 19 `:latest` image references, `golang:latest` default in 4 go templates; zero digest-pinned defaults.
3. README drift: 136 of 635 inputs undocumented in README (container-scanning 8/8, go 19/19).
4. `regex:` essentially unusable: 1 live use, 20+ commented out behind a GitLab bug, so input validation is left to jobs.
5. Component context (`$[[ component.version ]]`) 0 uses despite GA in 18.7; opentofu still carries a hand-synced `version` input.
6. README snippets use literal `gitlab.com` host in 24 places and `<VERSION>` placeholders in 51; 0 show SHA pinning though the docs rank SHA first.
7. Release jobs use `:latest` release images (`gitlab-org/cli:latest`) or untagged `release-cli`, and the tag regex `/\d+/` matches any digit.
8. Stub projects (dast, enforce-code-coverage) and 2024-dated aws remain in the group.
9. Functions: mixed `step.yml`/`func.yml`/`step_dir` in the official repos, no `description`/`options`/`regex` in the schema, undeclared inputs silently dropped.
10. Functions docs state no testing method and no minimum runner version.

## Patterns worth encoding

- Component with `spec:inputs` where every input has `type`, `default`, `description`, plus `options` for closed sets; `stage` and `job_name` inputs; body job key built from `"$[[ inputs.job_name ]]"`.
- Image as `prefix/name:tag` inputs, optional `image_digest` suffix, tag never `latest`.
- Self-test: `@$CI_COMMIT_SHA` include, jobs-API assertion, child-pipeline matrix over example pipelines with `strategy: depend`, description/README gates, tag-gated `release:` with semver.
- Consumers: `$CI_SERVER_FQDN`, pin to exact semver or SHA; `~latest` only knowingly; partial semver skips prereleases.
- `rules` as an overridable array input; `enable_mr_pipelines` toggle with `workflow`-safe duplicate-pipeline guard (`$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` -> never, gl-c-secret-detection/templates/secret-detection.yml:34-37).
- Generated README input table from the spec (tbc, opentofu) to eliminate drift.
- Functions: label as Experiment in any rule; OCI reference with an explicit registry and exact or major tag; `func:`/`func.yml`/`${{ func_dir }}` names, not the `step` ones; never mix `$[[ ]]` and `${{ }}`; inputs via `${{ vars.X }}`; `run:` job has no `script`.

## Sources

| URL | What | Era |
|---|---|---|
| https://docs.gitlab.com/ci/components/ | components docs, versioning, testing, release | fetched 2026-12-11 |
| https://docs.gitlab.com/ci/steps/ | GitLab Functions (ex Steps) overview | 2026-12-11 |
| https://docs.gitlab.com/ci/functions/create/ | func.yml, outputs, OCI publish | 2026-12-11 |
| https://docs.gitlab.com/runner/install/step-runner/ | step runner install, executors | 2026-12-11 |
| https://gitlab.com/gitlab-org/step-runner | repo clone, v0.47.0 | 2026-12-10 |
| https://gitlab.com/components (+sast, secret-detection, container-scanning, opentofu, go, ruby, rust, markdownlint, slsa, toolkit, fluxcd, package, aws, autodevops, dependency-scanning, code-quality, script) | official component repos | 2026-12 |
| https://gitlab.com/to-be-continuous (docker gitleaks golang maven node python terraform) | community component suite | 2026-12 |
| https://gitlab.com/api/v4/groups/components/projects | group inventory | 2026-12-11 |
