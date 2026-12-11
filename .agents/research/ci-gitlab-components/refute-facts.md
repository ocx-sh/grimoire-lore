# Refute (FACT lens): ci-gitlab-components.md

Fetched 2026-12-11 (docs.gitlab.com pages, raw docs source, GitLab REST API, registry.gitlab.com, release-cli repo). No claim of substance was refuted. Three citation defects found (below).

## Refuted (citation defects only; the facts hold)

### GL-CAT-14: quote attributed to the wrong page
- Problem: rationale quotes "No pipelines or notifications trigger when the other project's files change. From a security perspective, this is similar to pulling a third-party dependency." and links it to `https://docs.gitlab.com/ci/components/`. That page has no such sentence. Consume §4 names the yaml reference.
- Evidence: components page: phrase absent (WebFetch). Raw `doc/ci/yaml/_index.md` line 400-402 (include:remote section): "No pipelines or notifications trigger when the other project's files change. From a security perspective, this is similar to pulling a third-party dependency." The include:project section (line 361) words it "when CI/CD configuration files change." The "Carefully review all changes ... before changing to use an updated commit SHA" quote IS on the components page.
- Fix: link the first quote to `https://docs.gitlab.com/ci/yaml/#includeremote` (not the components page) and keep the components link for the "Carefully review" quote.

### Dated facts, row "Interpolation limits": wrong URL for "at most 50 options"
- Problem: row cites `https://docs.gitlab.com/ci/inputs/`; that page states 3 functions, 1 KB, 1 MB, 20 inputs, but not 50 options.
- Evidence: inputs page fetch: "The page does not state a maximum of 50 options." The yaml page (spec:inputs:options) says "The limit is 50 options per input."
- Fix: add `https://docs.gitlab.com/ci/yaml/#specinputsoptions` to the row.

### Dated facts, row "release-cli": cited URL lacks the removal date, last release and bundled glab
- Problem: `https://docs.gitlab.com/user/project/releases/release_cli/` rendered page shows only "deprecated 18.0, removal 20.0".
- Evidence: rendered page has no 2027-08-18, v0.24.0 or glab 1.58.0. The facts themselves hold: raw `doc/user/project/releases/release_cli.md` line 8 `remove_date: '2027-08-18'`; API `gitlab-org/release-cli/releases` v0.24.0 released_at 2025-06-02T17:40:04Z; release-cli repo at v0.24.0 Dockerfile `ARG GLAB_VERSION=1.58.0`.
- Fix: cite the raw docs source line for the date, and `https://gitlab.com/gitlab-org/release-cli/-/releases/v0.24.0` plus its Dockerfile for the glab bundle.

## Checked and could NOT refute (fact confirmed)
GL-INPUT-01 (types, no required), GL-INPUT-02 (`default: ''`, auto pipelines fail without default, 17.11), GL-INPUT-04 (exact "Do not rely on posix_escape ... untrusted input values"; posix_escape 18.6), GL-INPUT-05 (no `/`, string only, RE2, anchoring; fix in 18.1: issue 477707 closed 2025-06-02, milestone 18.1; MR 192082 merged 2025-05-29), GL-INPUT-06 (rules:if `$VAR` null; work item 601160 closed 2026-06-02; MR 238820 merged 2026-06-02; default() GA 19.7 accepts component.* fallback), GL-INPUT-08 (3 functions; "you must set `default` first"; expand_vars before posix_escape; truncate errors on null; split 19.2; array options 19.0), GL-COMP-01 (templates layout, no spec:include, 100 components since 18.5, 256 KiB 19.7), GL-COMP-02 ("Avoid using global keywords"), GL-COMP-03 (job names via inputs), GL-COMP-05 (`$CI_SERVER_FQDN`, `$CI_API_V4_URL`), GL-COMP-08 (version null for branch/SHA, reference literal text, sha), GL-CAT-01, GL-CAT-03 (mirror 18.2; depend "Not recommended, use mirror instead"; default success as soon as downstream created), GL-CAT-04 (glab v1.58.0+, must use release keyword not Releases API, existing release fails), GL-CAT-05 (cli v1.138.0 exists, released 2026-12-09; `latest` digest equals v1.138.0 digest sha256:c44c8cc7...), GL-CAT-06 (regex needs `/`; no-slash is substring; example "nightly1" claim consistent), GL-CAT-10/11 ("commit SHA (preferred)", "Only use release tags if you trust the component maintainer", ~latest breaking changes, partial versions catalog-only, pre-release full string, "Carefully review ..."), GL-CAT-12 (integrity 17.9 remote only; cache 18.9 exp, 19.0 GA, 1 h default, >1 day capped), GL-CAT-13 (quote "even if you intended to include the file from a protected branch"), GL-CAT-15 (Premium/Ultimate, 30 min; mirror needs description, catalog resource, release pipeline), GL-INPUT-09 (variables page quote exact; "mandatory if default not specified"), GL-INPUT-10 and GL-COMP-07 (dev guide: underscores; `default: [{when: on_success}]`).
Dated-facts rows confirmed: spec:inputs GA/pipeline-level 17.11/17.7; rules 18.7; posix_escape 18.6; component context 18.7 (beta 18.6); split 19.2; default flag 19.6 GA 19.7 (issue 578504 closed 2026-11-18); array index GA 18.11 (flag 18.10); regex fix 18.1; 500 inputs, flag ci_limit_spec_inputs_count disabled, 20 per pipeline; 3 functions/1 KB/1 MB; components 100 (was 30, 18.5); 256 KiB; 601160; 440468 open, 439524 open with label workflow::blocked; integrity; cache; strategy mirror; glab 1.58.0; release-cli 18.0/20.0; glab image; changelog API 17.7/18.2/19.1; partial versions; pull mirroring; Renovate gitlabci datasource gitlab-tags and gitlabci-include pinDigests.

## Could not verify (no evidence either way)
- GL-CAT-06: "no `v` prefix". Components page gives examples 1.0.0 etc. but does not say a `v` prefix is rejected.
- Dated facts row Renovate: `semver-partial` versioning for components not stated on the gitlabci page (only "read the versioning documentation"); "no digest" confirmed by absence of the word.
- GL-CAT-10: "protected tags not documented as immutable" confirmed only by absence (components page has no protected-tags text).
- GL-CAT-16: "Renovate bumps SHA-pinned component" already marked UNVERIFIED in the file.
- Tool versions row (gitlab-ci-local 4.78.0, check-jsonschema 0.40.0, google-re2): not re-measured.
- Catalog-inventory contradictions: none found; the file's rows agree with catalog-inventory lines 34-35, 164, 348 (0 GitLab component rules).
- Internal contradictions: none found. GL-CAT-05 (pin cli:vX.Y.Z) differs from the docs' own `cli:latest` example, but it is SHOULD and rationale names the conflict.
