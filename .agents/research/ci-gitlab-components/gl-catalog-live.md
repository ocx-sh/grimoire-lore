---
title: CI/CD Catalog publishing, tag forms, version immutability and consumer pins, measured on a real GitLab 19.6.3 instance
topic: gl-catalog-live (decides GL-CAT-05, -06, -10, -12, -16 of ci-gitlab-components)
agent: gl-catalog-live (wave-2 deep-dive researcher)
model: sonnet
date_researched: 2026-12-11
sources_count: 13
scope: |
  Covers what the Catalog accepts on release for five tag forms, whether a consumer pin `@x.y.z` can move,
  `$CI_SERVER_FQDN` / `CI_CATALOG_ROOT` in includes, integrity, and Renovate handling of SHA-pinned component includes.
  Measured on GitLab CE 19.6.3 (gitlab.com is 19.7 as of 2026-12, a one-minor gap). Does NOT cover: GitLab Ultimate/Premium
  features, a Developer-role attacker, gitlab.com behaviour, Renovate's actual file rewrite (UNVERIFIED), Functions.
---

# CI/CD Catalog on a live instance (2026-12-11)

## Table of contents
1. Summary
2. Findings (2.1 setup, 2.2 tag forms, 2.3 resolution, 2.4 mutability, 2.5 remote include and CI_CATALOG_ROOT, 2.6 release image, 2.7 Renovate)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary
- The Catalog accepts `1.0.0`, `v1.0.0`, `1.0.1-rc.1` and `1.0.0+build.1`. It rejects `1.0` with HTTP 422. The server's own error text allows a lowercase `v` prefix.
- The docs fetched say only "must be tagged with a semantic version" and never mention `v`; the observed behaviour contradicts the "no `v` prefix" SHOULD in GL-CAT-06, so demote that sub-point.
- A rejected release leaves the tag in the repository: tag `1.0` stayed, and `@1.0` then resolved to that tag, not to a Catalog partial version.
- `1.0.0+build.1` creates a Catalog version named `1.0.0` that duplicates the real `1.0.0` entry. Forbid `+` build metadata in release tags.
- A pinned `@1.0.0` MOVED. After delete and re-push of tag `1.0.0` on another commit, the consumer include resolved to the new commit. GL-CAT-10's MUST is backed by an observed mutable version.
- Protected tag `*` (create: Maintainers) did not stop this. A Maintainer deleted a protected tag over the API (204) and re-created it on another commit. Only an in-place force-push over an existing protected tag was rejected.
- Deleting a tag deletes its release; the Catalog entry for that tag was removed and re-created on re-push with a new `releasedAt`.
- `@1` and `@~latest` resolved to the highest stable release (1.1.0); pre-release `1.0.1-rc.1` was not picked.
- `$CI_SERVER_FQDN` expands inside `include:component` and inside an `include:remote` URL on 19.6.3, although the includes page's variable list does not name it.
- `CI_CATALOG_ROOT` is undefined on CE 19.6.3: `component: $CI_CATALOG_ROOT/...` fails with "the component path is not supported". Do not use it outside gitlab.com.
- A wrong `integrity:` on `include:remote` fails the pipeline with "failed integrity check!"; a branch URL (`/-/raw/main/`) returns whatever `main` holds now.
- The pinned release image `registry.gitlab.com/gitlab-org/cli:v1.138.0` released four tags on 19.6.3 without `latest`. GL-CAT-05 stands.
- Renovate 45.28.5 `gitlabci` bumps tag-pinned components (`5.1.0` to `5.3.0`) and needs no custom manager for them; it does NOT bump `@<sha> # x.y.z`: literal host gives `skipReason: invalid-value`, `$CI_SERVER_FQDN` gives lookup `no-result`.
- `registryAliases: {"$CI_SERVER_FQDN": "gitlab.com"}` fixes the host for built-in lookups (observed `registryUrls: ["https://gitlab.com"]`). A `customManagers` regex bumps SHA plus comment (lookup measured; file rewrite UNVERIFIED).

## Findings

### 2.1 Setup and gap to gitlab.com
- Instance: `gitlab/gitlab-ce:19.6.3-ce.0` digest `sha256:e77539eb7fdda954ae9abee29c893656b3e9978e123765bab4c409e742a1bc1e` ([tags](https://hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?page_size=100&name=19.) listed 19.6.3 as the newest 19.x, 2026-12-09). `GET /api/v4/version` returned `19.6.3`, revision `63db1938977`.
- Runner `gitlab/gitlab-runner:v19.6.0` (digest `sha256:fb454a097fd2...`, same minor), docker executor, socket mounted, network mode the research network. Release image `registry.gitlab.com/gitlab-org/cli@sha256:c44c8cc7247e1a42709bb913465a874e884cf576165539fb6eae0eaecd75309a` (v1.138.0). Renovate `ghcr.io/renovatebot/renovate:latest` = 45.28.5, digest `sha256:17338ec30fbcd96e7f3bd49ce8160672a9dd1ddd7b3217dd5efdad3b718d53b4`.
- Gap: gitlab.com ran 19.7 per the existing consolidation; CE is not Premium/Ultimate, and `external_url` was `http`. Catalog code is shared, but gitlab.com-only settings (CI_CATALOG_ROOT, see 2.5) are not covered.
- Scratch: `scratch/gl-catalog-live/` (`versions.txt`, `api.sh`, `gql.sh`, `lint.sh`). The repo `.git` of the throwaway project was removed after the run; its files stay.

### 2.2 Which tag forms publish
Catalog project `root/catalog-demo` with `templates/lint.yml` and `templates/build.yml`, a README, a description, and this release job (as the docs require, a `release:` keyword on a tag pipeline: ["You must use the `release` keyword ... not the Releases API"](https://docs.gitlab.com/ci/components/)):

```yaml
variables:
  RELEASE_IMAGE: registry.gitlab.com/gitlab-org/cli:v1.138.0
create-release:
  stage: deploy
  image: $RELEASE_IMAGE
  rules:
    - if: $CI_COMMIT_TAG
  script: echo "releasing $CI_COMMIT_TAG"
  release:
    tag_name: $CI_COMMIT_TAG
    description: "release $CI_COMMIT_TAG"
```

Catalog enabled with GraphQL `catalogResourcesCreate`. Five tags pushed to one commit:

| Tag | Pipeline | Release | In `ciCatalogResources` versions |
|---|---|---|---|
| `1.0.0` | success | created | `1.0.0` |
| `v1.0.0` | success | created | `v1.0.0` |
| `1.0.1-rc.1` | success | created | `1.0.1-rc.1` |
| `1.0.0+build.1` | success | created | listed as `1.0.0`, path `/tags/1.0.0` (a duplicate) |
| `1.0` | FAILED | none | absent |

Failure text for `1.0` (`scratch/gl-catalog-live/trace-tag-1.0.txt`), from `POST /api/v4/projects/root%2Fcatalog-demo/releases`: `422 {message: Semver must follow semantic version}. Use a MAJOR.MINOR.PATCH tag such as 1.0.0, v1.0.0, or 1.0.0-alpha. Only a lowercase v prefix is allowed, and numeric identifiers must not have leading zeros. See https://docs.gitlab.com/ci/components/#semantic-versioning.` The docs page fetched lists `1.0.0`, `2.3.4`, `1.0.0-alpha` and omits the `v` rule ([components](https://docs.gitlab.com/ci/components/)), so the server is the source for the `v` rule (documentation gap, 2026-12-11).

Raw outputs: `catalog-gql-1.json`, `catalog-gql-final.json`, `pipelines.txt`, `releases.txt`. Query used:
`query{ciCatalogResources{nodes{fullPath versions{nodes{name path components{nodes{name includePath}}}}}}}`. The field `latestVersion` does not exist on `CiCatalogResource` in 19.6.3.

### 2.3 Resolution of the pins
Consumer project, check by the CI lint API (`POST /projects/2/ci/lint`, `include:component: $CI_SERVER_FQDN/root/catalog-demo/lint@<ref>`; `lint.sh`). After a second commit C2 tagged `1.1.0`:

| Pin | Resolved blob | Note |
|---|---|---|
| `@1.1.0` | C2 | |
| `@1` | C2 | partial version, highest stable |
| `@~latest` | C2 | |
| `@1.0` | C1 | the failed stray tag `1.0` shadows the partial version |
| `@main` | C2 | branch, mutable |
| `@9.9` | error | `content not found` |

Matches the documented priority "commit SHA, tag, branch, `~latest`/partial", and ["Pre-release versions are never fetched when using partial version selection"](https://docs.gitlab.com/ci/components/) (`1.0.1-rc.1` was never selected). Files: `resolve-1.txt`, `resolve-2.txt`.

### 2.4 Can a pin move? Yes
Sequence (`mutate-tag.txt`): `@1.0.0` at C1 (`2c2e52c1`). `DELETE /projects/1/repository/tags/1.0.0` returned 204; `GET /releases/1.0.0` returned 404 (the release is gone too, as [the releases page](https://docs.gitlab.com/user/project/releases/) says: deleting a tag also deletes its release). Re-push of `1.0.0` on C2 (`76cba1b`) ran the tag pipeline and re-created the release (`released_at 2026-12-11T12:06:34Z`). `@1.0.0` then resolved to blob `76cba1b`: the same pin text now yields different code. The Catalog now listed two entries named `1.0.0` (the `+build.1` release and the new one).

Protected tags (`protected-tags.txt`): `POST /projects/1/protected_tags name=* create_access_level=40`, then user `maint` as Maintainer:

| Action by Maintainer on a protected `*` tag | Result |
|---|---|
| `DELETE .../tags/1.0.0` | 204 |
| push new tag `2.0.0` | accepted |
| `git push -f` `2.0.0` to another commit | `pre-receive hook declined` |
| `DELETE` then push `2.0.0` at another commit | accepted, `2.0.0` now at `2c2e52c1` |

So tag protection narrows WHO can move a tag, not whether it can move. The releases page only shows protection as a role limit ("protecting the tag with a wildcard (`*`)", [releases](https://docs.gitlab.com/user/project/releases/)). Not tested: Developer role, admin-only protection, GitLab Premium settings, a group-level push rule. Neither the components page nor the releases page claims Catalog immutability (the components page only says "Components released ... must be tagged with a semantic version").

### 2.5 `$CI_SERVER_FQDN`, `CI_CATALOG_ROOT`, remote includes
`remote-and-root.txt`, `integrity-wrong.txt`:
- `include: remote: 'http://$CI_SERVER_FQDN/root/catalog-demo/-/raw/main/templates/lint.yml'` is valid and expands to the instance host; the [includes page](https://docs.gitlab.com/ci/yaml/includes/) lists `CI_PROJECT_*`, `CI_PIPELINE_SOURCE`, `CI_PIPELINE_TRIGGERED`, `CI_COMMIT_REF_NAME` and does not name `CI_SERVER_FQDN`, so its use is observed, not documented.
- `component: $CI_CATALOG_ROOT/root/catalog-demo/lint@1.1.0` fails: `Component '/root/catalog-demo/lint@1.1.0' - the component path is not supported`. The variable expanded to empty. The text of [issue 479287](https://gitlab.com/gitlab-org/gitlab/-/issues/479287) fetched is a proposal plus a release note saying "All GitLab.com components now use CI_CATALOG_ROOT"; it gives no version or open/closed state, and a search of `lib`, `app`, `ee`, `config` of the 19.6.3 image found no `CI_CATALOG_ROOT`. Treat it as gitlab.com-only, not shipped on self-managed 19.6.3. NOT MEASURED on gitlab.com (needs a gitlab.com pipeline).
- A wrong hash: `Remote file ... failed integrity check!`, valid=false ([yaml include:remote](https://docs.gitlab.com/ci/yaml/#includeremote): the pipeline fails on a mismatch).
- `/-/raw/main/` returned the file at `main` HEAD at lint time (it had picked up the `lint v2` edit): a branch URL is a moving target.

### 2.6 Release image
The job ran `release:` with `registry.gitlab.com/gitlab-org/cli:v1.138.0` and the log shows `Release created: url=...` for four tags. The `release` docs say the job needs the `glab` CLI in `$PATH` and suggest `registry.gitlab.com/gitlab-org/cli:latest` ([yaml release](https://docs.gitlab.com/ci/yaml/#release)); a pinned tag works the same. The docs' own example uses `latest`, which GL-CAT-05 forbids. `release-cli` was not run (NOT MEASURED; the existing consolidation covers its 18.0 deprecation).

### 2.7 Renovate (45.28.5, `--platform=local`, `dryRun: lookup`)
Fixture: `scratch/gl-catalog-live/renovate-fixture/.gitlab-ci.yml` (two SHA pins with `# x.y.z` comments, one tag pin, one `image:`), real public tags of `components/opentofu` read from [gitlab.com API](https://gitlab.com/api/v4/projects/components%2Fopentofu/repository/tags?per_page=6) (5.3.0 `bd5d7b69...`, 5.1.2 `7909d36e...`, 5.2.0 `8c42873f...`). Command (`renovate-run.sh`): `docker run --rm -v $PWD:/repo ghcr.io/renovatebot/renovate:latest renovate --platform=local` with `RENOVATE_CONFIG_FILE`.

| Case, built-in `gitlabci` manager only | Observed |
|---|---|
| `gitlab.com/components/opentofu/fmt@5.1.0` | update to `5.3.0`, `depType: repository`, datasource `gitlab-tags` |
| `$CI_SERVER_FQDN/...@5.1.2` | `registryUrls: ["https://$CI_SERVER_FQDN"]`, `Failed to look up gitlab-tags package components/opentofu: no-result` |
| `gitlab.com/...@<40-hex> # 5.2.0` | `skipReason: invalid-value`, comment ignored |
| `$CI_SERVER_FQDN/...@<40-hex> # 5.1.2` | `no-result` warning |
| `registryAliases: {"$CI_SERVER_FQDN":"gitlab.com"}` | tag pin `@5.1.2` gets `registryUrls: ["https://gitlab.com"]` and `newValue 5.3.0` |

The [gitlabci manager page](https://docs.renovatebot.com/modules/manager/gitlabci/) documents `repository` depType as the component reference, datasources `docker` and `gitlab-tags`, and `registryAliases` for predefined variables; it says nothing about SHA pins with comments, which the run confirms are unsupported.

Custom manager (`cfg-custom2.json`), based on the [customManagers docs](https://docs.renovatebot.com/configuration-options/#custommanagers) (needs `datasource`, `depName`/`packageName`, `currentValue`):

```json
{
  "enabledManagers": ["gitlabci", "custom.regex"],
  "registryAliases": { "$CI_SERVER_FQDN": "gitlab.com" },
  "customManagers": [{
    "customType": "regex",
    "managerFilePatterns": ["/(^|/)\\.gitlab-ci\\.ya?ml$/", "/(^|/)\\.gitlab/.+\\.ya?ml$/"],
    "matchStrings": ["component:\\s*[^/\\s]+/(?<depName>[^@\\s]+)/[^/@\\s]+@(?<currentDigest>[a-f0-9]{40})\\s+#\\s*(?<currentValue>\\d+\\.\\d+\\.\\d+\\S*)"],
    "datasourceTemplate": "gitlab-tags",
    "registryUrlTemplate": "https://gitlab.com",
    "versioningTemplate": "semver"
  }],
  "packageRules": [{
    "matchManagers": ["gitlabci"], "matchDepTypes": ["repository"],
    "matchCurrentValue": "/^[a-f0-9]{40}$/", "enabled": false
  }]
}
```

Observed: both SHA lines extracted (`currentValue 5.1.2` / `5.2.0`, `currentDigest` set) with `newValue 5.3.0` and `newDigest bd5d7b69e6ae094aeb19c89b9c03906baeb7d8ae` (the true 5.3.0 commit); the built-in duplicates showed `skipReason: disabled`; zero `no-result` warnings. Pitfalls: `depName` is the project path (the last path segment is the component name and stays out); `registryUrlTemplate` is one fixed host, so one manager block per instance. UNVERIFIED: the rewritten file text (an `autoReplaceStringTemplate` I first used was dropped since `registryHost` is not a documented variable; the docs fetched give no default replacement rule for regex managers) because local mode creates no branch. Settle with `renovate --platform=local --dry-run=full` on a hosted fork, or a run against the local CE with `RENOVATE_PLATFORM=gitlab` and `RENOVATE_ENDPOINT`.

## Normative guidance candidates

1. **GL-CAT-06 (decided: MUST gate stays, "no `v` prefix" is dropped).** Gate the release job and a failing `.pre` job on one anchored pattern: `SEMVER_TAG: '/^v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-[0-9A-Za-z.-]+)?$/'`. Pick one form per project (bare `x.y.z` recommended, because the docs show it); never mix `1.0.0` and `v1.0.0`. Rationale: 19.6.3 accepts both, and a mixed set lists two versions of one release. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE 'SEMVER_TAG|CI_COMMIT_TAG =~'` shows the pattern with `^` and `$` anchors and no `\+`.
2. **GL-CAT-06a (new, MUST).** The release pattern excludes `+build` metadata and two-part tags (`1.0`). Rationale: `1.0.0+build.1` created a second Catalog version named `1.0.0`; a failed `1.0` release left a tag that shadows `@1.0`. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE 'SEMVER_TAG:' | grep -F '+'` is empty; and `git ls-remote --tags <url> | grep -E 'refs/tags/[0-9]+\.[0-9]+$'` is empty.
3. **GL-CAT-10 (confirmed MUST, backed by an observed mutable version).** Pin third-party components to a 40-hex SHA with `# x.y.z`. Rationale: a Maintainer's delete and re-push moved `@1.0.0` to a new commit, protected `*` tags included. An exact tag is acceptable only for components your own organisation maintains AND controls Maintainer membership of. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE 'component:' | grep -vE '@[0-9a-f]{40}( |$)'` lists only own-organisation components.
4. **GL-CAT-10a (new, SHOULD).** For own components, restrict tag creation to the release role (`POST /projects/:id/protected_tags name='*' create_access_level=40`) AND keep the Maintainer set small; document that protection does not stop delete-and-recreate. Verify: `GET /projects/:id/protected_tags` returns a `*` entry.
5. **GL-CAT-11 (unchanged, consequence).** `@~latest`, `@1` and `@1.0` are mutable by design; never in committed production includes. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE 'component:.*@(~latest|[0-9]+(\.[0-9]+)?)([[:space:]]|$)'` is empty.
6. **GL-CAT-12 (decided, MUST stays; text amended).** Prefer `include:local` or a SHA-pinned component. If `include:remote` is unavoidable: URL has a commit SHA, `integrity: 'sha256-...'` is set (observed to fail the pipeline on a wrong hash), and the host is written `$CI_SERVER_FQDN` (observed to expand on 19.6.3) only when the file lives on the same instance. Never use `CI_CATALOG_ROOT` (not defined on 19.6.3). Verify: existing GL-CAT-12 count grep, plus `git ls-files -z '*.yml' | xargs -0 -r grep -nF 'CI_CATALOG_ROOT'` is empty.
7. **GL-CAT-05 (decided, SHOULD stays).** `RELEASE_IMAGE: registry.gitlab.com/gitlab-org/cli:vX.Y.Z`; v1.138.0 released on 19.6.3. Verify: the existing GL-CAT-05 grep.
8. **GL-CAT-16 (decided: CONSIDER becomes SHOULD with a tested config; the rewrite is UNVERIFIED).** When Renovate is the update bot: set `registryAliases` for `$CI_SERVER_FQDN`, disable the built-in rule on 40-hex `currentValue`, and add the regex `customManagers` entry from Finding 2.7. Verify: `git ls-files -z 'renovate.json*' '.renovaterc*' '.gitlab/renovate.json*' | xargs -0 -r grep -nE 'custom\.regex|customType|registryAliases'` hits, and `renovate --platform=local` logs a `currentDigest` for every SHA-pinned include.
9. **GL-CAT-17 (new, SHOULD).** Before relying on a self-hosted Catalog pin, test it: `POST /projects/:id/ci/lint` with the include and compare the returned `blob` SHA with the one in the lockstep review. Verify: the blob URL in `includes[].blob` contains the pinned SHA.

## AI-agent angle
- **Model assumes `v1.0.0` is rejected, or that bare semver is required.** Both forms publish on 19.6.3. Check: the SEMVER_TAG grep in rule 1; a project mixing both is flagged by `git tag -l | grep -c '^v'` next to `git tag -l | grep -vc '^v'` both non-zero.
- **Model creates a release tag with `+build` or `1.0`.** Check: rule 2 greps.
- **Model treats a tag as immutable ("pinned at 1.0.0 is safe").** Observed false. Check: rule 3 grep.
- **Model writes `component: $CI_CATALOG_ROOT/...` from issue text.** Fails on self-managed. Check: the CI_CATALOG_ROOT grep.
- **Model writes `cli:latest` copied from the docs example.** Check: GL-CAT-05 grep.
- **Model assumes Renovate bumps SHA pins with comments out of the box.** It skips them. Check: dry-run log has `skipReason: invalid-value` or the custom manager is configured.
- **Model emits `autoReplaceStringTemplate` with an undocumented `{{registryHost}}`.** Check: grep the config for `registryHost`.

## Contested / evolving
- Immutability: no fetched GitLab doc claims it and the test shows none for Maintainers; may change (UNVERIFIED for versions after 19.6.3 and for gitlab.com 19.7).
- `v` prefix: docs omit it, server permits it (2026-12-11); the doc gap may be fixed.
- `CI_CATALOG_ROOT`: release note says all gitlab.com components use it; absent on CE 19.6.3. Likely to land on self-managed later; recheck each minor.
- Renovate component support is young; a native digest-plus-comment reader for `include:component` could replace the regex manager (UNVERIFIED trend).
- The `1.0.0+build.1` duplicate is probably a GitLab bug or a normalization choice; no source fetched says which.

## Sources
| URL | What | Date/era | Why |
|---|---|---|---|
| https://docs.gitlab.com/ci/components/ | Components and Catalog docs (primary) | 2026-12 | publish steps, semver rule, partial versions, priority order |
| https://docs.gitlab.com/ci/yaml/#release | `release` keyword (primary) | 2026-12 | glab in `$PATH`, `cli:latest` suggestion |
| https://docs.gitlab.com/ci/yaml/#includeremote | `include:remote` (primary) | 2026-12 | public URL, integrity, no auth |
| https://docs.gitlab.com/ci/yaml/includes/ | Includes and variables (primary) | 2026-12 | variable list for include |
| https://docs.gitlab.com/user/project/releases/ | Releases (primary) | 2026-12 | tag delete removes release, protection wording |
| https://gitlab.com/gitlab-org/gitlab/-/issues/479287 | CI_CATALOG_ROOT issue (primary) | 2024 to 2026 | claimed variable, no version stated |
| https://docs.renovatebot.com/modules/manager/gitlabci/ | Renovate gitlabci manager (primary) | 2026-12 | depTypes, datasources, registryAliases |
| https://docs.renovatebot.com/configuration-options/#custommanagers | customManagers (primary) | 2026-12 | regex manager groups and templates |
| https://hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?page_size=100&name=19. | CE image tags | 2026-12-09 | latest 19.x is 19.6.3 |
| https://hub.docker.com/v2/repositories/gitlab/gitlab-runner/tags?page_size=50&name=v19.6 | runner tags | 2026-12 | same-minor runner |
| https://registry.gitlab.com/v2/gitlab-org/cli/tags/list | glab image registry | 2026-12-11 | `v1.138.0` pull |
| https://gitlab.com/api/v4/projects/components%2Fopentofu/repository/tags | public tag list (read-only GET) | 2026-12-11 | real SHAs for the Renovate fixture |
| https://ghcr.io/renovatebot/renovate | Renovate container 45.28.5 | 2026-12-11 | tool under test |
| local: `scratch/gl-catalog-live/` | experiment logs | 2026-12-11 | every observed value above |
