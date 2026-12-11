---
title: Authoring composite, JavaScript and Docker GitHub actions (kind choice, metadata, runtime, self-reference) as of 2026-12
topic: gha-action-authoring
agent: deep-dive researcher gha-action-authoring (group ci-gha-reuse, wave 1)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers `action.yml` metadata, the kind-selection rule (composite / JavaScript / Docker / reusable workflow), the Node 20 removal and `node24`, the `$/` self-repository `uses:` syntax, composite traps (required inputs, `INPUT_*`, outputs, `post:`), JavaScript `dist/` + check-dist, Docker action constraints, and what actionlint 1.7.12, zizmor 1.33.1 and act 0.2.99 do and do not catch (local experiment).
  Not covered: pin/lock policy (gha-pin-or-lock), reusable-workflow contract (gha-reusable-workflows), unit testing and release of actions (gha-unit-test-release), shell strictness inside `run:` (rules/shell-quality.md, SH-CI-05/06). Nothing was run on github.com (no pushes), so real-runner behaviour is taken from docs and marked UNVERIFIED where no doc states it.
---

# Authoring composite, JavaScript and Docker actions (as of 2026-12)

## Table of contents
1. Summary
2. Findings (1 kind selection, 2 metadata, 3 runtime and Node 20 removal, 4 `$/` self-reference (conflict 11), 5 composite traps and required enforcement (conflict 14), 6 JavaScript actions, 7 Docker actions, 8 local experiment, 9 fleet evidence)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary
- Choose by constraint, not taste: composite for glue over existing steps/CLIs on any OS; JavaScript for logic, cross-OS, fast start, `pre`/`post` cleanup or typed I/O; Docker only for a fixed Linux toolchain; reusable workflow when you need whole jobs, runners, services or secrets ([custom-actions concept](https://docs.github.com/en/actions/concepts/workflows-and-actions/custom-actions)).
- Docker actions run on Linux runners only and are slower than JavaScript ones because of image build/pull ([custom-actions concept](https://docs.github.com/en/actions/concepts/workflows-and-actions/custom-actions)).
- `required: true` is documentation only: "Actions using `required: true` will not automatically return an error if the input is not specified" ([metadata-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax)); act 0.2.99 confirmed the composite runs with the input missing (experiment 8.4). Give inputs a `default`, or validate in the first step.
- actionlint 1.7.12 DOES catch a missing required input statically at the call site (`missing input "who" which is required by action`) when the action is a local `./` path; zizmor does not.
- Declare `runs.using: node24` for every JavaScript action. GitHub retired Node 20 on 2026-09-23: JavaScript actions now run on Node 24 and the `ACTIONS_ALLOW_USE_UNSECURE_NODE_VERSION` opt-out is gone ([changelog](https://blog.github.com/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/)). Neither actionlint nor zizmor flags `node20`.
- The correct metadata key is `deprecationMessage`; `deprecation-message` is rejected by actionlint ("unexpected key") and silently accepted by zizmor's schema (experiment 8.2).
- A composite output needs `value: ${{ steps.<id>.outputs.<name> }}`; a declared output without `value` yields an empty string and no lint complains (zizmor and actionlint both silent; act printed `greeting=`).
- Composite `run:` steps need `shell:`; zizmor's schema rejects the whole file when it is missing, which then yields "no inputs collected" and no other findings for that file.
- Composite actions cannot declare `pre:`/`post:`; the feature request actions/runner#1478 is open since 2021-11-12 and labelled `future` as of 2026-12. Nested actions (e.g. `actions/cache`) keep their own post steps. Use a JavaScript action when you need cleanup.
- Same-repo references: `$/path` (runner 2.336.0+ for workflow steps, 2.338.0+ for action manifests) resolves to the repository and commit that is running, with no checkout; `./path` resolves against the workspace and a checkout. zizmor 1.30.0+ audit `self-repository` flags `./`; actionlint 1.7.12 (latest release 2026-03-30) rejects `$/`, so `$/` and an unpatched actionlint cannot be combined without an ignore rule.
- JavaScript actions commit the bundled `dist/` and guard it with a CI rebuild-and-diff job; 13 of 16 measured JS exemplars have one ([github-exemplars §2](../ci-audit/github-exemplars.md)); install with `npm ci --ignore-scripts`.
- Docker: no `USER`, no `WORKDIR`, exec-form entrypoint does no shell expansion, `GITHUB_WORKSPACE` is mounted over the image path ([dockerfile-support](https://docs.github.com/en/actions/reference/workflows-and-actions/dockerfile-support)); the docs never mention digest pinning for `runs.image`, so pin by `docker://image@sha256:...` as your own rule (UNVERIFIED in docs, experiment not run).

## Findings

### 1. Kind selection

GitHub's own comparison ([custom-actions concept](https://docs.github.com/en/actions/concepts/workflows-and-actions/custom-actions)): Docker "can only execute on runners with a Linux operating system" and is "slower than JavaScript actions" because of "the latency to build and retrieve the container"; JavaScript "executes faster" and runs on Linux, macOS and Windows; composite runs on all three and "combine[s] multiple workflow steps within one action".

Decision table (as of 2026-12). The reusable-workflow column cites [gha-reusable-workflows](./gha-reusable-workflows.md).

| Need | Composite | JavaScript | Docker | Reusable workflow |
|---|---|---|---|---|
| Windows / macOS runners | yes | yes | no (Linux only) | yes (per-job `runs-on`) |
| Start-up cost | none (steps inline) | Node start, bundled `dist/` | image pull/build every use | whole new job (runner allocation) |
| Cleanup after job (`post`) | no `post:` (runner#1478 open); nested actions keep theirs | `post:` + `post-if` (default `always()`) | `post-entrypoint` in a separate container | job-level `if: always()` steps |
| Secrets | none in the `secrets` context; caller passes via `inputs` or `env` | same (receives as input/env) | same | first-class `secrets:` / `secrets: inherit` |
| Testability | hard: only whole-workflow runs, act partly | best: unit tests on `src/`, `dist/` checked | container test locally | `workflow_call` run on a branch |
| Multiple jobs / services / `runs-on` choice | no | no | no | yes |
| Typical right use | glue: set up tool, then call CLI | API logic, parsing, cross-OS, cleanup | fixed Linux toolchain image | pipeline stage shared across repos |

Rule: pick the first row that rules a kind out. Needs Windows or macOS -> not Docker. Needs `post` cleanup -> JavaScript (or Docker). Needs jobs/services/secrets inheritance -> reusable workflow. Otherwise composite. The brief hypothesis that pypa/gh-action-pypi-publish is Docker-style is stale: it is now `using: composite` and generates a docker action at runtime ([github-exemplars §1](../ci-audit/github-exemplars.md), `gh-pypi-publish/action.yml:93,133`).

### 2. Metadata

From [metadata-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax) (fetched 2026-12-11):
- `name` and `description` are both required.
- `inputs.<id>.required`: "Actions using `required: true` will not automatically return an error if the input is not specified."
- `inputs.<id>.default`: "The default value is used when an input parameter isn't specified in a workflow file."
- `inputs.<id>.deprecationMessage`: "If the input parameter is used, this `string` is logged as a warning message."
- `outputs.<id>.value` (composite): "The value that the output parameter will be mapped to"; may be a context expression.
- `runs.using`: `node20`, `node24`, `composite`, `docker`.
- `runs.pre-if` / `post-if` default to `always()`; "`runs.pre` is not supported for local actions."
- `branding.color`: one of `white black yellow blue green orange red purple gray-dark`; `branding.icon` is a Feather icon (v4.28.0).

The toolkit says the same from the consumer side: with `required: false` "the input should have a default value in `action.yml`" ([toolkit core README](https://github.com/actions/toolkit/blob/main/packages/core/README.md)). `core.getInput(name, { required: true })` is what actually throws in JavaScript, so enforcement belongs in code, not metadata.

Wrong / right:

```yaml
# wrong: typo key (gradle-actions, setup-gradle/action.yml:70,261), undescribed input, output without value
inputs:
  old:
    deprecation-message: use who     # actionlint: unexpected key "deprecation-message"
outputs:
  greeting:
    description: x                   # no value: always empty
```
```yaml
# right
inputs:
  old:
    description: Legacy name; use `who`.
    required: false
    default: ''
    deprecationMessage: Use `who` instead.
outputs:
  greeting:
    description: The greeting text.
    value: ${{ steps.g.outputs.greeting }}
```

Fleet-exemplar measurement: 0 `required: true` in 12 of 16 JS roots; every non-slsa-internal input has a `description`; `deprecationMessage` appears in 3 repos ([github-exemplars §1](../ci-audit/github-exemplars.md), cache `action.yml:33`, pypi-publish lines 19,32,45,61,78).

### 3. Runtime and Node 20 removal

- Changelog dated 2026-09-23 (URL slug 2026-09-24), state "Retired": Node 20 is no longer available; "JavaScript actions now run on Node 24"; the temporary `ACTIONS_ALLOW_USE_UNSECURE_NODE_VERSION` opt-out is removed; maintainers should set `runs.using: node24` and release; self-hosted runners on macOS 13.4 and earlier and ARM32 are unsupported ([changelog](https://blog.github.com/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/)).
- Runner releases ([releases](https://github.com/actions/runner/releases)): v2.335.1 (09 Jun) "Update Node 24 default date to June 16th, 2026"; v2.336.0 (20 Jul) adds self-repository reference syntax (#4457) and "expose effective cache-mode to steps via `ACTIONS_CACHE_MODE`" (#4538); v2.337.0 (26 Aug) nothing relevant in the visible notes; v2.338.0 (06 Oct, [notes](https://github.com/actions/runner/releases/tag/v2.338.0)) runner internals (`hashFiles()`, `--check`) move to Node 24 (revert with `ACTIONS_RUNNER_FORCED_INTERNAL_NODE_VERSION=node20`) and "Accept `$/` self-repository references in action manifests" (#4669); v2.338.2 on 26 Oct; v2.339.0 on 10 Dec with no Node/`$/`/cache-mode entry in the visible notes. The page lists dates without years; the 2026 reading comes from the page footer and the changelog dates (partly read: the page text was truncated at 100000 of 129624 characters).
- The JavaScript tutorial now says "Download and install Node.js 24.x" and uses `using: node24`, `main: dist/index.js` ([create-a-javascript-action](https://docs.github.com/en/actions/tutorials/create-actions/create-a-javascript-action)).
- Fleet evidence: node24 on 16 of 16 maintained JS exemplar roots; node20 survives only in slsa-github-generator, 8 `action.yml` files ([github-exemplars §1, surprise 8](../ci-audit/github-exemplars.md)).
- What `ACTIONS_CACHE_MODE` does beyond "exposed to steps" is UNVERIFIED (release note is one line; no doc fetched).

Experiment: `jsa/action.yml` with `using: node20` produced no finding in actionlint 1.7.12 (it only complained that `dist/index.js` was absent) nor in zizmor 1.33.1 (variant v5, 8.2). The runtime rule therefore needs a grep.

### 4. `$/` self-repository syntax (conflict 11, settled)

- Introduced: GitHub changelog 2026-07-30 "Reference same-repository actions with self-repository syntax" ([changelog](https://blog.github.com/changelog/2026-07-30-reference-same-repository-actions-with-self-repository-syntax/)). Quote: "A `uses:` value that starts with `$/` resolves to your workflow's own repository at the exact commit that is running", "with no checkout required"; "It works everywhere the workspace-relative `./` syntax works"; "This feature requires the GitHub Actions runner to be on version 2.336.0 or newer"; available on github.com. Sibling actions/workflows "automatically match the ref you are already running", so a caller pinned to a full SHA gets internal references on the same SHA, and an org SHA-pinning policy becomes enforceable for self-calls. The same slug exists at 2026-07-01 and 2026-07-21 (search results); I fetched only 07-01 (metadata partially: date July 30, syntax, runner 2.336.0) and 07-30. Which of the three is the original is UNVERIFIED.
- Runner: 2.336.0 (20 Jul 2026) added the syntax; 2.338.0 (06 Oct 2026) made action manifests (a composite `action.yml` step) accept it ([v2.336.0](https://github.com/actions/runner/releases/tag/v2.336.0), [v2.338.0](https://github.com/actions/runner/releases/tag/v2.338.0)). Consequence: `$/` inside a composite `action.yml` needs runner >= 2.338.0, inside a workflow >= 2.336.0 (the changelog states 2.336.0 for everything; the runner notes for 2.338.0 imply manifests were not covered before; treat 2.338.0 as the safe minimum for manifests). GitHub-hosted runners self-update; self-hosted fleets must be checked.
- Semantics versus `./`: `./` is resolved against the workspace on disk and so needs a prior checkout, and can load an action cloned by an earlier step; `$/` "isn't affected by filesystem state at runtime" and counts as a pin ([zizmor self-repository](https://docs.zizmor.sh/audits/#self-repository)). Inside a reusable workflow, `./` for a job-level `uses:` resolves to the caller's commit (see [gha-reusable-workflows](./gha-reusable-workflows.md), reference table: `./.github/workflows/{file}` "same repo, caller's commit", `$/.github/workflows/{file}` "same repo, no `@ref`, not on GHES"). The precise `./` resolution for step-level `uses: ./` inside a reusable workflow (the caller's checkout) was not re-fetched here: UNVERIFIED beyond the cross-reference.
- Lint: zizmor 1.30.0+ audit `self-repository` (offline, auto-fix is unsafe-flagged) flags `uses: ./my-action` and says to use `$/my-action`; in the experiment it fired as `help[self-repository]` with High confidence on both `./jsa` and `./comp` and did not flag `$/comp` ([zizmor audits](https://docs.zizmor.sh/audits/#self-repository), `scratch/gha-action-authoring/zizmor.txt`). actionlint 1.7.12 on `uses: $/comp`: `specifying action "$/comp" in invalid format because ref is missing ...` (`actionlint-workflow.txt`). actionlint's latest release is v1.7.12 (2026-03-30) and `main` has no commit after 2026-04-19 (GitHub API, 2026-12-11), earlier than the July feature; issues [#711](https://github.com/rhysd/actionlint/issues/711), [#780](https://github.com/rhysd/actionlint/issues/780) and PR [#732](https://github.com/rhysd/actionlint/pull/732) ("Support the `$/` self-repository `uses:` syntax") are open and unmerged. So `main` rejects `$/` too by commit history; I could not build `main` (no Go toolchain installed), so that is inferred, not executed.
- Adoption: 2 of 24 exemplars use `$/` (setup-uv 46 uses, install-action) ([github-exemplars §3](../ci-audit/github-exemplars.md)); zizmor flags 652 `./` uses across 13 repos.

Decision: new fleet-neutral guidance says prefer `$/` for same-repo actions and reusable workflows when every consuming runner is >= 2.338.0 (github.com hosted: yes; GHES: no, per the reusable-workflows dive); where actionlint runs, use `./` or add an `-ignore` regexp for the `$/` message until #732 lands.

### 5. Composite traps and `required` enforcement (conflict 14, settled)

Conflict 14: "Do composite `required: true` inputs get enforced?" Answer: no at runtime (doc statement above), but yes statically in actionlint for local-path calls.

Experiment (8.4): composite `comp/action.yml` with `who: {required: true}` and no `default`, called as `uses: ./comp` with no `with:`:
- actionlint 1.7.12: `act.yml:8:15: missing input "who" which is required by action "comp" defined at "./comp". all required inputs are "who" [action]`.
- act 0.2.99 (`--bind`, image catthehacker/ubuntu:act-latest): job succeeded; step printed `hello '' env=''`; no error for the missing input (`act-run.txt`). act is not the runner, so this is corroboration of the doc's "will not automatically return an error", not a measurement of github.com.
- zizmor: no finding.

Other composite facts:
- `INPUT_*`: the metadata page says GitHub creates `INPUT_<NAME>` env vars for inputs; the fetched summary says composite actions do not get these automatically and use the `inputs` context ([metadata-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax)). In act, `$INPUT_WHO` was empty while the step ran with `who` unset; the real-runner behaviour with `who` set is UNVERIFIED (not run). Rule: read `${{ inputs.x }}` via a step `env:` mapping, never rely on `INPUT_*` in composites (SH-CI-06 already takes inputs through `env:`).
- No `secrets` context in composite actions: the page set fetched did not state it; this is widely held but UNVERIFIED here. Pass secrets as an input (masked by the runner when the caller supplies `${{ secrets.X }}`) or `env:`.
- `shell:` "Required if `run` is set" ([metadata-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax), `steps[*].shell`). Missing `shell` in zizmor 1.33.1: `WARN ... failed to validate file://v1-noshell/action.yml as action: input does not match expected validation schema` and the file is dropped from audit (variants/v1-noshell). Fleet: 39 of 39 composite `run:` steps in the exemplars declare `shell:`; only 6 of 39 start strict (SH-CI-05/06 in `skills/shell-quality-reference/ci.md:62-77`, not restated here).
- `github.action_path`: the composite tutorial appends `${{ github.action_path }}` to `$GITHUB_PATH` so the runner can locate the bundled `goodbye.sh` ([create-a-composite-action](https://docs.github.com/en/actions/tutorials/create-actions/create-a-composite-action)). Reach bundled scripts through it, never through a path relative to the cwd (the caller's workspace).
- Outputs: the tutorial maps `steps.random-number-generator.outputs.random-number` into the declared output with `value:`. Experiment: declared output `greeting` without `value` -> `greeting=` empty in act; no lint warned. act additionally leaked the undeclared inner step output `y` as an action output (`greeting=[] y=[1]`), which actionlint correctly says does not exist (`property "y" is not defined in object type {greeting: string}`): act is more permissive than the runner here, do not accept act as proof for outputs.
- `post:` unsupported: [actions/runner#1478](https://github.com/actions/runner/issues/1478) "Support pre and post steps in Composite Actions", opened 2021-11-12, label `future`, last activity 2026-07-23 and a cross-reference 2026-11-08; on 2026-01-01 a GitHub collaborator noted "The cache use case already works today" because nested actions run their own pre/post and asked whether `run`-only `pre:/post:` would suffice; no decision recorded. The metadata page documents `pre`/`post` only for JavaScript and Docker. Workaround: a small JavaScript wrapper.

### 6. JavaScript actions

- Tutorial: bundle with "rollup.js or @vercel/ncc"; commit `dist/index.js`; do not commit `node_modules`; use `@actions/core` (`getInput`, `setOutput`, `setFailed`) ([create-a-javascript-action](https://docs.github.com/en/actions/tutorials/create-actions/create-a-javascript-action)).
- Toolkit: `core.getInput('x', { required: true })` throws on empty; `core.getBooleanInput` parses YAML 1.2 booleans; `core.setOutput`; `core.saveState('k', v)` in main then `core.getState('k')` in post; `core.setSecret` masks; `core.setFailed` sets a failing exit code ([toolkit core README](https://github.com/actions/toolkit/blob/main/packages/core/README.md)). State travels through `GITHUB_STATE`, stored as env `STATE_<name>`, readable only in the action that wrote it ([workflow-commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands)). The per-step command-file cap is 1 MiB, summaries 1 MiB per step, 20 summaries per job.
- `pre`/`post`: `post-if` defaults to `always()`; `pre` is "not supported for local actions"; checkout uses `post: dist/index.js` (`gh-checkout/action.yml:116-118`) to remove credentials; 12 of 16 JS exemplars use `post:`, 1 uses `pre:` (harden-runner) ([github-exemplars §1](../ci-audit/github-exemplars.md)).
- `dist/` verification (16 of 16 JS exemplar repos commit compiled output; 13 of 16 verify it in CI): rebuild, then `git diff --ignore-space-at-eol dist/ | wc -l` (checkout, upload-artifact) or `git diff --exit-code` (pnpm, sccache, setup-uv); the shared `actions/reusable-workflows` check-dist installs with `npm ci --ignore-scripts` and default node `24.x`, but interpolates `${{inputs.dist-path}}` into `run:` (`check-dist.yml:48`), a template injection ([github-exemplars §2](../ci-audit/github-exemplars.md)). Copy the shape, route inputs through `env:`. Checkout's own `check-dist.yml:33` uses plain `npm ci` (no `--ignore-scripts`, measured in the clone).

Wrong / right check-dist step:

```yaml
# wrong: input interpolated into the script; lifecycle scripts run
- run: npm ci
- run: npm run build
- run: git diff --ignore-space-at-eol --exit-code ${{ inputs.dist-path }}
```
```yaml
# right
- run: npm ci --ignore-scripts
- run: npm run build
- env:
    DIST_PATH: ${{ inputs.dist-path }}
  run: git diff --ignore-space-at-eol --exit-code -- "$DIST_PATH"
```

### 7. Docker actions

- Linux runners only ([custom-actions concept](https://docs.github.com/en/actions/concepts/workflows-and-actions/custom-actions)).
- `runs.image` accepts a base image name, a local Dockerfile or `docker://debian:stretch-slim`; `args` replace `CMD`; `entrypoint` overrides `ENTRYPOINT`; `pre-entrypoint` and `post-entrypoint` exist and run as separate containers from the main entrypoint (per the fetched summary of [metadata-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax)).
- Dockerfile support ([dockerfile-support](https://docs.github.com/en/actions/reference/workflows-and-actions/dockerfile-support)): do not use `USER` ("you won't be able to access the `GITHUB_WORKSPACE`"); do not use `WORKDIR`; `args` "won't run in a command shell" so an exec-form entrypoint needs a wrapper script; `GITHUB_WORKSPACE` is mounted over anything at that path in the image.
- The tutorial passes inputs as `args` (`$1`); how inputs reach a container beyond that is not in the tutorial ([creating-a-docker-container-action](https://docs.github.com/en/actions/tutorials/creating-a-docker-container-action)). `INPUT_*` env for Docker actions is UNVERIFIED here.
- Digest pinning: the metadata page says nothing on digests. Rule is ours: `image: docker://ghcr.io/org/img@sha256:<64 hex>` rather than a tag; zizmor `unpinned-images` covers container images in workflows and (per the exemplar histogram) action files ([github-exemplars §3](../ci-audit/github-exemplars.md)); whether it checks `runs.image` is UNVERIFIED.
- State: Docker pre/post separate containers share nothing except `GITHUB_STATE` and the mounted workspace.

### 8. Local experiment

Scratch: `.agents/research/ci-gha-reuse/scratch/gha-action-authoring/` (`repo/` planted fixtures, `variants/v1..v6`, outputs `actionlint.txt`, `actionlint-workflow.txt`, `actionlint-act.txt`, `zizmor.txt`, `act-run.txt`). Versions: actionlint 1.7.12, zizmor 1.33.1, act 0.2.99 (image `catthehacker/ubuntu:act-latest`); the git-initialised act copy ran under the session scratchpad, not the worktree.

8.1 Planted `repo/`: `comp/action.yml` (required input `who`, no `shell`, output without `value`, `deprecation-message` typo), `jsa/action.yml` (`node20`), workflow using `$/comp`, `./jsa`, `./comp`.
- `actionlint .github/workflows/ci.yml` (from a copy with a `.git` marker, `actionlint-workflow.txt`): 3 findings: `$/comp` "invalid format because ref is missing"; `dist/index.js` missing for `jsa`; `could not parse action metadata in ".../comp": line 4: unexpected key "deprecation-message" for definition of input "old"`. Running actionlint directly on `action.yml` paths just treats them as workflows ("`jobs` section is missing") - never pass action files to it; it checks actions only through a calling workflow, and only resolves `./` paths against a git root.
- zizmor on the dir: `WARN failed to validate file://./comp/action.yml as action` (the missing `shell`), then 5 findings in `ci.yml`/`jsa`: `self-repository` x2, `template-injection` (Low, on the empty-output interpolation), nothing on `node20`, nothing on `$/comp`.

8.2 Variants, each a minimal `action.yml`, `zizmor --offline` (1.33.1):

| variant | defect | zizmor |
|---|---|---|
| v1-noshell | `run:` without `shell:` | WARN schema validation failed; file dropped |
| v2-nooutvalue | output without `value` | No findings |
| v3-deprkey | `deprecation-message` | No findings |
| v4-post | composite with `post:` | No findings |
| v5-node20 | `using: node20` | No findings |
| v6-good | correct metadata | No findings |

So zizmor's action schema enforces `shell` only; it is a security linter, not a metadata validator. Gaps (v2-v5) need a grep or `check-jsonschema` against the SchemaStore `github-action.json`; that was not installed or run here (UNVERIFIED that it catches v2-v5).

8.3 act, composite with `who` unset (`act-run.txt`): `Job succeeded`, `hello '' env=''`.
8.4 actionlint on `act.yml` (call without `with:`): `missing input "who" ...` and `property "y" is not defined`.

### 9. Fleet evidence

- 52 `action.yml` files measured in 24 exemplars: node24 28, composite 25, node20 1 (+7 under slsa), docker 3; inputs per root action from 3 to 51; `required: true` rare ([github-exemplars §1](../ci-audit/github-exemplars.md)).
- Fleet: `ocx-sh/conventions` ships one composite `.github/actions/setup/action.yml` (337 lines, 7 inputs, all `required: false` with defaults) and is called 53 times in core, 110 in contrib; the fleet has 17 composite actions in core and 47 of 48 job-level `uses:` are local `./.github/workflows/*.yml`, zero cross-repo reuse of fleet reusable workflows ([fleet-github-shape](../ci-audit/fleet-github-shape.md), lines 43 and 87; [fleet-github-posture](../ci-audit/fleet-github-posture.md) "Unit of reuse"). Defaults over `required` is already the fleet's practice.

## Normative guidance candidates

1. Choose the action kind by the first excluding constraint: Windows or macOS needed -> not Docker; `post` cleanup needed -> JavaScript (or Docker); extra jobs, services, `runs-on` or `secrets: inherit` -> reusable workflow; otherwise composite. Why: each kind has a hard limit (table 1). Verify: reviewer compares `runs.using` against the constraints; `git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -n -E "using:[[:space:]]*['\"]?docker" ` lists Docker actions, each must name why Linux-only is acceptable.
2. Declare `runs.using: node24` on every JavaScript action; never `node20` or older. Why: Node 20 retired 2026-09-23 ([changelog](https://blog.github.com/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/)); no linter flags it. Verify: `git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -n -E "using:[[:space:]]*['\"]?node(1[0-9]|20)"` must print nothing.
3. Give every input a `description`, prefer `default:` over `required: true`, and enforce truly mandatory inputs in the first step or with `core.getInput(..., {required: true})`. Why: runtime ignores `required` (doc + act). Verify: `actionlint` on a calling workflow fails with `missing input`; reviewer greps `required: true` and confirms a code-side check exists.
4. Spell the deprecation key `deprecationMessage` (camelCase). Why: `deprecation-message` is an invalid key that actionlint rejects and zizmor ignores. Verify: `git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -n -E "deprecation-message"` must print nothing.
5. Every declared composite output carries `value: ${{ steps.<id>.outputs.<name> }}` and the step has an `id`. Why: without `value` the output is empty and nothing lints it. Verify: reading heuristic, per `outputs:` entry check a `value:` line; `git ls-files -z '*action.yml' | xargs -0 -r grep -c -E "^[[:space:]]+value:"` against the number of outputs; actionlint flags reads of undefined step outputs in callers.
6. Every `run:` step in a composite action sets `shell:`; strictness of that shell follows SH-CI-05/06 (`skills/shell-quality-reference/ci.md:62-77`). Why: required by the metadata schema; zizmor drops a file lacking it and then reports nothing else for it. Verify: `skills/shell-quality-reference/checks/ci-steps.sh` composite mode (SH-CI-06); additionally treat `failed to validate ... as action` in zizmor output as a failure, not a warning.
7. Reach bundled scripts and files through `${{ github.action_path }}` (composite) and read inputs through step `env:` mapped from `${{ inputs.x }}`, not by interpolating into the script and not via `INPUT_*` in composites. Why: the cwd is the caller's workspace; interpolation is injection; `INPUT_*` for composites is undocumented. Verify: `git ls-files -z '*action.yml' | xargs -0 -r grep -n -E "run:.*\\$\\{\\{[[:space:]]*inputs\\."` (single-line cases) and review block scalars; zizmor `template-injection`.
8. Do not use `post:` or `pre:` in a composite action; when cleanup is needed make the action JavaScript (`post:` + `core.saveState/getState`, `post-if: always()`) or let a nested action carry it. Why: unsupported since 2021, #1478 still open. Verify: `git ls-files -z '*action.yml' | xargs -0 -r grep -n -E "^[[:space:]]+(pre|post):"` and confirm none sits under `using: composite`.
9. Same-repo `uses:` use `$/path` when every consuming runner is >= 2.338.0 (github.com: yes; GHES: no); keep `./` only where runner age or actionlint blocks it, and then suppress zizmor `self-repository` on purpose. Why: `$/` needs no checkout, is a pin and follows the caller's ref. Verify: `git ls-files -z '.github/*' | xargs -0 -r grep -n -E "uses:[[:space:]]+\\./"` lists the `./` leftovers; `zizmor` reports `self-repository` for the same; for actionlint add `-ignore 'invalid format because ref is missing'` only while PR #732 is unmerged and document the date.
10. JavaScript actions commit a bundled `dist/` (or `lib/`) and CI rebuilds it and fails on drift using `npm ci --ignore-scripts`, with dist-path-like inputs passed via `env:`. Why: 13 of 16 exemplars do; the shared one shows the injection and the missing `--ignore-scripts` is a supply-chain risk (lifecycle scripts). Verify: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -n -E "git (diff|status).*dist|--exit-code"` finds the guard; `grep -n "npm ci" ` lines carry `--ignore-scripts`.
11. Docker actions: no `USER`, no `WORKDIR`, a wrapper-script entrypoint when shell expansion is needed, base image pinned by `@sha256:` digest, and a reason recorded for Linux-only. Why: doc constraints; digest because tags move. Verify: `git ls-files -z '*Dockerfile*' | xargs -0 -r grep -n -E "^(USER|WORKDIR)[[:space:]]"` prints nothing; `git ls-files -z '*action.yml' | xargs -0 -r grep -n -E "image:[[:space:]]*['\"]?docker://" | grep -v "@sha256:"` prints nothing.
12. Run `actionlint` and `zizmor` both on every action repo and run actionlint through a calling workflow for each local action. Why: actionlint checks metadata and required inputs only via callers; zizmor checks only `shell` plus security audits. Verify: CI contains both steps; reviewer checks a test workflow calls each action with and without optional inputs.

## AI-agent angle

| Characteristic mistake | Why | Smallest mechanical check |
|---|---|---|
| `runs.using: node20` (or `node16`) copied from older action templates | training data predates 2026-09 retirement | grep rule 2 |
| `required: true` treated as enforcement | works that way in many CLIs | rule 3: actionlint `missing input` at the call site, or a first-step check |
| `deprecation-message` / `deprecation_message` | snake/kebab habit | grep rule 4 |
| Composite output without `value`, or `value: ${{ steps.x.outputs.y }}` with no step `id` | outputs look declared | rule 5 grep; actionlint "undefined property" on the caller |
| Composite `run:` without `shell:` | works in workflow `run:` | zizmor WARN `failed to validate ... as action` |
| `${{ inputs.x }}` pasted into `run:` | idiom from tutorials | rule 7; zizmor template-injection |
| `post:` in a composite | exists in JS actions | rule 8 grep |
| `uses: ./path` in new code, or `uses: $/path` and then "fixing" the actionlint error by reverting to `./` | `$/` is 2026 | rule 9; zizmor `self-repository` |
| Hallucinated `runs.using: node22` / `docker` with `runs.image: ubuntu:latest` | guesses | doc-listed values only: `node20 node24 composite docker` (2026-12) |
| Dockerfile with `USER nonroot` / `WORKDIR /app` | security-hardening reflex | rule 11 grep; fails to read the workspace |
| `core.set-output` / `::set-output` | old toolkit | grep `::set-output`; use `core.setOutput` or `$GITHUB_OUTPUT` |
| Committing `node_modules/` or no `dist/` | tutorial drift | `git ls-files | grep -c '^node_modules/'` is 0; check-dist job present |
| Trusting act to prove outputs/required behaviour | act is more permissive (leaked inner output `y`, accepted missing `who`) | confirm in a real workflow run before claiming |

## Contested / evolving

- `$/` vs `./`: GitHub calls `$/` the recommended way and the zizmor audit treats `./` as a finding as of 2026-07; actionlint has no support yet (PR #732 open, `main` last commit 2026-04-19), so the fleet must pick which tool to silence. Trend: `$/` becomes default once actionlint ships it; check `rhysd/actionlint` releases after 1.7.12.
- Composite `pre`/`post`: #1478 still open and `future`; GitHub's 2026-01 comment suggests `run`-only `pre:/post:` might come incrementally. Watch the issue.
- `required` enforcement: docs have said "not enforced" for years; a future runner validation would be a breaking change and is not announced (as of 2026-12).
- Docker digest pinning: the docs describe tag-style `docker://` images only; practice (zizmor `unpinned-images`) says digest; unresolved in the official doc.
- `ACTIONS_CACHE_MODE` exposure (runner 2.336.0): semantics undocumented in sources read; revisit.

## Sources

| URL | What | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax | action.yml reference (primary) | fetched 2026-12-11 | inputs, outputs, runs.using, pre/post, branding, shell |
| https://blog.github.com/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/ | Node 20 retired (primary) | 2026-09-23 | removes opt-out, node24 mandate |
| https://github.com/actions/runner/releases | runner release list 2.335-2.339 (primary) | 2026-06 to 2026-12-10 | Node 24, `$/`, `ACTIONS_CACHE_MODE` entries |
| https://github.com/actions/runner/releases/tag/v2.336.0 | runner release (primary) | 2026-07-20 | adds self-repository syntax, cache mode |
| https://github.com/actions/runner/releases/tag/v2.338.0 | runner release (primary) | 2026-10-06 | `$/` in action manifests, runner Node 24 |
| https://blog.github.com/changelog/2026-07-30-reference-same-repository-actions-with-self-repository-syntax/ | `$/` announcement (primary) | 2026-07-30 | semantics, runner minimum 2.336.0 |
| https://blog.github.com/changelog/2026-07-01-reference-same-repository-actions-with-self-repository-syntax/ | same slug, earlier date | 2026-07 | date ambiguity (see §4) |
| https://docs.zizmor.sh/audits/#self-repository | zizmor audit page (primary) | zizmor 1.30.0+, 2026-07 | `./` vs `$/` rationale, audit list (42) |
| https://github.com/actions/toolkit/blob/main/packages/core/README.md | @actions/core docs (primary) | main, 2026-12 | getInput required, state, outputs |
| https://docs.github.com/en/actions/concepts/workflows-and-actions/custom-actions | kind comparison (primary) | 2026-12 | Linux-only Docker, speed |
| https://docs.github.com/en/actions/reference/workflows-and-actions/dockerfile-support | Docker action Dockerfile rules (primary) | 2026-12 | USER, WORKDIR, entrypoint |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands | GITHUB_STATE, GITHUB_OUTPUT, limits | 2026-12 | pre/post state, 1 MiB caps |
| https://docs.github.com/en/actions/tutorials/create-actions/create-a-javascript-action | JS tutorial | 2026-12 | node24, ncc, dist |
| https://docs.github.com/en/actions/tutorials/create-actions/create-a-composite-action | composite tutorial | 2026-12 | action_path, outputs value |
| https://docs.github.com/en/actions/tutorials/creating-a-docker-container-action | Docker tutorial | 2026-12 | args, workspace mapping |
| https://github.com/actions/runner/issues/1478 | composite pre/post feature request | opened 2021-11, active 2026 | still open, `future` |
| https://github.com/rhysd/actionlint/pull/732 | actionlint `$/` support PR | open as of 2026-12-11 | tool gap (also issues #711, #780) |
| ../ci-audit/github-exemplars.md, fleet-github-shape.md, fleet-github-posture.md | local grounding audits | 2026-12 | exemplar and fleet measurements |
