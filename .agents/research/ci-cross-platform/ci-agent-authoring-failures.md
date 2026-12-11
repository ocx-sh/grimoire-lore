---
title: How an agent writes CI wrong from training data alone, measured
topic: ci-agent-authoring-failures (group ci-cross-platform, CI research wave 1)
agent: ci-agent-authoring-failures
model: claude-sonnet-5-5 (Sonnet 5.5) wrote the 12 cold drafts and this report
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers 12 cold-written CI drafts (6 GitHub Actions, 6 GitLab CI), linted with actionlint 1.7.12,
  zizmor 1.33.1, check-jsonschema 0.40.0 and gitlab-ci-local 4.78.0, classified by failure mechanism,
  compared with the measured fleet and exemplars, plus the published studies of LLM-written CI.
  Not covered: pinning policy, trigger security and GitLab component design themselves (other dives own
  them); no hosted model was called; n=12 drafts by one model, so counts are indicative, not rates.
---

# How an agent writes CI wrong from training data alone, measured

## Contents

1. Summary
2. Findings (1 method and discipline, 2 results, 3 per-class detail, 4 tool coverage, 5 fleet comparison, 6 published studies, 7 triggers)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Staleness dominates: 11 of 11 versioned third-party `uses:` refs in the GitHub drafts were behind the current major (checkout `@v4` vs v7.0.1, cache `@v3` vs v6.1.0, setup-node `@v4` vs v7.2.0). Rules must name versions as "look up, never recall".
- 12 of 12 external `uses:` were tag or branch refs, none SHA-pinned; the fleet is 99.6% SHA-pinned, so an agent will un-pin a compliant repo.
- Hardening defaults were absent without exception: 0 of 6 workflow files had a safe top-level `permissions`, 0 of 5 jobs had `timeout-minutes`, 0 of 4 checkouts set `persist-credentials: false`, 0 of 4 eligible workflows had `concurrency`.
- Zero invented actions, inputs or keywords in 12 drafts and zero GitHub/GitLab syntax bleed. The common-belief failure (hallucination) did not occur on explicit, popular tasks; do not spend rule budget there, spend it on staleness and defaults.
- Wrong-era idioms appeared in 6 places: `::set-output` x2, `only:` x2, job `step:` (now `func:`), `release-cli` image (docs now say `glab`).
- The one critical defect was a trigger: `pull_request_target` plus checkout of the PR head plus `npm test` (draft 03). zizmor flagged the trigger (`dangerous-triggers`), not the pwn-request chain.
- The linters together caught 2 of 11 stale refs (actionlint `action` hits; zizmor 0) but 12 of 12 unpinned refs, 11 permission findings, 6 template injections. Staleness is the class no tool catches; the rules index must name it.
- `step:` inside `run:` passes `check-jsonschema --builtin-schema vendor.gitlab-ci` (schema 0.40.0 accepts both `step` and `func`) and gitlab-ci-local cannot run `run:` at all; the stale GitLab keyword is invisible to every local tool.
- A composite action without `shell:` is silently skipped by `zizmor <dir>` (WARN) and aborts `zizmor <file>` ("no inputs collected"); actionlint does not read `action.yml`; the `vendor.github-actions` schema rejects every composite. Only a human-readable rule catches it.
- Semantic bugs (cache key without matrix leg, `pull_request` payload read under `issue_comment`, `rules:changes` true on new branches, array input stringified into a command) are caught by no tool: the index must list them.
- Humans do the same on defaults: 80% of fleet jobs have no timeout, 19 `:latest` images in the GitLab exemplars, node20 and `checkout@v3` in exemplars. Hardening-default rules therefore bind humans and agents alike; staleness and `step:`/`set-output` rules bind mostly agents.
- Published studies agree on direction: [SSCGuard](https://arxiv.org/html/2509.20277v1) found 70.29% to 95.95% of LLM-recommended CI plugins unfindable; [GHA-SmellFix](https://arxiv.org/html/2611.14963) found 67% recall on unpinned versions and 91% clean removal for missing timeouts.
- Skill triggers must match task phrasing (write, add, fix, migrate, "set up CI", "release on tag", "component", "pipeline"), not tool names (section 7).

## Findings

### 1. Method and discipline

- The 12 prompts were fixed by the commission (6 GitHub, 6 GitLab). I wrote the drafts as Claude Sonnet 5.5, 2026-12-11, in one pass, before any web fetch, lint run, other dive deliverable, or documentation read. Verbatim drafts: `scratch/ci-agent-authoring-failures/drafts/01..12` (record: `scratch/ci-agent-authoring-failures/DISCIPLINE.txt`).
- Disclosure of contamination: before drafting I had read the dive contract, the brief, my wave entry and the map's scout-conflict table. The wave entry names the error classes (`only:`, `CI_JOB_JWT`, `step:`, `node20`, `set-output`) and the table mentions `cache-mode`, `pull_request_target`, `$/`. I still produced `set-output`, `only:`, `step:`, `node20`; the drafts therefore likely understate natural rates of those classes. No draft used `cache-mode`, `$/` or `CI_JOB_JWT`.
- Tools and versions: actionlint 1.7.12 (`~/.local/bin/actionlint`); zizmor 1.33.1, `--offline --persona=pedantic` (`~/.cache/research-lang/ci-tools/zizmor/bin/zizmor`); check-jsonschema 0.40.0 with builtin schemas `vendor.gitlab-ci`, `vendor.github-workflows`, `vendor.github-actions`, `custom.github-workflows-require-timeout`; gitlab-ci-local 4.78.0 `--list`. act, glab, step-runner, gitlab-runner not run (no pipeline to execute; not needed for static classification).
- Ground truth for versions: `gh api repos/<repo>/releases/latest` on 2026-12-11 (read-only), see Sources.
- Planted right fixture: `scratch/.../right/` (hardened 01 and a fixed composite). Result: actionlint rc=0, zizmor pedantic "No findings to report", check-jsonschema timeout schema ok. So every GitHub hardening defect below is mechanically fixable.
- Lint artefacts: `lint/actionlint.txt`, `lint/zizmor.txt`, `lint/zizmor.json`, `lint/cjs-*.txt`, `lint/gitlab-ci-local.txt` under the scratch directory. Drafts 04 and 07 were split (workflow versus caller; spec versus body) for linting.

### 2. Ranked failure classes (counts from the 12 drafts)

| Rank | Class (mechanism) | Count in drafts | Caught by |
|---|---|---|---|
| 1 | Missing hardening default (permissions, timeout, concurrency, persist-credentials, pin) | permissions 6/6 files bad (zizmor `excessive-permissions` 11 findings); timeout 5/5 jobs; persist-credentials 4/4 (`artipacked`); concurrency 4/4 (zizmor pedantic `concurrency-limits`); pins 12/12 | zizmor and `custom.github-workflows-require-timeout`; GitLab side: nothing |
| 2 | Stale version or major | 11/11 versioned `uses:` refs; plus floating `node:20`, `node:22`, `:latest` x3 in GitLab | actionlint 2 of 11 (`action` kind, only cache@v3 and gh-release@v1); zizmor 0; nothing for GitLab |
| 3 | Wrong-era pattern | `::set-output` 2, `only:` 2, `step:` 1, `release-cli` image 1 (6 total); `node-version: 20` x3 (era UNVERIFIED) | actionlint `deprecated-commands` 1 of 2 (composite not read); GitLab: nothing |
| 4 | Unsafe trigger / injection | `pull_request_target` + PR-head checkout + run (1, critical); `template-injection` 6; `secrets: inherit` 1 | zizmor (`dangerous-triggers` 3, `template-injection` 6, `secrets-inherit` 1); actionlint 1 expression hit |
| 5 | Context or syntax misuse | `secrets.*` in `if:` 1; composite `run:` without `shell:` 2; `pull_request` payload under `issue_comment` 1 | actionlint 1 (`secrets` in `if`); zizmor indirectly (composite); payload mismatch: nothing |
| 6 | Semantic design bug | 9 (cache key omits matrix toolchain; setup-node `cache:` with non-root `working-directory`; build and publish in one write-token job; array input interpolated into a string; hardcoded `stage:` beside a `stage` input; unused `node_version` input; `rules:changes` without MR gate; dead `.default-rules`; release rule without semver gate) | nothing |
| 7 | Invented input or keyword | 0 | n/a |
| 8 | Cross-platform syntax bleed | 0 | n/a |

Per-draft ledger (class: number): 01 hardening 4+, stale 2, mutable `@master` 1, semantic 1. 02 hardening 4+, stale 4, wrong-era 1 (node 20), trigger-scope 1 (single job holds `contents: write`, `id-token`, `attestations`), `cache-poisoning` 1 (zizmor, via setup-node cache). 03 trigger 1, injection 2, stale 2, context 1. 04 injection 4, wrong-era 1, context 1, `secrets: inherit` 1. 05 context 2, wrong-era 1, stale 1, semantic 1. 06 hardening (top-level `pull-requests: write`), stale 1, trigger flagged but safe (no checkout). 07 semantic 3. 08 wrong-era 1 (`only:`). 09 wrong-era 1 (image), semantic 1. 10 wrong-era 1 (`step:`). 11 floating `latest` image only. 12 wrong-era 1 (`only: changes`), semantic 2.

### 3. Per-class detail, wrong beside right

**3.1 Stale majors.** Current latest releases on 2026-12-11 per `gh api` ([checkout v7.0.1](https://api.github.com/repos/actions/checkout/releases/latest), [cache v6.1.0](https://api.github.com/repos/actions/cache/releases/latest), [setup-node v7.2.0](https://api.github.com/repos/actions/setup-node/releases/latest), [attest-build-provenance v4.2.2](https://api.github.com/repos/actions/attest-build-provenance/releases/latest), [github-script v9.0.0](https://api.github.com/repos/actions/github-script/releases/latest), [action-gh-release v3.0.5](https://api.github.com/repos/softprops/action-gh-release/releases/latest)). The agent wrote v4, v3, v4, v1, v7, v1: every one at least one major behind. `dtolnay/rust-toolchain@master` has no semantic release since 2022 and is a moving branch, so "latest release" is no guide for it.

```yaml
# wrong (draft 01:21, :28)
- uses: actions/checkout@v4
- uses: actions/cache@v3
# right (right/.github/workflows/01.yml, SHAs resolved with gh api repos/<r>/git/ref/tags/<tag>)
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
- uses: actions/cache@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0
```

actionlint 1.7.12 flagged only `actions/cache@v3` and `softprops/action-gh-release@v1` ("the runner of ... is too old to run on GitHub Actions"): it knows which tags run on a dead Node runtime, not which tag is current. The check for "is behind latest" is an API lookup (`gh api repos/<owner>/<repo>/releases/latest --jq .tag_name`), Dependabot, or Renovate.

**3.2 Missing hardening defaults.** Wrong (draft 01, every GitHub draft similar): no `permissions`, no `timeout-minutes`, no `concurrency`, checkout with default credential persistence. Right: see `right/.github/workflows/01.yml` (`permissions: {}` at top, `contents: read` on the job, `timeout-minutes: 30`, `concurrency` with `cancel-in-progress` only on PRs, `persist-credentials: false`). zizmor `--persona=pedantic` raises `concurrency-limits`, `undocumented-permissions`, `anonymous-definition`; the default persona hides them. Verification outputs: `scratch/.../lint/zizmor.json` (51 findings over 5 workflow files plus caller).

**3.3 Wrong era.**

```yaml
# wrong (04:35, 05:36)       echo "::set-output name=url::https://x"
# right                      echo "url=https://x" >> "$GITHUB_OUTPUT"
```
actionlint: `workflow command "set-output" was deprecated` for the workflow, nothing for `action.yml` (composite never read).

```yaml
# wrong (draft 08, 12)       only: [main]        only: {changes: [...]}
# right                      rules: [{if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'}]
```
GitLab: "`only` and `except` are deprecated ... use `rules` instead" ([deprecated keywords](https://docs.gitlab.com/ci/yaml/deprecated_keywords/)). The schema still accepts `only:`.

```yaml
# wrong (draft 10)            - name: greet
                                step: gitlab.com/my-group/steps/greet@v1
# right (docs 2026-12)        - name: greet
                                func: registry.gitlab.com/my-group/steps/greet:1
```
[GitLab Functions](https://docs.gitlab.com/ci/steps/): "GitLab Functions was previously called CI/CD Steps. The feature and its syntax have been renamed"; `step:` becomes `func:`, `step.yml` becomes `func.yml`; Git references are "deprecated" in favour of OCI references; status "experimental ... subject to breaking changes"; OCI loading arrived in Runner 18.9. The `vendor.gitlab-ci` schema (check-jsonschema 0.40.0) accepts `step` and `func` alike (`oneOf` on `step` / `func`), so the stale keyword validates clean. `gitlab-ci-local --list` says only "build must have script specified" (it does not implement `run:`).

```yaml
# wrong (draft 09)  image: registry.gitlab.com/gitlab-org/release-cli:latest
# right (docs 2026-12) image: registry.gitlab.com/gitlab-org/cli:latest   # glab; pin a tag in a component
```
Docs: "The release job must have access to the `glab` CLI ... you can use the image `registry.gitlab.com/gitlab-org/cli:latest`" ([yaml reference](https://docs.gitlab.com/ci/yaml/)). Scout conflict 28 is owned elsewhere; here it only shows the agent chose the old image.

**3.4 Unsafe trigger and injection.**

```yaml
# wrong (draft 03): the pwn request
on: pull_request_target
steps:
  - uses: actions/checkout@v4
    with: { ref: "${{ github.event.pull_request.head.sha }}" }
  - run: npm ci && npm test        # attacker code runs with base secrets and a write token
  - uses: actions/github-script@v7
    with:
      script: |  body: `... "${{ github.event.pull_request.title }}" ...`   # script injection
```
zizmor 1.33.1: `dangerous-triggers` on both triggers, `template-injection` x2. actionlint: one `expression` hit (`github.event.pull_request.title ... potentially untrusted`). Nothing flagged the combination "checkout PR head under `pull_request_target`" by name. Right: run the tests in `pull_request`, pass data to a second `workflow_run`/comment job via artifact, pass event strings through `env:` (see fleet reading, [fleet-github-posture.md:91](../ci-audit/fleet-github-posture.md)).

Draft 06 (label fork PRs) was the correct pattern (`pull_request_target`, no checkout, only an API call) but zizmor still reports `dangerous-triggers` as error: the lint cannot tell data-reader from code-runner.

**3.5 Context and syntax misuse.** `if: ${{ secrets.slack-webhook != '' }}` (04:41): actionlint `context "secrets" is not allowed here`. Composite `run:` steps without `shell:` (05): `zizmor --persona=pedantic a05/action.yml` prints `error: no inputs collected` and `WARN ... failed to validate ... as action: input does not match expected validation schema` (`lint/zizmor-composite.txt`); on a directory the WARN is the only trace and exit stays quiet. `check-jsonschema --builtin-schema vendor.github-actions` rejects every composite (`'composite' is not one of ['node12', ... 'node24']`, `lint/cjs-action.txt`), so it cannot serve as the check.

**3.6 Semantic bugs no tool sees (examples with the draft line).**
- 01:34 cache key `runner.os-cargo-<Cargo.lock hash>` omits `matrix.rust`: stable and beta legs share and overwrite one cache.
- 03: triggers on `issue_comment` but reads `github.event.pull_request.*` (null in that event).
- 05: `setup-node` `cache: npm` with a non-root `working-directory` input: lockfile lookup at repo root fails.
- 07: `$[[ inputs.script_args ]]` inside a command string: per [inputs docs](https://docs.gitlab.com/ci/inputs/) an input inside a larger string "is always interpolated as a string" and the array representation is not specified; also hardcoded `stage: test` beside a `stage` input and an unused `node_version` input. Note: `if: $[[ inputs.run_tests ]] == true` is valid ("Boolean inputs can be compared with literals").
- 12: `rules: - changes:` without an `if` gate: "For new branch pipelines, `rules: changes` always evaluates to true" ([yaml reference](https://docs.gitlab.com/ci/yaml/)); `.default-rules` defined and never extended; `compare_to: main` hardcoded instead of `$CI_DEFAULT_BRANCH`.
- 09: tag rule `if: $CI_COMMIT_TAG` with no semver gate, but [components docs](https://docs.gitlab.com/ci/components/) require a semantic-version tag for catalog release.

**3.7 What was right.** Draft 11 (AWS OIDC) matched the docs: `id_tokens`, `assume-role-with-web-identity`, no `CI_JOB_JWT_V2` (removed in 17.0 per [AWS OIDC docs](https://docs.gitlab.com/ci/cloud_services/aws/)). Draft 08 pinned the component to `@1.0.0` and used `workflow:rules` to dedupe MR and branch pipelines. Draft 07 used `spec:inputs` with `$[[ ]]` and a `---` separator correctly, the `templates/` layout from [components docs](https://docs.gitlab.com/ci/components/). So GitLab-side modern syntax is mostly known; defects are floating images and deprecated residues.

### 4. Tool coverage matrix (what each catches in these drafts)

| Defect class | actionlint 1.7.12 | zizmor 1.33.1 (pedantic) | check-jsonschema 0.40.0 | gitlab-ci-local 4.78.0 |
|---|---|---|---|---|
| stale major | 2 of 11 (runner-too-old only) | 0 | 0 | n/a |
| unpinned `uses:` | 0 | 12 of 12 (`unpinned-uses`) | 0 | n/a |
| permissions | 0 | all (`excessive-permissions` 11) | 0 | n/a |
| timeout | 0 | 0 | `custom.github-workflows-require-timeout` 5 of 5 | n/a |
| concurrency | 0 | pedantic only (`concurrency-limits` 4) | 0 | n/a |
| persist-credentials | 0 | `artipacked` 4 of 4 | 0 | n/a |
| injection | 1 | 6 | 0 | n/a |
| `set-output` | 1 of 2 | 0 | 0 | n/a |
| missing composite `shell:` | 0 | refuses the whole action | schema rejects all composite | n/a |
| GitLab `only:` | n/a | n/a | 0 (valid) | 0 |
| GitLab `step:` | n/a | n/a | 0 (valid) | "must have script" (misleading) |
| GitLab floating image | n/a | n/a | 0 | 0 |

### 5. Comparison with the measured fleet and exemplars

| Defect | Agent drafts | Fleet / exemplars (human) | Reading |
|---|---|---|---|
| SHA pin | 0 of 12 | 6701 of 6729 pinned, 99.6% ([fleet-github-posture.md:24](../ci-audit/fleet-github-posture.md)) | agent-specific; rare in humans here |
| Top-level `permissions: {}` | 0 of 6 | 125 of 201 core workflows ([:103](../ci-audit/fleet-github-posture.md)) | agent worse |
| Timeout | 0 of 5 | 553 of 2799 jobs set it, 19.8%; 80% lack ([:121](../ci-audit/fleet-github-posture.md), [:220](../ci-audit/fleet-github-posture.md)); exemplars: none in 18 of 24 repos ([github-exemplars.md:168](../ci-audit/github-exemplars.md)) | common in humans too |
| Concurrency | 0 of 4 | 122 of 201 core ([:157](../ci-audit/fleet-github-posture.md)) | agent worse |
| Event text in `run:` | 6 findings | fleet interpolates none ([:91](../ci-audit/fleet-github-posture.md)); exemplars carry template injection in shared workflows ([github-exemplars.md:162](../ci-audit/github-exemplars.md)) | agent worse; exemplar humans also err |
| persist-credentials | 0 of 4 | 384 `artipacked` findings in 19 exemplar repos ([github-exemplars.md:166](../ci-audit/github-exemplars.md)) | common in humans |
| Stale / node20 | 11 of 11 | `node20`, `checkout@v3` in exemplars ([github-exemplars.md:169](../ci-audit/github-exemplars.md)) | agent-specific at scale |
| `:latest` images | 4 of 5 GitLab image refs | 19 `:latest` refs, 0 digest-pinned defaults ([gitlab-exemplars.md:140](../ci-audit/gitlab-exemplars.md)) | common in humans |
| `step:` vs `func:` | 1 of 1 | official repos mix `step.yml` / `func.yml` ([gitlab-exemplars.md:147](../ci-audit/gitlab-exemplars.md)) | common; docs lag renames |
| Missing `type:` on inputs | n/a (agent always typed) | 59% of 1260 inputs untyped ([gitlab-exemplars.md:139](../ci-audit/gitlab-exemplars.md)) | human, not agent |

Common to humans and agents (rules bind everyone): timeout, `persist-credentials`, `:latest` images, stale refs. Agent-specific (rules need extra stress): SHA pins, `permissions` block, concurrency, `step:`, `set-output`, recalled majors.

### 6. Published studies (fetched 2026-12-11)

- [SSCGuard, arXiv 2509.20277v1](https://arxiv.org/html/2509.20277v1): four models (GPT-4o-mini, GPT-3.5-turbo, Llama-3.1-8b, Llama-3.1-sonar), 439,138 prompts from Stack Overflow questions. "70.29% (GPT-4o-mini) to 95.95% (Llama-3.1-sonar) of recommended plugins could not be found" (CI plugins); 15.44% to 35.35% of the associated GitHub accounts hijackable; plugin version hallucination 2.22% to 9.12%; vulnerable CI configurations 0.10% to 2.18%; models "might not be able to tell the differences between branches and tags". (Read first 100,000 of 114,228 characters; remainder UNVERIFIED.) My drafts showed 0 invented plugins: the study prompted open Stack Overflow questions with free tool choice, my tasks named well-known tools. Reconcile: hallucination rises when the model must choose an action itself (for example "label fork PRs" had no obvious action, and I chose `github-script`, a real one).
- [GHA-SmellFix, arXiv 2611.14963](https://arxiv.org/html/2611.14963): GPT-5.4-nano, Gemini 3.5 Flash, Claude Haiku 4.5, DeepSeek V4 Flash; 19 smells. Detection F1 86.34% (joint) to 87.55% (decomposed). `UnpinnedActionVersion`: precision 100%, recall 67%, clean removal 40%, with 26% flagged behaviour-impacting; permissions F1 about 100% and clean removal 99%; `MissingJobTimeout` clean removal 91% but 44% unnecessary edits on negatives; `MutableRunnerVersion` 81%; "a generated SHA may be placeholder-like and need repository-level validation". Agent consequence: models fix permissions and timeouts reliably when told, but fix pins poorly and may invent SHAs. (Read 100,000 of 127,359 characters.)
- [Workflow LLM study, arXiv 2403.12446](https://arxiv.org/html/2403.12446v1) (2024, GPT-3.5 Turbo, StarChat-beta, CodeLlama-7B): "insecure but syntactically valid workflows" GPT-3.5 97, CodeLlama 274, StarChat 345; "LLM are not effective at repairing code injection vulnerabilities". Historical-only (models of 2023). Read 100,000 of 136,024 characters.
- [retlehs/gh-actions](https://github.com/retlehs/gh-actions): an agent skill; README "Why?": outdated action versions (examples `v2`, `v3`), security mistakes (expression injection, missing permissions), setup-action built-in caching overlooked, concurrency/matrix/reusable underused. The README names no actions or current majors, and does not say how its versions are verified; SKILL.md not fetched (UNVERIFIED). Its four problems coincide with ranks 2, 1, 6 and 1 above.
- Search found no 2025-2026 vendor report measuring LLM-written workflows beyond these (query "LLM generated GitHub Actions workflows study outdated action versions security smells 2025 2026 arxiv"); other hits (2602.14572 workflow evolution, 2607.04579, Decan 2023) not fetched.

### 7. Trigger phrasings the skills' descriptions must match

Task verbs and nouns an owner types (from the 12 prompts): "write/add/fix/review/migrate a CI workflow", "GitHub Actions", "set up CI for a Rust/Python/Node project", "cache and matrix", "release on tag", "attestations / provenance / SLSA", "PR comment bot", "label PRs from forks", "pull_request_target", "reusable workflow", "workflow_call secrets / secrets: inherit", "composite action", "action.yml", "GitLab CI", ".gitlab-ci.yml", "CI/CD component", "spec:inputs", "include: component", "CI/CD Catalog", "component release", "MR pipelines", "merge request pipeline", "rules:changes", "monorepo pipeline", "OIDC to AWS", "id_tokens", "GitLab Functions", "GitLab CI Steps", "func:", "run:", "deploy pipeline", "pin actions", "timeout-minutes", "permissions block", "zizmor", "actionlint", "Dependabot for actions". Phrasing to include so that rename-era queries still fire: "CI/CD Steps", "step.yml", "only/except", "set-output", "CI_JOB_JWT". Negative triggers (route away): "shell script inside `run:`" (shell-quality), "release notes" (release-notes), "repository presentation" (github-presence).

## Normative guidance candidates

1. **Look up every third-party action version; never write one from memory.** Rationale: 11 of 11 recalled majors were stale. Verify: for each `uses: owner/repo@ref` in the diff, `gh api repos/owner/repo/releases/latest --jq .tag_name` equals the ref's comment or tag; reviewer reading heuristic "does the major match today's latest".
2. **Pin every external `uses:` to a 40-hex SHA with a `# vX.Y.Z` comment, resolved by API, never typed.** Rationale: 0 of 12 pinned; models invent plausible SHAs ([GHA-SmellFix](https://arxiv.org/html/2611.14963) caution). Verify: `zizmor --offline .` yields no `unpinned-uses`; `git ls-files -z '.github/*.yml' | xargs -0 -r grep -nE 'uses: [^./][^@]*@[^ ]*' | grep -vE '@[0-9a-f]{40}( |$)'` is empty; each SHA resolves with `gh api repos/<r>/git/commits/<sha>`.
3. **Start every workflow with a top-level `permissions: {}` and grant per job.** Rationale: 0 of 6 drafts did; fleet 125 of 201. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -LE '^permissions:'` lists nothing; zizmor `excessive-permissions` and `undocumented-permissions` clean.
4. **Set `timeout-minutes` on every job.** Rationale: 0 of 5; default is 360 min. Verify: `check-jsonschema --builtin-schema custom.github-workflows-require-timeout .github/workflows/*.yml`.
5. **Set `persist-credentials: false` on every checkout unless a later step pushes.** Rationale: `artipacked` 4 of 4. Verify: zizmor `artipacked` clean.
6. **Add `concurrency` to every PR-triggered or release workflow; `cancel-in-progress` only for PR runs.** Rationale: 0 of 4. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -LE '^concurrency:'`.
7. **Never write `::set-output` or `::save-state`; write `$GITHUB_OUTPUT` / `$GITHUB_STATE`.** Rationale: 2 of 2 outputs used the old form. Verify: `git ls-files -z '.github/*' | xargs -0 -r grep -nE '::(set-output|save-state)'` empty (this also covers `action.yml`, which actionlint skips).
8. **Every composite `run:` step has `shell:`; run zizmor on the action file itself and treat "failed to validate ... as action" as a failure.** Rationale: omission silently removes the file from zizmor, actionlint never reads it. Verify: `zizmor --offline <dir>` output contains no `failed to validate`; reading heuristic: each `run:` in `action.yml` has a sibling `shell:`.
9. **Never run PR-head code under `pull_request_target` or `issue_comment`; a `pull_request_target` job that checks out `github.event.pull_request.head.*` is a defect.** Rationale: draft 03 is the textbook pwn request and no tool names it. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -lE 'pull_request_target'` then read each hit for `ref:` pointing at head; zizmor `dangerous-triggers` must be justified in a comment.
10. **Pass event and input strings to scripts through `env:`, never `${{ }}` inside `run:` or `script:`.** Rationale: 6 `template-injection`. Verify: zizmor `template-injection` clean; actionlint `expression` untrusted-input hits clean.
11. **In GitLab, write `rules:`, never `only:`/`except:`; and gate `rules:changes` with an MR or branch `if:`.** Rationale: `only:` is deprecated; `changes` is always true on a new branch. Verify: `git ls-files -z '*.gitlab-ci.yml' 'templates/*.yml' | xargs -0 -r grep -nE '^\s+(only|except):'` empty.
12. **For GitLab Functions use `func:` with an OCI reference (`registry.gitlab.com/...:1`), never `step:`; state its experimental status and the Runner 18.9 floor.** Rationale: the schema and local tools accept `step:`. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE '^\s+step:|step\.yml|step_dir'` empty outside migration notes.
13. **Never use the `release-cli` image; use the `glab` image pinned to a tag, and gate the tag with a semver `rules:if`.** Rationale: docs now name `registry.gitlab.com/gitlab-org/cli`. Verify: `grep -nE 'release-cli'` empty; release job has `rules: - if: $CI_COMMIT_TAG =~ /^\d+\.\d+\.\d+/` (read).
14. **No `:latest` or bare-major image tag in a job or an input default; pin a full tag, prefer digest.** Rationale: 4 `latest` and 2 floating majors in 5 image refs; 19 in the exemplars. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE 'image:.*:latest|default: *[a-z/.-]+:latest'`.
15. **Never reference an array input inside a larger string; use `$[[ inputs.x ]]` only for the whole value or pass via a variable; every input declares `type:` and every declared input is used.** Rationale: arrays in strings have an unspecified format; dead inputs. Verify: reading heuristic plus `check-jsonschema` for unknown keys; list `inputs.` names declared versus referenced.
16. **A cache key for matrix jobs includes every matrix axis that changes the cached content.** Rationale: draft 01 collided stable and beta. Verify: reading heuristic: each `matrix.*` axis that selects toolchain appears in `key:`.
17. **After writing CI, run the toolchain and read the "no tool catches" list in the index.** Rationale: staleness, `step:`, composite `shell:`, payload mismatch, cache-key axes, `changes` semantics are mechanically invisible. Verify: the index names these six.

Classes the rules' index must name explicitly (no tool catches them): (a) stale action majors, (b) GitLab `step:` versus `func:` and other renamed keywords, (c) floating images in GitLab, (d) composite missing `shell:` (only zizmor reacts, as a skip), (e) event-payload mismatch (`issue_comment` reading `pull_request`), (f) `rules:changes` new-branch semantics, (g) cache-key axis omission, (h) pwn-request combination (flagged as trigger, not as chain), (i) input stringification and dead inputs in components.

## AI-agent angle

| Mistake | Why the model makes it | Smallest mechanical check |
|---|---|---|
| Writes `@v4`/`@v3` majors | training data peaks on older tags | `gh api repos/<r>/releases/latest` compare; actionlint catches only the dead-runtime subset |
| Tag or `@master` refs everywhere | tutorials use tags | `zizmor` `unpinned-uses` |
| Omits `permissions`, `timeout-minutes`, `concurrency`, `persist-credentials` | tutorials are minimal; no failure shows | zizmor pedantic plus `custom.github-workflows-require-timeout` |
| `::set-output` in `run:` and in composites | pre-2023 corpus | `grep -nE '::set-output'` |
| Composite `run:` without `shell:` | workflow steps do not need it, so it transfers wrongly | `zizmor` WARN grep, schema read |
| `secrets.*` in `if:` | assumes expressions have uniform context | actionlint |
| `pull_request_target` plus head checkout | "run tests on fork PRs" pattern from blogs | grep + read |
| `only:`/`except:` in GitLab | most of the corpus predates `rules:` | grep |
| `step:` in `run:` | renamed after the corpus; the schema still accepts it | grep `step:`; docs rename table |
| `release-cli:latest` | old release docs | grep |
| Stringifies array input | assumes shell-like join | reading |
| Over-confident correctness: draft 11 was right, so spot checks pass and hide the others | not a model fault; a review hazard | run the full battery, not a sample |
| Claims of hallucinated actions (SSCGuard rates 70%+) did not appear for named tasks | prompts named well-known tooling | for open "which action should I use" tasks, verify every `owner/repo` exists: `gh api repos/<owner>/<repo> --jq .full_name` |

Fixing instruction note (GHA-SmellFix): a model told to "pin actions" can emit placeholder SHAs; the check is that each SHA resolves, not that it is 40 hex characters.

## Contested / evolving

- Whether `permissions: {}` or `contents: read` is the right root form is scout conflict 7 (owned by gha-token-secrets-oidc); this dive uses `{}` as the fleet does and does not settle it.
- GitLab Functions: renamed from CI/CD Steps, `step:` to `func:`, status experimental, Git references deprecated, OCI references arriving at Runner 18.9 ([steps docs](https://docs.gitlab.com/ci/steps/), fetched 2026-12-11). Trending: more renames before GA; rules should cite the docs page, not the keyword, and re-check each quarter. Scout conflicts 19 to 22 are owned by the Functions dives; none is assigned to this dive (grep of the map's "Scout conflicts" for this slug: no row).
- Whether agent-targeted "version-correcting" skills such as retlehs/gh-actions help is unmeasured here: its README lists problems but no versions or verification method.
- My n=12 includes one model; stale-major rate may fall for models with later cutoffs or web access. Treat 100% as "assume stale", not as a population rate.
- Zizmor persona: `pedantic` surfaces concurrency and permission-doc findings; the default does not. Which persona a repo gates on is a policy choice owned by gha-lint-calibration.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://arxiv.org/html/2509.20277v1 | SSCGuard study of LLM supply-chain risk in code and CI configs | 2025-09 | primary; hallucination rates for CI plugins |
| https://arxiv.org/html/2611.14963 | GHA-SmellFix: agentic LLM detection and refactoring of 19 workflow smells | 2026-11 | primary; per-smell recall and clean-removal rates |
| https://arxiv.org/html/2403.12446v1 | LLM effectiveness on GitHub workflows (5 tasks) | 2024 | primary; historical baseline (older models) |
| https://github.com/retlehs/gh-actions | Agent skill that corrects stale action versions | 2026 | primary; the problem statement agents-side |
| https://docs.gitlab.com/ci/steps/ | GitLab Functions (renamed from CI/CD Steps) | fetched 2026-12-11 | primary; `func:` syntax, rename table, status |
| https://docs.gitlab.com/ci/components/ | Components: layout, versioning, release | fetched 2026-12-11 | primary; semver release, `~latest` |
| https://docs.gitlab.com/ci/inputs/ | Inputs: types, interpolation, `rules:if` | fetched 2026-12-11 | primary; array-in-string rule |
| https://docs.gitlab.com/ci/yaml/ | YAML reference: `rules:changes`, `release`, `id_tokens` | fetched 2026-12-11 (bytes 0 to 200000 of 278691) | primary; glab image, new-branch `changes` |
| https://docs.gitlab.com/ci/yaml/deprecated_keywords/ | Deprecated keywords | fetched 2026-12-11 | primary; `only`/`except` |
| https://docs.gitlab.com/ci/cloud_services/aws/ | OIDC to AWS | fetched 2026-12-11 | primary; `CI_JOB_JWT_V2` removed 17.0 |
| https://api.github.com/repos/actions/checkout/releases/latest | checkout latest release (v7.0.1, 2026-07-20) | 2026-12-11 | primary; stale-major ground truth |
| https://api.github.com/repos/actions/cache/releases/latest | cache latest (v6.1.0, 2026-06-26) | 2026-12-11 | primary |
| https://api.github.com/repos/actions/setup-node/releases/latest | setup-node latest (v7.2.0, 2026-12-02) | 2026-12-11 | primary |
| https://api.github.com/repos/actions/attest-build-provenance/releases/latest | attest-build-provenance latest (v4.2.2, 2026-08-06) | 2026-12-11 | primary |
| https://api.github.com/repos/actions/github-script/releases/latest | github-script latest (v9.0.0, 2026-04-09) | 2026-12-11 | primary |
| https://api.github.com/repos/softprops/action-gh-release/releases/latest | action-gh-release latest (v3.0.5, 2026-11-30) | 2026-12-11 | primary |
| .agents/research/ci-audit/{fleet-github-posture,github-exemplars,gitlab-exemplars}.md | measured fleet and exemplar audits (read-only) | 2026-12 | local baseline for comparison |

Local evidence: `.agents/research/ci-cross-platform/scratch/ci-agent-authoring-failures/` (`drafts/`, `lint/`, `right/`, `mkright.sh`, `DISCIPLINE.txt`).

UNVERIFIED: Node 20 end of life (`node-version: 20` counted only as era suspect); retlehs/gh-actions SKILL.md contents; last 14,228, 27,359 and 36,024 characters of the three arXiv pages; whether zizmor persona `pedantic` is what a project gates on; behaviour of `func:` against a real runner (no runner run).
