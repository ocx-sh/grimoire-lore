---
title: Publishing and referencing GitLab Functions on OCI
topic: How a GitLab Function is built, versioned, published to an OCI registry and referenced immutably (as of 2026-12)
agent: gl-functions-publish-pin (CI research program, wave 1)
model: sonnet
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers build (`function/oci/build`), publish (`function/oci/publish`), tag semantics, reference
  resolution (OCI vs Git vs dynamic), consumer pinning, private-registry auth, multi-arch, legacy names and
  whether a function catalog exists. Local experiment against `registry:2` with step-runner 0.46.0.
  Does not cover writing `func.yml` bodies (see gl-functions-run-local), runner install and feature flags
  (gl-functions-status-adoption) or Components.
---

# Publishing and referencing GitLab Functions on OCI

## Table of contents

1. Summary
2. Findings (1 Status and names, 2 Reference resolution, 3 Build, 4 Publish and tags, 5 Consumer pinning, 6 Dynamic references, 7 Private registry auth, 8 Multi-arch, 9 Catalog, 10 Experiment log)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Functions (ex "CI/CD Steps") are `Status: Experiment` as of 2026-12-11 and "subject to breaking changes"; any rule built on them carries an Experiment banner.
- OCI is "the recommended way to distribute and consume functions"; Git loading is "supported but deprecated" with removal planned.
- Publish with two jobs: `builtin://function/oci/build` produces `function-image.tar`, then `builtin://function/oci/publish` pushes it. The version lives inside the tar, not in the publish inputs.
- `publish` never overwrites `major.minor.patch` (measured: "already exists, will not overwrite", exit 1). A rebuild gets a new digest (creation timestamp), so a failed retry cannot silently replace a release.
- A release candidate (`1.2.0-rc1`) pushes only its exact tag; stable releases move `major`, `major.minor`, `latest`.
- A short reference without a registry (`myorg/myrepo@v1`) falls through to Git; force OCI by writing the registry host.
- Consumers pin `registry/repo@sha256:...` (strongest) or `registry/repo:MAJOR.MINOR.PATCH` (measured: only these two forms are cached by step-runner). `:1`, `:1.0`, `:latest` and no tag all float.
- `func: ${{ ... }}` is resolved at run time and cannot be reviewed from the YAML; forbid it for third-party code.
- Private registries: authenticate with the `docker/auth` builtin (exports `DOCKER_AUTH_CONFIG`). A bad or file-path `DOCKER_AUTH_CONFIG` degrades to anonymous with only a warning.
- Measured on step-runner 0.46.0: a `DOCKER_AUTH_CONFIG` CI variable is NOT read by `step-runner ci` (job variable); the fallback is in v0.47.0 (changelog), which was not yet tagged on 2026-12-11.
- Version strings must be strict semver (`v1.0` rejected, `+build` rejected); derive them from a tag whose name is exactly the version, without `v`.
- Multi-arch is declared per `os/arch` under `platforms`; the consumer picks the host platform, then `generic/generic`.
- No catalog of functions exists (docs silent; epic lists discovery as a future "later on in the CI catalog" item). Discovery is by registry path.
- A hand-pushed image tagged only `latest` fails at consume time with `MANIFEST_UNKNOWN` on the annotated version tag (measured).
- The published exemplar `gl-c-script` (components/script) is a Git-loaded `step.yml` last touched 2025-01-30: it is legacy, not a model.

## Findings

### 1. Status, names, maturity (as of 2026-12-11)

- Both the [functions overview](https://docs.gitlab.com/ci/functions/) and [create page](https://docs.gitlab.com/ci/functions/create/) show "Status: Experiment"; the overview says "GitLab Functions is an experimental feature in active development and is subject to breaking changes."
- Loading: "Functions are loaded from the file system or an OCI repository", Git "supported but deprecated", OCI "recommended way to distribute and consume functions", introduced for OCI in Runner 18.9 (per the page's history line; I did not find the OCI recommendation start date separately). "GitLab plans to remove support for loading functions from Git repositories in a future release."
- Names: `func:` (not `step:`), `func.yml` (default filename), builtins `builtin://function/oci/build|publish`. Legacy builtin names `step/oci/build` and `step/oci/promote` are still registered ([oci-publish.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/oci-publish.md), [oci-build.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/oci-build.md)). Measured: `builtin://step/oci/promote` publishes exactly like `function/oci/publish` (scratch `out-misc.txt`).
- step-runner versions: [tags API](https://gitlab.com/api/v4/projects/gitlab-org%2Fstep-runner/repository/tags) and [releases API](https://gitlab.com/api/v4/projects/gitlab-org%2Fstep-runner/releases) top out at v0.46.0 (2026-11-27); the local clone's CHANGELOG already has a `v0.47.0` heading. Docker image `registry.gitlab.com/gitlab-org/step-runner:v0` reported `step-runner version 0.46.0` (image created 2026-11-27). Both facts hold: 0.47.0 is unreleased (scout conflict 19 belongs to gl-functions-status-adoption; recorded here only because auth behaviour depends on it).

### 2. Reference resolution: why `myorg/myrepo@v1` is Git

[func_ref/README.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/README.md) fixes the short-reference order: (1) dynamic (contains `${{ ... }}`), (2) local (starts with `.` or `/`), (3) builtin (`builtin://`), (4) OCI `[registry/]repository[:tag] [path/to/file.yml]`, (5) Git `url[/-/path]@version` as fallback.

[func_ref/oci.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/oci.md): "A registry must be present; if missing, parsing fails and falls through to Git. The tag defaults to `latest`." and "`myorg/myrepo@v1` has no registry component, so OCI parsing fails and it is resolved as a Git reference instead. To force OCI resolution, include an explicit registry". [func_ref/git.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/git.md) adds that Git short references prepend `steps/` to the path and receive `https://` when no scheme is given.

Measured (scratch `out-consume.txt`, step-runner 0.46.0):

```
### func: acme/hello@v1
Error: ... fetching git func: escaping path: malformed module path "acme/hello": missing dot in first path element
### func: acme/hello:1
Error: compiling STEPS: ... expecting url@rev. got "acme/hello:1"
```

The first shows the Git path being taken; a real host (`gitlab.com/org/repo@v1`) would clone (not run, no network side effects wanted). A typo or dropped registry thus yields either a Git fetch or a parse error, never an OCI pull.

Incorrect / correct:

```yaml
# wrong: no registry, resolves as Git
func: myorg/myrepo@v1
# right: explicit registry, exact semver
func: registry.example.com/myorg/myrepo:1.0.3
```

### 3. Build job

[create page, "Build"](https://docs.gitlab.com/ci/functions/create/) (raw source saved as scratch `create.md`): the builtin "builds a multi-architecture function OCI image ... and archives it as `function-image.tar` in the `CI_PROJECT_DIR`"; `common.files` copies files shared across platforms, `platforms.<os/arch>.files` per platform; map keys are source paths relative to `CI_PROJECT_DIR`, values destinations in the image.

[oci-build.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/oci-build.md): `version` required, `major.minor.patch[-release]`, numeric pre-release identifiers without leading zeros, build metadata `+build` rejected; platform names exactly `os/arch`, duplicates rejected; outputs `digest`, `archive`, `version`. Measured: `version: "v1.0"` fails with `parse version v1.0: does not conform to semver major.minor.patch`.

Measured build (scratch `mk.sh`): `building image platform=linux/amd64`, `...linux/arm64`, `building image index`, `built function image archive file=/work/function-image.tar size=14336`.

### 4. Publish job, tags, no overwrite, rc

[oci-publish.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/oci-publish.md): the step reads the version from the index annotation `org.opencontainers.image.version`, checks the remote for the exact `major.minor.patch` tag and fails if present ("existing versions are never overwritten"), pushes an rc (`-suffix`) only under its exact tag, and for stable versions recomputes `major`, `major.minor`, `major.minor.patch`, `latest` "based on the versions already published".

Measured (scratch `out-1.0.0.txt`, `out-1.0.1.txt`, `out-rc-latest-dynamic.txt`, registry `registry:2`, crane `v0.0.0-20261202162537-42980d3d9f6e`):

```
publish 1.0.0 -> pushed :1.0.0 :1.0 :1 :latest
publish 1.0.1 -> pushed :1.0.1 :1.0 :1 :latest
publish 1.0.1 again (rebuilt) -> Error: step "publish": exec: version 1.0.1: already exists, will not overwrite   (exit 1)
publish 1.1.0-rc1 -> pushed :1.1.0-rc1 only; :1 still sha256:4f6e... (1.0.1)
crane ls: 1.0.1 1.1.0-rc1 latest 1.0 1 1.0.0
:1 index annotations: org.opencontainers.image.version=1.0.1 (+ ...image.created)
digests: 1.0.0=sha256:b6a8c9c7...  1.0.1=1=1.0=latest=sha256:4f6eeb3f...
```

Two consequences: (a) the same version rebuilt yields a different digest because `org.opencontainers.image.created` is stamped at build, so builds are not reproducible and the no-overwrite check is the only guard; (b) the "highest version wins" rule means publishing `1.0.2` after `1.1.0` leaves `:1` on 1.1.0 (computed from published versions; not separately tested).

The tag-must-exist rule ([oci.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/oci.md)): partial tags (`latest`, `major`, `major.minor`) are used only to read the annotation, then the image is pulled by the tag equal to the annotated version. Measured: `crane copy` of the 1.0.0 index to `localhost:5055/acme/manual:latest`, then consume `:latest`:

```
Error: ... fetching oci func: fetching index: GET http://localhost:5055/v2/acme/manual/manifests/1.0.0: MANIFEST_UNKNOWN: manifest unknown; map[Tag:1.0.0]
```

Never push functions by hand with `docker push`/`crane`; always through `function/oci/publish`, or push the full-semver tag too.

Pipeline (documented jobs, plus the tag gate this research decides):

```yaml
# Experiment: GitLab Functions, as of 2026-12
build_function:
  rules:
    - if: $CI_COMMIT_TAG =~ /^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$/
  artifacts:
    paths: [function-image.tar]
  run:
    - name: build
      func: builtin://function/oci/build
      inputs:
        version: ${{ vars.CI_COMMIT_TAG }}   # tag == version; no leading v
        common:
          files: { func.yml: func.yml, run.sh: run.sh }
        platforms:
          linux/amd64: { files: { bin/amd64/tool: bin/tool } }
          linux/arm64: { files: { bin/arm64/tool: bin/tool } }

publish_function:
  needs: [build_function]
  rules:
    - if: $CI_COMMIT_TAG =~ /^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$/
  run:
    - name: auth
      func: registry.gitlab.com/gitlab-org/ci-cd/runner-tools/gitlab-functions-examples/docker-auth:1   # see rule 12: pin by digest
      inputs:
        registry: ${{ vars.CI_REGISTRY }}
        username: ${{ vars.CI_REGISTRY_USER }}
        password: ${{ vars.CI_REGISTRY_PASSWORD }}
    - name: publish
      func: builtin://function/oci/publish
      inputs:
        archive: function-image.tar
        to_repository: ${{ vars.CI_REGISTRY_IMAGE }}
```

The `${{ vars.CI_COMMIT_TAG }}` expression in `version:` follows the documented `vars.CI_REGISTRY` pattern; I tested `${{ vars.CI_* }}` expansion (scratch `out-rc-latest-dynamic.txt`, "dynamic with vars") but not this exact line inside a real pipeline: UNVERIFIED in-pipeline. The tag regex is my own decision; the docs give none ("The Build and release functions section doesn't include tag regex rules", checked on the raw page). The regex accepts exactly what `oci-build` accepts except leading zeros in numeric pre-release identifiers, which the build step rejects anyway (fails the job, nothing published).

### 5. Digest vs full semver vs major tag for consumers

[resource-resolution.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/resource-resolution.md): "Only fully qualified references (digest or `major.minor.patch` tags) are cached. Partial version tags (`1`, `1.2`, `latest`) are not cached"; "Digest references always pass validation"; partial matching "requesting `1.2` is satisfied by `1.2.7` but not `1.3.0`". "There is no cache expiration or eviction."

| Reference | Cached | Moves | Review value |
|---|---|---|---|
| `repo@sha256:...` | yes | never | immutable by content |
| `repo:1.2.3` | yes | only if the registry lets a maintainer delete and re-push (publish itself refuses) | immutable by convention |
| `repo:1.2`, `repo:1` | no (re-resolved each run) | on every publish | floats |
| `repo`, `repo:latest` | no | on every stable publish | floats, silent |

Measured: all of `@sha256:...`, `:1.0.1`, `:1`, `:latest` and an untagged ref ran (`hello pin from fn`). The digest used is the OCI index digest from `crane digest`.

Decision: consumers use a digest or full semver with an explicit registry. Full semver is acceptable where the registry blocks tag deletion (publish enforces no-overwrite only on its own path); prefer digest for third-party functions and keep the tag as a comment. Git references are never acceptable: the resolver fetches at every run (even cache hits, [resource-resolution.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/resource-resolution.md)), tags and branches move, and the docs announce removal. The Git full form `git: {url, rev}` with a 40-hex commit `rev` is immutable but still deprecated.

### 6. Dynamic references

[func_ref/dynamic.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/dynamic.md): "Any reference containing `${{ ... }}` is treated as dynamic regardless of other content", resolved at run time "and re-parsed as a concrete reference type". The pattern takes priority over every other form. So `func: ${{ vars.CI_REF }}` runs whatever a variable holds (measured: `CI_REF=localhost:5055/acme/hello:1.0.1` ran). A reviewer cannot see the pinned target in YAML, and a project/group/pipeline variable change swaps the code with no diff. Also measured: `${{ env.REF }}` failed with `attribute not found` because `step-runner ci` only exposes an allowlisted OS environment (plus `CI_`/`GITLAB_`/`DOCKER_` job variables via `vars.`), so dynamic references cannot even be fed arbitrary env vars.

The v0.46.0 changelog bounds expression output to 8 MiB (`limits.DefaultMaxOutputBytes`, "fails with `output too large`") ([CHANGELOG](https://gitlab.com/gitlab-org/step-runner/-/blob/main/CHANGELOG.md)). That is a resource-exhaustion guard, not a safety property for references; do not cite it as one.

### 7. Private-registry auth and the silent anonymous fallback

Sources: [oci-publish.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/oci-publish.md), [docker-auth.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/docker-auth.md), CHANGELOG v0.47.0.

- `DOCKER_AUTH_CONFIG` is "looked up in the environment first and in the job variables only when the environment does not set it" (v0.47.0 text). Pre-0.47.0 the keychain read only the environment.
- A File-type CI/CD variable (holds a path), or a value that does not parse, "is logged as a warning, and anonymous authentication is used". A failing credential helper is "logged as a warning and skipped". If unset or empty, anonymous. An earlier step exporting an empty value opts out of the CI/CD variable.
- No input carries credentials; use the `docker/auth` builtin (exactly one of username/helper/store, password marked sensitive) which exports `DOCKER_AUTH_CONFIG` to later sibling steps; the create page documents this for publishing.
- Error text for a missing/misspelt repo now reads as "the repository may not exist, or it is private and no credentials were found" because gitlab.com, github.com, Docker Hub, GHCR answer a missing repo with 401/403 (v0.46.0 changelog).

Measured on a second registry with htpasswd (scratch `out-auth.txt`, `out-auth2.txt`, `out-misc.txt`):

```
publish, no auth:   Error: ... checking if image exists: HEAD http://localhost:5056/v2/acme/hello/manifests/2.0.0: unexpected status code 401 Unauthorized
docker/auth builtin (registry/username/password) then publish -> pushed :2.0.0 :2.0 :2 :latest
docker/auth then consume localhost:5056/acme/hello:2.0.0       -> hello world from fn
DOCKER_AUTH_CONFIG as -e in `step-runner ci` (job variable)    -> UNAUTHORIZED ... no credentials were found for localhost:5056   (0.46.0)
DOCKER_AUTH_CONFIG as process env, `step-runner run`           -> works
DOCKER_AUTH_CONFIG=/builds/x/DOCKER_AUTH_CONFIG (path)         -> parsing docker auth config: invalid character '/' ...
```

The last line is `step-runner run`, which surfaces the parse error; per the 0.47.0 text the job path logs a warning and goes anonymous, which on a private registry ends in the 401 above. "Silent" therefore means the failure reads as an authentication or "may not exist" error, not as "your credential variable was ignored". With a public registry a bad credential variable is fully silent (anonymous pull succeeds). Not tested on 0.47.0 (unreleased); the job-variable fallback is UNVERIFIED by me.

Decision: for a private registry, always put a `docker/auth` step immediately before the first private func or publish; do not rely on a bare `DOCKER_AUTH_CONFIG` project variable until the runner in use bundles step-runner >= 0.47.0 (check `step-runner --version` in the job log). Never use a File-type variable for it.

### 8. Multi-arch `platforms`

One index, one manifest per `os/arch` key (measured: `:1` index lists linux/amd64 and linux/arm64 manifests). The consumer takes "the host platform first, then `generic/generic` as a fallback" ([resource-resolution.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/resource-resolution.md)); a pure script function can therefore ship one `generic/generic` platform... UNVERIFIED: I did not publish or consume a `generic/generic` image. Keep the same destination file name per platform so `func.yml` stays platform independent (create page). `os.version`, `os.features`, `variant`, `features` are optional per-platform fields ([oci-build.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/oci-build.md)).

### 9. Is there a function catalog?

No. The [functions overview](https://docs.gitlab.com/ci/functions/) does not mention one (it points to CI/CD Components for pipeline-level reuse); the [examples page](https://docs.gitlab.com/ci/functions/examples/) lists four functions (echo, random, jq, docker-auth) under `registry.gitlab.com/gitlab-org/ci-cd/runner-tools/gitlab-functions-examples/`, all `:1`, with no discovery mechanism. The [Functions epic 11535](https://gitlab.com/groups/gitlab-org/-/epics/11535) (fetched via search result and a page fetch) lists only a requirement: "Implement a system for discovering and browsing available steps (e.g., an official project and later on in the CI catalog)", with no status. The CI/CD Catalog of Components does not list functions. Result: the registry path is the identity; vet it like any third-party dependency.

The cloned exemplar `gl-c-script` (https://gitlab.com/components/script, HEAD 9760c80, 2025-01-30) is a Git-loaded `step.yml` using `${{step_dir}}`, tested by downloading step-runner 0.3.0, and has no build/publish pipeline: a historical exemplar only (old filename, old reference style).

### 10. Experiment record

All under `.agents/research/ci-gitlab-functions/scratch/gl-functions-publish-pin/` (`mk.sh`, `pub.sh`, `pub-auth2.sh`, `run.sh`, `crane.sh`, `proj/`, `fixtures/`, `out-*.txt`). Versions: step-runner 0.46.0 (`registry.gitlab.com/gitlab-org/step-runner:v0`), registry `registry:2` (ports 5055 open, 5056 htpasswd), crane `v0.0.0-20261202162537-42980d3d9f6e` (`gcr.io/go-containerregistry/crane:latest`), docker on host. Jobs were simulated with `step-runner ci` and a `STEPS` env var (the CI integration path in [ci-integration.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/ci-integration.md)), not a real runner. Both registries stopped afterwards (`docker stop pin-reg pin-reg-auth`).

Verification fixtures: `fixtures/wrong.gitlab-ci.yml` (Git short, no registry, `:1`, `:latest`, untagged, dynamic, Git full) is fully flagged by the grep in rule 8; `fixtures/right.gitlab-ci.yml` yields no hits (`out-verify.txt`).

## Normative guidance candidates

Banner for every rule here: GitLab Functions are Experiment as of 2026-12; re-check status before reusing.

1. **Reference functions only by OCI with an explicit registry host.** Why: a missing registry silently falls through to Git. Verify: `git ls-files -z -- '*.yml' '*.yaml' | xargs -0 -r grep -n -E 'func:.*@' | grep -v -E '@sha256:[0-9a-f]{64}'` finds Git short refs (`...@v1`); and rule 8's grep.
2. **Never use Git references (short `url@rev` or `git:` full form).** Why: deprecated, removal planned, network fetch every run, tags move. Verify: `git ls-files -z -- '*.yml' '*.yaml' | xargs -0 -r grep -n -E '^[[:space:]]*git:[[:space:]]*$'` returns nothing, plus rule 1 grep returns nothing.
3. **Pin third-party functions by digest `registry/repo@sha256:<64 hex>`; first-party and same-org ones may use full `MAJOR.MINOR.PATCH`.** Why: only these two forms are cached and immutable; `:1`, `:1.2`, `:latest` float. Verify: rule 8 grep returns nothing.
4. **Never write an untagged, `:latest`, `:MAJOR` or `:MAJOR.MINOR` consumer reference.** Why: untagged is `latest`; all re-resolve each run. Verify: rule 8 grep (any `func:` not matching the allowed form is printed).
5. **No `func: ${{ ... }}`.** Why: dynamic refs hide the code that runs behind a variable. Verify: `git ls-files -z -- '*.yml' '*.yaml' | xargs -0 -r grep -n -E 'func:.*\$\{\{'` returns nothing.
6. **Publish only via `builtin://function/oci/build` then `builtin://function/oci/publish` in two jobs (`needs: [build_function]`), `archive: function-image.tar` as artifact.** Why: publish pushes the whole tag set and its annotation; hand pushes break the tag-must-exist rule (measured `MANIFEST_UNKNOWN`). Verify: `grep -n -E 'docker (push|tag)|crane (push|copy|tag)' .gitlab-ci.yml` returns nothing in the release job; read for both builtins.
7. **Release only from a tag that equals the version: gate with `rules: - if: $CI_COMMIT_TAG =~ /^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$/` and set `version: ${{ vars.CI_COMMIT_TAG }}`; no leading `v`, no `+build`.** Why: the build step rejects non-semver (measured `v1.0`). Verify: `grep -n -E 'CI_COMMIT_TAG' .gitlab-ci.yml` shows the regex on both jobs and the `version:` input.
8. **Mechanical consumer check** (portable): `git ls-files -z -- '*.yml' '*.yaml' | xargs -0 -r grep -n -E 'func:' | grep -v -E 'func:[[:space:]]*(\./|/|builtin://|[A-Za-z0-9.-]+(:[0-9]+)?/[A-Za-z0-9._/-]+(:[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?|@sha256:[0-9a-f]{64})([[:space:]]|$))'` must print nothing (tested: flags all 7 wrong lines, 0 of 5 right ones). A bare `func:` line is the full object form: read it, require `oci:` with a semver `tag`.
9. **Never overwrite or delete a published `major.minor.patch`; to fix, publish the next patch.** Why: the publisher refuses overwrite (measured exit 1), consumers cache by tag. Verify: registry settings forbid tag deletion/overwrite; `grep -n -E 'crane (delete|rm)|skopeo delete' .gitlab-ci.yml` returns nothing.
10. **Cut release candidates as `X.Y.Z-rcN` through the same jobs.** Why: rc moves only its own tag (measured; `:1` unchanged). Verify: `crane ls <repo>` shows `:1` digest unchanged after an rc.
11. **Authenticate every private-registry publish or consume with a `docker/auth` step directly before it; do not rely on a bare `DOCKER_AUTH_CONFIG` variable, and never a File-type one, until the step-runner in the job log is >= 0.47.0.** Why: 0.46.0 ignores it in `ci` (measured); bad values degrade to anonymous with a warning. Verify: read each private `func:`/publish job for a preceding `docker/auth` step; job log shows `step-runner version`.
12. **Treat the `docker/auth` helper itself as a dependency: pin `gitlab-functions-examples/docker-auth` by digest, not `:1`.** Why: it receives the registry password. Verify: rule 8 grep flags `:1`.
13. **Use the builtin names `function/oci/build|publish`; flag `step/oci/promote` and `step/oci/build` as legacy.** Why: the legacy aliases exist only for back-compat. Verify: `git ls-files -z -- '*.yml' | xargs -0 -r grep -n -E 'builtin://step/'` returns nothing.
14. **State the shipped platforms explicitly and use the same in-image destination path for the binary on each.** Why: one `func.yml` serves all. Verify: read `platforms:` keys are `os/arch` and `func.yml` has no arch-specific path.
15. **Do not look for a catalog; record every external function's registry path, tag and digest in the repo (README table or the YAML itself).** Why: discovery is by path only. Verify: rule 8 grep passes; each external `func:` has a digest.

## AI-agent angle

| Mistake an LLM makes | Why | Cheapest catch |
|---|---|---|
| Writes `step:` / `step.yml` / `${{ step_dir }}` / `gitlab.com/org/repo@v1` Git refs from 2024-25 training data | Old "CI/CD Steps" syntax, Git was the only source | rule 2 and 8 greps; ask for `func:` / `func.yml` |
| Writes `func: mygroup/myfunc:1` or `mygroup/myfunc@v1` | Looks like a Docker image or action; no registry host | rule 8 grep (fails to parse or falls to Git) |
| Pins with `:latest` or `:1` thinking "semver tag is pinned" | GitHub Actions habit of major tags | rule 4 |
| Publishes with `docker build && docker push` or `crane push` as `latest` | Familiar OCI flow; breaks the tag-must-exist rule | rule 6 grep; `MANIFEST_UNKNOWN` |
| Sets `version: "v1.2.3"` or `${{ vars.CI_COMMIT_REF_NAME }}` | v-prefixed tags are common | build fails on semver; rule 7 regex |
| Passes credentials as publish `inputs` | No such input exists | `docker/auth` rule 11 |
| Puts `DOCKER_AUTH_CONFIG` as a File variable (GitLab docs habit for `image:` pulls) | File var holds a path | rule 11 |
| Invents `registry` or `tag:` inputs on publish, or a `--tags` list | Publish computes tags itself | read inputs: only `archive`, `to_repository` |
| Assumes republishing the same version works | Docker semantics | rule 9 (exit 1) |
| Assumes a Catalog entry exists for functions | Components catalog analogy | rule 15 |

## Contested / evolving

- Maturity: Experiment, breaking changes expected. Git loading is deprecated with no removal date given (as of 2026-12-11).
- Whether a `DOCKER_AUTH_CONFIG` CI variable works in a `run:` job depends on the bundled step-runner: fixed in CHANGELOG v0.47.0 (not tagged by 2026-12-11); verify against the runner's version.
- Digest vs full semver: tags are immutable only by the publisher's convention; registries differ on tag-delete protection (GitLab Container Registry tag protection not researched here). Trend: digest pinning for anything third-party.
- Docs (create page) show `${{ vars.CI_REGISTRY_IMAGE }}` as `to_repository` without a tag-regex or release-trigger example; the tag gate here is my decision, not GitLab's.
- Functions discovery: epic wording ("later on in the CI catalog") suggests a future catalog; nothing shipped as of 2026-12-11.

## Sources

| URL | What | Date/era | Why |
|---|---|---|---|
| https://docs.gitlab.com/ci/functions/ | Functions overview, reference section | fetched 2026-12-11 | Experiment banner, OCI recommended, Git deprecated, Runner 18.9 |
| https://docs.gitlab.com/ci/functions/create/ | Create, build, release, auth | fetched 2026-12-11 | Build/publish jobs, rc rule, docker-auth |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/functions/create.md | Raw source of the create page (scratch `create.md`) | 2026-12-11 | Verbatim YAML |
| https://docs.gitlab.com/ci/functions/examples/ | Example functions, registry paths | 2026-12-11 | `:1` tags, no discovery |
| https://docs.gitlab.com/runner/install/step-runner/ | step-runner install on executors | 2026-12-11 | Which executors need a binary |
| https://gitlab.com/groups/gitlab-org/-/epics/11535 | Steps/Functions portfolio epic | 2026-12-11 | Discoverability requirement |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/README.md | Short-reference resolution order | clone 5404b74, 2026-12-10 | Dynamic, local, builtin, OCI, Git |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/oci.md | OCI refs, tag-must-exist, Git fall-through | same | Core trap |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/git.md | Git refs | same | `steps/` prefix, fallback |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/dynamic.md | Dynamic refs | same | Priority over all other forms |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/resource-resolution.md | Resolution and caching | same | Only digest and full semver cached |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/oci-publish.md | Publish builtin | same | No overwrite, rc, auth |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/oci-build.md | Build builtin | same | Semver constraints, platforms |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/docker-auth.md | docker/auth builtin | same | Exports `DOCKER_AUTH_CONFIG` |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/CHANGELOG.md | Changelog v0.46.0, v0.47.0 | same | Auth fallback, 8 MiB cap |
| https://gitlab.com/api/v4/projects/gitlab-org%2Fstep-runner/repository/tags | Tags API | 2026-12-11 | v0.46.0 is latest tag |
| https://gitlab.com/components/script | gl-c-script exemplar | HEAD 9760c80, 2025-01-30 | Legacy Git `step.yml` exemplar |
