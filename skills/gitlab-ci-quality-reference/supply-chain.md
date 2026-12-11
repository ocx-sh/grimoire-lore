---
title: GitLab Caches, Images, Runners and Tool Downloads
summary: The GL-SEC rows for protected cache separation, cache keys, image tags and digests, runner selection and configuration, and downloads that run in a job
---

# GitLab Caches, Images, Runners and Tool Downloads

Owns what a job pulls in and where it runs: cache keys and separation, image references, runner tags and runner configuration, and tools downloaded in `script:`. Tokens, ID tokens, secrets and fork pipelines are GL-SEC-01 to 14 and 23 to 26. Pinning a component or an include is GL-CAT-10 to 16. Quoting a download line in shell is SH-CI-28 and SH-CI-29. Whether a component exposes registry, name and tag inputs is GL-COMP.

Contents: [Dates and Versions](#dates-and-versions) · [Caches](#caches) · [Images and Runners](#images-and-runners) ·
[Downloads](#downloads) · [Wrong and Right](#wrong-and-right) · [What Agents Get Wrong Here](#what-agents-get-wrong-here)

Row 21 is a runner setting that no pipeline file shows. Read it from the runner host, and otherwise list it as not run.

Blocks run from the repository root. `CHECKS` is set as in the rule's Gate section (`CHECKS=.claude/skills/gitlab-ci-quality-reference/checks`). `T` is a token that can read the project, `GL` the instance URL and `ID` the project id. An empty file list reads as a pass, so run the canary first.

```sh
# canary: any output means the YAML file list is empty
git ls-files --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' | awk 'END { if (NR == 0) print "canary: no YAML files listed" }'
```

## Dates and Versions

Read and measured 2026-12-11. The cache tests ran on GitLab CE 19.6.3 with a docker-executor cache and Runner 19.6.x [GL-F48]. Distributed S3 and GCS caches, and gitlab.com, were not measured. Re-check a row when GitLab ships a minor release, or after 3 months.

| Fact | Where |
|---|---|
| The cache key gets the `-protected` suffix when the ref is protected, or when a Maintainer or Owner starts the pipeline | [GL-F35] |
| Untagged jobs on GitLab.com run on `saas-linux-small-amd64` with image `ruby:3.1` | [GL-F36] |

Local facts, not in the registry. Read or measured 2026-12-11.

| Fact | Value (as of 2026-12) | Source |
|---|---|---|
| `ci_separated_caches` | Default `true` on CE 19.6.3 (measured). Only Owners and admins can see the field | [projects API](https://docs.gitlab.com/api/projects/) |
| Cache limits | 4 caches per job; `key:files` up to 10 entries; `fallback_keys` up to 5; hosted cache contents are removed when not updated for 14 days | [caching](https://docs.gitlab.com/ci/caching/) |
| Cache poisoning, issue 494478 | Closed 2026-01-05. The shipped fix was not read, so `cache: []` in a credential job (GL-SEC-05) holds either way | [issue](https://gitlab.com/gitlab-org/gitlab/-/issues/494478) |
| Trivy compromise | On 2026-03-19, 76 of 77 Trivy GitHub Action version tags were force-pushed and a trojanized Trivy `0.69.4` was published. GitLab's block list covers image tags `aquasec/trivy:0.69.4` to `0.69.6` | [GitLab post](https://about.gitlab.com/blog/pipeline-security-lessons-from-march-supply-chain-incidents/) |
| Image pins in official GitLab components | 19 `:latest` and 0 digest defaults (measured) | read from the public components |
| Runner patch levels | 19.4.6, 19.5.5 and 19.6.2 (2026-12-02) confine cache archive paths. 19.4.0 added the credential-helper allowlist | [Runner changelog](https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/CHANGELOG.md) |
| Runner platform mismatch | `image:docker:platform` fails on a mismatch from Runner 19.5.0 | [Runner changelog](https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/CHANGELOG.md) |

No ID of this file is retired.

## Caches

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GL-SEC-15 | Never set `cache:unprotect: true`, and keep the project setting `ci_separated_caches` at `true` (settings row). | `unprotect: true` lets "users without access to protected branches ... read and write to cache keys used by protected branches". The YAML section carries no warning of its own, and an agent reaches for the key to "fix" a cache miss. `ci_separated_caches` is the project switch behind the suffix [GL-F35]. | See block GL-SEC-15. The grep prints nothing, and the API read prints `true`. | MUST |
| GL-SEC-16 | Build cache keys from `$CI_COMMIT_REF_SLUG`, never from `$CI_COMMIT_REF_NAME` or `$CI_COMMIT_BRANCH`. | A key cannot contain `/` or `%2F`, so `feat/x` breaks the key. The schema accepts the wrong form. | See block GL-SEC-16. It prints nothing. | MUST |
| GL-SEC-17 | Key caches by content: use `cache:key:files` (up to 10 entries) with `prefix: $CI_JOB_NAME` or another per-job prefix. Give consuming jobs `policy: pull`, and give each key one `pull-push` producer. Use `fallback_keys` only for keys of the same trust. Keep to at most 4 caches per job. | A lockfile change invalidates the cache. Jobs with different `paths` that share a key overwrite each other. Fewer writers means less poisoning surface. This rule is about build caches: a run-scoped cache follows TEL-CI-10 against TEL-BUILD-01. | See block GL-SEC-17: it flags constant keys. Reading check: each `cache:` has `files` and `policy`. | SHOULD |

```sh
# GL-SEC-15: unprotected caches; prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' | xargs -0 -r grep -n -H -E -e 'unprotect:[[:space:]]*true' --
# GL-SEC-15: the project setting; prints true
curl -s -H "PRIVATE-TOKEN: $T" "$GL/api/v4/projects/$ID" | jq -r '.ci_separated_caches'
# GL-SEC-16: ref-name keys; prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' | xargs -0 -r grep -n -H -E -e '(key|prefix):.*CI_COMMIT_(REF_NAME|BRANCH)([^A-Z_]|$)' --
# GL-SEC-16: GitHub cache keywords; prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' | xargs -0 -r grep -n -H -E -e 'restore-keys|hashFiles' --
# GL-SEC-17: constant cache keys; each needs a content key
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' | xargs -0 -r grep -n -H -E -e '^[[:space:]]+key:[[:space:]]+[A-Za-z0-9_-]+[[:space:]]*$' --
```

## Images and Runners

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GL-SEC-18 | Never reference an image as `:latest`, untagged, or by bare name. This applies to job images, `default:` images, `services:` and component input defaults. Test fixtures under `tests/` that hold no credential are exempt. Release helpers and component templates are not. | Tags are mutable: on 2026-03-19 attackers force-pushed 76 of 77 Trivy Action version tags and published a trojanized Trivy `0.69.4` (as of 2026-12). In a registry experiment, `:latest` returned new content while the old digest returned the old content. Measured: 4 of 5 image references in the agent's GitLab cold drafts floated, and official components carry 19 `:latest`. | See block GL-SEC-18. The first command lists bare, `:latest` and variable references. It also lists non-image `name:` keys: read and skip those. The tag test needs a numeric tag at the end of the value with no `/` after it, so a registry port does not count as a tag. The second prints nothing. Reading check: list `services:` blocks and read each bare list item (`- postgres`), because a line grep cannot tell a service name from another one-word list item. | MUST |
| GL-SEC-19 | Pin images as `name:tag@sha256:DIGEST` (64 hex) and run an updater that bumps the digests. Build image references from `$[[ inputs.* ]]` directly, or from the GitLab-set prefixes: `$CI_REGISTRY_IMAGE`, `$CI_DEPENDENCY_PROXY_GROUP_IMAGE_PREFIX`, `$CI_DEPENDENCY_PROXY_DIRECT_GROUP_IMAGE_PREFIX`, `$CI_TEMPLATE_REGISTRY_HOST`. Never build them from a variable that a project, group or pipeline variable can override. A component exposes registry, name, tag and digest inputs. | GitLab says "Use SHA digests for Docker images whenever possible" and "avoid using variables in container references". A YAML `variables:` value is outranked by pipeline variables, so `image: $RUBY_IMAGE` is overridable even when the YAML sets it from an input. A tag pulled through the dependency proxy is still mutable, and only the digest freezes the content. SHOULD, not MUST: the docs say "whenever possible", and GL-SEC-10 closes the override path. | See block GL-SEC-19: it prints nothing. Also confirm that a `renovate.json` or a similar updater covers `.gitlab-ci.yml`. | SHOULD |
| GL-SEC-20 | In a project pipeline, set `tags:` and `image:` on every job, or once in `default:`. Never rely on the untagged runner or on the default image. A component template leaves `tags:` to its consumer and is out of scope. | As of 2026-12, untagged jobs on GitLab.com run on `saas-linux-small-amd64` with `ruby:3.1` [GL-F36], and the docs say "The machine type and underlying processor type might change". On self-managed, the untagged target is whichever runner ticks "Run untagged jobs", so the trust level of that job cannot be read from the YAML. | See block GL-SEC-20. It is a per-job check, because a per-file grep lets one tagged job hide untagged ones: it prints each job with no `tags:` in a file whose `default:` has none. A job that gets `tags` through `extends` is printed, so read it and skip. Reading check: `default:` or each job carries `image:` too. | SHOULD |
| GL-SEC-21 | On self-managed runners, make runners that serve untrusted projects ephemeral or turn "Run untagged jobs" off. Limit privileged runners to protected refs. Leave `if-not-present` out of `allowed_pull_policies` on mixed-trust runners. Restrict `allowed_images` to the approved registry. Treat `allowed_docker_credential_helpers` as an allowlist. Run Runner 19.4.6, 19.5.5 or 19.6.2 or later. In YAML, use `pull_policy: always` for private images on shared runners. Runner-config row. | A non-ephemeral runner lets one repository's job compromise another's. `if-not-present` lets a user without registry rights run a cached private image. The 2026-12-02 patches confine cache archive paths. `if-not-present` is fine for a public, digest-pinned image, because a digest protects content and not authorization. | See block GL-SEC-21. Reading check of `config.toml`. | SHOULD |

```sh
# GL-SEC-18: image and name lines that are bare, latest or a variable; read each and skip non-image name keys
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' ':(exclude,glob)**/tests/**' | xargs -0 -r grep -n -H -E -e '^[[:space:]]*-?[[:space:]]*(image|name):[[:space:]]' -- | grep -v -E '@sha256:|[$][[]|:[0-9][A-Za-z0-9._-]*[[:punct:]]?[[:space:]]*(#.*)?$'
# GL-SEC-18: explicit latest tags; prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' ':(exclude,glob)**/tests/**' | xargs -0 -r grep -n -H -E -e '(image|name|default):[^#]*:latest' --
# GL-SEC-19: image references built from a variable outside the allowed prefixes; prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' | xargs -0 -r grep -n -H -E -e '(^|[[:space:]-])(image|name):[^#]*[$][{]?[A-Za-z_]' -- | grep -v -E 'CI_REGISTRY_IMAGE|CI_DEPENDENCY_PROXY_(DIRECT_)?GROUP_IMAGE_PREFIX|CI_TEMPLATE_REGISTRY_HOST|CI_COMMIT_SHA'
# GL-SEC-20: jobs without tags in a project pipeline file; project pipelines only, not component templates
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob)**/.gitlab-ci.yaml' ':(glob)**/.gitlab/ci/**/*.yml' ':(glob)**/.gitlab/ci/**/*.yaml' ':(glob)**/*.gitlab-ci.yml' | xargs -0 -r python3 -I "$CHECKS"/gl_lint.py tags
# GL-SEC-21: the runner configuration and version, run on the runner host
gitlab-runner lint
gitlab-runner --version
```

## Downloads

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GL-SEC-22 | Never pipe or substitute a download into a shell (`curl \| sh`, `sh -c "$(curl ...)"`, `bash <(curl ...)`, `eval "$(wget ...)"`). Download a tool in `script:` only as follows. Put an exact version in the URL. Commit the checksum in the repository, and never fetch it from the same host. Check it with a failing verify: `curl -fsSLo f URL && echo "SHA256  f" \| sha256sum -c -`. Prefer a digest-pinned image that already contains the tool, and use lockfiles for language packages. The checksum step is MUST in a job that holds a credential (GL-SEC-05 sense) and SHOULD in other jobs. | GitLab says "IMPORTANT: Always verify checksums". The March 2026 incidents replaced the artifact behind a stable name (as of 2026-12). This is the GitLab twin of the GHA-PIN installer row. The pipe-to-shell ban stays MUST everywhere. The checksum is MUST only where a tampered binary meets a credential: the official OpenTofu component downloads `oras` and `opa` with no checksum, and three of those jobs then run `oras login` with a password, so a blanket MUST would contradict GitLab's own exemplar. | See block GL-SEC-22. The first command prints nothing. Each hit of the second is followed by `sha256sum -c`, `gpg --verify` or `cosign verify-blob`. A miss inside a credential job is a MUST violation. | MUST: no pipe-to-shell anywhere, and checksums in credential jobs; SHOULD: checksums elsewhere |

```sh
# GL-SEC-22: a download piped or substituted into a shell; prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' | xargs -0 -r grep -n -H -E -e '(curl|wget)[^|#]*[|][[:space:]]*(sudo([[:space:]]+-[A-Za-z]+)*[[:space:]]+)?(ba|z|da)?sh([^A-Za-z]|$)|((ba|z|da)?sh|source|[.]|eval)[[:space:]]+(-c[[:space:]]+)?[[:punct:]]?([$][(]|<[(])[[:space:]]*(curl|wget)' --
# GL-SEC-22: downloads written to a file; each is followed by a checksum or signature check
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' | xargs -0 -r grep -n -H -E -e 'wget[^#]*-O|curl[^#]*-[A-Za-z]*o[[:space:]]' --
```

## Wrong and Right

```yaml
# GL-SEC-16: wrong, a branch name with a slash breaks the key
cache:
  key: $CI_COMMIT_REF_NAME
# GL-SEC-16: right, a slug keyed by the lockfile
cache:
  key:
    files: [package-lock.json]
    prefix: $CI_JOB_NAME
```

```yaml
# GL-SEC-18, GL-SEC-19: wrong, a bare name floats
build:
  image: python
# GL-SEC-18, GL-SEC-19: right, a tag and a digest; the version here is an example
build:
  image: python:3.13.1@sha256:0000000000000000000000000000000000000000000000000000000000000000
```

```yaml
# GL-SEC-20: wrong, no tags, so the trust level of the runner cannot be read from the YAML
build:
  script: make
# GL-SEC-20: right
build:
  tags: [saas-linux-small-amd64]
  image: python:3.13.1
  script: make
```

```yaml
# GL-SEC-22: wrong, the script runs whatever the host serves today
install:
  script:
    - curl -sSL https://example.com/install.sh | sh
# GL-SEC-22: right, an exact version and a committed checksum that fails the job
install:
  script:
    - curl -fsSLo tool.tgz https://example.com/tool-1.2.3.tgz
    - echo "0000000000000000000000000000000000000000000000000000000000000000  tool.tgz" | sha256sum -c -
```

## What Agents Get Wrong Here

1. **Convenience default.** It writes the shortest thing that runs: `:latest` or a bare tag on 4 of 5 image references (measured), untagged jobs, `curl | sh`, and `unprotect: true` to "fix" a cache miss. The schema passes all of them. Check: the GL-SEC-18, GL-SEC-20, GL-SEC-22 and GL-SEC-15 blocks.
2. **GitHub transfer.** It writes `key: $CI_COMMIT_REF_NAME` (from `github.ref_name`), and `restore-keys` or `hashFiles` in `.gitlab-ci.yml`. Check: the two GL-SEC-16 commands.
3. **Stale era and recall as current.** It pins a tool version from memory, and trusts a tag as immutable after the March 2026 incidents. Check: the GL-SEC-19 block, and the updater read in its verification.
4. **Schema "ok" taken as proof.** `check-jsonschema` passed `:latest`, variable images, `curl | sh` and `$CI_COMMIT_REF_NAME` keys. Check: run the blocks above, and leave the gate itself to GL-GATE.
