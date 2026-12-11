---
title: "Consuming GitLab CI components and other includes safely: reference form, version resolution, pinning, trust"
topic: gl-component-consume
agent: gl-component-consume (deep-dive researcher, ci-gitlab-components group, wave 1)
model: sonnet
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers the consumer side as of 2026-12: `include: component` / `project` / `remote`
  reference forms, version resolution, pinning (SHA vs tag vs `~latest` vs partial),
  `include:integrity`, `include:cache`, protected-tag immutability, cross-instance
  mirroring, `$CI_SERVER_FQDN`, and what Renovate's gitlabci managers can bump.
  Does NOT cover authoring a component (spec:inputs, templates/, release), Catalog
  publishing, or CI Functions (other dives). GitLab docs fetched are the 19.x-era pages.
  No GitLab token was available, so the CI Lint API was NOT run (see Unverified).
---

# Consuming GitLab CI components and other includes safely

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. Reference forms and version resolution
   2. Pin: SHA vs exact tag vs partial vs `~latest`
   3. Is a protected tag immutable?
   4. Reviewing a diff before a bump
   5. `include:remote`, `include:integrity` (conflict 26), `include:cache`
   6. `include:project` and `include:local`
   7. Merge, order, `rules:exists` traps
   8. Cross-instance consumption (mirroring)
   9. `$CI_SERVER_FQDN` in consumer includes
   10. Update bots: what Renovate can bump
   11. Local experiments
   12. Exemplar measurements
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- `include:integrity` exists: introduced GitLab 17.9, value is `sha256-<base64 SHA-256>`, applies to `include:remote` only, mismatch fails the pipeline (conflict 26 settled).
- Component version precedence is SHA, then tag, then branch, then `~latest` / partial semver; a 40-hex SHA is the only reference that cannot be moved.
- GitLab itself says "Pin CI/CD components to a specific commit SHA (preferred) or release version tag", tags only "if you trust the component maintainer", and "Avoid using `latest`".
- Decision: SHA pin is MUST for components you do not control; an exact full-semver tag is acceptable only for components your own organisation maintains behind protected tags.
- `~latest`, `1`, `1.2` and branch names MUST NOT appear in production pipelines; partial versions work only for Catalog-published components and skip pre-releases.
- A protected tag is not documented as immutable: it limits who may create or delete; Maintainers can unprotect then delete or recreate. Only a SHA is immutable.
- Nothing notifies a consumer when an included file changes; review the diff between the pinned and the new SHA before every bump.
- `include:remote` is unauthenticated, unversioned URL fetch: forbid it, or require `integrity` on an immutable URL, or vendor the file with `local:`.
- Components resolve only on the same instance: self-managed must pull-mirror, re-add the project description, mark it a catalog resource, and release a tag pipeline.
- Always write the host as `$CI_SERVER_FQDN`, never a literal; a literal `gitlab.com` breaks on every mirror.
- `include:project`: use a full 40-char SHA, or a fully qualified `refs/tags/...`; a short ref matching both a branch and a tag resolves to the tag.
- Renovate's gitlabci manager bumps component tags (datasource gitlab-tags, versioning semver-partial) but sets no digest field; `pinDigests` is documented only for `include:project`. SHA-pinned components therefore need a manual or scripted bump.
- Renovate cannot expand `$CI_SERVER_FQDN`; configure `registryAliases` or it cannot find the registry.
- Local tools do not enforce trust: gitlab-ci-local 4.78.0 and the vendor.gitlab-ci schema accept a wrong `integrity` hash and every version form; enforce rules with grep or CI policy.
- Exemplars do not follow the docs: 0 of 5 re-measured clones pin a component to a SHA, and two READMEs show `@~latest`.

## Findings

### 1. Reference forms and version resolution

Form: `<fully-qualified-domain-name>/<project-path>/<component-name>@<specific-version>`, e.g. `$CI_SERVER_FQDN/my-org/security-components/secret-detection@1.0.0`. The component name maps to `templates/<name>.yml` or `templates/<name>/template.yml`. [components docs](https://docs.gitlab.com/ci/components/) (fetched 2026-12-11; local copy of the same page scratch `gl-inputs-contract/doc_ci_components__index.md:150-215`).

Resolution order, highest priority first ([components docs, "Component versions"](https://docs.gitlab.com/ci/components/)):

1. Commit SHA. "If a tag and commit SHA exist with the same name, the commit SHA takes precedence over the tag."
2. Tag. Components released to the Catalog "must be tagged with a semantic version".
3. Branch name. "If a branch and tag exist with the same name, the tag takes precedence over the branch."
4. `~latest` or a partial semantic version: selects the latest matching version published in the Catalog.

Further facts from the same page:

- Partial versions (`1`, `1.2`, `~latest`) work only with published Catalog components, not plain project components. Example on the page: `1` selects `1.2.0`, `1.1` selects `1.1.1`, `~latest` selects `2.1.0`.
- "Pre-release versions are never fetched when using partial version selection." To use `1.0.1-rc` give the full version.
- The "content not found" error appears when `~latest` or a partial version references a project that is not a published Catalog project; fix by publishing a release. (Page text is paraphrased from the fetch; the exact phrase is not quoted because the fetch tool limits quotes to 125 characters.)
- "You can only reference components in the same GitLab instance as your project."
- Version via SHA or branch "might not be published in the CI/CD catalog, but could be used for testing".

Wrong versus right:

```yaml
# WRONG: moves silently, includes breaking majors
include:
  - component: $CI_SERVER_FQDN/acme/comps/lint@~latest
  - component: $CI_SERVER_FQDN/acme/comps/build@1.2
  - component: $CI_SERVER_FQDN/acme/comps/deploy@main
# RIGHT: immutable, tag kept as a reviewer comment
include:
  - component: $CI_SERVER_FQDN/acme/comps/lint@e3262fdd0914fa823210cdb79a8c421e2cef79d8  # 1.2.3
```

Because SHA outranks tag of the same name, a ref spelled like a 40-hex string is always a SHA; never name a tag with a hex string.

### 2. Pin: SHA vs exact tag vs partial vs `~latest`

- Components docs, "For component users": "Pin CI/CD components to a specific commit SHA (preferred) or release version tag to ensure the integrity of the component used in a pipeline. Only use release tags if you trust the component maintainer. Avoid using `latest`." [components docs](https://docs.gitlab.com/ci/components/)
- Pipeline security page shows three safe forms (`ref:` SHA "Pin to a specific commit", `ref: v2.1.0` "Pin to a protected tag", `version: '1.2.3'` "Pin to a specific version") and labels versionless includes "Unsafe". [pipeline_security](https://docs.gitlab.com/ci/pipeline_security/)
- Maintainers are told to avoid `@latest` in README examples; `~latest` "could include breaking changes". [components docs](https://docs.gitlab.com/ci/components/)

Catalog semantics decide SHA MUST versus SHOULD. A tag is a mutable pointer unless something outside GitLab's tag protection prevents it (finding 3), and the Catalog resolves tag names, not content. The docs call SHA "preferred", not required; this dive tightens it to MUST for third-party components because the only documented guarantee of immutability is the SHA, and gives one carve-out for components the same organisation maintains under protected tags, 2FA and protected branches (the maintainer practices the docs list).

Decision matrix (this dive's rule, not GitLab wording):

| Component owner | Reference | Verdict |
|---|---|---|
| Outside your org (gitlab.com/components, community, mirror of third party) | 40-hex SHA + `# x.y.z` comment | MUST |
| Your own org, protected tags, release pipeline | exact `x.y.z` | SHOULD be SHA; exact tag allowed |
| Anyone | `~latest`, `1`, `1.2`, branch, no `@` | MUST NOT in production |
| Throw-away branch pipelines testing a component MR | SHA of the MR commit or branch | allowed in the component's own self-test only |

### 3. Is a protected tag immutable?

Not documented as such. The protected tags page says protection exists to "Prevent accidental update or deletion once created"; creation and deletion require being on the "Allowed to create" list; a Maintainer or Owner can remove the rule, after which "any user with the Developer, Maintainer, or Owner role can delete tags matching that pattern". The page does not describe force-updating a protected tag and never calls it immutable. [protected tags](https://docs.gitlab.com/user/project/protected_tags/). A search for a Catalog "immutable version" feature found only immutable container-registry tags (a different feature, Beta, Ultimate) [search 2026-12-11], so UNVERIFIED that Catalog versions become immutable on release. Consequence: a tag pin trusts the maintainers' account security; a SHA pin trusts nothing but Git's content addressing. The pipeline security page's "Pin to a protected tag" is a trust-reduction, not a guarantee.

### 4. Reviewing a diff before a bump

- Nothing notifies consumers when an included file changes: "No pipelines or notifications trigger when the other project's files change. From a security perspective, this is similar to pulling a third-party dependency." [yaml reference, include:project / include:remote](https://docs.gitlab.com/ci/yaml/)
- Docs instruct: "Carefully review all changes to the CI/CD component configuration before changing to use an updated commit SHA or release tag". [components docs](https://docs.gitlab.com/ci/components/)
- Also audit: where the component uses tokens or passwords, check they are only used for expected actions; use minimal scopes; limit `CI_JOB_TOKEN` access; do not pass cache or artifacts into component jobs unless necessary; review custom container images. [components docs](https://docs.gitlab.com/ci/components/)
- Procedure this dive recommends (mechanical): `git diff <old-sha>..<new-sha> -- templates/ README.md` in a clone of the component project (or the mirror), read changes to `script:`, `image:`, `variables:`, `rules:`, `artifacts`, `secrets`, `id_tokens`, and inputs defaults; reject the bump if a new image tag is `latest` or a new network fetch appears; record the new SHA and tag in the commit message.
- Because components merge into the pipeline (same-named jobs merge; `extends` can hit the wrong job), also re-lint the merged result with `gitlab-ci-local --preview` (see finding 11) after a bump. [components docs](https://docs.gitlab.com/ci/components/)

### 5. `include:remote`, `include:integrity` (conflict 26), `include:cache`

**Conflict 26 settled: `include:integrity` exists.** Quoted from the YAML reference ([yaml reference, `include:integrity`](https://docs.gitlab.com/ci/yaml/), fetched 2026-12-11; local copy `gl-inputs-contract/doc_ci_yaml__index.md:529-551`):

- History: "Introduced in GitLab 17.9" (MR 178593).
- "Use `integrity` with `include:remote` to specify a SHA256 hash of the included remote file. If `integrity` does not match the actual content, the remote file is not processed and the pipeline fails."
- Supported value: "Base64-encoded SHA256 hash of the included content", written with a `sha256-` prefix:

```yaml
include:
  - remote: 'https://gitlab.com/example-project/-/raw/main/.gitlab-ci.yml'
    integrity: 'sha256-L3/GAoKaw0Arw6hDCKeKQlV1QPEgHYxGBHsH4zG1IY8='
```

- It applies to `include:remote` only. The page documents it for no other include type; `integrity` next to `component:` or `project:` is not documented (the vendor.gitlab-ci schema in check-jsonschema 0.40.0 also rejects it; finding 11). The remote reference text itself says "To verify the integrity of the included file, consider using the `integrity` keyword".
- Compute a hash: `openssl dgst -sha256 -binary included.yml | base64`, prefix `sha256-` (result for the fixture: `sha256-UtJ7bU7kkiBy8qAjXR6G4xPoI0PfArREa3KkHnqblaw=`, scratch `hash.txt`).

`include:remote` facts ([yaml reference](https://docs.gitlab.com/ci/yaml/)): public URL via HTTP/HTTPS GET; "Authentication with the remote URL is not supported"; extension `.yml` or `.yaml`; nested includes inside it run "without context as a public user".

`include:cache` ([yaml reference](https://docs.gitlab.com/ci/yaml/)): introduced 18.9 as an experiment behind flag `ci_cache_remote_includes`, generally available in 19.0, flag removed. `cache: true` = 1 hour TTL; a duration string, minimum `1 minute`, maximum `1 day` (longer is clamped to 1 day). Only for `include:remote`. Cached content is used until TTL expires even if upstream changed; with `integrity`, "the integrity check is performed on every pipeline run, even when using cached content". Without `cache`, the file is fetched every pipeline.

Pipeline security rule: "Instead of including remote files, download the file and save it in your repository. Then you can include the local copy" with `local: '/ci/security-scan.yml'` marked "Verified and stored in the repository". [pipeline_security](https://docs.gitlab.com/ci/pipeline_security/)

Wrong versus right:

```yaml
# WRONG: branch URL, no integrity: content changes silently each pipeline
include:
  - remote: 'https://example.com/ci/main/security.yml'
# RIGHT 1: vendored, reviewed in an MR
include:
  - local: '/ci/security-scan.yml'
# RIGHT 2: only if vendoring is impossible: immutable URL + integrity
include:
  - remote: 'https://example.com/ci/<40-hex-commit>/security.yml'
    integrity: 'sha256-<base64>'
    cache: '1 day'
```

An integrity hash on a mutable URL turns every upstream change into a red pipeline; that is intended behaviour, but pair it with an immutable URL so the failure signals tampering, not a normal edit.

### 6. `include:project` and `include:local`

([yaml reference](https://docs.gitlab.com/ci/yaml/))

- `ref` is optional and defaults to the project's `HEAD`; it can be branch, tag or SHA. Advice: use "the full 40-character SHA hash"; use fully qualified `refs/heads/<branch>` or `refs/tags/<tag>`, because a short name matching both a branch and a tag is fetched from the tag, "even if you intended to include the file from a protected branch with the same name"; apply protected branch and protected tag rules to the ref in the other project.
- Private projects need at least Reporter for the pipeline user; `not found or access denied` otherwise. Unlike `remote`, `project` stays on the instance and makes no external HTTP request. [includes docs](https://docs.gitlab.com/ci/yaml/includes/)
- The include is "a snapshot in time"; GitLab "does not reflect any changes to the referenced file until the next pipeline starts". [yaml reference](https://docs.gitlab.com/ci/yaml/)
- Nested includes: limit 150 includes per pipeline, adjustable on self-managed. [includes docs](https://docs.gitlab.com/ci/yaml/includes/)

### 7. Merge, order, `rules:exists` traps

- Hash maps merge at any depth; arrays do not ("you cannot add or modify individual items in an array"), so overriding `rules:` or `script:` replaces the list. "If parameters overlap, the last included file takes precedence". [includes docs](https://docs.gitlab.com/ci/yaml/includes/)
- Components share the pipeline namespace: same-named jobs merge; an `extends` target with the same name as a consumer job extends the wrong thing. [components docs](https://docs.gitlab.com/ci/components/)
- `rules:exists` inside an include from another project looks in that other project, not the pipeline project; use `rules:exists:paths` with `rules:exists:project` to change the search context. [includes docs](https://docs.gitlab.com/ci/yaml/includes/)
- Only certain variables work in `include:` (project, group, instance, `CI_PROJECT_*`, trigger/schedule variables, `CI_PIPELINE_SOURCE`, `CI_COMMIT_REF_NAME`); job-level and global `variables:` do not, because includes evaluate first. [includes docs](https://docs.gitlab.com/ci/yaml/includes/) The includes page does not list `CI_SERVER_FQDN`, while the components page uses it in `component:`; the components page governs for components (UNVERIFIED for `remote:` URLs).

### 8. Cross-instance consumption (self-managed mirroring a gitlab.com component)

A component can only be referenced on the same instance. Documented procedure ([components docs](https://docs.gitlab.com/ci/components/), local copy lines 955-965):

1. Allow outbound requests to `gitlab.com`.
2. Create a group for component projects (recommended group name `components`).
3. Create a pull mirror of the component project in that group.
4. Write a project description: "mirroring repositories does not copy the description".
5. Set the mirror as a catalog resource (needs the description).
6. Publish a release by running a pipeline for a tag (usually the latest tag).

Mirror facts ([pull mirror docs](https://docs.gitlab.com/user/project/repository/mirror/pull/)): requires Premium or Ultimate; copies branches, tags and commits; pulls run 30 minutes after the previous pull; a diverged ref stops updating unless "Overwrite diverged branches" (documented for branches); upstream deletions are not reflected.

Consumer procedure derived from this (inference marked): commit SHAs are Git content hashes, so a SHA pin should stay valid on the mirror and match upstream (inference, not stated in the docs; verify with `git rev-parse <tag>` on both). For each mirrored version, compare `refs/tags/x.y.z` SHA on mirror versus upstream before accepting; releases on the mirror must be re-created per new tag (step 6), otherwise Catalog partial versions and `~latest` return "content not found" for that tag. Reference the mirror with `$CI_SERVER_FQDN/components/<name>/<component>@<sha>`, never the upstream host. A configurable component root `CI_CATALOG_ROOT` proposal exists to let admins mirror under a subgroup ([gitlab issue 479287](https://gitlab.com/gitlab-org/gitlab/-/issues/479287)); shipped state UNVERIFIED (fetch showed no milestone).

### 9. `$CI_SERVER_FQDN` in consumer includes

- Docs use it in the canonical example and tell maintainers to use it instead of hardcoding `gitlab.com`. [components docs](https://docs.gitlab.com/ci/components/)
- Reason: a literal host fails on any mirror or another instance; the variable resolves to the host of the instance running the pipeline.
- Cost: tools that do not know the variable break. Renovate cannot resolve it without `registryAliases` (finding 10); gitlab-ci-local resolves component includes by running git against the host in the string (finding 11).
- Wrong: `component: gitlab.com/components/ruby/lint@~latest` (the pattern in gl-c-ruby README lines 13, 29, 58). Right: `component: $CI_SERVER_FQDN/components/ruby/lint@<sha>`.

### 10. Update bots: what Renovate can bump

Fetched 2026-12-11:

- `gitlabci` manager: default file pattern `/\.gitlab-ci\.ya?ml$/`; handles `image`, services, and `repository` depType "A GitLab CI/CD component reference"; datasources `docker` and `gitlab-tags`. [Renovate gitlabci](https://docs.renovatebot.com/modules/manager/gitlabci/)
- Source `extract.ts`: component string parsed by regex `(?<fqdn>[^/]+)\/(?<projectPath>.+)\/(?:.+)@(?<specificVersion>.+)`; `datasource: GitlabTagsDatasource.id`, `depType: 'repository'`, `currentValue` = text after `@`, `registryUrls: https://<fqdn>`, `versioning: semverPartialId`; `registryAliases` is the only substitution; no `currentDigest` is set; no `~latest` special case. [extract.ts](https://raw.githubusercontent.com/renovatebot/renovate/main/lib/modules/manager/gitlabci/extract.ts) (summary by the fetch tool, not a verbatim file read).
- Consequence: `$CI_SERVER_FQDN` becomes the registry URL `https://$CI_SERVER_FQDN`; set `registryAliases` `{"$CI_SERVER_FQDN": "gitlab.example.com"}` as the docs example shows. [Renovate gitlabci](https://docs.renovatebot.com/modules/manager/gitlabci/)
- `gitlabci-include` manager: `include:project` refs only, datasource `gitlab-tags`; `pinDigests: true` pins refs to commit SHAs while keeping the tag in a comment (SHA-1 40 and SHA-256 64 supported); a bare SHA with no tag comment is skipped as `unversioned-reference`; no digest pinning for flow mappings, block scalars or aliased `ref`. Not documented for component refs, remote includes, or `integrity`. [Renovate gitlabci-include](https://docs.renovatebot.com/modules/manager/gitlabci-include/)
- `semver-partial` versioning: `1.2`, `1`, `~latest` resolve to latest matches; pre-releases not selected; SHA not mentioned. [semver-partial](https://docs.renovatebot.com/modules/versioning/semver-partial/)

What this means: Renovate can propose `1.2.3` to `1.3.0` bumps for components (with alias set) and can pin-and-track `include:project` to SHA with a tag comment. A SHA-pinned component line is UNVERIFIED as bumpable: the code path puts the SHA in `currentValue`, with no `currentDigest`, and nothing in the docs says it will propose a newer tag. `include:remote` and `integrity` are not bumped by any documented Renovate manager; recompute the hash by script. Recommendation: for third-party components, SHA-pin and bump through a reviewed script or custom Renovate `customManagers` regex (UNVERIFIED, not tested); for first-party components, let Renovate bump exact tags with `minimumReleaseAge`. Both then pass the diff review of finding 4.

### 11. Local experiments

Tools (all under `~/.cache/research-lang/ci-tools/`): check-jsonschema 0.40.0 (`cjs/`, schema `--builtin-schema vendor.gitlab-ci`), gitlab-ci-local 4.78.0 (`gcl/`), fixtures in `.agents/research/ci-gitlab-components/scratch/gl-component-consume/`.

**a. Schema validation** (`consumer/*.gitlab-ci.yml`, `t_none`, `t_good`, `t_bad`, `t_badfmt`):

```
$ python3 -m check_jsonschema --builtin-schema vendor.gitlab-ci consumer/sha.gitlab-ci.yml   # also tag, partial, latest, branch
ok -- validation done                       # all five reference forms
ok -- validation done                       # t_none, t_good, t_bad (wrong hash value, valid shape)
$ ... t_badfmt/.gitlab-ci.yml               # integrity: 'md5-abc' and integrity next to component:
$.include[0].integrity: 'md5-abc' does not match '^sha256-[A-Za-z0-9+/]{43}=$'
  29 other errors were produced.
```

The schema checks shape only: it accepts `@~latest`, `@main`, a literal host, and a wrong-but-well-formed hash. It rejects `integrity` on a `component:` entry and a non-`sha256-` value.

**b. `include:remote` with and without `integrity`** (python http.server on 127.0.0.1:18765, `gitlab-ci-local --cwd t_<x> --preview`):

| Fixture | Result |
|---|---|
| `t_none` (no integrity) | `downloaded ... json schema validated`, job `remote-job` merged |
| `t_good` (correct hash) | same, merged |
| `t_bad` (hash `sha256-AAAA...=`, wrong) | same, merged: gitlab-ci-local 4.78.0 does NOT enforce `integrity`; it only validates the pattern |

So `--preview` cannot prove an integrity hash. GitLab's server does the check (docs: pipeline fails). Recompute with `openssl` instead.

**c. Component reference forms through gitlab-ci-local** (fixture repo with remote `git@gitlab.example.com:acme/comps.git`, tag `1.2.3`, scratch repo outside the worktree):

| Reference | Result with `--preview` |
|---|---|
| `@<full SHA of local HEAD>` | resolved locally as a self-include, job `lint-job` rendered |
| `@1.2.3` | `Component include could not be fetched ... git archive --remote='ssh://git@gitlab.example.com:22/...' ... Could not resolve hostname` |
| `@main` | same fetch failure |
| `@1.2` | `git ls-remote --tags 'git@gitlab.example.com:acme/comps'` fails (the tool resolves partials by listing remote tags) |
| `@~latest` | same ls-remote failure |

Observation: only the SHA that equals the current checkout resolves offline; other forms need the network, so a CI pipeline of the consumer cannot be fully previewed offline unless the component is vendored or mirrored. This is tool behaviour, not GitLab server behaviour.

**d. CI Lint API**: NOT run, no `GITLAB_TOKEN`/`glpat` in the environment (`env | grep -i gitlab` empty). Which forms the server accepts or rejects (`content not found`, mismatch of integrity) is therefore taken from the docs only.

**e. Mechanical checks tested on planted fixtures** (`verify/bad`, `verify/good`, output `verify-output.txt`): the greps in the guidance section flag every bad line in `verify/bad/.gitlab-ci.yml` (R1 flagged 4 of 4 non-SHA components; R2 flagged `~latest`, `1.2`, `main`; R3 the literal host; R4 returns 0 for the unprotected remote; R5 flags `ref: main`) and print nothing on `verify/good`, where R4 returns 1.

### 12. Exemplar measurements

The brief's figures (0 SHA pins; 81 `$CI_SERVER_FQDN` vs 24 literal; `<VERSION>` 51) come from [gitlab-exemplars audit §3](../ci-audit/gitlab-exemplars.md). Re-measured here on 5 clones under `~/.cache/research-lang/exemplars/ci/gl-*`:

```
git ls-files -z | xargs -0 -r grep -E -- 'component:.*@[0-9a-f]{40}'   -> 0 in all 5
@~latest hits: gl-c-opentofu 4 (README.md:88, :1263, template lines), gl-c-ruby 3 (README.md:13,29,58)
remote: includes in YAML: gl-c-ruby 1 (a Gemfile.lock hit, not an include); integrity: 0 in all 5
```

Even GitLab's own component READMEs (opentofu, ruby) show `@~latest`, contradicting the docs' "maintainers avoid `@latest`"; an agent copying README examples reproduces the unsafe form. gl-c-ruby also uses a literal `gitlab.com` host.

## Normative guidance candidates

1. **Rule:** Pin every third-party `include: component` to a full 40-hex commit SHA, with the release tag in a trailing `# x.y.z` comment. **Why:** a SHA is the only reference that cannot be moved; docs call it "preferred". **Verify:** `git ls-files -z '*.gitlab-ci.yml' '*.gitlab-ci.yaml' | xargs -0 -r grep -n -E 'component:' | grep -v -E '@[0-9a-f]{40}([[:space:]]|$)'` prints only components on an owned-component allowlist.
2. **Rule:** An exact `x.y.z` tag is acceptable only for components maintained by your own organisation behind protected tags, protected branches and 2FA. **Why:** a protected tag limits creators but is not documented as immutable. **Verify:** reviewer checks the project's Settings > Repository > Protected tags for the pattern; the grep in rule 1 output is each justified in the MR.
3. **Rule:** Never use `@~latest`, a partial version (`@1`, `@1.2`), a branch name, or a missing `@` in production pipelines. **Why:** each moves without a change in your repository; partial versions skip pre-releases and fail with "content not found" on non-Catalog projects. **Verify:** `git ls-files -z '*.gitlab-ci.yml' | xargs -0 -r grep -n -E 'component:[^#]*(@(~latest|[0-9]+(\.[0-9]+)?|main|master)([[:space:]]|$)|[a-z]$)'` is empty (the trailing-`[a-z]` alternative catches a missing `@` on a line ending in a name; tested forms: first alternative, `verify-output.txt` R2).
4. **Rule:** Write the host as `$CI_SERVER_FQDN` in every `component:` value; never `gitlab.com` or another literal. **Why:** components resolve only on the instance running the pipeline, so a literal breaks on every mirror and instance move. **Verify:** `git ls-files -z '*.gitlab-ci.yml' | xargs -0 -r grep -n -E 'component:[[:space:]]+[a-z0-9-]+\.[a-z.]+/'` is empty.
5. **Rule:** Do not use `include: remote`; vendor the file under `local:` through a reviewed MR. **Why:** unauthenticated, unversioned fetch of mutable content; GitLab's own guidance is to mirror locally. **Verify:** `git ls-files -z '*.gitlab-ci.yml' | xargs -0 -r grep -n -E '^[[:space:]]*-?[[:space:]]*remote:'` is empty or every hit follows rule 6.
6. **Rule:** If `remote:` is unavoidable, use an immutable URL (commit SHA in the path) and add `integrity: 'sha256-<base64>'` (GitLab 17.9+). **Why:** the pipeline fails on content mismatch; works for `remote` only. **Verify:** `git ls-files -z '*.gitlab-ci.yml' | xargs -0 -r grep -n -A2 -E '^[[:space:]]*-?[[:space:]]*remote:' | grep -c integrity` equals the count of `remote:` hits; recompute the hash with `openssl dgst -sha256 -binary <file> | base64`.
7. **Rule:** `include:project` uses `ref:` with a full 40-char SHA, or a fully qualified `refs/tags/<tag>`; never a short branch name or omitted `ref`. **Why:** omitted `ref` is the project `HEAD`; a short name matching a branch and a tag resolves to the tag. **Verify:** `git ls-files -z '*.gitlab-ci.yml' | xargs -0 -r grep -n -E '^[[:space:]]*ref:' | grep -v -E 'ref:[[:space:]]+([0-9a-f]{40}|refs/tags/)'` is empty; also grep `project:` hits with no `ref:` within 2 following lines by reading.
8. **Rule:** Before any bump, review `git diff <old>..<new> -- templates/` of the component and record old and new SHA in the commit message. **Why:** no notification fires when an included file changes; the docs require review before changing the SHA or tag. **Verify:** the MR touching a `component:` line contains the diff review note and the new SHA; a reviewer reads `git log -1 --format=%B`.
9. **Rule:** Set `include:cache` (GitLab 19.0+) only for `remote:` includes and never above `1 day`; with `integrity` the check still runs every pipeline. **Why:** stale content is served until the TTL ends. **Verify:** `grep -n -E 'cache:[[:space:]]+.?[0-9]+ (days|weeks)' ` on the include files finds nothing.
10. **Rule:** On a self-managed instance, consume a gitlab.com component only through a pull mirror that has a project description, is a catalog resource, and has a release per tag, then confirm the mirror's tag SHA equals the upstream SHA before pinning. **Why:** mirroring drops the description; no release means partial versions fail; the mirror could diverge. **Verify:** `git ls-remote <upstream> refs/tags/<tag>` and `git ls-remote <mirror> refs/tags/<tag>` print the same SHA; the Catalog page lists the version.
11. **Rule:** If Renovate manages GitLab includes, configure `registryAliases` for `$CI_SERVER_FQDN` (and `$CI_SERVER_HOST`) and enable `pinDigests` for `gitlabci-include`; do not assume it bumps SHA-pinned components. **Why:** the extractor builds `https://$CI_SERVER_FQDN` otherwise; digest pinning is documented only for `include:project`. **Verify:** `renovate.json` contains `"$CI_SERVER_FQDN":` under `registryAliases`; `renovate --platform=local` (or the dependency dashboard) lists the component deps.
12. **Rule:** Ensure consumer jobs and component jobs have distinct names unless an override is intended; check the merged result after each bump. **Why:** same-named jobs merge; `extends` can bind to the wrong job. **Verify:** `gitlab-ci-local --preview` rendered job list diffed before and after the bump shows only expected changes.
13. **Rule:** Do not copy README examples that use `@~latest` or a literal host into pipelines. **Why:** exemplar READMEs (gl-c-opentofu, gl-c-ruby) show them against GitLab's own guidance. **Verify:** rules 3 and 4 greps.
14. **Rule:** Treat schema validation and `gitlab-ci-local --preview` as shape checks only; the trust rules above are enforced by the greps or a CI policy job. **Why:** both accepted `@~latest` and a wrong `integrity` hash in experiments. **Verify:** CI job that runs rules 1, 3, 4, 5, 6 greps on the tree.

## AI-agent angle

| Typical mistake | Why it happens | Smallest mechanical check |
|---|---|---|
| Writes `@~latest` or `@1` copied from READMEs | READMEs (opentofu, ruby) show it; docs of the Catalog "install" snippet | rule 3 grep |
| Writes literal `gitlab.com/...` host | older docs and READMEs use it | rule 4 grep |
| Invents `integrity:` on `component:` or `project:` includes | `integrity` exists, so the model generalises | schema: vendor.gitlab-ci rejects it (`check-jsonschema --builtin-schema vendor.gitlab-ci`) |
| Writes `integrity: 'sha256:...'` hex, or a base64 string without the `sha256-` prefix | confusion with GitHub/OCI digests | schema regex `^sha256-[A-Za-z0-9+/]{43}=$` |
| Uses `remote:` against a `/-/raw/main/` URL | the YAML reference's own example does | rules 5 and 6 |
| Writes a 7-char short SHA or a tag shaped like a SHA | "pin" intuition from GitHub | rule 1 grep needs 40 hex |
| Assumes `ref: main` is safe because the branch is protected | short ref resolves to the tag if both exist | rule 7 grep |
| Assumes a protected tag is immutable | GitHub immutable releases analogy | rule 2 review; docs say only "prevent accidental update or deletion" |
| Tells self-managed users to reference gitlab.com directly | misses same-instance constraint | rule 10; reject any `component:` host that is not `$CI_SERVER_FQDN` |
| Trusts `gitlab-ci-local --preview` as proof that integrity or a version resolves | the tool prints a merged YAML | rule 14; experiment 11b shows the wrong hash passes |
| Adds `include:cache` to `component:`/`project:` | assumes general | docs: remote only; schema/CI Lint rejects |

## Contested / evolving

- SHA MUST versus SHOULD: GitLab says "preferred" for SHA and permits release tags for trusted maintainers; the Catalog UI and README examples push tags and `~latest`. This dive tightens third-party to MUST (as of 2026-12). Trend: GitLab's security page has grown pinning examples since 2025; no mandate.
- Renovate and SHA-pinned components: the manager extracts `currentValue` only; `pinDigests` for `include:project` is documented (the page's own date was not shown). Trend: possible extension to components; UNVERIFIED either way.
- `~latest` on a mirror: partial versions depend on the mirror having per-tag Catalog releases (finding 8), which GitLab's procedure does by manual pipeline run; no automation documented.
- `integrity` for `component:` and `project:`: not available as of the fetched 19.x docs; the Catalog gives no content hash. Trend unknown.
- `CI_CATALOG_ROOT`: proposal issue 479287 mentions a release note; shipped state unconfirmed.
- Protected tag immutability: GitLab ships immutable container tags (Beta) but no documented immutable Git tags or Catalog versions as of 2026-12.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.gitlab.com/ci/components/ | Components docs: reference form, versions, security, verified creators, mirroring | fetched 2026-12-11, 19.x | primary for pin, partial, `~latest`, mirror, tiers |
| https://docs.gitlab.com/ci/pipeline_security/ | Pipeline security: pin/SHA/protected tag/avoid remote | fetched 2026-12-11 | primary for include trust rules |
| https://docs.gitlab.com/ci/yaml/includes/ | Includes guide: merge, order, variables, `rules:exists` | fetched 2026-12-11 | primary for merge and `rules:exists` traps |
| https://docs.gitlab.com/ci/yaml/ | YAML reference: `include:integrity` (17.9), `include:cache` (GA 19.0), `include:project` ref advice | fetched 2026-12-11 (local copy lines 300-620) | primary, settles conflict 26 |
| https://docs.gitlab.com/user/project/protected_tags/ | Protected tags | fetched 2026-12-11 | primary; shows no immutability claim |
| https://docs.gitlab.com/user/project/repository/mirror/pull/ | Pull mirroring | fetched 2026-12-11 | primary; interval, tags, tier |
| https://docs.renovatebot.com/modules/manager/gitlabci/ | Renovate gitlabci manager | fetched 2026-12-11 | primary; component depType, registryAliases |
| https://docs.renovatebot.com/modules/manager/gitlabci-include/ | Renovate gitlabci-include manager | fetched 2026-12-11 | primary; pinDigests for include:project |
| https://docs.renovatebot.com/modules/versioning/semver-partial/ | semver-partial versioning | fetched 2026-12-11 | primary; partial and `~latest` handling |
| https://raw.githubusercontent.com/renovatebot/renovate/main/lib/modules/manager/gitlabci/extract.ts | Renovate extractor source | `main` at fetch, 2026-12-11 (summarised by the fetch tool) | shows no `currentDigest` for components |
| https://raw.githubusercontent.com/renovatebot/renovate/main/lib/modules/manager/gitlabci/utils.ts | Renovate utils (`getGitlabDep`) | `main` at fetch | confirms `registryAliases` is the only registry input for images |
| https://gitlab.com/gitlab-org/gitlab/-/issues/479287 | Proposal for `CI_CATALOG_ROOT` | fetched 2026-12-11, state unclear | cross-instance root; shipped state UNVERIFIED |
| https://github.com/firecow/gitlab-ci-local | gitlab-ci-local README | fetched 2026-12-11, tool 4.78.0 | include caching note; tool limits |
| https://www.npmjs.com/package/gitlab-ci-local | gitlab-ci-local 4.78.0 package (dist/index.js read directly for integrity and component resolution) | installed 2026-12-11 | explains why it ignores integrity |
| https://pypi.org/project/check-jsonschema/ | check-jsonschema 0.40.0 with `vendor.gitlab-ci` builtin schema | installed 2026-12-11 | schema shape checks used in experiments |
| https://docs.gitlab.com/user/packages/container_registry/immutable_container_tags/ | Immutable container tags (contrast; seen in search result only) | 2026-12 | shows immutability exists only for registry tags (not fetched) |
| `~/.cache/research-lang/exemplars/ci/gl-c-opentofu`, `gl-c-ruby` (README.md) | exemplar component READMEs, local clones | clones as of 2026-12-11 | measured `@~latest` and literal host |

Unverified and not asserted: Catalog version immutability; CI Lint API behaviour (no token); `CI_CATALOG_ROOT` shipped state; Renovate bumping SHA-pinned component refs; `CI_SERVER_FQDN` inside `remote:` URLs; the exact GitLab error text for a wrong `integrity` hash.
