---
title: Held-out round 3, GitLab Catalog components and consumers
round: 3
slice: gl-components
repos:
  - xrow-public/ci-tools @ c52dac9bc060 (gitlab.com, 79 components, 7 stars)
  - l3montree/devguard @ d65a4cba574d (gitlab.com, 27 generated components, 4 stars)
  - nubilo/opendesk-gitlab-ci-templates @ 62333cb233fb (gitlab.com, 11 components, 0 stars)
  - mautz-et-tong/gitlab-ci-templates @ 972f7d066837 (gitlab.com, 6 components plus a legacy include pipeline, 0 stars)
  - shipyardbuild/ci-component @ 0f08404a5c6c (gitlab.com, 1 component, 0 stars)
date: 2026-12-11
---

# Held-out round 3: gl-components

Artifacts under test: `rules/gitlab-ci-quality.md`, `skills/gitlab-ci-quality-reference/` (depth files, `checks/`),
`skills/ci-review/`, `skills/gitlab-component-author/`. Tools: yamllint, check-jsonschema (pyvenv), gitlab-ci-local
(gcl), no `GL_LINT_TOKEN` (server layer SKIP on every tree). Line refs below are paths inside the shipped artifacts.

## Repositories

None appears in `github-exemplars.md`, `gitlab-exemplars.md` or `heldout-r1/r2-gl-*.md` (all three listed and grepped
first). Found through `api/v4/projects?search=` (the `ci-cd-catalog` topic returns 2 projects), then filtered for a root
`templates/` plus `spec:`. Seven were cloned, two dropped (no `spec:`), five kept. Clones deleted at the end.

| Repo | Role | Shape | gl_files.sh all |
|---|---|---|---|
| xrow-public/ci-tools | producer | 79 components, root `.gitlab-ci.yml` includes `.gitlab/.*.gitlab-ci.yml`, self-test via `@$[[ inputs.version ]]` | 82 |
| l3montree/devguard | producer | 27 GENERATED templates (`src/templates/*.ts`), release by Releases API, no self-test, GitHub twin in `.github/workflows` | 28 |
| nubilo/opendesk-gitlab-ci-templates | producer | 11 components, self-test by `include: local:` plus 2 trigger children | 14 |
| mautz-et-tong/gitlab-ci-templates | producer + legacy pipeline | 6 components (`deploy` with prod/staging), legacy `only/except` self-test, 9 root dotfile includes by shorthand | 7 (of 16 real) |
| shipyardbuild/ci-component | producer | 1 component, self-test at `@$CI_COMMIT_SHA`, `release-cli:latest` release job | 2 |

## Runs

Procedure per repo: Gate block of the rule extracted verbatim (11 lines), each run as its own command with
`CHECKS` set; then all 52 `sh` blocks of the 11 depth files (the one needing `$T`/`$ID`, `rules-and-workflow` block 4
GET call, skipped: token); then `ci-review` and the author checklist on two trees and one unit. Exit codes ignored as
the rule says. No block failed to start (`grep -i 'usage\|not found\|syntax error'` over 260 outputs: 0 real errors).

### xrow-public/ci-tools

- Gate: step 1 yamllint 2 errors, both TRUE (`templates/docusaurus/template.yml:103` duplicate job key `needs`;
  `templates/helm-mirror/template.yml:51` duplicate input `rules` in the spec header, the second silently replaces the first).
  Step 2 SKIP for the two-document root; one hit `templates/ansible-ee/.gitlab-ci.yml: None is not of type 'object'`:
  a 0-byte sidecar file the `**/.gitlab-ci.yml` glob lists (cosmetic TRUE, no pipeline uses it). Steps 3, 4, 7b: exit 1
  `templates/python-unittest/template.yml: parallel input: provided value is not a number` (input `parallel`,
  `type: number`, `default: null`): UNVERIFIED, cannot run as written, see D14. Step 5: 60 NODESC (SHOULD, TRUE) plus
  134 VARDEFAULT info lines. Step 7: 63 lines, 7 TRUE `retry when value outside the allow-list` on `default:` of
  `common/template.yml:87-94` (`unknown_failure`, `server_timeout_*`), `deploy job without ...` on environment-verify jobs
  (FALSE POSITIVE, D13), `test-component` trigger without mirror (TRUE, GL-FLOW-21). Step 8: 1 hit `zap:139`
  (FALSE POSITIVE, D10). Step 8b none. Step 9 SKIP exit 3.
- Blocks: GL-CAT-01 count `1` vs `79` (FALSE POSITIVE, D2); GL-COMP-02/03 54 lines (TRUE for `variables:`/`default:`/`stages:`
  in `common` and 20+ templates; the COMP-03 generic-key command repeats them, D4); GL-CAT-17 prints tag `1.0` (TRUE);
  GL-CAT-10/11 six hits, all `templates/mirror-operator/examples/.gitlab-ci.yml` `@main` (nested example file, D26);
  GL-FLOW-13 grep 15 lines of shell `case` globs and `&page=` (FALSE POSITIVE, D7); GL-FLOW-62 four `git push --force`
  (TRUE read); GL-INPUT-10 268 hyphen names (TRUE, CONSIDER, correct severity); GL-INPUT-04 243 lines (TRUE under the rule,
  D19); GL-SEC-18 `name:` of labels (D12); GL-SEC-29: no hit although `CI_PROJECT_NAME ==` gates 11 templates (D22).
- Hand reading: D23, D24 below.

### l3montree/devguard

- Gate: steps 1, 2, 3, 4, 6, 7, 7b, 8 clean (`ok gitlab-ci-local preview/chain/merged`); step 5 164 VARDEFAULT lines
  (information); step 8b "no func.yml"; step 9 SKIP exit 3. A fully green offline gate on a tree that has no self-test,
  releases through the API and ships `:latest`.
- Blocks: GL-CAT-01 `0` of `27` (TRUE, MUST); GL-CAT-05 `templates/release.yml:67 release-cli:latest` (TRUE);
  GL-CAT-02 `.gitlab-ci.yml:15 curl --fail-with-body` (FALSE POSITIVE, D3); GL-CAT-17 tag `0.0.05` (TRUE);
  GL-INPUT-04 812 lines over 27 files (D19); GL-FLOW-50 command prints nothing although `.gitlab-ci.yml` creates the release
  from a tag pipeline by `curl POST /releases` with no ancestry and no SemVer gate (FALSE NEGATIVE, D17); GL-SEC-18
  `name: ghcr.io/l3montree-dev/devguard/scanner:main` (TRUE, mutable branch tag); GL-SEC-09 `echo "$NIX_CACHE_SECRET_KEY" > file`
  (redirect, compliant per row, a documented read).

### nubilo/opendesk-gitlab-ci-templates

- Gate: steps 1, 3, 4, 5, 6 clean; step 2 nine SKIP (two-document files, correct); step 7 and 7b: `container-build-test` and
  `helm-build-test` trigger without `strategy: mirror` and without `inherit: variables` (TRUE; they use `strategy: depend`
  and forward `RELEASE_VERSION` by `variables:` on purpose), `helm-publish retry on stuck_or_timeout_failure` (TRUE read).
- Blocks: GL-CAT-01 `0` of `11` (the project self-tests by `include: local:` of every template plus two end-to-end fixture
  children; D28); GL-COMP-02 `base/template.yml:28 workflow:` (TRUE); GL-COMP-08 `inputs.version_stage` (FALSE POSITIVE, D5);
  GL-SEC-20 14 jobs in `templates/` (FALSE POSITIVE, D11); GL-SEC-05/09 `devguard-scanner login -u ... -p ${CI_REGISTRY_PASSWORD}`
  and `crane auth login -p` (TRUE reads, secret on argv; GL-SEC-09 covers only the log).

### mautz-et-tong/gitlab-ci-templates

- Gate: step 1 clean (wrong: D1), step 2 `services: None is not of type 'array'` x2, step 3 and 7b gcl rejects `services: null`
  (`.gitlab-ci.yml:141,163`, D15), step 7 12 TRUE `only/except` (GL-FLOW-01), 12 `deploy job without ...` of which 8 are
  `environment: action: verify` jobs (FALSE POSITIVE, D13) and 4 TRUE (`deploy:staging`, `deploy:production` no timeout).
- By hand after the gate: yamllint over the 9 root dotfiles that `.gitlab-ci.yml` includes finds
  `.backend_tests.yml:133 duplication of key ".unit_local_sylius"` (TRUE, missed by the gate, D1).
- Blocks: GL-COMP-01 `root: no license file` (TRUE SHOULD); GL-COMP-02 `base.yml:40 workflow`, `:50 stages`, `:52 default`
  (TRUE, MUST, undocumented aggregate); GL-COMP-03 deploy/smoke/e2e keys `deploy:staging`, `smoke:production`, `e2e:full`
  (TRUE, generic MUST); GL-COMP-05 README/`templates/*.yml` private host `gitlab.wilma.tech` (TRUE); GL-CAT-01 `0` of `6`
  (TRUE); no tag release job in the project (versions by `scripts/versions_sync.py`).

### shipyardbuild/ci-component

- Gate: all green; step 3/4/7b `ok`. Block hits: GL-CAT-05 `.gitlab-ci.yml:20 release-cli:latest` (TRUE); GL-COMP-05
  README lines 14 and 45 `gitlab.com/shipyardbuild/...@1.0.0` (TRUE under the row, D21); GL-INPUT-10 5 hyphen names (TRUE
  CONSIDER); GL-CAT-06 `gl_lint: no SEMVER_TAG variable in any file` (TRUE; message misleading, D17).
- No hit, but the file has real problems no row names: image default `ghcr.io/shipyard/ci-plugin:1` is a floating tag (GL-COMP-06
  grep sees only `latest`, D18); no `rules` input (GL-COMP-07 prints nothing when the input is absent); the self-test job is
  `rules: $SHIPYARD_API_TOKEN && $CI_COMMIT_TAG == null`, so on most pipelines it does not exist and there is no assertion job
  (GL-CAT-02 command cannot report a missing assertion, D3); release job `rules: - if: $CI_COMMIT_TAG` with no SemVer gate.

### ci-review, literal, on xrow-public/ci-tools and mautz-et-tong/gitlab-ci-templates

Followed SKILL.md steps 1 to 7 (scope lists, generator scan, `selftest.sh` `selftest ok: 19 checks`, gate as written,
checks over `gl-all.txt`, dimensions L1 to L7, refutation, report). Results:

```text
# CI review: xrow-public/ci-tools
scope: 82 files (GitLab 82), 1 unit
read: L1 clean (no only/except, no MR rules), L2 findings, L3 findings, L4 findings, L5 findings, L6 findings, L7 findings, L8 not touched
| 1 | MUST | GL-COMP-02 | templates/common/template.yml:81,96,126 | top-level default, variables, stages hit every job in the consumer pipeline | check: templates/common/template.yml:96:variables: | split the shared defaults out of the component, or name the aggregate exception in the README |
| 2 | MUST | GL-COMP-02 | templates/common/template.yml:97-98 | variables CI_REGISTRY and CI_REGISTRY_IMAGE (root .gitlab-ci.yml:50) redefine predefined variables for every job of the consumer | read: `CI_REGISTRY: "$[[ inputs.registry | expand_vars ]]"` | pass the host as an input and read it in the component's own jobs |
| 3 | MUST | GL-SEC-22 (candidate, not covered) | templates/cypress/template.yml:97 | `source <( echo "${CI_BOOTLOADER}" | base64 -d ) $[[ component.sha ]]` executes an encoded blob kept in an input default (66 of 79 templates decode base64) and fetches more code at run time | read | ship the library as plain script in the component or an image pinned by digest |
| 4 | MUST | GL-FLOW-32 | templates/common/template.yml:87-94 | default retry lists unknown_failure and server_timeout_* | check: gljobs.awk | restrict to infrastructure reasons |
| 5 | MUST | GL-CAT-11 | templates/mirror-operator/examples/.gitlab-ci.yml:6-8 | example pins own components at @main | check | pin examples to a SHA or version |
| 6 | MUST | yamllint | templates/docusaurus/template.yml:103, templates/helm-mirror/template.yml:51 | duplicate key: second `needs`/`rules` wins | tool | delete the duplicate |
| 7 | SHOULD | GL-INPUT-03 | 60 inputs, e.g. templates/ansible-ee/template.yml:4 | no description | check | add one |
ran: yamllint 1.x, check-jsonschema, 11 awk and py checks, selftest 19
did not run: gitlab-ci-local steps 3, 4, 7b (python-unittest `parallel` default null rejected, UNVERIFIED), settings, CI Lint (no token), L1 matrix
green does not cover: GL-FLOW-19, GL-SEC-07, GL-SEC-10, GL-SEC-23, GL-GATE-09
Verdict: block
```

```text
# CI review: mautz-et-tong/gitlab-ci-templates
scope: 16 files by hand (7 listed by gl_files.sh plus 9 root dotfiles read by hand), 1 unit
| 1 | MUST | GL-FLOW-01 | .gitlab-ci.yml:65,71,86,92,105,111,126,132,147,153,169,175 | only/except | check: gljobs.awk | convert to rules |
| 2 | MUST | yamllint | .backend_tests.yml:133 | duplicate key `.unit_local_sylius`: first definition silently dropped | tool (run by hand, not by the gate) | delete one |
| 3 | MUST | GL-COMP-02 | templates/base.yml:40,50,52 | top-level workflow, stages, default in a published component | read | split into an aggregate component named in README |
| 4 | MUST | GL-COMP-03 | templates/deploy.yml:69,83,97,111,134,154 | generic job keys `deploy:staging`, `smoke:production`, `e2e:full` collide in a consumer | grep | prefix with the component name |
| 5 | MUST | GL-FLOW-26 | templates/deploy.yml:69 | `deploy:staging` has no `interruptible: false`, no timeout (the 8 verify-job hits are dropped at step 6: D13) | check | set both |
| 6 | MUST | GL-SEC-18 | .gitlab-ci-sylius.yml:233 | service image `...sylius-demo-develop-mysql:latest` | read (file outside the lists) | pin |
| 7 | MUST | GL-CAT-01 | .gitlab-ci.yml | no component is included at @$CI_COMMIT_SHA (0 of 6); `.validate_config.yml` lints only | grep | add the self-test |
ran: yamllint, check-jsonschema, 12 checks, selftest 19
did not run: gitlab-ci-local (rejects `services: null`, D15), CI Lint, settings
Verdict: block
```

The claim scan (`grep -n -E -i 'is (fully )?(secure|safe|hardened)' ...`) printed nothing on both reports. Step-6
refutation dropped 8 gljobs hits (D13) and the GL-CAT-01 count of xrow (D2).

### Author checklist (gitlab-component-author) on shipyardbuild `fetch-shipyard-env`

Step 1 layout and marker grep: README, `.gitlab-ci.yml`, LICENSE present; the marker grep exits 123 with no output (clean).
Step 2 `gl_lint.py spec` prints nothing (clean). Hyphenated names conflict with the checklist line "snake_case" (CONSIDER).
Step 3: `image` comes from an input, but the default `:1` is floating (D18); no `rules` input (GL-COMP-07 `array` default)
and nothing in the skill's "Done" read detects its absence; the job holds a masked token variable and no guard. Step 4:
component at `@$CI_COMMIT_SHA` yes; assertion no (D3). Step 5: `release:` yes, image `latest` (GL-CAT-05 caught), no SemVer
gate; `gl_lint.py semver` prints `no SEMVER_TAG variable in any file` and the skill's instruction (line 252) says the gate
"is written inline"; here there is no gate at all, so "move the pattern into one variable" has nothing to move (D17). Step 6
README: hand-written table `README.md:33`, no `<!-- inputs:NAME -->` markers (GL-CAT-09 prints `0` markers: TRUE). Checklist is
followable to the end; steps 2 and 5 dead-end for a project that never had a gate.

## Artifact defects

| id | file:line | defect | evidence | proposed fix | kind |
|---|---|---|---|---|---|
| D1 | `skills/gitlab-ci-quality-reference/checks/gl_files.sh:33-43` (`reached()`); rule Gate prose `rules/gitlab-ci-quality.md:49`; `skills/ci-review/references/gitlab.md:209-217` | `reached()` follows only `local: /path` with a leading slash. The shorthand string include (`- .kubernetes_deploy.yml`, `- /.ssh_setup.yml`) and `local: file.yml` are never followed, and "Scope by hand" does not name them either (its `local:` grep misses them too) | mautz: `gl_files.sh all` lists 7 of 16 files; yamllint over the 9 skipped root files finds `.backend_tests.yml:133 duplication of key ".unit_local_sylius"`, while Gate step 1 printed nothing and exit 0 | match a bare string item ending `.yml/.yaml` under `include:` and a `local:` value without `/`; add the case to `fixtures/` and to "Scope by hand" | procedure |
| D2 | `catalog-release.md:47` (GL-CAT-01 count) | counts only `.gitlab-ci.yml` and `tests/*.yml`, and only the literal `@$CI_COMMIT_SHA`; a self-test reached through `include: local:` files that pass the version as `@$[[ inputs.version ]]` prints `1` against `79` | xrow: `.gitlab/.components.gitlab-ci.yml:17 component: .../test-component@$[[ inputs.version ]]` with `version: $CI_COMMIT_SHA` from root; the rule row demands the two numbers be equal | list the closure with `gl_files.sh pipeline`, accept `@$[[ inputs.* ]]` when the root sets it to the SHA, or print `read:` | false-positive |
| D3 | `catalog-release.md:53` (GL-CAT-02 curl line) and row GL-CAT-02 | (a) flags every `curl` line lacking both `JOB-TOKEN` and `--fail`, not only the jobs-API assertion; a backslash-continued release `curl --fail-with-body --request POST \` is a hit; (b) a missing assertion job prints nothing, so a self-test with no assertion reads as compliant | devguard `.gitlab-ci.yml:15` hit (release POST, `JOB-TOKEN` on line 16); shipyard has no assertion, command exit 1 and empty | restrict to lines naming `/jobs`; add a positive count `needs: [JOB]` of at least one per included component | false-positive |
| D4 | `components.md:73` (GL-COMP-03 command 1) | pattern `^[A-Za-z0-9_]+:[[:space:]]*$` lists the reserved keywords `variables:`, `default:`, `workflow:` as generic job keys, duplicating GL-COMP-02 | xrow 54 lines (e.g. `templates/ansible-collection/template.yml:54:variables:`); mautz `templates/base.yml:40:workflow:`, `:52:default:` | exclude `variables\|default\|workflow\|stages\|image\|services\|cache\|before_script\|after_script` as the awk already does elsewhere | false-positive |
| D5 | `components.md:106` (GL-COMP-08 hand-kept version inputs) | `inputs\.version` matches `inputs.version_stage`, `inputs.versions` | nubilo `semantic-release/template.yml:160 stage: "$[[ inputs.version_stage ]]"` | `inputs\.version([^A-Za-z0-9_-]|$)` | false-positive |
| D6 | `components.md:100` (GL-COMP-07 RULESDEFAULT); `inputs.md` GL-INPUT-09; `rules/gitlab-ci-quality.md:49` | the block says "any line that carries RULESDEFAULT is the finding" but runs the whole `gl_lint.py spec`, so every NODESC and VARDEFAULT prints; `VARDEFAULT` flags `$CI_REGISTRY`-style defaults that GL-INPUT-09 prescribes for token inputs | devguard 163, xrow 134 VARDEFAULT lines in that block alone | pipe through `grep RULESDEFAULT`; make VARDEFAULT opt-in (`--info`) | false-positive |
| D7 | `includes-and-reuse.md:59` (GL-FLOW-13) and `:63` (GL-FLOW-14) | the anchor/alias grep is not YAML-aware: shell `case ... *h)` and URL `&page=` match; GL-FLOW-14 lists idiomatic `needs: []` | xrow `deploy-argocd/template.yml:112 *h) echo`, `trigger-pipeline:259 &page=${page}`, 9 `needs: []`; devguard `build-nix.yml:137 ...&scheme=https` | limit to YAML keys/values outside block scalars (reuse `gl_lint.py vars`); print `needs: []` only when the job has `extends` | false-positive |
| D8 | `inputs.md:82` (GL-INPUT-06 first command) | lists every `$[[` in root `.gitlab-ci.yml`, but pipeline-level `spec:inputs` is valid there; the label says "HEADERCTX comes from the GL-INPUT-01 run" | xrow `.gitlab-ci.yml:36-40`, nubilo `.gitlab-ci.yml:48-89` (all valid pipeline inputs) | read only files without a `spec:` header, or drop the command and keep the server leg | false-positive |
| D9 | `functions.md:71` (GL-FUNC-03 `action:`) | pattern excludes only the four literal values, so `environment: action: $[[ inputs.environment-action ]]` is listed | xrow `templates/zap/template.yml:81` | also skip values starting `$[[` | false-positive |
| D10 | `rules/gitlab-ci-quality.md:44` (Gate step 8), `functions.md:95`, `checks/func_script_inject.awk`, `gl_files.sh scripts` | step 8 says "a run: job, func.yml, ..." but `scripts` = `all` + `func`, so every classic `script:` is scanned; a Python f-string `f"${{VAR}}"` fires | xrow `templates/zap/template.yml:139` (no `run:` job in the tree) | scan only files where `^  run:` or `func.yml` exists, or rename the step | false-positive |
| D11 | `supply-chain.md:88` (GL-SEC-20 block) | comment says "project pipelines only, not component templates" but `gl_files.sh pipeline` adds every file a root `include: local:` reaches, so a component project that includes its templates locally is graded as a project pipeline | nubilo 14 jobs from `templates/base`, `helm-build`, `lint`, `semantic-release` | filter paths under `templates/` in the awk or the list | false-positive |
| D12 | `supply-chain.md:82` (GL-SEC-18, `image_refs.awk`) | prints any `name:` value, including `environment: name: staging`, label and step names | mautz `deploy.yml:76,90,104,121`; xrow `label/template.yml:13,15,17`, `changelog-generator:29` | track the `image:` block, or skip keys under `environment:`, `labels:`, `run:` | false-positive |
| D13 | `checks/gljobs.awk:22-23` (flush), `:65` (`act`) | `environment: action: verify/access/prepare` only waives the rules and resource_group lines; the job still prints `deploy job without interruptible: false` and `without timeout`. For a read-only smoke or e2e job `interruptible: true` is the right value | mautz `deploy.yml:83,97,134,154` (hidden parents set `interruptible: true`); xrow `cypress/template.yml:64` (`action: verify`) | if `act` and no `rg`, `pub`, `pushes`: print a `read:` line only | severity |
| D14 | `checks/local_gate.sh:21-31` (`classify`), `rules/gitlab-ci-quality.md:49` | gcl rejects an input `default: null` with `type: number` (`parallel input: provided value is not a number`), exits 1 with the raw message: not classified as a known misfire and not a rule row, so steps 3, 4, 7b are red for all 82 files and every real finding behind it is hidden. Whether the server accepts it is not established (no token) | xrow `python-unittest/template.yml:22-25`, Gate steps 3, 4, 7b identical `exit=1` | classify as `did not run: ... input default null (UNVERIFIED, prove with CI Lint dry run)`; add a GL-INPUT row for null defaults (UNVERIFIED, SHOULD) | cannot-run |
| D15 | `components.md:102` (GL-COMP-07 null grep) vs. Gate steps 2, 3, 7b | the null-unset grep reads only `templates/` and only `rules\|default`. `services: null`, `artifacts: null`, `before_script: null` in a pipeline file reach gcl and check-jsonschema as hard failures (`services: None is not of type 'array'`), with no rule ID to cite and no known-misfire label | mautz `.gitlab-ci.yml:141,163 services: null`; step 2 exit 123, steps 3 and 7b exit 1 | widen the grep to any key in `all`; document null-unset as one finding with the tool's two errors named | procedure |
| D16 | `skills/ci-review/SKILL.md:118-131` (generator scan) | the scan covers workflows, root and `.gitlab/ci/` only; a generated component template (`templates/*.yml`) is not seen, so findings are filed against the output | devguard 27 `templates/*.yml` carry `# This file is automatically generated. Do not edit directly.` on line 4 (source `src/templates/*.ts`); the scan lists only the 27 `.github/workflows/*` | add `':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml'` to the pathspecs | procedure |
| D17 | `run-control.md:180` (GL-FLOW-50 blocks); `catalog-release.md` GL-CAT-06; `gitlab-component-author/SKILL.md:252` | (a) both FLOW-50 commands key on `^\s+release:` in `pipeline` files: a tag pipeline that creates the release by `curl POST /releases` with `JOB-TOKEN` is invisible, and `templates/` is not listed; (b) `gl_lint.py semver` prints "no SEMVER_TAG variable in any file" for a project with no tag gate at all, and the author skill calls it an inline gate | devguard `.gitlab-ci.yml:5-21` (API release, `if: $CI_COMMIT_TAG`, no ancestry); shipyard `.gitlab-ci.yml:22 if: $CI_COMMIT_TAG` | (a) HAS on `release:` OR `/releases`; (b) print `no tag gate` when the release rule has no `=~`, and teach the skill both cases | procedure |
| D18 | `components.md:81` (GL-COMP-06 grep) | catches `latest` only, while the row says "concrete tag": a floating major `:1` or a branch tag `:main` passes (devguard `:main` was caught only by the GL-SEC-18 awk) | shipyard `fetch-shipyard-env.yml` input `image` default `ghcr.io/shipyard/ci-plugin:1` | extend with `:[0-9]+['"]?$` for inputs named `image` | missing-rule |
| D19 | `inputs.md:60` (GL-INPUT-04, MUST); `rules/gitlab-ci-quality.md` row 11 | MUST for every string input in a script body. All four trees that interpolate inputs break it on essentially every input, by design (image, flags, URLs the consumer writes into their own pipeline); the stated threat (a value an attacker writes) needs an untrusted source, which row text does not define | devguard 812 hits in 27 files, xrow 243, nubilo 34, mautz 4 | MUST when an input can be fed from `trigger:inputs`, the API or a variable-expanded user value; SHOULD otherwise; ship a count so a reviewer reads the shape, not 800 lines | severity |
| D20 | `rules-and-workflow.md:63` (GL-FLOW-02 top-level keys), `inputs.md` blocks 02/03, `ci-review/SKILL.md` step 4 | broad listing greps return hundreds of lines (xrow 512, devguard 812) with no ordering; the `| head -50` cap the skill prescribes hides the real hits behind the first file | xrow rules-and-workflow.02 512 lines, first 50 from 4 files | print per-file counts first (`grep -c`), then the hit lines of files with a count above a threshold | procedure |
| D21 | `components.md:95` (GL-COMP-05, MUST, includes README) | MUST on a README snippet with a literal host; a project that lives on gitlab.com only writes `gitlab.com/...` (GitLab's own Catalog page shows that form; not fetched this round, UNVERIFIED), and the row has no exemption | shipyard `README.md:14,45`; real harm shown only by mautz (private host in a `component:` include in README and in `base.yml:5` comments) | MUST for `templates/` and `.gitlab-ci.yml`; SHOULD for README | severity |
| D22 | `tokens-and-secrets.md:123` (GL-SEC-29) | the row and block cover `=~` on identity variables only; equality on `CI_PROJECT_NAME`, which is not unique across namespaces or forks, is neither named nor listed | xrow `templates/common/template.yml:77 if: '$CI_PROJECT_NAME != "ci-tools"'` and 10 more files; block prints nothing | list `CI_PROJECT_NAME ==\|!=` and `CI_PROJECT_TITLE`; row text: prefer `CI_PROJECT_ID` or `CI_PROJECT_PATH` | missing-rule |
| D23 | `components.md:62` (GL-COMP-02 row and block) | rationale names `variables` as hitting every job, but not that a component can redefine PREDEFINED variables (`CI_REGISTRY`, `CI_REGISTRY_IMAGE`, `CI_DEBUG_TRACE`, `CI_REGISTRY_PROJECT_PATH`): consumers' own jobs change registry and trace behaviour | xrow `common/template.yml:96-116`, root `.gitlab-ci.yml:50-51` | add a GL-COMP row (MUST: a component never assigns a `CI_*` name in `variables:`); check `^\s+CI_[A-Z_]+:` under top-level `variables:` | missing-rule |
| D24 | `supply-chain.md:109` (GL-SEC-22 first command) | matches `curl\|wget ... \| sh`, `source`, `eval` fed by a download; does not match an executable payload decoded from a variable or input default | xrow: `source <( echo "${CI_BOOTLOADER}" \| base64 -d ) $[[ component.sha ]]` in 94 places (66 of 79 templates use `base64 -d`), blob in input default `common/template.yml:56` that then fetches a library with a token | new row, SHOULD: no `base64 -d` or `source <(` of an encoded value in a script; MUST when it also fetches code at run time | missing-rule |
| D25 | `components.md:100`, `catalog-release.md:47` | the self-test alternative of GL-CAT-01 ("a structural validator or a fixtures lint through gitlab-ci-local") does not say whether a local include of each template plus fixture children counts | nubilo: 11 templates tested end to end by `include: local:` plus trigger children, graded `0 of 11` MUST | state the accepted forms (local include with fixtures: SHOULD) and what it cannot test (`component.*` context, spec at catalog publish) | severity |
| D26 | `checks/gl_files.sh` globs `**/.gitlab-ci.yml` | nested example or fixture pipelines under `templates/<name>/` are graded as real pipelines | xrow `templates/mirror-operator/examples/.gitlab-ci.yml:6-8` (`@main` x3), empty `templates/ansible-ee/.gitlab-ci.yml` (step 2 exit 123) | exclude `templates/*/**` and `**/examples/**` from `pipeline`, or tag them `example` | false-positive |
| D27 | `lint-and-local.md` block GL-GATE-13 scopes | `curl -s -H "PRIVATE-TOKEN: $GL_LINT_TOKEN" "$CI_API_V4_URL/personal_access_tokens/self" \| jq -c .scopes` has no guard: unset variables make curl print nothing and the run reads as a pass; the "prints [read_api]" check relies on the reader noticing empty output | all five trees print nothing | `[ -n "$GL_LINT_TOKEN" ] \|\| echo "did not run: no token"` first | procedure |
| D28 | `catalog-release.md:64-68` GL-CAT-06 and block `git tag -l \| grep -c` | tag-form counts read local tags; on a shallow or fresh CI clone both print `0 0` and the "mixed project" test says nothing; GL-CAT-17 uses `git ls-remote origin` instead | all five clones (depth 1) | use `git ls-remote --tags origin` in both, print `did not run` when it fails | procedure |

## Uncovered mechanisms

| # | mechanism | tree and line | class |
|---|---|---|---|
| U1 | Encoded executable payload in an input default, decoded and `source`d at run time, which then fetches further code from the component's git ref with a deployment token. A consumer pin by SHA does not show what the blob does, and `GL-CAT-14` bump review reads YAML, not a base64 string | xrow `common/template.yml:56`, `cypress/template.yml:97`, 94 sites | NEW CLASS candidate (supply chain: opaque payload; neighbour of GL-SEC-22, D24) |
| U2 | A component assigns predefined `CI_*` variables (`CI_REGISTRY`, `CI_REGISTRY_IMAGE`) at top level | xrow `common/template.yml:96-98`, `.gitlab-ci.yml:50-51` | instance of GL-COMP-02 with a new failure (D23); candidate sub-row |
| U3 | Duplicate key inside a `spec:inputs` header: the second `rules:` input definition replaces the first, so its default is lost and the input becomes a different shape | xrow `helm-mirror/template.yml:51` | instance of GL-F42 / GL-GATE-01; caught only when the file is in the list |
| U4 | `key: null` unset of inherited keys (`services`, `artifacts`, `before_script`) in a pipeline file; gcl and check-jsonschema reject, GitLab behaviour undocumented | mautz `.gitlab-ci.yml:50-168` | instance of GL-COMP-07 item 5 ("Unsetting a key with null"); grep coverage gap (D15) |
| U5 | Release created by the Releases API from a tag pipeline: no `release:` keyword (so GL-CAT-04 prints `1` only for the other file), no ancestry job, no SemVer gate, JSON body built by string interpolation | devguard `.gitlab-ci.yml:5-21` | instance of GL-FLOW-50, GL-CAT-04, GL-CAT-06 with a detection gap (D17) |
| U6 | Project identity by `CI_PROJECT_NAME` equality | xrow `common/template.yml:77` and 10 files | instance of GL-SEC-29 (D22) |
| U7 | Generated component library (27 templates from TypeScript) whose release job and image are hand-written; the generated header sits where the review scan does not look | devguard | instance of GHA-FLOW-56 by analogy (D16) |
| U8 | `-p ${CI_REGISTRY_PASSWORD}` on a command line (`devguard-scanner login -u .. -p ..`, `crane auth login -p`): value is in argv, not in the log | nubilo `container-build/template.yml:444,486,551`; devguard `attest.yml:106` | instance of GL-SEC-09 only in spirit (the row covers stdout and the log); candidate SHOULD `--password-stdin` |
| U9 | Self-test job whose `rules` need a secret and exclude tags: it runs on almost no pipeline, so the component is never proven | shipyard `.gitlab-ci.yml:14-16` | instance of GL-CAT-02 (D3) |
| U10 | `when: manual` production deploy with `allow_failure: true` and `needs:` on e2e, inside a component with `stage: production` as an extra stage the consumer must declare | mautz `deploy.yml:111-125` | instance of GL-COMP-04 (stage input) plus GL-FLOW-09, no new class |

New class candidates: U1 (opaque encoded payload plus runtime code fetch) and the predefined-variable override of U2
(sub-row of GL-COMP-02). Nothing else exceeds an existing ID.

## What held

- Gate step 1 yamllint with `key-duplicates` found three real duplicate-key defects (xrow x2, mautz after the file list was fixed by hand).
- Steps 3, 4, 7b printed `ok gitlab-ci-local preview/chain/merged` on devguard, nubilo and shipyard, and `did not run`/raw errors only
  where the tool rejected the input; no run left `.gitlab-ci-local/` behind (`git status` clean on all five trees).
- Step 2 printed `SKIP check-jsonschema ... two documents` for all two-document files, never an error for a valid spec header.
- Step 7 and 7b `strategy: mirror` / `inherit: variables` findings on nubilo and xrow `test-component` (TRUE, correct row), `only/except` on mautz
  (12 of 12 TRUE), `retry` outside the allow-list on xrow `default:` (TRUE).
- GL-CAT-05 `release-cli:latest` on devguard `templates/release.yml:67` and shipyard `.gitlab-ci.yml:20` (both TRUE).
- GL-CAT-17 listed the non-SemVer tags `1.0` (xrow) and `0.0.05` (devguard) from `ls-remote` (TRUE).
- GL-COMP-02, GL-COMP-03 (prefixed-generic MUST wording), GL-COMP-01 license line and GL-INPUT-03, GL-INPUT-10 CONSIDER were right in count and
  severity on real components; GL-INPUT-09 matched devguard's `default: $DEVGUARD_TOKEN` as compliant by reading, not by grep.
- GL-CAT-12 and GL-CAT-13 printed `0` on all five trees (no remote include, no `project:` without `ref:`): no false hit.
- `selftest.sh` `selftest ok: 19 checks`; `server_lint.sh` printed `SKIP gitlab-ci-lint: no GL_LINT_TOKEN` and the `NOT RUN` line, exit 3, on every tree;
  the report ending `ran:`, `did not run:`, `green does not cover:` was producible for each.
- The `ci-review` skeleton (steps 1 to 7, report table, claim scan) ran as written on two trees; the author checklist was followable to the end
  except steps 2 and 5 (D17).
