---
title: GitHub Actions reuse units in public exemplars (measurement audit)
agent: github-exemplars (grounding worker, CI program)
model: sonnet
date: 2026-12-11
scope: 26 shallow clones under ~/.cache/research-lang/exemplars/ci/gh-<name> (HEAD as of 2026-12-11, commit dates 2026-07..2026-12; org .github stub dated 2021). 24 action/workflow repos + actions/starter-workflows + 2 org .github repos.
method: >
  Python (pyyaml, `uv run --with pyyaml python -I`) scripts and bash one-liners under
  .agents/research/ci-audit/scratch/github-exemplars/ (shape.py, composite.py, wfcall.py, own-ci.sh, agg.py);
  actionlint 1.7.12 (latest release, 2026-03-30) and zizmor 1.33.1 (latest, 2026-11-22, installed with
  `uv pip install --target ~/.cache/research-lang/ci-tools/zizmor zizmor`) run per repo with
  `actionlint -format '{{json .}}'` and `zizmor --offline --no-progress --format json --no-exit-codes .`
  (offline: online audits such as ref-confusion/impostor-commit/known-vulnerable-actions did NOT run).
  Every command is inlined next to its result below. Denominators are stated; "repo" counts a clone, not an org.
---

# GitHub Actions reuse units: what exemplars actually do

Clone set (all `--depth 1`): JS = action-gh-release, build-push, cache, checkout, codeql-action, gradle-actions, harden-runner, paths-filter, pnpm-setup, release-please, sccache, setup-node, setup-python, setup-uv, swatinem-cache, upload-artifact; composite = cosign-installer, install-action, pypi-publish, rust-toolchain (+ composite sub-actions in slsa-generator, gradle-actions, codeql-action); Docker = super-linter, hello-docker; reusable-workflow hubs = slsa-github-generator, actions/reusable-workflows; templates = actions/starter-workflows; org stubs = actions/.github, github/.github.
Caveat: the shallow clones carry no tags, so tag mechanics are read from workflows and READMEs, not from `git tag`. Clone depth also means no history of `pnpm/action-setup` style migrations.

## 1. action.yml shape

Command: `shape.py` over `find gh-* -name 'action.y*ml'` (scratch/shape.tsv; hidden dirs such as slsa's `.github/actions/*` are not globbed by Python's glob, spot-checked by `grep -rln node20 --include=action.yml .`).

| Measure | Result | Cite |
|---|---|---|
| action.yml files measured | 52 | shape.tsv |
| `runs.using` | node24: 28, composite: 25 (slsa 18, others 7), node20: 1 (+7 more under slsa `.github/actions`), docker: 3 (hello-docker, super-linter x2) | e.g. `gh-checkout/action.yml:116`, `gh-slsa-generator/actions/delegator/setup-generic/action.yml:91`, `gh-hello-docker/action.yml:18`, `gh-super-linter/action.yml:6-7` |
| JS root actions on node24 | 16 of 16 (every maintained JS exemplar); node20 survives only in slsa (8 files) | shape.tsv |
| `pre:` | 1 of 16 JS actions (harden-runner) | `gh-harden-runner/action.yml:73-75` |
| `post:` | 12 of 16 JS actions (cache/save, checkout, build-push, harden, pnpm, sccache, setup-node/python/uv, swatinem, gradle sub-actions) | shape.tsv |
| inputs per root action | 3 (cosign-installer: 4, install-action: 3) to 51 (setup-gradle); upper end: setup-gradle 51, dependency-submission 34, build-push 33, setup-uv 28 | shape.tsv |
| `required: true` inputs | rare: 0 required in 12 of 16 JS roots; only cache (2), upload-artifact (1), paths-filter (1), codeql sub-actions | shape.tsv col `req` |
| every input has a `description` | yes in all non-slsa-internal files; 15 of 17 inputs undescribed in each of slsa's 4 `internal/builders/*` | shape.tsv col `descr_missing_in` |
| `deprecationMessage` used | 3 repos: cache (1, `gh-cache/action.yml:33`), codeql analyze (1), pypi-publish (5, `gh-pypi-publish/action.yml:19,32,45,61,78`) |
| invalid deprecation key | gradle-actions writes `deprecation-message:` (not `deprecationMessage`) at `gh-gradle-actions/setup-gradle/action.yml:70,261`; actionlint rejects it: "unexpected key "deprecation-message" for definition of input" (10 hits) |
| `branding` | present in most JS roots (shape.tsv col `branding`) |
| outputs | 0 to 9 per action; setup-uv 9 (`shape.tsv`) |

Composite shell handling (`composite.py` over the 25 composite files; scratch/composite.txt): 39 `run:` steps, 100% declare `shell:`; 36 `bash`, 2 `pwsh`, 1 custom (`/usr/bin/env -u ENV -u BASH_ENV ... /bin/sh -eu {0}`, `gh-install-action/action.yml:51`); only 6 of 39 run steps start with strict mode; one uses the shell-template form `bash -eEuo pipefail {0}` (`gh-pypi-publish/action.yml:100`). 27 of 39 run steps use a step-level `env:`; 1 interpolates `${{ ... }}` straight into the script (`gh-pypi-publish/action.yml:133`, which also uses `${{ github.action_path }}` to reach the sibling script). `working-directory` on a composite step: 0 of 39. `$GITHUB_ENV`/`$GITHUB_PATH` writes: 10 steps (rust-toolchain 7, cosign 2, pypi 1). Input-to-env idiom example: `gh-cosign-installer/action.yml:288-298` (`env: input_install_dir`, read as `${env:input_install_dir}` in pwsh).

Hypothesis check: the brief names pypa/gh-action-pypi-publish as a Docker-style action. It is now `using: composite` (`gh-pypi-publish/action.yml:93`) and generates a docker action at runtime via `create-docker-action.py` (`:133`).

## 2. dist/ production and verification

Commands: `git ls-files | grep -c dist/`, `grep -n 'git diff\|git status --porcelain\|--exit-code' .github/workflows/*`.

- 16 of 16 JS repos commit compiled output (dist/ in 15; codeql-action commits `lib/`: 14 files, `gh-codeql-action/init/action.yml:184`, plus slsa's 24 tracked dist files).
- A CI job that rebuilds and fails on drift: 13 of 16 (cache and setup-node/python via the shared `actions/reusable-workflows/.github/workflows/check-dist.yml@main`; checkout, upload-artifact, swatinem own `check-dist.yml`; pnpm-setup `pr-check.yaml:34-35`; paths-filter `pull-request-verification.yml:21-25`; sccache `CI.yml:40-58`; action-gh-release `main.yml:29-34`; harden-runner `test.yml:66-71`; setup-uv `test.yml:48`; slsa `pre-submit.actions.yml:51`; gradle `ci-check-no-dist-update.yml`).
- Auto-commit instead of fail: build-push `update-dist.yml:45-47`, gradle `ci-update-dist.yml`, release-please builds dist in a PR (`release-please.yaml:24-34`).
- Check mechanics are two shapes: `git diff --ignore-space-at-eol dist/ | wc -l` (checkout, upload-artifact, reusable check-dist) vs `git diff --exit-code` (pnpm, sccache, setup-uv). Shared reusable form takes `dist-path`, `node-version` (default "24.x"), `node-caching` inputs (`gh-reusable-workflows/.github/workflows/check-dist.yml:10-27`) and installs with `npm ci --ignore-scripts`.
- Defect in the exemplar: that reusable workflow interpolates `${{inputs.dist-path}}` directly into `run:` (`check-dist.yml:48`), a template-injection finding (see 6).

## 3. How actions are tested in their own CI

Commands: `grep -hE "uses: *[\"']?\./" .github/workflows/*`, `grep -l matrix | xargs grep -l 'windows|macos'`.

- Repos that call the action under test through a local reference: 19 of 24 (`./`, `./sub`, or the new `$/`); the 5 without: action-gh-release, harden-runner, install-action, release-please, reusable-workflows. Counts: codeql 237, gradle 207, slsa 70, setup-python 58, build-push 49, setup-uv 44 (`$/`, `gh-setup-uv/.github/workflows/test.yml:63,88`), setup-node 28.
- OS matrix workflows: 16 of 24 repos (e.g. setup-uv `test.yml:51-54`: ubuntu-latest, macos-latest, macos-15, windows-latest; codeql 20 workflows).
- Test matrices over inputs with assert steps (`uv --version` equals expected, `gh-setup-uv/.github/workflows/test.yml:105-150`) and generated per-scenario workflows: codeql ships 59 `__*.yml` generated files (`ls gh-codeql-action/.github/workflows | grep -c '^__'`).
- Fixture/sample repos: gradle `integ-test-sample-*`, slsa `e2e.*` and `pre-submit.e2e.*` (13 workflows referencing local actions).

## 4. Release mechanics

- Immutable Actions publish (`actions/publish-immutable-action@v0.0.4`, `on: release: published`, `id-token: write`, `packages: write`): 7 repos (cache, checkout, harden-runner, setup-node, setup-python, upload-artifact, build-push). Example `gh-checkout/.github/workflows/publish-immutable-actions.yml`; build-push pins it to SHA (`publish.yml:28`).
- GitHub immutable releases are mentioned in READMEs of super-linter (`README.md:203-209`, `latest` tags are NOT immutable) and action-gh-release (`README.md:268-270`).
- Major-tag moving: manual `workflow_dispatch` with force-push in checkout (`update-main-version.yml:34-36`, its `options:` list is v2..v5 while checkout is at v7 per `check-dist.yml:25`); automated in harden-runner (`release.yml:36-51`), release-please (`release-please.yaml:60-65`: `git tag -d`/`git tag -a` for `vMAJOR` and `vMAJOR.MINOR`), install-action ("`@v<major>` and `@<tool_name>` tags are updated with each release", `README.md:126`).
- setup-uv: no floating major tag in README (9 of 10 `uses:` lines are 40-char SHA with `# v10.4.2` comment, `README.md:30,46,167,178,196`); release is a `workflow_dispatch` that validates a pre-created draft release targets `$GITHUB_SHA`, then `gh release edit --draft=false` (`release.yml:73-110`, `permissions: {}` at `:12`, release-drafter for notes).
- Release-please used for the release PR in release-please-action itself and super-linter (`image: ... # x-release-please-version`, `gh-super-linter/action.yml:7`).
- Provenance/attestation/signing workflows: slsa-generator 23 workflows (`id-token: write # For signing`, `release.yml:62`), build-push 2, gradle 2, install-action 1 (`attestations: write`, `release.yml:47`), cosign-installer 1. No exemplar shows signed git tags (`grep -E 'git tag -s|--sign'` found none in the tag workflows).
- `pypa/gh-action-pypi-publish` ships via branch `release/v1` (`README.md:27,79`): a branch pointer, and its README says to pin tags or SHAs.

## 5. SECURITY.md and README pin guidance

Command: `[ -f SECURITY.md ]` plus `grep -oE 'uses: *...@...' README.md | classify`.

- Repo-level SECURITY.md: 8 of 23 action repos (build-push, harden-runner, pypi-publish, release-please, reusable-workflows, setup-uv, slsa, super-linter). Official `actions/*` repos have none and inherit from the org: `gh-org-dotgithub/SECURITY.md` exists; the "org-level .github" stub has only CODE_OF_CONDUCT, CODEOWNERS, SECURITY.md and zero workflow templates (workflow templates live in `actions/starter-workflows`, `ci/*.yml` 53 files + `ci/properties/*.properties.json`; its CONTRIBUTING requires third-party actions "pinned to a specific SHA", `CONTRIBUTING.md:22`; 97 of its `uses:` lines are still `@vN`).
- README `uses:` examples: major tag in 18 repos, full version in cosign-installer/install-action/sccache/super-linter, SHA in setup-uv (9) and harden-runner (2), branch in pypi-publish/rust-toolchain/hello-docker/reusable-workflows.
- Explicit pin guidance in README: rust-toolchain `README.md:102-110` ("Choice of full-length commit SHA"), install-action `README.md:126,145`, pypi-publish `README.md:79`, codeql `README.md:86`, hello-docker `README.md:49`, super-linter `README.md:209`. Only 6-7 of 24.

## 6. Reusable workflows (`on: workflow_call`)

Command: `wfcall.py` (scratch/wfcall.tsv). 100 workflow_call files in 7 repos, but only slsa-generator (10) and actions/reusable-workflows (5) and setup-uv/pypi are public-facing; gradle-actions has ~28 internal test suites.

- 186 inputs, 186 typed (100%), 125 described (67%; gradle's internal ones undescribed), 37 secrets declared (slsa delegators declare 15 each), 36 outputs.
- Permissions: slsa uses `permissions: {}` or `contents: read` at top and per-job grants (`release.yml:29`; `id-token: write` only on signing jobs). reusable-workflows declares none at top-level in 5 of 5 files (`wf-top-permissions None`).
- `secrets: inherit` appears 8 times in 1 repo (zizmor `secrets-inherit`).
- Input defaults: `required` rare (14 of 186); defaults on 94 of 186.

## 7. Own-CI hygiene (24 repos, `own-ci.sh`; scratch/own-ci.txt)

| Practice | Repos | Share |
|---|---|---|
| majority of `uses:` pinned to 40-hex SHA | 15 | 62% |
| majority tag-pinned (cache, checkout, hello-docker, paths-filter, pypi, rust-toolchain, sccache, super-linter, upload-artifact) | 9 | 38% |
| top-level `permissions:` in every workflow | 14 | 58% |
| top-level `permissions:` in at least one workflow | 21 | 88% |
| `persist-credentials: false` on every checkout | 3 (cosign 8/8, pypi 3/3, swatinem 16/16; setup-uv 33/35 and super-linter 11/12 nearly) | 12% |
| any `concurrency:` | 11 | 46% |
| any `timeout-minutes` | 6 (codeql 75, install-action 3, pypi 5, super-linter 8, rust-toolchain 1, ...) | 25% |
| dependabot `cooldown` (7 of the 17 repos with dependabot.yml) | 7 | 29% |

## 8. Linter findings

### actionlint 1.7.12 (`actionlint -format '{{json .}}'` inside each repo; 273 findings, 11 repos)

By kind: runner-label 165, syntax-check 49, expression 33, action 22, if-cond 3, workflow-call 1.
- 154 are `label "ubuntu-26.04" is unknown`, 1 `ubuntu-26.04-arm`, 2 `xcode-27`: actionlint's last release (2026-03-30) predates those runner labels; false positives in a stale tool.
- 3 `specifying action "$/" in invalid format because ref is missing`: actionlint does not know the July 2026 self-repository syntax (see zizmor below).
- 49 syntax-check: 44 are non-workflow YAML under slsa `.github/workflows/configs-*/` (config files read as workflows); noise.
- 27+ `property "any/error/modified_files" is not defined in object type {changes: string}`: dynamic outputs of paths-filter (false positive).
- True positives: gradle `deprecation-message` invalid key (10), 3 constant `if: false` (codeql), `actions/checkout@v3` runner too old (6, slsa), `docker/setup-buildx-action@v3` deprecated input `install` (build-push), missing `description` on a local composite (2).
So 0 serious defects among 273; ~85% of findings are tool-staleness or non-workflow files.

### zizmor 1.33.1 (offline; 1,599 findings after dropping 260 under test/fixture/node_modules paths; severity: High 350, Medium 469, Low 698, Informational 82)

Histogram (`agg.py`; count / repos of 26 hit):
self-repository 652 / 13; artipacked 384 / 19; unpinned-uses 234 / 13; template-injection 100 / 10; excessive-permissions 75 / 8; cache-poisoning 71 / 4; dependabot-cooldown 26 / 14; adhoc-packages 17 / 2; unpinned-images 15 / 6; secrets-inherit 8 / 1; dangerous-triggers 4 / 4; github-env 4 / 2; superfluous-actions 4 / 1; github-app 3 / 1; bot-conditions 1 / 1; archived-uses 1 / 1.
- Clean (0 non-self findings): install-action, setup-uv (both SHA-pinned in own CI, cooldown set, setup-uv `persist-credentials: false` 33/35). Codeql 154, setup-python 143, slsa 163, gradle 134, build-push 114 lead the table (volume driven by many generated workflows).
- High severity (350): unpinned-uses 234, cache-poisoning 71, template-injection 18, unpinned-images 15, dangerous-triggers 4, github-env 4, github-app 3, bot-conditions 1.
- In `action.yml` files themselves (not workflows): unpinned-uses 35, self-repository 17, artipacked 5, adhoc-packages 3, github-env 4, template-injection 2, archived-uses 1.
- `self-repository` is a NEW audit (introduced zizmor v1.30.0): [docs](https://docs.zizmor.sh/audits/) say "As of July 2026, GitHub supports a new self-repository syntax", `uses: ./my-action` becomes `uses: $/my-action`. Only setup-uv (46 uses in git) and install-action already adopted it; every other exemplar triggers it.
- Even exemplars with a zizmor workflow (build-push, pypi-publish, swatinem have `zizmor.yml`) still flag: build-push 114 findings, swatinem 3, pypi 3.

## Convention shares (denominator in brackets)

At least 2/3 of exemplars share (rule candidates):
1. JS runtime is node24 [16/16 JS roots]; no `node16`/`node12` left.
2. JS actions commit compiled output [16/16] and a CI step rebuilds and compares it [13/16, 81%].
3. Every composite `run:` step declares `shell:` [39/39 steps, all 6 non-slsa composites].
4. Inputs have `description` and are typed in workflow_call [186/186 typed; 125/186 described; action.yml 100% outside slsa-internal].
5. Few `required: true` inputs, defaults supplied [12/16 JS roots have 0 required].
6. The action tests itself via local reference [19/24, 79%], and runs OS matrix [16/24, 67%].
7. Top-level `permissions:` declared in at least one workflow [21/24, 88%] with least-privilege `contents: read` / `{}` in release/reusable workflows (slsa, setup-uv, install-action).
8. Release workflows use `permissions: {}`/least-privilege and `id-token: write` only on signing/publish jobs [slsa, setup-uv, install-action, build-push, harden-runner: workflows read; not counted across all 24].
9. Untrusted inputs go through `env:` rather than into `run:` in composites [1 of 39 composite run steps interpolates an expression directly: pypi `:133`; 27 use `env:`].

Split (below 2/3 or no majority):
- SHA vs tag pinning in own CI: 15 SHA vs 9 tag [62%]. The official `actions/*` repos pin tags; third parties pin SHAs.
- README pin guidance: 6-7/24; examples are `@vMAJOR` in 13 repos, SHA in 2.
- Floating major tag: moved by workflow in 3-4 repos; setup-uv has none in README; pypi uses a branch.
- Immutable publishing: 7/24 (all `actions/*`-adjacent plus build-push, harden-runner).
- SECURITY.md: 8/23 repo-level.
- `persist-credentials: false` everywhere: 3/24; concurrency 11/24; timeouts 6/24; cooldown 7/17.
- Strict shell in composite scripts: 6/39 steps.
- `deprecationMessage` used: 3/24 repos.

## Surprises (contradict the brief or common belief)

1. `$/` self-repository `uses:` syntax (GitHub, July 2026): actionlint 1.7.12 rejects it; only 2 of 24 exemplars adopted it; zizmor flags 652 other uses.
2. actionlint's latest release (2026-03-30) flags `ubuntu-26.04` in 154 places: running it unconfigured produces ~85% false positives in 2026 repos.
3. pypa/gh-action-pypi-publish is no longer a Docker action; it is composite and generates a docker action at runtime.
4. Official actions/cache, checkout, upload-artifact pin their own CI by tag (`actions/checkout@v7`), while the shared `actions/reusable-workflows` pins by SHA but is consumed by `@main` (`gh-cache/.github/workflows/check-dist.yml:20`).
5. The "org-level .github repo with workflow templates" does not exist in `actions/.github` (3 files, none workflow templates); templates live in `actions/starter-workflows` (53 templates, 32 without `permissions:`).
6. setup-uv README pins every example by SHA and offers no major tag; its zizmor result is 0 and install-action 0.
7. Exemplar defects: `deprecation-message` typo-key in gradle; stale `options:` v2..v5 in checkout's tag-mover with command injection via `${{ github.event.inputs.* }}` in `run:` (`update-main-version.yml:34-36`); template injection in `check-dist.yml:48,61`.
8. node20 survives in slsa (8 action.yml) despite Node 20 removal from the runner; no other exemplar.

## Smells (ranked)

1. Template injection in widely-consumed shared workflow (`actions/reusable-workflows` check-dist, used by cache/setup-node/setup-python).
2. Tag-mover workflow with unquoted `inputs` in `run:` (checkout).
3. 71 cache-poisoning High findings in 4 repos (release workflows reading caches).
4. Mutable refs: `@main` for shared workflow, `release/v1` branch for pypi, `latest` docker tags.
5. Missing `persist-credentials: false` [384 artipacked findings, 19 repos].
6. Invalid metadata keys (`deprecation-message`) and undescribed inputs.
7. No timeouts in 18/24 repos; no cooldown in 10/17 dependabot configs.
8. Stale static data (tag-mover version list, node20, `actions/checkout@v3` in slsa).

## Patterns worth encoding

- Composite: `shell:` on every `run:`, inputs into `env:` and read as `"$VAR"`/`${env:VAR}`; `${{ github.action_path }}` for bundled scripts; `bash -eEuo pipefail {0}`.
- JS: node24, commit `dist/`, a check-dist job (`npm ci --ignore-scripts && npm run build && git diff --exit-code dist/`); `post:` for cache save; tests via local ref with matrix OS and expected-output asserts.
- Release: draft release created by tooling, publish step verifies tag SHA == `$GITHUB_SHA`; `permissions: {}` at top; `id-token`/`attestations` only on the publishing job; immutable-actions publish on `release: published`; move major tag by workflow, never by hand.
- Reusable workflows: typed, described inputs; `permissions: {}` or `contents: read` at top; per-job elevation; declare secrets explicitly (never `inherit`).
- Pin third-party `uses:` to 40-hex SHA with `# vX.Y.Z` comment; dependabot with `cooldown`.
- Run zizmor offline plus online, but treat actionlint 1.7.12 findings on runner labels and `$/` as tool-staleness; pin actionlint config `self-hosted-runner.labels`.
