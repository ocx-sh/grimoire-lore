---
title: Self-test and CI/CD Catalog release of a GitLab component project
topic: gl-component-test-release (procedure behind the gitlab-component-author skill)
agent: gl-component-test-release (wave-1 deep-dive researcher)
model: sonnet
date_researched: 2026-12-11
sources_count: 18
scope: |
  Covers how a component project tests itself (self-include at $CI_COMMIT_SHA, job assertions, child-pipeline
  input variants), how it releases to the CI/CD Catalog (release keyword, image, tag regex, gating, changelog,
  pre-releases) and README generation. Settles scout conflicts 28 and 29.
  Does NOT cover spec:inputs design (gl-inputs-contract), consumer-side pinning, GitLab Functions, or GitHub Actions.
---

# Self-test and CI/CD Catalog release of a component project (as of 2026-12-11)

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Doc facts, fetched](#1-doc-facts-fetched-2026-12-11)
   2. [Conflict 28: the release image](#2-conflict-28-which-image-the-release-keyword-needs)
   3. [Conflict 29: depend versus mirror](#3-conflict-29-strategy-depend-versus-mirror)
   4. [What the exemplars do, and where they are weak](#4-what-the-exemplars-do-and-where-they-are-weak)
   5. [The decided self-test and release template](#5-the-decided-self-test-and-release-template)
   6. [The tag regex](#6-the-tag-regex)
   7. [README generation](#7-readme-generation)
   8. [Changelog and release notes](#8-changelog-and-release-notes)
   9. [Pre-release tags](#9-pre-release-tags)
   10. [Local experiment: gitlab-ci-local](#10-local-experiment-gitlab-ci-local)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- A component project needs a root `.gitlab-ci.yml` that includes its own component at `$CI_SERVER_FQDN/$CI_PROJECT_PATH/<name>@$CI_COMMIT_SHA`; a SHA is the highest-priority version form, so untagged commits are testable ([components docs](https://docs.gitlab.com/ci/components/)).
- Prove the component produced its job with `needs: [<component job>]`: if the job vanishes, the pipeline fails at creation and no tag can go green (measured locally, section 10).
- Add the documented jobs-API count check with `CI_JOB_TOKEN`, but compare the job name with `==`, not `contains` (the secret-detection exemplar's `contains` also matches renamed or suffixed jobs).
- Test input variants as child pipelines, one file per variant under `tests/variants/`, fanned out with `parallel:matrix` and `trigger:strategy: mirror`.
- Use `strategy: mirror`, not `depend`. GitLab says `depend` is "Not recommended"; `mirror` needs GitLab 18.2 or later. On older self-managed servers use `depend` and say so.
- Release only through a job with the `release:` keyword, never the Releases API; the Catalog does not publish from the API ([components docs](https://docs.gitlab.com/ci/components/#publish-a-new-release)).
- Release image: `registry.gitlab.com/gitlab-org/cli:vX.Y.Z` (a version tag, `v1.138.0` as of 2026-12-11), held in one variable. The `release` keyword needs `glab` v1.58.0 or later; `release-cli` is deprecated since 18.0 and removed in 20.0. Never `latest`, never untagged.
- Tag regex: the SemVer 2.0.0 grammar, anchored, no `v` prefix, stored once in a variable and used as `$CI_COMMIT_TAG =~ $SEMVER_TAG`. The exemplar `/\d+/` matches `latest2`, `v1`, `2026-12-11` (measured with RE2).
- Add a `check-tag` job that fails on a non-SemVer tag; otherwise the release job silently never appears and the tag looks green.
- The release job runs in the last stage with no `needs`, so it starts only after every job of the test stage passed. Never tag from a red or unrun pipeline.
- The skill refuses to create or push a tag unless the default-branch pipeline of that commit is green and the README gate passed.
- Generate the README input table from `spec:inputs` between markers and gate it with a `--check` job. Measured drift for hand-written READMEs: 21 percent of input names missing (gitlab-exemplars audit).
- Build release notes from the Changelog API (`GET /projects/:id/repository/changelog?version=`; job-token auth since 17.7), and let a failed call fail the job.
- Pre-releases (`1.0.0-rc.1`) are valid Catalog tags but partial versions (`1`, `1.2`, `~latest`) never resolve to them; consumers must pin the full pre-release string.
- Locally, `gitlab-ci-local` 4.78.0 resolves the self-include, runs `needs` and child pipelines, and evaluates the tag rules; it does not execute the `release:` keyword, the jobs API, the Catalog, or project metadata. Those are provable only on a GitLab instance.

## Findings

### 1. Doc facts, fetched 2026-12-11

All pages were read from the GitLab documentation source at `gitlab-org/gitlab` master (raw Markdown, saved under `scratch/gl-component-test-release/docs/`) and match the published pages at docs.gitlab.com.

**Testing** ([components docs, "Test the component"](https://docs.gitlab.com/ci/components/#test-the-component)):

> "Testing CI/CD components as part of the development workflow is strongly recommended"

The documented example includes `component: $CI_SERVER_FQDN/$CI_PROJECT_PATH/my-component@$CI_COMMIT_SHA`, an `ensure-job-added` job that calls `${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/pipelines/${CI_PIPELINE_ID}/jobs` with `JOB-TOKEN: ${CI_JOB_TOKEN}` and `jq`, and a `create-release` job on `if: $CI_COMMIT_TAG`. Docs note: "Authentication is necessary if the project is private." Sample source files for the component to act on belong in the same repository ([examples](https://docs.gitlab.com/ci/components/examples/#test-a-component)).

**Versions** ([components docs, "Component versions"](https://docs.gitlab.com/ci/components/#component-versions)): priority is commit SHA, then tag (SHA wins on a name clash), then branch, then `~latest` or a partial version. "The version referenced with a commit SHA or branch name might not be published in the CI/CD catalog, but could be used for testing." Partial versions "only work with published CI/CD catalog components".

**Publishing prerequisites** ([components docs, "Publish a new release"](https://docs.gitlab.com/ci/components/#publish-a-new-release)): Maintainer or Owner role; project set as catalog project; project description; `README.md` in the root "for the commit SHA of the tag being released"; at least one component in `templates/` at that SHA; and "You must use the `release` keyword in a CI/CD job to create the release, not the Releases API." Setting the project as a catalog project needs the Owner role (Settings > General > Visibility, project features, permissions > "CI/CD Catalog project" toggle); "The project only becomes findable in the catalog after you publish a new release." Automation: the `catalogResourcesCreate` GraphQL mutation ([issue 463043](https://gitlab.com/gitlab-org/gitlab/-/issues/463043) proposes REST). Tags "must use semantic versioning"; `1.0.0`, `2.3.4` and `1.0.0-alpha` are the listed valid examples.

**Unpublishing**: turning the toggle off "destroys the metadata about the component project and its versions published in the catalog. The project and its repository still exist"; to republish, publish a new release.

**Official development guide** ([development/cicd/components](https://docs.gitlab.com/development/cicd/components/)): the project "must have a `.gitlab-ci.yml` file that validates all the components in the project correctly" and "contains a `release` job to publish newly released tags to the catalog". Release procedure: "Ensure all tests pass on the `main` branch", tag with SemVer, "Expect a pipeline for the tag to run and create a release automatically", confirm the version is in the Catalog, then manually test it from the Catalog. Breaking-change list for a major bump includes adding required inputs, tightening validation, adding YAML nodes consumers may override, and requiring newer runners.

**The `release` keyword** ([CI/CD YAML reference](https://docs.gitlab.com/ci/yaml/#release)): "The release job must have access to the `glab` CLI, which must be in the `$PATH`." Docker executor: "you can use this image from the GitLab container registry: `registry.gitlab.com/gitlab-org/cli:latest`". Shell executor: install `glab`. The job must have `script` ("Release jobs must include the `script` keyword", placeholder `echo "release job"` allowed). "The `release` section executes after the `script` keyword and before the `after_script`." "A release is created only if the job's main script succeeds." "If the release already exists, it is not updated and the job with the `release` keyword fails." Auth defaults to `CI_JOB_TOKEN`; `GITLAB_TOKEN`, `GITLAB_ACCESS_TOKEN` or `OAUTH_TOKEN`, when defined, win and can cause a 401 if under-scoped. `release:description` may be a path relative to `$CI_PROJECT_DIR` (no spaces); `release:tag_name` creates the tag if absent.

**glab version floor** ([Releases docs, troubleshooting](https://docs.gitlab.com/user/project/releases/#gitlab-cli-version-requirement)): "You must use GitLab CLI tool `v1.58.0` or higher"; error text `Error: glab command not found. Please install glab v1.58.0 or higher.`; the `release-cli:v0.24.0` image "contains `glab` `v1.58.0`".

**release-cli end of life** ([release-cli page](https://docs.gitlab.com/user/project/releases/release_cli/)): "deprecated in GitLab 18.0 and is planned for removal in 20.0"; page source carries `remove_date: '2027-08-18'`. WebFetch of the rendered page adds: introduced in 18.0 behind `ci_glab_for_release` (on by default), generally available in 18.4; with `release-cli` commands in `script`, use `glab release create` and set `GLAB_ENABLE_CI_AUTOLOGIN: "true"` (job token) or `GITLAB_TOKEN` (access token with `api` scope; "Don't set it to `$CI_JOB_TOKEN`", it returns 404).

**Downstream pipelines** ([downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/), [trigger:strategy](https://docs.gitlab.com/ci/yaml/#triggerstrategy)): see section 3.

### 2. Conflict 28: which image the `release:` keyword needs

Both exemplar forms are present in the fleet of exemplars (ground truth cloned 2026-12-11):

| Project | Line | Image |
|---|---|---|
| gl-c-secret-detection (9a58299, 2026-11-26) | `.gitlab-ci.yml:13` | `registry.gitlab.com/gitlab-org/cli:latest` in variable `RELEASE_IMAGE`; comment `:9-12` offers `registry.gitlab.com/gitlab-org/release-cli:latest` for older self-managed |
| gl-c-ruby (4f6db2f, 2026-10-12) | `.gitlab-ci.yml:14` | `registry.gitlab.com/gitlab-org/release-cli` (untagged) |
| gl-c-markdownlint (989985c, 2026-11-10) | `.gitlab-ci.yml:17` | `registry.gitlab.com/gitlab-org/release-cli` (untagged) |

Verdict: the keyword requires `glab` in `$PATH` (YAML reference above), so the current image is `registry.gitlab.com/gitlab-org/cli`. `release-cli` is deprecated (18.0) and removed in 20.0, but its `v0.24.0` image still bundles glab 1.58.0, the exact minimum.

Pinning evidence, measured with the registry API (`curl https://registry.gitlab.com/v2/gitlab-org/cli/tags/list` with an anonymous pull token, [registry](https://registry.gitlab.com/v2/gitlab-org/cli/tags/list)):

```text
443 tags; semver tags v1.100.0 .. v1.138.0; non-version tags: latest, 3.3.3-amd64
latest      -> sha256:c44c8cc7247e1a42709bb913465a874e884cf576165539fb6eae0eaecd75309a
v1.138.0    -> sha256:c44c8cc7247e1a42709bb913465a874e884cf576165539fb6eae0eaecd75309a   (same manifest list)
```

`glab` v1.138.0 was released 2026-12-09 ([releases API](https://gitlab.com/api/v4/projects/gitlab-org%2Fcli/releases)). `release-cli` v0.24.0 is its last release, 2025-06-02 ([releases API](https://gitlab.com/api/v4/projects/gitlab-org%2Frelease-cli/releases)). Image contents, via `docker run`: the cli image is Alpine with `/bin/sh`, `jq`, `git`, `glab` 1.138.0, no `curl`, `Entrypoint []`, `Cmd [glab]`; the release-cli v0.24.0 image carries `release-cli` 0.24.0 and `glab` 1.58.0.

Decision:

```yaml
variables:
  RELEASE_IMAGE: registry.gitlab.com/gitlab-org/cli:v1.138.0   # one place, Renovate-bumpable
```

- Pin to an exact `vX.Y.Z` tag (the registry publishes them, so `latest` is never needed). The docs example uses `latest`; that is documentation convenience, not a pinning policy. A digest suffix (`@sha256:...`) is stricter and optional.
- Never pin below `v1.58.0`.
- GitLab servers older than 18.0 still ran `release-cli` for the keyword. Whether the cli image works there is UNVERIFIED (no old instance available). For such servers use `registry.gitlab.com/gitlab-org/release-cli:v0.24.0`, which holds both binaries, and state the server version in the project README.
- `RELEASE_IMAGE` is a regular job variable, so consumers of the exemplar pattern can override it for a mirror (`$CI_REGISTRY`-hosted copy).

### 3. Conflict 29: `strategy: depend` versus `mirror`

Fetched text ([trigger:strategy](https://docs.gitlab.com/ci/yaml/#triggerstrategy)): "`mirror` option introduced in GitLab 18.2"; "`mirror`: Mirrors the status of the downstream pipeline exactly. `depend`: Not recommended, use `mirror` instead. The trigger job status shows failed, success, or running, depending on the downstream pipeline status." Differences listed for `depend`: shows running if the downstream waits on manual jobs, and shows **success** when a downstream job failed with `allow_failure: true`. The downstream page says: "`strategy: depend` is not recommended, because the trigger job status does not always match the status of the downstream pipeline" ([downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/#mirror-the-status-of-a-downstream-pipeline-in-the-trigger-job)). Without any `strategy`, the trigger job is "marked as success as soon as the downstream pipeline is created", so a self-test without `strategy` can never go red. Both values keep MR report widgets working; without either "the parent pipeline completes before child pipelines finish".

Exemplar census, `grep -c "strategy:" ` per repo (2026-12-11):

| Project | strategy | Evidence |
|---|---|---|
| gl-c-ruby | `depend` | `.gitlab-ci.yml:4` |
| gl-c-markdownlint | `depend` | `.gitlab-ci.yml:4` |
| gl-c-opentofu | `mirror`, 18 trigger jobs | `tests/integration.gitlab-ci.yml:22,49,72,...` |

Correction to the grounding audit: it lists opentofu among `depend` users; the clone shows `mirror` only (`grep -rn "strategy:" gl-c-opentofu/.gitlab-ci.yml gl-c-opentofu/tests/*.yml`). The official project with the largest test matrix has already moved to `mirror`; the two `depend` users are the older, smaller ones.

Decision: `strategy: mirror` for every self-test child pipeline. Fall back to `depend` only on a GitLab server older than 18.2, and record why in a comment; never omit the strategy. UNVERIFIED: behaviour of `mirror` on a pipeline with a blocking manual job beyond what the page states (not exercised; needs an instance).

### 4. What the exemplars do, and where they are weak

`gl-c-secret-detection/.gitlab-ci.yml:1-77` (read in full):

- Lines 1-4: self-include at `@$CI_COMMIT_SHA`. Good.
- Lines 27-42: `ensure-job-added` counts jobs with `contains("secret_detection")` and compares to 1. `contains` matches any job whose name includes the substring, so `secret_detection_old` plus the real job makes the count 2 (red for the wrong reason) and a renamed job `x_secret_detection` passes (green for the wrong reason). Use `.name == "..."`.
- Lines 38-42 and 59: gates run only when `$CI_SERVER_HOST =~ /gitlab.com/`; a mirror on another host gets no assertion. Acceptable for the official project; a general skill should not host-gate.
- Lines 46-57: the description check calls the project API without a token. On a private project this returns 401/404 and `jq '.description'` prints `null`, so the check fails for the wrong reason; send `JOB-TOKEN`.
- Line 64: `check-readme` uses the cli image just for `ls`; any image works.
- Lines 69-77: release rule `$CI_COMMIT_TAG =~ /\d+/`, unanchored; stage `release`; no `needs`. A tag `nightly1` triggers a release attempt; a tag `latest` skips it silently.

`gl-c-ruby/.gitlab-ci.yml:1-27`: matrix trigger over `example_pipelines/.all-jobs.gitlab-ci.yml`, `.matrix`, `.some-jobs` (each is `include: component: $CI_SERVER_FQDN/$CI_PROJECT_PATH/all-jobs@$CI_COMMIT_SHA` plus inputs), `strategy: depend`; release builds notes from `GET .../repository/changelog?version=$CI_COMMIT_TAG` with an unauthenticated `curl` and the untagged `release-cli` image; the release job is `rules: if: $CI_COMMIT_TAG` with no SemVer check and no `needs`.

`gl-c-opentofu` (62da55c, 2026-12-11): `check-semantic-version` in `.pre` on any tag (`.gitlab-ci.yml:157-166`) running `.gitlab/scripts/check-semantic-version.sh`, which pipes the tag through perl with the full semver.org regex including build metadata; `check-readme` runs `make docs` then `git diff --exit-code` (`.gitlab-ci.yml:283-300`); the release job uses `release:description: './release-notes.md'` generated by a script, and `release:dry-run` on non-tags (`.gitlab-ci.yml:567-591`). This is the only exemplar that fails loudly on a bad tag and gates README drift.

to-be-continuous `gl-tbc-python/bumpversion.sh:1-40` (575e729, 2026-12-04): rewrites `component: ...@$curVer` and `ref:` in README.md at release time with `sed`, so snippets track the version. Complements generation but does not test the component itself (the audit measured 0 of 7 tbc projects self-include at the SHA).

### 5. The decided self-test template

The full, tested project is in `scratch/gl-component-test-release/project/` (files: `.gitlab-ci.yml`, `templates/greet.yml`, `tests/variants/{default,strict}.gitlab-ci.yml`, `.gitlab/scripts/gen-readme-inputs.py`, `README.md`, `LICENSE.md`). The pipeline:

```yaml
include:
  - component: $CI_SERVER_FQDN/$CI_PROJECT_PATH/greet@$CI_COMMIT_SHA
    inputs:
      job_name: greet-default

stages: [.pre, test, release]

variables:
  SEMVER_TAG: '/^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(-((0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(\.(0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?$/'
  RELEASE_IMAGE: registry.gitlab.com/gitlab-org/cli:v1.138.0
  README_IMAGE: python:3.13.1-alpine3.21

workflow:
  rules:
    - if: $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS && $CI_PIPELINE_SOURCE == "push"
      when: never
    - when: always

check-tag:                     # fails a non-SemVer tag loudly
  stage: .pre
  image: alpine:3.22
  rules:
    - if: $CI_COMMIT_TAG && $CI_COMMIT_TAG !~ $SEMVER_TAG
  script:
    - echo "tag '$CI_COMMIT_TAG' is not SemVer (X.Y.Z or X.Y.Z-pre.N, no v prefix)" >&2
    - exit 1

assert-job-added:              # existence test 1: pipeline creation fails if the job disappears
  stage: test
  image: alpine:3.22
  needs: [greet-default]
  script: [echo "component job greet-default is in the pipeline and passed"]

assert-job-count:              # existence test 2: exactly one job of that exact name
  stage: test
  image: alpine:3.22
  needs: []
  before_script: [apk add --no-cache curl jq]
  script:
    - |
      route="$CI_API_V4_URL/projects/$CI_PROJECT_ID/pipelines/$CI_PIPELINE_ID/jobs?per_page=100"
      count=$(curl --silent --fail --header "JOB-TOKEN: $CI_JOB_TOKEN" "$route" | jq '[.[] | select(.name == "greet-default")] | length')
      test "$count" = "1" || { echo "expected 1 job greet-default, found $count" >&2; exit 1; }

variants:                      # one child pipeline per input variant
  stage: test
  needs: []
  trigger:
    include: tests/variants/$VARIANT.gitlab-ci.yml
    strategy: mirror
  parallel:
    matrix:
      - VARIANT: [default, strict]

check-metadata: { ... README.md, a template under templates/, non-empty project description via JOB-TOKEN ... }
check-readme:   { ... python3 .gitlab/scripts/gen-readme-inputs.py --check ... }

release:
  stage: release
  image: $RELEASE_IMAGE
  rules:
    - if: $CI_COMMIT_TAG =~ $SEMVER_TAG
  variables:
    GLAB_ENABLE_CI_AUTOLOGIN: "true"
  script:
    - glab api "projects/$CI_PROJECT_ID/repository/changelog?version=$CI_COMMIT_TAG" > changelog.json
    - jq -r '.notes' changelog.json > RELEASE_NOTES.md
    - test -s RELEASE_NOTES.md || echo "Release $CI_COMMIT_TAG" > RELEASE_NOTES.md
  release:
    tag_name: $CI_COMMIT_TAG
    description: ./RELEASE_NOTES.md
```

Design points, each tied to a measured or documented fact:

- `needs: [greet-default]` references a job that exists only if the component expanded. Experiment (`out/neg-renamed-job.out`): after renaming the component's job key, `gitlab-ci-local --list` stops with `needs: [greet-default] for assert-job-added could not be found`. GitLab rejects such a pipeline at creation, so no jobs run and the tag has no green pipeline. UNVERIFIED on a live instance whether the failed pipeline is shown as "failed" or as a creation error with no pipeline; either way the release job cannot run.
- The API assertion adds what `needs` cannot: no duplicate or double-expanded jobs. It runs only on an instance (section 10).
- The release job has no `needs` on purpose. With `needs: [a, b]` listing a job missing from the tag pipeline, creation fails; with `needs` omitted it follows stage order, and every job in the `test` stage must succeed first ([stage semantics in the YAML reference](https://docs.gitlab.com/ci/yaml/#stage)). All `test` jobs carry no `rules`, so none can be skipped on a tag. A reviewer adding `rules:` or `allow_failure: true` to a test job breaks this; rule 8 forbids it.
- `workflow:rules` suppresses the duplicate branch pipeline when a merge request is open, as secret-detection does (`.gitlab-ci.yml:17`), so a tag pipeline is the only pipeline for a tag.
- Child pipelines run the component at the same `$CI_COMMIT_SHA` as the parent (`tests/variants/*.yml` repeat the include), exactly like gl-c-ruby's `example_pipelines`. `trigger:include:component` with `inputs` also exists ([trigger:include:component](https://docs.gitlab.com/ci/yaml/#triggerincludecomponent), 16.3+, inputs as in the example) but whether `$CI_COMMIT_SHA` expands inside it is UNVERIFIED; the file form is the proven one.
- Behaviour tests need sample inputs in the repo ([examples](https://docs.gitlab.com/ci/components/examples/#test-a-component)): the component's job must run against files under `tests/` or `example_project/`, not only appear.
- Private projects: the jobs API and project API calls need `JOB-TOKEN`; the exemplar's description check lacks it.

### 6. The tag regex

Rule candidates, measured with Google RE2 (`google-re2 1.1.20261208`, the syntax GitLab documents for `=~`, [rules](https://docs.gitlab.com/ci/jobs/job_rules/#compare-a-variable-to-a-regular-expression)); script `scratch/gl-component-test-release/semver_test.py`, output `semver_test.out`:

```text
tag                         decided regex   exemplar /\d+/
1.0.0                       match           match
1.0.0-rc.1                  match           match
1.0.0+build.5               no match        match
v1.0.0                      no match        match
1.0                         no match        match
01.0.0                      no match        match
latest                      no match        no match   (silently no release)
nightly1, main2, release-2  no match        match      (release attempted)
2026-12-11                  no match        match
```

The regex is the semver.org grammar as vendored in `gl-c-opentofu/.gitlab/scripts/check-semantic-version.sh` (the semver.org page itself was not fetched; UNVERIFIED against the original), with the optional `+build` suffix removed and non-capturing groups turned into plain groups. GitLab's own docs list "`1.0.0`, `2.3.4`, and `1.0.0-alpha`" as valid and say the tag "must use semantic versioning". Reasons for the choices:

- Anchor with `^` and `$`: the docs say unanchored patterns match substrings (`/issue/` matches `severe-issues`) ([rules](https://docs.gitlab.com/ci/jobs/job_rules/#compare-a-variable-to-a-regular-expression)).
- No `v` prefix: the Catalog doc examples and partial versions (`1`, `1.2`) are written without one, and every consumer reference is `@1.2.3`. Whether the Catalog accepts `v1.0.0` is UNVERIFIED (not stated in the docs); a `v` tag is not SemVer 2.0.0.
- No build metadata: `+` in a ref name and its Catalog ordering are undocumented; UNVERIFIED, so excluded.
- Store the pattern in a variable and use `$CI_COMMIT_TAG =~ $SEMVER_TAG`: "Variables on the right side of `=~` and `!~` expressions are evaluated as regular expressions. The regular expression must be enclosed in forward slashes" and "Variables in a regular expression are not expanded" ([rules](https://docs.gitlab.com/ci/jobs/job_rules/#store-a-regular-expression-in-a-variable)). One definition, two uses (release and `check-tag`).
- Never write the right side without slashes: "the comparison checks if the left side is a substring of the right side" ([rules, troubleshooting](https://docs.gitlab.com/ci/jobs/job_rules/#unexpected-behavior-from-regular-expression-matching-with-)).

Local confirmation: `gitlab-ci-local --list --variable CI_COMMIT_TAG=<tag>` (`out/list-tags.out`) shows `release` for `1.0.0` and `1.0.0-rc.1`, and `check-tag` (no `release`) for `v1.0.0` and `latest`.

### 7. README generation

Facts: the documentation disagrees with itself. The components page says "Do not duplicate input documentation in the `README`. Inputs appear automatically on the component page. Instead, link to the published component." ([components docs](https://docs.gitlab.com/ci/components/#write-a-clear-readmemd)); the official-components guide requires an **Inputs** table "showing the input names, types, default values (if any) and descriptions" ([dev guide](https://docs.gitlab.com/development/cicd/components/#best-practices-for-official-components)). The measured outcome of hand-writing: 136 of 635 input names (21 percent) absent from official READMEs, 100 percent in container-scanning and go (gitlab-exemplars audit, section 4); generated READMEs drift 0 to 1 (tbc, opentofu).

Decision: the README carries a generated input table between `<!-- inputs:NAME -->` and `<!-- /inputs -->` markers; `spec:inputs:description` is the single source; a CI job fails when the committed table differs. Reasons: a table helps readers on instances without Catalog pages and in merge requests, and the generated form removes the maintenance cost the docs warn about. Where a team prefers the documented stance, replace the table by a link and delete the check; hand-written tables are forbidden either way.

The generator is 25 lines (`project/.gitlab/scripts/gen-readme-inputs.py`): PyYAML `safe_load_all`, first document only, escapes `|`, prints booleans lowercase (a first draft printed Python's `False`; found by running it, now fixed). Run locally and on the instance image `python:3.13.1-alpine3.21` with `pyyaml==6.0.2`. Negative test: editing one `description:` made `check-readme` fail with `README.md inputs table is stale` (`out/neg-stale-readme.out`). Alternative used by opentofu: `.gitlab/README.md.template` rendered by `make docs`, then `git diff --exit-code` (`.gitlab-ci.yml:283-300`); choose it when the README holds more generated content than inputs.

### 8. Changelog and release notes

Fetched ([repository API](https://docs.gitlab.com/api/repositories/#generate-changelog-data)): `GET /projects/:id/repository/changelog` requires `version` ("Format must follow semantic versioning"), reads commits carrying the `Changelog` trailer by default (`trailer`), uses `.gitlab/changelog_config.yml` by default (`config_file`; `config_file_ref` since 18.2), returns `notes` as Markdown, does not commit anything; "authentication through CI/CD job token" since 17.7; a `.txt` plain-text variant since 19.1. Because `version` must be SemVer, the same tag regex protects this call; gl-c-ruby passes the raw tag, so a `v`-prefixed tag leaves it to the server's parser.

Decision: in the release job write the response to a file first (`glab api ... > changelog.json`, then `jq -r '.notes'`), not `curl | jq`: a pipe returns `jq`'s exit code and hides a failed request, which the exemplars' `curl --silent` also does (no `--fail`). The cli image has `glab` and `jq` but no `curl`; `glab api` uses the job token when `GLAB_ENABLE_CI_AUTOLOGIN` is `true`. Locally `glab api` on the pinned image reached gitlab.com and answered `404 Project Not Found` for the fake project id (`out/run-release.out`), proving the binary and command form run; the authenticated call is UNVERIFIED without an instance. The release description is a file path ("The path to a file that contains the description", relative to the project directory, no spaces).

Commit-trailer discipline for notes (`Changelog: added|fixed|changed`) is a project convention, not a requirement; with no trailers `notes` holds only a version header, so the fallback line keeps `RELEASE_NOTES.md` non-empty. A retry after a failed first release attempt fails on purpose: "If the release already exists, it is not updated and the job with the `release` keyword fails"; delete the release (not the tag) in the UI and re-run the job.

### 9. Pre-release tags and partial-version consumers

Fetched ([versions](https://docs.gitlab.com/ci/components/#component-versions)): "`~latest` does not include pre-releases, for example `1.0.1-rc`, which are not considered production-ready." and "Pre-release versions are never fetched when using partial version selection. To fetch a pre-release version, specify the full version, for example `1.0.1-rc`." Worked example in the docs: with `1.0.0 ... 2.1.0` published, `1` selects `1.2.0`, `1.1` selects `1.1.1`, `~latest` selects `2.1.0`. Consequences:

- Publish `X.Y.Z-rc.N` to let early adopters test; no partial-version consumer receives it. The regex above accepts it, so it follows the same gated release path.
- A major release `2.0.0` does not reach consumers on `@1`; the dev guide lists what counts as breaking (new required input, stricter `regex`, new YAML nodes, newer runner requirement, higher tier).
- Release the stable tag from the same commit only if it is the same tested SHA; otherwise tag again after a new green pipeline.

### 10. Local experiment: gitlab-ci-local

Tools (all recorded): `gitlab-ci-local` 4.78.0 (`npm install --prefix ~/.cache/research-lang/ci-tools/glc gitlab-ci-local`), `check-jsonschema` 0.40.0 (`pip --target ~/.cache/research-lang/ci-tools/py-cjs`, built-in schema `vendor.gitlab-ci`), `google-re2` 1.1.20261208, docker with `alpine:3.22`, `python:3.13.1-alpine3.21`, `registry.gitlab.com/gitlab-org/cli:v1.138.0` (glab 1.138.0), `registry.gitlab.com/gitlab-org/release-cli:v0.24.0`. The experiment ran in a throwaway git repo (`git remote` = `git@gitlab.com:acme/greet-components.git`) outside the research worktree; the project files were copied to `scratch/gl-component-test-release/project/` and outputs to `scratch/gl-component-test-release/out/`.

| Step | Command | Observed | What it proves |
|---|---|---|---|
| Expand pipeline | `gitlab-ci-local --list` | Lists `greet-default`, `assert-job-added` (needs `[greet-default]`), `assert-job-count`, `variants: [default]`, `variants: [strict]`, `check-metadata`, `check-readme` (`out/list-tags.out`) | `include: component: $CI_SERVER_FQDN/$CI_PROJECT_PATH/greet@$CI_COMMIT_SHA` resolves from the working tree; `parallel:matrix` on a trigger job expands |
| Run component | `gitlab-ci-local greet-default` | `hello from greet-default`, PASS (`out/run-greet-default.out`) | the spec inputs interpolate (`$[[ inputs.* ]]`) |
| Needs assertion | `gitlab-ci-local --needs assert-job-added` | `greet-default` PASS, `assert-job-added` PASS | the existence test |
| Child pipeline | `gitlab-ci-local "variants: [strict]"` | child job `greet-strict` prints `hi from greet-strict`; both PASS (`out/run-variants.out`) | trigger with `include:` file and the component at the SHA with typed inputs (`strict: true`) works |
| README gate | `gitlab-ci-local check-readme` | PASS; with an edited `description:` FAIL `README.md inputs table is stale` | the gate catches drift |
| Tag rules | `--list --variable CI_COMMIT_TAG=1.0.0 / 1.0.0-rc.1 / v1.0.0 / latest` | `release` for the first two; `check-tag` and no `release` for the last two | the `=~ $SEMVER_TAG` variable form evaluates as designed |
| Rename the job | edit `templates/greet.yml`, `--list` | `needs: [greet-default] for assert-job-added could not be found` | breakage is caught at creation |
| Jobs API | `gitlab-ci-local assert-job-count` | `curl` exit 22 (no GitLab API) FAIL | instance only |
| Release | `--variable CI_COMMIT_TAG=1.0.0 release` | the script step runs in the pinned cli image; `glab api` returns 404 (no such project) | the keyword-block is not exercised |
| Release with a passing script | replace the `glab api` line by `echo` | PASS, with no release output | gitlab-ci-local ignores the `release:` keyword |
| Lint | `check-jsonschema --builtin-schema vendor.gitlab-ci` on `.gitlab-ci.yml`, both variant files and the body of the template | `ok -- validation done` (`out/check-jsonschema.out`) | schema-valid; the multi-document `templates/greet.yml` is rejected by the tool (`ComposerError: expected a single document in the stream`), so lint the part after `---` separately (`out/greet.body.json`); the `spec:` header is not covered by this schema |

Provable only on a GitLab instance: that the `release:` keyword creates a release and publishes to the Catalog; Catalog metadata checks (description, README at the tag SHA, Owner toggle); `CI_JOB_TOKEN` access to the jobs API, project API and Changelog API; `strategy: mirror` status propagation; protected-tag and role requirements; duplicate-pipeline suppression by `workflow:rules`; behaviour of a failing `needs` reference at pipeline creation (error shown to the user).

## Normative guidance candidates

1. **A component project has a root `.gitlab-ci.yml` that includes each of its components at `@$CI_COMMIT_SHA`.** Rationale: the SHA is the highest-priority version, so the exact commit under test is what a consumer will get. Verify: `git ls-files -z .gitlab-ci.yml | xargs -0 -r grep -E 'component: *\$CI_SERVER_FQDN/\$CI_PROJECT_PATH/[a-z0-9._-]+@\$CI_COMMIT_SHA'` returns one line per file under `templates/`.
2. **Never include the project's own component by tag or branch in its own pipeline.** Rationale: a tag does not exist before release; a branch tests a moving target. Verify: `git ls-files -z .gitlab-ci.yml tests | xargs -0 -r grep -E 'component: *\$CI_SERVER_FQDN/\$CI_PROJECT_PATH/[^@]+@([0-9]|~|main)'` finds nothing.
3. **Assert each component's job with `needs: [<job>]` and also count it through the jobs API using `==` on the job name.** Rationale: `needs` fails pipeline creation if the job vanishes; `==` avoids the exemplar's `contains` false positives. Verify: `git ls-files -z .gitlab-ci.yml | xargs -0 -r grep -E 'JOB-TOKEN' ` finds the API call, and the same file has no `contains(` (`grep -E 'contains\('` finds nothing).
4. **Every API call in a test job sends `--header "JOB-TOKEN: $CI_JOB_TOKEN"` and uses `curl --fail`.** Rationale: private projects need the token; without `--fail` an HTTP error becomes `null` and a wrong verdict. Verify: `git ls-files -z .gitlab-ci.yml | xargs -0 -r grep -E 'curl ' ` shows each line also carrying `JOB-TOKEN` and `--fail`.
5. **Test input variants as child pipelines, one file per variant, with `parallel:matrix` over the file name.** Rationale: one pipeline cannot include the same component twice with conflicting inputs and the same job name; child pipelines isolate them. Verify: `git ls-files -z tests | xargs -0 -r grep -l 'component:'` lists the variant files and `.gitlab-ci.yml` contains `trigger:` with `include: tests/`.
6. **Every trigger job in a self-test sets `strategy: mirror`; `depend` only with a comment naming a server older than 18.2; never no strategy.** Rationale: the default marks the trigger job green when the child is merely created; `depend` is "Not recommended". Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -E -A6 '^[[:space:]]+trigger:'` shows `strategy: mirror` in each block; `grep -E 'strategy: *depend'` finds nothing or a commented line.
7. **Sample inputs live in the repository and the component job runs on them.** Rationale: a job that merely exists proves nothing about behaviour. Verify (reading heuristic): each component has a `tests/` or `example_*` path referenced by a variant file or job.
8. **No job in the `test` stage or earlier has `rules:`, `allow_failure: true` or `when: manual` unless it is on the documented skip list.** Rationale: the release job relies on stage order, and a skipped or tolerated job lets a tag go out untested. Verify: `git ls-files -z .gitlab-ci.yml | xargs -0 -r grep -E 'allow_failure: *true|when: *manual'` finds nothing; review each `rules:` in a test job.
9. **The release job is the only job with `release:`; it sets `tag_name: $CI_COMMIT_TAG`, has `script`, and never calls the Releases API.** Rationale: the Catalog publishes only from the keyword. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -E 'api/v4/projects/[^ ]*/releases|glab release create'` finds nothing; `grep -E '^[[:space:]]+release:'` finds exactly one.
10. **The release image is `registry.gitlab.com/gitlab-org/cli:vX.Y.Z` held in one `RELEASE_IMAGE` variable; never `latest`, never untagged, never `release-cli` unless the server is older than 18.0 (then `release-cli:v0.24.0`).** Rationale: the keyword needs glab 1.58.0 or later; unpinned release images change under the tag job. Verify: `git ls-files -z .gitlab-ci.yml | xargs -0 -r grep -E 'gitlab-org/(cli|release-cli)'` shows `cli:v[0-9]+\.[0-9]+\.[0-9]+` and no `:latest` or bare name.
11. **Bump the pinned release image with the project's dependency bot, and re-run the release dry run before merging the bump.** Rationale: glab ships a release every few days (v1.137.0 and v1.138.0 on 2026-12-09). Verify: a Renovate or Dependabot config names the image, or the README states the manual bump cadence.
12. **The tag pattern is the SemVer grammar, anchored, no `v` prefix, stored in `SEMVER_TAG` as `/.../` and used as `$CI_COMMIT_TAG =~ $SEMVER_TAG`.** Rationale: `/\d+/` matches `nightly1` and `v1`; a bare string on the right is a substring test. Verify: `git ls-files -z .gitlab-ci.yml | xargs -0 -r grep -E 'CI_COMMIT_TAG *=~'` shows only `\$SEMVER_TAG` or a regex starting with `/\^`; `grep -E 'CI_COMMIT_TAG *=~ */\\d\+/'` finds nothing.
13. **A `check-tag` job in `.pre` fails any tag not matching `SEMVER_TAG`.** Rationale: otherwise the release job silently never appears and the tag looks green. Verify: `grep -E 'CI_COMMIT_TAG *!~ *\$SEMVER_TAG' .gitlab-ci.yml` matches.
14. **The release job uses `rules: if: $CI_COMMIT_TAG =~ $SEMVER_TAG`, sits in a stage after all test jobs, and has no `needs` that can be absent from a tag pipeline.** Rationale: a `needs` on a job that does not exist fails pipeline creation; stage order gives the same gate. Verify: `grep -E -A12 '^release:' .gitlab-ci.yml` shows `stage: release` and no `needs:`; `grep -E '^stages:'` lists `release` last.
15. **Refusal: the skill never creates, pushes or suggests a tag unless the commit's pipeline is green and `check-readme`, `check-metadata`, `assert-job-added` and the variants all passed on that SHA.** Rationale: the release is the Catalog publication, and `release` fails (and cannot be replayed) if the release exists. Verify: before tagging run `glab ci status --branch <default-branch>` (or read the MR pipeline) and record the green SHA; tag that SHA only; a reviewer checks the tag commit equals the green SHA with `git rev-parse <tag>^{commit}`.
16. **Never create the release with the Releases API or `glab release create` in `script` for a Catalog project.** Rationale: docs: "not the Releases API". Verify: same grep as rule 9.
17. **Project metadata gates exist: README.md at the tag SHA, at least one `templates/*.yml` or `templates/*/template.yml`, and a non-empty project description.** Rationale: all three are Catalog prerequisites and fail late. Verify: `grep -E 'check-metadata|README.md' .gitlab-ci.yml` plus `git ls-files -z templates | xargs -0 -r grep -l 'spec:'`.
18. **The README input table is generated from `spec:inputs` and a `--check` job fails on any diff; hand-written input tables are forbidden.** Rationale: 21 percent of input names were missing from hand-maintained READMEs; generated ones drifted 0 to 1. Verify: `git ls-files -z README.md | xargs -0 -r grep -E '<!-- inputs:[a-z0-9_-]+ -->'` per component; `git ls-files -z .gitlab-ci.yml | xargs -0 -r grep -E 'gen-readme-inputs.py --check|git diff --exit-code'` matches.
19. **README snippets show `$CI_SERVER_FQDN/<path>/<name>@<version>` with a full released version, never `@latest` or `@~latest`.** Rationale: GitLab says to discourage `latest` in READMEs. Verify: `git ls-files -z README.md | xargs -0 -r grep -E 'component:.*@(~?latest|main)'` finds nothing.
20. **Release notes come from `GET /projects/:id/repository/changelog?version=$CI_COMMIT_TAG` written to a file before parsing, and the job fails when the call fails.** Rationale: a pipe or `curl --silent` hides errors; the endpoint needs 17.7 for job-token auth. Verify: `grep -E 'changelog\?version=' .gitlab-ci.yml` is followed by a redirect to a file, not `| jq`; no `--silent` without `--fail`.
21. **Pre-release tags (`X.Y.Z-rc.N`) are published through the same pipeline; the README tells early adopters to pin the full string.** Rationale: partial versions and `~latest` never resolve to pre-releases. Verify: README contains `@1.0.0-rc` style example only in a pre-release section; `grep -E 'SEMVER_TAG.*-\(\('` shows the regex accepts a pre-release part.
22. **State the minimum GitLab version in the README (18.2 for `mirror`, 17.7 for job-token changelog, 18.0 for glab-based release) when the project is for self-managed users.** Rationale: the pattern depends on three version gates. Verify: README mentions a minimum version, or the project is gitlab.com only.
23. **Lint the pipeline files with `check-jsonschema --builtin-schema vendor.gitlab-ci` (split multi-document templates at `---` and lint the body) and run `gitlab-ci-local --list` before pushing.** Rationale: both ran without an instance and caught the rename failure and tag-rule behaviour. Verify: a `task`/`make` target or CI job named `lint` runs both commands.
24. **List in the project README or skill output what could not be tested locally** (release keyword, Catalog, jobs API, `mirror` propagation). Rationale: local green is not a release proof. Verify: reading heuristic on the PR description.
25. **Protect release tags and keep the default branch protected with merge-request-only changes.** Rationale: the maintainer guidance asks for protected release branches and reviewed changes ([security best practices](https://docs.gitlab.com/ci/components/#cicd-component-security-best-practices)); tag protection is an author recommendation, not a documented Catalog requirement (UNVERIFIED). Verify: `glab api projects/:id/protected_tags` lists a pattern covering the SemVer tags.

## AI-agent angle

| Typical mistake | Why it happens | Smallest mechanical check |
|---|---|---|
| Writes `image: registry.gitlab.com/gitlab-org/release-cli:latest` or an untagged `release-cli` | Trained on 2020-2024 docs | `git ls-files -z '*.yml' \| xargs -0 -r grep -E 'release-cli(:latest)?($\|[[:space:]])'` finds nothing |
| Copies the docs' `image: .../cli:latest` verbatim | The current docs example uses `latest` | rule 10 grep: `cli:latest` and bare `cli` forbidden |
| Tag rule `if: $CI_COMMIT_TAG` or `/\d+/` or `/^v\d+\.\d+\.\d+$/` | Common in blogs and in the exemplar | rule 12 grep; require `=~ $SEMVER_TAG` |
| Right side of `=~` without slashes, e.g. `=~ "^[0-9]+"` | Looks like other languages | `grep -E '=~ *"'` finds nothing; docs warn this is a substring test |
| Calls the Releases API with `curl` instead of the `release:` keyword | Older tutorials | rule 9 grep |
| Release job with `needs: [check-tag]` where `check-tag` runs only on bad tags | Wants an explicit gate | fails pipeline creation; `grep -E -A12 '^release:'` must show no `needs` naming a conditional job |
| Self-test omits the include at the SHA, or includes `@main` or `@1.0.0` | Treats the component like a consumer | rule 1 and 2 greps |
| Asserts the job only with `contains(...)` | Copies the exemplar | rule 3 grep |
| `strategy: depend` (and no strategy) on child pipelines | Pre-18.2 docs | rule 6 grep |
| Tags and pushes a release itself ("let me tag v1.0.0") | Completes the task literally | rule 15: the skill refuses and prints the green SHA requirement |
| Hand-writes the inputs table in README | Looks like documentation | rule 18; `--check` job |
| Uses `rules: - if: $CI_COMMIT_TAG` on test jobs "to run on tags too" and adds `allow_failure` to quiet red jobs | Fixing CI by relaxing it | rule 8 grep |
| Adds `v` prefix in README examples `@v1.0.0` | Copied from GitHub Actions habit | `grep -E 'component:.*@v[0-9]'` finds nothing |
| Puts `$CI_COMMIT_SHA` in a `release:` or job `image:` field expecting a tag | Mixes the two | review: only the `include:` line uses the SHA |

## Contested / evolving

- **README inputs table**: the components page says do not duplicate inputs, the official-component guide requires a table. Practice trend: generated tables (opentofu, tbc). Unresolved by GitLab as of 2026-12; this guidance picks generated plus check.
- **`release-cli` removal**: planned for GitLab 20.0, source marker `remove_date: '2027-08-18'`; the migration path is stable (cli image). Self-managed servers older than 18.0 are the only reason to keep `release-cli`.
- **`strategy: depend` to `mirror`**: new in 18.2, `depend` explicitly discouraged; two official projects still use `depend`. Trend: `mirror` everywhere.
- **Tag format**: Catalog docs say SemVer; whether a `v` prefix works is undocumented. Projects such as gl-c-secret-detection historically used a "v + number" convention (the comment in their CI says so) while the current regex is `\d+`. Trend: no prefix.
- **Pinning the release image**: the docs example shows `latest`; the registry publishes `vX.Y.Z` tags. GitLab itself has not stated a pinning policy for this image.
- **`include:component` inside `trigger:`**: documented since 16.3; use with `$CI_COMMIT_SHA` unverified.
- **Component context** (`$[[ component.version ]]`, GA 18.7 per the audit) could let a component print its own version in a self-test; not covered here.

## Sources

Docs pages were read as raw Markdown from `https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/<path>.md` on 2026-12-11 (copies in `scratch/gl-component-test-release/docs/`); the published URL is listed.

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://docs.gitlab.com/ci/components/ | Components: testing, versions, publishing, README, security | master, 2026-12-11 | Primary: test example, Catalog prerequisites, pre-release semantics |
| https://docs.gitlab.com/ci/components/examples/ | Component examples, testing against sample files | master, 2026-12-11 | Primary: sample sources in the repository |
| https://docs.gitlab.com/development/cicd/components/ | Official component dev guide | master, 2026-12-11 | Primary: required `.gitlab-ci.yml` content, release procedure, breaking changes |
| https://docs.gitlab.com/ci/yaml/#release | `release` keyword reference | master, 2026-12-11 | Primary: glab requirement, image, auth, description file |
| https://docs.gitlab.com/ci/yaml/#triggerstrategy | `trigger:strategy` reference | master, 2026-12-11 | Primary: `mirror` (18.2), `depend` not recommended |
| https://docs.gitlab.com/ci/pipelines/downstream_pipelines/ | Downstream pipelines | master, 2026-12-11 | Primary: mirror semantics, MR reports |
| https://docs.gitlab.com/user/project/releases/release_cli/ | release-cli deprecation and migration | 18.0 deprecation, 20.0 removal, remove_date 2027-08-18 | Primary: image migration, auth modes |
| https://docs.gitlab.com/user/project/releases/ | Releases, glab version floor | master, 2026-12-11 | Primary: glab v1.58.0, `release-cli:v0.24.0` |
| https://docs.gitlab.com/api/repositories/#generate-changelog-data | Changelog API | job token 17.7, `.txt` 19.1 | Primary: version, trailer, config file |
| https://docs.gitlab.com/ci/jobs/job_rules/ | `rules:if` regex rules | master, 2026-12-11 | Primary: RE2, anchors, regex variable, substring trap |
| https://registry.gitlab.com/v2/gitlab-org/cli/tags/list | Registry tag list of the glab image | 2026-12-11 (v1.138.0, 443 tags) | Primary: proves version tags and `latest` digest equality |
| https://gitlab.com/api/v4/projects/gitlab-org%2Fcli/releases | glab release list | v1.138.0 on 2026-12-09 | Primary: release cadence |
| https://gitlab.com/api/v4/projects/gitlab-org%2Frelease-cli/releases | release-cli release list | v0.24.0 on 2025-06-02 | Primary: last release |
| https://gitlab.com/components/secret-detection | Official exemplar (clone 9a58299, 2026-11-26) | `.gitlab-ci.yml:1-77` | Self-include, API assertion, metadata gates, release |
| https://gitlab.com/components/ruby | Official exemplar (4f6db2f, 2026-10-12) | `.gitlab-ci.yml:1-27` | Child-pipeline matrix, changelog release |
| https://gitlab.com/components/markdownlint | Official exemplar (989985c, 2026-11-10) | `.gitlab-ci.yml:1-31` | Same pattern, untagged `release-cli` |
| https://gitlab.com/components/opentofu | Official exemplar (62da55c, 2026-12-11) | `.gitlab-ci.yml:157-166, 283-300, 567-591`; `.gitlab/scripts/*` | `mirror`, semver check, generated README, dry-run release |
| https://gitlab.com/to-be-continuous/python | Community exemplar (575e729, 2026-12-04) | `bumpversion.sh` | README version bump at release |
