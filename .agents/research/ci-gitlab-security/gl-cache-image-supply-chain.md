---
title: GitLab CI caches, images and runner selection - protected caches, digest pins, explicit runners
topic: gl-cache-image-supply-chain
agent: gl-cache-image-supply-chain (ci-gitlab-security, wave 1)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 14
scope: |
  Covers: cache key design and protected/non-protected separation, `cache:unprotect`, cache poisoning (issue 494478), image pinning (digest, variables, inputs, mirrors), runner selection and hosted-runner defaults, Runner 19.1-19.6 behaviour changes, a supply-chain checklist for tools downloaded in `script:`.
  Does not cover: `include:` / component pinning (gl-component-consume), shell quality inside `script:` (SH-CI-28/29/33 in `skills/shell-quality-reference/ci.md`), job tokens and secrets (gl-variables-secrets-forks).
  Experiments ran locally with gitlab-runner 19.6.2 (docker), gitlab-ci-local 4.78.0, check-jsonschema 0.40.0, docker 29.10.0. A real runner could not execute a job: it needs a GitLab instance.
---

# GitLab CI caches, images and runner selection

## Contents
1. Summary
2. Findings (1 cache separation, 2 poisoning, 3 key design, 4 image pins, 5 mirrors, 6 runner selection, 7 Runner 19.x changes, 8 tool downloads, 9 experiments)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- GitLab splits caches by protection status by appending `-protected` or `-non_protected` to the key. Never turn this off with `cache:unprotect: true` unless every user who can push a branch is fully trusted.
- Issue 494478 (cache poisoning to the owner's `CI_JOB_TOKEN`) is closed as of 2026-04-30 (milestone 18.7, label `workflow::awaiting security release`). The mitigation is the key split; treat any cache readable by unprotected refs as attacker-writable.
- A job-level `cache:` replaces `default:cache` wholesale; there is no merge. Re-state `key`, `paths`, `policy` in each job that sets `cache:`.
- `cache:key` cannot contain `/` or `%2F`, nor be only dots. `$CI_COMMIT_REF_NAME` breaks on `feat/x`; use `$CI_COMMIT_REF_SLUG`. The JSON schema does not catch this.
- Prefer `cache:key:files` (up to 10 files) so a cache is tied to a lockfile; use `fallback_keys` only for same-trust caches. At most 4 caches per job.
- Never ship `:latest` or a bare tag as an image default. Pin `name:tag@sha256:...` and keep the tag as human-readable context (the digest wins).
- Never build an image reference from CI variables that a pipeline author or a pushed branch can set. Component inputs are fine because they resolve at include time ([pipeline security](https://docs.gitlab.com/ci/pipeline_security/): "avoid using variables in container references").
- Expose image coordinates as component inputs (`registry`, `name`, `tag`, `digest`) so consumers can mirror and re-pin; official components have 19 `:latest` and 0 digest defaults ([gitlab-exemplars](../ci-audit/gitlab-exemplars.md) section 2).
- Untagged jobs on GitLab.com run on `saas-linux-small-amd64`, default image `ruby:3.1` ([hosted runners](https://docs.gitlab.com/ci/runners/hosted_runners/linux/)). Set `tags` and `image` explicitly on every job; the defaults are not a contract ("machine type and underlying processor type might change").
- Runner 19.5.0 (2026-10-14): a requested platform mismatch now fails the job. Set `image:docker:platform` only when the image really is multi-arch or arch-specific.
- Runner 19.4.0 (2026-09-11) gates job-supplied Docker credential helpers behind `allowed_docker_credential_helpers`; backported to 19.1-19.3.
- Runner 19.4.6 / 19.5.5 / 19.6.2 (2026-12-02): "Keep alternate cache archive paths inside the cache directory" (security fix). Upgrade to these patch levels.
- Runner 18.1.0 (2025-06-19): symlinks are no longer followed when archiving. Cache and artifact paths that relied on a symlink to elsewhere silently shrink.
- `pull_policy: if-not-present` on a shared runner lets a user without registry rights use a locally cached private image ([runner security](https://docs.gitlab.com/runner/security/)). Use `always` there; digest pins make `if-not-present` safe for the content, not for authorization.
- Tools downloaded in `script:` need a version in the URL, a checksum compared against a value committed in the repo, and a failing exit code on mismatch; never `curl | sh`.

## Findings

### 1. Protected / non-protected cache separation

[Caching docs](https://docs.gitlab.com/ci/caching/), fetched 2026-12-11:

- "By default, protected and non-protected branches do not share the cache." "The cache separation with cache key names is a security feature."
- Keys get the `-protected` suffix if the pipeline "Runs for a protected branch or tag" or "Was started by a user with the Maintainer or Owner role"; keys from other pipelines get the `non_protected` suffix.
- For tags, the protection of the tag sets the suffix: "the triggering reference determines cache access permissions."
- Caches per job: "a maximum of four". Fallback order: `cache:key`, then each `fallback_keys` entry in order (up to five per cache entry), then `CACHE_FALLBACK_KEY`; extraction stops at the first hit. With several caches plus a global fallback, "the global fallback cache is fetched every time a cache is not found."
- The opt-out: `cache:unprotect: true` ([YAML reference](https://docs.gitlab.com/ci/yaml/#cacheunprotect)) "users without access to protected branches can read and write to cache keys used by protected branches". Default `false`; the section carries no warning of its own, which is why the rule must.

Wrong / right:

```yaml
# WRONG: one cache shared by protected and unprotected refs
build:
  cache:
    unprotect: true
    paths: [.cache/]
# RIGHT: leave unprotect unset (default false); protected refs get their own cache
build:
  cache:
    key: {files: [go.sum], prefix: $CI_JOB_NAME}
    paths: [.cache/]
```

### 2. Cache poisoning to `CI_JOB_TOKEN` (issue 494478)

[Issue 494478](https://gitlab.com/gitlab-org/gitlab/-/issues/494478) (read via the API, the HTML page returned HTTP 429): "Malicious Developer can exfiltrate project Owner's CI_JOB_TOKEN via CI/CD Cache Poisoning in GitLab Pipelines", HackerOne report 2707421 filed 2024-09-09, issue created 2024-09-25, state `closed`, last update 2026-04-30, milestone 18.7 (release 2025-12-18), labels `severity::2`, `bug::vulnerability`, `Runner::P1`, `workflow::awaiting security release`. The report: the cache is trusted content "shared across unprotected branches"; a Developer poisons a predictable key (the key is visible in pipeline logs or the YAML) and the poisoned content runs in another user's pipeline under that user's identity, exposing their `CI_JOB_TOKEN`. UNVERIFIED: the exact shipped fix (the issue notes were not readable anonymously). Design consequence that holds regardless: a cache that unprotected refs can write is attacker-controlled input to every job that reads it; jobs that hold secrets or deploy must read only a `-protected` cache, or no cache.

### 3. Cache key design

From the [YAML reference](https://docs.gitlab.com/ci/yaml/):

- `cache:key` cannot contain `/` or `%2F`, nor consist only of `.` (any number) or `%2E`. Must be used with `cache:paths`.
- `cache:key:files`: "up to 10 file paths or patterns".
- `cache:policy`: `pull`, `push`, `pull-push` (default). `cache:when`: `on_success` (default), `on_failure`, `always`.
- `default:cache`: "Job configuration and default configuration does not merge together"; a job's `cache` replaces the default.
- `CI_COMMIT_REF_SLUG` is the lowercased ref name shortened to 63 bytes with everything outside `0-9a-z` replaced by `-` ([predefined variables](https://docs.gitlab.com/ci/variables/predefined_variables/)). `CI_COMMIT_REF_NAME` keeps `/`.
- "The cache is shared between jobs": two jobs with different `paths` and the same key overwrite each other, so put `$CI_JOB_NAME` in the key or prefix.

Measured: check-jsonschema 0.40.0 with `--builtin-schema vendor.gitlab-ci` returned `ok -- validation done` for `fx/wrong.gitlab-ci.yml`, which has `key: $CI_COMMIT_REF_NAME`, `unprotect: true`, `:latest`, a variable image and `curl | sh`. The schema checks structure only; every rule below needs a grep or a review heuristic (fixtures under `scratch/gl-cache-image-supply-chain/fx/`).

### 4. Image pinning

- [Pipeline security](https://docs.gitlab.com/ci/pipeline_security/): "Use SHA digests for Docker images whenever possible to ensure client-side integrity verification." "When possible, avoid using variables in container references as they can be modified to point to malicious images." "IMPORTANT: Always verify checksums."
- [March 2026 incidents post](https://about.gitlab.com/blog/pipeline-security-lessons-from-march-supply-chain-incidents/) (2026-04-07): mutable tags were repointed (Trivy v0.69.4 binary and tags, 2026-03-19; KICS actions 2026-03-23). Recommendation: "Pin tools and actions to immutable references (commit SHAs or image digests) rather than mutable version tags." Where pinning is impractical, "verify the integrity ... against known-good checksums or signatures". Pipeline Execution Policies can force digests; the Tool Integrity policy ships a block list that includes `aquasec/trivy:0.69.4` to `0.69.6`.
- The official component corpus: 19 `:latest` references, 0 digest defaults; opentofu alone has an opt-in `image_digest` input (default `''`) ([gitlab-exemplars](../ci-audit/gitlab-exemplars.md) lines 52-54).
- Experiment (`scratch/.../image-experiment.log`): in a local `registry:2`, `:latest` was repointed to new content. A pull by `:latest` returned the new content (`/changed` present); a pull by the old digest returned the old content (`ls: /changed: No such file`). A `name:tag@sha256:` reference ran under gitlab-ci-local 4.78.0 (`image: alpine:3.22@sha256:49340b...` printed `3.22.8`, `glcl-run.log`). Caveat: the digest in this run resolved from the local daemon copy, so it shows digest semantics, not registry round-trip; the tag-moves-digest-stays property is the documented OCI behaviour.
- Digest plus tag: Docker resolves by digest and ignores the tag when both are present; keep the tag for readers and for Renovate-style updaters.

Wrong / right:

```yaml
# WRONG
image: golang:latest
image: "$MY_REGISTRY/builder:$TAG"        # variables in an image reference
# RIGHT (component): coordinates are inputs, the default is tag@digest
spec:
  inputs:
    image_name:   {default: "library/golang"}
    image_tag:    {default: "1.24.3"}
    image_digest: {default: "sha256:<64 hex>"}
---
default:
  image: {name: "docker.io/$[[ inputs.image_name ]]:$[[ inputs.image_tag ]]@$[[ inputs.image_digest ]]", pull_policy: if-not-present}
```

(`fx/right.gitlab-ci.yml`; the body validates with check-jsonschema, `fx/right.body.yml`: `ok -- validation done`. The `spec:` header is a component file with two YAML documents, so the schema is run on the second document only.)

### 5. Mirrors and the dependency proxy

- [Dependency proxy](https://docs.gitlab.com/user/packages/dependency_proxy/): `image: ${CI_DEPENDENCY_PROXY_GROUP_IMAGE_PREFIX}/alpine:latest` form; digest pulls work (`.../alpine@sha256:...`); runners authenticate automatically; the proxy starts with a HEAD request and re-pulls when the cached manifest is stale. So a tag through the proxy is still a mutable tag; only the digest freezes content.
- [Predefined variables](https://docs.gitlab.com/ci/variables/predefined_variables/): `CI_TEMPLATE_REGISTRY_HOST` is "the host of the registry used by CI/CD templates. Defaults to `registry.gitlab.com`"; `CI_DEPENDENCY_PROXY_GROUP_IMAGE_PREFIX` (top-level group) and `CI_DEPENDENCY_PROXY_DIRECT_GROUP_IMAGE_PREFIX` (direct group) are pre-pipeline variables.
- Tension with finding 4: the registry host is a variable. The rule: the host prefix may come from one of these GitLab-set pre-pipeline variables or an input; the repository path and digest never come from a user-settable variable. A digest on the end makes a hostile mirror unable to swap content.

### 6. Runner selection and defaults

- [Hosted runners (Linux)](https://docs.gitlab.com/ci/runners/hosted_runners/linux/): "Untagged jobs run on the `small` Linux x86-64 runner." Default image "`ruby:3.1`" when none is set. Tags: `saas-linux-small-amd64` (default), `-medium-`, `-large-`, `-xlarge-`, `-2xlarge-` (large and up Premium/Ultimate); Arm64 `saas-linux-small-arm64`, `-medium-`, `-large-` (medium and large Premium/Ultimate). "The machine type and underlying processor type might change." Arm64 DinD has a known MTU issue (workaround `--mtu=1400`).
- [Hosted runners overview](https://docs.gitlab.com/ci/runners/hosted_runners/): "Ephemeral runner VMs serve a single job and are deleted right after the job execution"; the shared distributed cache lives in a GCS bucket and entries not updated in 14 days are removed.
- [Configure runners](https://docs.gitlab.com/ci/runners/configure_runners/): "For a runner to be selected to run a job, it must have all of the tags defined in the job." Runners can be restricted to protected refs; the "Run untagged jobs" checkbox decides whether a runner takes untagged jobs. On self-managed instances the untagged target is whatever runner has that box ticked, so an untagged job's trust level is unknowable from the YAML.
- [Runner security](https://docs.gitlab.com/runner/security/): on non-ephemeral runners "a job from a repository embedded with malicious code can compromise the security of other repositories"; privileged runners should run "jobs only on protected branches"; `if-not-present` on mixed-trust runners lets a user without registry access run a locally cached private image ("never use if-not-present" there).
- [Docker executor](https://docs.gitlab.com/runner/executors/docker/): effective policies are the intersection of job `pull_policy` and runner `allowed_pull_policies`; the job fails if none match; repeating a policy adds a retry; `allowed_images` restricts what jobs may pull. Without `cache_dir`, `/cache` persists in Docker volumes on the runner host: a non-ephemeral self-managed docker runner shares that local cache across every job it serves, and protected separation depends on the key suffix alone.
- [YAML reference](https://docs.gitlab.com/ci/yaml/) (image): `pull_policy` takes one of `always`, `if-not-present`, `never`, or an array tried in order; `image:docker:platform` "selects the architecture of the image to pull".

Experiment (`runner-lint.log`): gitlab-runner 19.6.2 `lint` accepts a `config.toml` with `allowed_images`, `allowed_pull_policies = ["always","if-not-present"]`, `pull_policy = ["always"]`, an image pinned by digest, `Shared = false` for the cache (`Configuration file is valid.`) and rejects a typo (`FATAL: 1 unknown key(s) ... runners.docker.allowd_images`). Use `gitlab-runner lint` as the gate on runner configuration.

### 7. Runner 19.1 to 19.6 behaviour changes

All from the [Runner CHANGELOG](https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/CHANGELOG.md), fetched 2026-12-11 (copy in `scratch/.../changelog.md`):

| Release (date) | Change | Consequence |
|---|---|---|
| 19.5.0 (2026-10-14) | "Pass requested platform to ContainerCreate, not inspected image (jobs with a platform mismatch now fail)" [!7268](https://gitlab.com/gitlab-org/gitlab-runner/-/merge_requests/7268) | `image:docker:platform: linux/arm64` on an amd64-only image now fails the job instead of running it |
| 19.4.0 (2026-09-11) | "Gate job-supplied Docker credential helpers behind an allowlist" [!7320](https://gitlab.com/gitlab-org/gitlab-runner/-/merge_requests/7320), backports `[19.1]`, `[19.2]`, `[19.3]` | A job-supplied `DOCKER_AUTH_CONFIG` helper no longer executes unless in `allowed_docker_credential_helpers` ([runner security](https://docs.gitlab.com/runner/security/)); the host's `~/.docker/config.json` is not restricted |
| 19.3.0 (2026-08-19) | "Fix bare platform strings resolving to the runner host's OS"; "Fix platform key breaking image inspect on Podman backend"; Functions on the shell executor | Write full `os/arch` (`linux/amd64`) |
| 19.4.6, 19.5.5, 19.6.2 (2026-12-02) | "Keep alternate cache archive paths inside the cache directory" [!8081](https://gitlab.com/gitlab-org/gitlab-runner/-/merge_requests/8081) (Security fixes) | Cache path confinement; patch to these levels |
| 19.4.5, 19.5.4, 19.6.1 (2026-11-24) | "Apply allowed_users to Docker service containers" (Security fixes) | `services:` honour `allowed_users` |
| 19.2.7, 19.3.7, 19.4.6, 19.5.5, 19.6.2 (2026-12-02) | "Limit the output of job input expressions to 8 MiB per job" | Functions inputs |
| 18.1.0 (2025-06-19) | "Stop following symlinks when archiving documents" [!5543](https://gitlab.com/gitlab-org/gitlab-runner/-/merge_requests/5543) | Applies to artifacts and cache archives; a symlinked `paths:` entry yields a smaller archive. UNVERIFIED which of cache or artifacts the MR covers beyond the title |

The 19.1 entry the brief names (credential-helper allowlist) appears under 19.1 only as a backport; no stand-alone 19.1 platform change was found in the changelog.

### 8. Tools downloaded in `script:`

The March 2026 incidents (Trivy, KICS, LiteLLM, axios) are package and release-tag compromises. For GitLab: pin to an immutable reference or "verify the integrity of tools and dependencies against known-good checksums or signatures. If verification fails, block execution"; run policy checks in the `.pipeline-policy-pre` stage ([blog](https://about.gitlab.com/blog/pipeline-security-lessons-from-march-supply-chain-incidents/)). "Compare dependency resolutions against committed lockfiles on every pipeline run." Checklist: exact version in the URL; hash committed in the repo (not fetched from the same host); `curl -fsSLo` then `sha256sum -c -`; no pipe-to-shell; install into `$CI_PROJECT_DIR`, not `/usr/local`; prefer an image that already contains the tool, pinned by digest; for language packages use the lockfile (`npm ci`, `uv sync --frozen`, `go mod verify`). Quoting and `eval` rules for these lines: SH-CI-28/29 in `skills/shell-quality-reference/ci.md`.

### 9. What the local experiments did and did not prove

| Item | Result | Where |
|---|---|---|
| (a) protected vs unprotected key | NOT PROVEN. gitlab-ci-local 4.78.0 hard-codes `CI_COMMIT_REF_PROTECTED:"false"` and writes `.gitlab-ci-local/cache/feat-x-false` and `main-false`: refs get different keys, but there is no `-protected` suffix because the suffixing happens in GitLab server/Runner trust logic. | `glcl-run.log`, `proj/` |
| (b) digest vs `:latest` | proven for OCI semantics (docker + registry:2) and for `tag@digest` execution (gitlab-ci-local) | `image-experiment.log` |
| (c) platform mismatch | partial: an amd64-only image run with `--platform linux/arm64` fails with `exec /bin/true: exec format error` (Docker 29.10.0). The 19.5 runner failure path (job fails at ContainerCreate) not reproduced; no GitLab instance. | `image-experiment.log` |
| runner config | `gitlab-runner lint` 19.6.2 valid / typo rejected | `runner-lint.log` |
| YAML structure | check-jsonschema 0.40.0 `vendor.gitlab-ci`: wrong and right bodies both `ok`; an invalid `pull_policy: sometimes` is rejected | `fx/` |

## Normative guidance candidates

1. **Keep cache separation on.** Never set `cache:unprotect: true` unless every pusher is fully trusted. Rationale: Developers can write unprotected caches that protected pipelines would otherwise read (issue 494478). Verify: `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -nE 'unprotect:[[:space:]]*true'` returns nothing, or each hit carries a comment naming the trust decision.
2. **A job that deploys, signs or holds a secret reads no unprotected cache.** Run it on protected refs only (`rules: - if: $CI_COMMIT_REF_PROTECTED == "true"`) or set no `cache:`. Rationale: a key suffix is the only barrier. Verify: reading heuristic on each job with `id_tokens`, `environment:` or `release:` and a `cache:` key.
3. **Use `$CI_COMMIT_REF_SLUG`, never `$CI_COMMIT_REF_NAME` or `$CI_COMMIT_BRANCH`, in a cache key.** Rationale: `/` is invalid in keys. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE 'key:.*\$\{?CI_COMMIT_(REF_NAME|BRANCH)'` returns nothing.
4. **Key by content: `cache:key:files` (max 10) plus `prefix: $CI_JOB_NAME`.** Rationale: a lockfile change invalidates the cache and jobs with different `paths` do not overwrite each other. Verify: every `cache:` has `key:` with `files` (reading heuristic); `grep -nE '^[[:space:]]+key:[[:space:]]+[a-z]+$'` flags constant keys.
5. **Restate the whole `cache:` in a job that sets one; limit to 4 caches per job; use `fallback_keys` only to fall back to a key of the same trust.** Rationale: `default:cache` is replaced, not merged. Verify: for each job with `cache:`, confirm `key`, `paths`, `policy` are all present.
6. **Use `policy: pull` in test jobs and `pull-push` in one producer job per key.** Rationale: fewer writers is less poisoning surface and less upload time. Verify: reading heuristic; grep `policy:`.
7. **Pin images as `name:tag@sha256:<64 hex>`; the tag is a comment-grade hint.** Never `:latest`, never a bare tag, never an untagged image. Rationale: tags are mutable; the March 2026 incidents repointed tags. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE 'image:.*(:latest|:\$)'` returns nothing and `grep -nE 'image:[[:space:]]+["'"'"']?[a-z0-9./_-]+(:[A-Za-z0-9._-]+)?["'"'"']?[[:space:]]*$'` hits are explained.
8. **Exceptions to rule 7:** an image built in the same pipeline and referenced by `$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA` or its digest from a `build.env` dotenv artifact; an image referenced through an input whose default is a digest. Rationale: the commit SHA is immutable per pipeline. Verify: the hit is `$CI_COMMIT_SHA` or `$[[ inputs.* ]]`.
9. **Never compose an image reference from a CI/CD variable a user can set (project, group, trigger, schedule or MR variables).** Allowed: `$[[ inputs.* ]]`, `$CI_DEPENDENCY_PROXY_GROUP_IMAGE_PREFIX`, `$CI_DEPENDENCY_PROXY_DIRECT_GROUP_IMAGE_PREFIX`, `$CI_TEMPLATE_REGISTRY_HOST`, `$CI_REGISTRY_IMAGE`. Rationale: [pipeline security](https://docs.gitlab.com/ci/pipeline_security/). Verify: `grep -nE 'image:.*\$[A-Za-z{]'` and `grep -nE 'name:.*\$[A-Za-z{]'` hits outside the allowed list.
10. **A component exposes `image_registry`, `image_name`, `image_tag`, `image_digest` inputs with a digest default and no `latest`.** Rationale: consumers mirror and re-pin; 0 of the official components ship a digest default. Verify: `grep -nE 'default:[[:space:]]*["'"'"']?latest' templates/*.yml` empty; `grep -c image_digest templates/*.yml` non-zero.
11. **Pull through the dependency proxy or an internal mirror; the digest still goes on the end.** Rationale: the proxy honours digests; a tag through it is still mutable. Verify: images on Docker Hub name the prefix variable.
12. **Set `tags:` and `image:` on every job (or in `default:`); never rely on untagged hosted runners or the `ruby:3.1` default.** Use `saas-linux-small-amd64` (or a named larger/arm tag). Rationale: hardware and default image are documented as changeable. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -LE '(tags|image):'` on files defining jobs; reading heuristic for `default:`.
13. **On self-managed runners: runners for untrusted projects are ephemeral or have `Run untagged jobs` off; privileged runners are protected-ref-only; `allowed_pull_policies` excludes `if-not-present` on mixed-trust runners; `allowed_images` restricts to the approved registry.** Rationale: [runner security](https://docs.gitlab.com/runner/security/), [docker executor](https://docs.gitlab.com/runner/executors/docker/). Verify: `gitlab-runner lint` plus a reading of `config.toml`.
14. **Set `image:docker:platform` only with a full `os/arch` value and only for an image that provides it; require Runner >= 19.5 to depend on the failure.** Rationale: 19.5.0 turned a silent mismatch into a failure; 19.3 fixed bare strings. Verify: `grep -nE 'platform:[[:space:]]*[a-z0-9]+[[:space:]]*$'` finds bare values (no `/`).
15. **Run Runner >= 19.4.6, 19.5.5 or 19.6.2 (cache path confinement, 2026-12-02), and treat `allowed_docker_credential_helpers` as an allowlist, not a default.** Verify: `gitlab-runner --version` in the runner fleet inventory.
16. **Do not rely on symlinks in `cache:paths` or `artifacts:paths` (Runner >= 18.1).** List real directories. Verify: `find` the cached tree for symlinks in a test job: `find .cache -type l`.
17. **Download tools only with a pinned version, a committed checksum and a failing verify: `curl -fsSLo f URL && echo "<sha256>  f" | sha256sum -c -`.** Rationale: Trivy/KICS style compromises replaced the artifact behind a stable name. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE '(curl|wget)[^|]*\|[[:space:]]*(sudo[[:space:]]+)?(ba)?sh'` returns nothing; each `curl -o` is followed by `sha256sum -c`/`gpg --verify`/`cosign verify-blob`.
18. **Gate CI structure with check-jsonschema, runner config with `gitlab-runner lint`, and the rules above with the greps, because the schema accepts every wrong fixture.** Rationale: measured in `fx/`. Verify: `check-jsonschema --builtin-schema vendor.gitlab-ci <file>` in CI plus the greps.

## AI-agent angle

| Mistake an LLM makes | Mechanical check |
|---|---|
| Writes `image: python:latest` / `golang:latest` / `node:lts` as the quick default | rule 7 grep for `:latest`; flag any tag without `@sha256:` |
| Uses `key: $CI_COMMIT_REF_NAME` (works in GitHub's `github.ref_name` habits) | rule 3 grep; branch `feat/x` breaks it |
| Sets `cache:` in a job and expects `default:cache` paths to merge | rule 5 reading heuristic |
| Adds `cache:unprotect: true` to "fix" a cache miss on an MR pipeline | rule 1 grep |
| Builds `image: $CI_REGISTRY/$IMAGE_NAME:$IMAGE_TAG` from variables | rule 9 grep |
| Leaves jobs untagged and assumes "the default runner" | rule 12 grep with `-L` |
| Copies the GitHub `actions/cache` model (restore-keys, `hashFiles`) | grep for `restore-keys\|hashFiles` in `.gitlab-ci.yml` |
| `curl -sSL URL \| sh` for an installer | rule 17 grep |
| Writes `platform: arm64` (bare) or sets `docker:platform` for an amd64 image | rule 14 grep |
| Treats the JSON schema "ok" as proof of safety | the schema passed every wrong fixture; always run the greps |
| Quotes `release-cli` or old runner flags | check the pinned Runner version against the table in finding 7 |

## Contested / evolving

- **Digest pinning vs update fatigue.** GitLab docs say "whenever possible" ([pipeline security](https://docs.gitlab.com/ci/pipeline_security/)); the incident post says to enforce digests by policy. Both trend toward mandatory digests (as of 2026-04). The cost is update automation; if no bot updates digests, digests rot, so pair the rule with an updater.
- **Mutable tags through the dependency proxy.** The proxy checks staleness by HEAD each request, so tag pins through a mirror follow upstream. Digest only.
- **Issue 494478.** Closed 2026-04-30 with `workflow::awaiting security release`; the exact fix is UNVERIFIED. Until it is confirmed on your version, keep rule 2.
- **Cache vs artifact for trust boundaries.** The hosted-runner cache is shared infrastructure with 14-day expiry; the GitLab docs describe the key suffix as the security control, not a stronger isolation. UNVERIFIED whether self-managed S3 caches add per-project ACLs.
- **Hosted-runner default image `ruby:3.1`** is documented as of 2026-12 but is an old image; expect change, hence rule 12.
- **Symlink MR scope** (18.1) beyond the changelog title: UNVERIFIED.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://docs.gitlab.com/ci/caching/ | Caching docs (primary) | read 2026-12-11 | suffixes, 4-cache limit, fallback order |
| https://docs.gitlab.com/ci/yaml/ | CI/CD YAML reference (primary) | read 2026-12-11 | `cache:key`, `unprotect`, `policy`, `image:pull_policy`, `docker:platform` |
| https://gitlab.com/gitlab-org/gitlab/-/issues/494478 (read via https://gitlab.com/api/v4/projects/gitlab-org%2Fgitlab/issues/494478) | Cache-poisoning vulnerability issue (primary) | opened 2024-09-25, updated 2026-04-30 | threat model, status |
| https://about.gitlab.com/blog/pipeline-security-lessons-from-march-supply-chain-incidents/ | GitLab post on Trivy/KICS/LiteLLM/axios | 2026-04-07 | digest and checksum guidance, policies |
| https://docs.gitlab.com/ci/pipeline_security/ | Pipeline security docs (primary) | read 2026-12-11 | digest, variables in image refs, checksums |
| https://docs.gitlab.com/ci/runners/hosted_runners/linux/ | Hosted Linux runners (primary) | read 2026-12-11 | untagged default, tags, `ruby:3.1` |
| https://docs.gitlab.com/ci/runners/hosted_runners/ | Hosted runners overview (primary) | read 2026-12-11 | ephemeral VMs, 14-day cache |
| https://docs.gitlab.com/ci/runners/configure_runners/ | Configure runners (primary) | read 2026-12-11 | tag matching, protected runners, untagged |
| https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/CHANGELOG.md | Runner changelog (primary) | top entry 19.6.2, 2026-12-02 | platform, credential helper, cache archive, symlinks |
| https://docs.gitlab.com/runner/security/ | Runner security (primary) | read 2026-12-11 | credential-helper allowlist, `if-not-present` risk |
| https://docs.gitlab.com/runner/executors/docker/ | Docker executor (primary) | read 2026-12-11 | `allowed_pull_policies`, platform failure, `cache_dir` |
| https://docs.gitlab.com/user/packages/dependency_proxy/ | Dependency proxy | read 2026-12-11 | prefix variables, digest pulls |
| https://docs.gitlab.com/ci/variables/predefined_variables/ | Predefined variables (primary) | read 2026-12-11 | `CI_TEMPLATE_REGISTRY_HOST`, `CI_COMMIT_REF_SLUG` |
| .agents/research/ci-audit/gitlab-exemplars.md | Local grounding audit of official components | 2026-12 | 19 `:latest`, 0 digest defaults |
