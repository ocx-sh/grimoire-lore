---
title: "GitHub Actions reuse units: reusable workflows, composite / JavaScript / Docker actions, and how they are tested and released (consolidated, as of 2026-12)"
topic: ci-gha-reuse
model: claude-opus-5-5
consolidates:
  - .agents/research/ci-gha-reuse/gha-reusable-workflows.md
  - .agents/research/ci-gha-reuse/gha-action-authoring.md
  - .agents/research/ci-gha-reuse/gha-unit-test-release.md
  - .agents/research/ci-audit/fleet-github-shape.md
  - .agents/research/ci-audit/fleet-github-posture.md
  - .agents/research/ci-audit/github-exemplars.md
  - .agents/research/ci-audit/catalog-inventory.md
date: 2026-12-11
rule_prefix: GHA-UNIT
---

# GitHub Actions reuse units (consolidated)

## Verdict

1. **A reuse unit is an interface first.** Its inputs, secrets, outputs and
   permissions are the contract. Write that contract explicitly, because the
   platform enforces only part of it. `workflow_call` inputs are typed and
   checked. An action's `required: true` is not enforced at runtime. Nothing
   compares a callee's `permissions:` against its caller's ceiling.
2. **Pick the unit by its first hard limit, not by taste.** Docker runs on
   Linux only. A composite action has no `post:` and no `secrets` context. A
   reusable workflow replaces a whole job. Every other case is a composite.
3. **JavaScript actions declare `node24` (as of 2026-12).** Node 20 was
   retired on 2026-09-23 and its opt-out is gone, yet no linter flags
   `node20`. A grep is the gate.
4. **Same-repo references move to `$/` on github.com (as of 2026-12).**
   This is a SHOULD, not a MUST. The current actionlint (1.7.12) rejects
   `$/` with two different messages, so a repository that gates on
   actionlint carries two scoped ignores until rhysd/actionlint#732 merges.
   actionlint also skips the interface check at a `$/` call site, so test
   callers keep `./` until then. GHES keeps `./`.
5. **A unit should be tested in its own repo through a local reference,
   with assertions that fail the job.** `act` counts only as a logic smoke
   test, never as evidence. actionlint is the cheap, faithful interface
   check, and only when a calling workflow in the same repository uses `./`.
6. **Release = an immutable `vX.Y.Z` GitHub release, cut as a draft and
   published by a workflow that checks the draft's target SHA.** `vMAJOR` is a
   plain git tag with no release, moved only by that workflow.
   `actions/publish-immutable-action` is dead: its roadmap item was closed as
   "not planned" on 2025-12-11. Do not copy it from the seven exemplars that
   still carry it.
7. **Ownership boundaries.** The general `secrets: inherit` ban belongs to
   `GHA-TOK`, consumer pin policy to `GHA-PIN`, the aggregate required-check
   gate to `GHA-FLOW`, shell inside `run:` to `SH-CI-*`, and the lint-gate
   version and config to `GHA-GATE`. `GHA-UNIT` cites these rules and does
   not restate them.

## The ruleset

Notes on verification. File searches use `git ls-files` pathspecs. In those
pathspecs `*` matches across `/`, so `'*action.yml'` finds nested actions.
Exclude test fixtures from every grep. In the measured fleet, every
`node20` and composite `post:` hit sat under
`**/code-docs-reference/checks/fixtures/` (see Applied to the fleet).

### Choosing and shaping the unit

**GHA-UNIT-01 — Choose the unit kind by the first constraint that rules
the others out.**
- Windows or macOS needed: not Docker.
- Cleanup after the job (`post`) needed: JavaScript, or Docker.
- Several jobs, `runs-on`, services, an `environment` gate, or first-class
  `secrets:` needed: a reusable workflow.
- Otherwise: a composite action.

Rationale: each kind has a hard limit that the wrong choice discovers only
in production (Docker is Linux-only, composite has no `post`, a reusable
workflow cannot add steps to the calling job). The custom-actions page says
"Docker container actions can only execute on runners with a Linux
operating system" (fetched 2026-12-11). Sources:
[custom-actions concept](https://docs.github.com/en/actions/concepts/workflows-and-actions/custom-actions),
[reusable-workflows concept](https://docs.github.com/en/actions/concepts/workflows-and-actions/reusable-workflows).

Verification:
`git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -n -E "using:[[:space:]]*['\"]?docker"`.
Each Docker action needs a stated reason why Linux-only is acceptable.
Reading heuristic: a composite that documents "call twice with
`if: always()`" is a JavaScript action in disguise.

Severity: SHOULD.

**GHA-UNIT-02 — Give every `on.workflow_call` input a `type` (`boolean`,
`number` or `string` only) and either `required: true` or an explicit
`default`. Also give it a `description`.** Keep `choice` and `environment`
for `workflow_dispatch` only.

Rationale: an unset input silently becomes `false`, `0` or `""`. A boolean
that is unset cannot be told apart from `false`. The platform requires only
`type`
([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)).
`description` is house policy for the interface contract (Verdict 1), and
no tool checks it.

Verification:
- List the callees:
  `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -l -E '^[[:space:]]+workflow_call:'`.
  Read each `inputs:` block for `type`, `required` or `default`, and
  `description`.
- `actionlint` (run with cwd = repo root) flags a missing `type`, unknown
  `with:` keys and missing required inputs at `./` callers. It does not
  check the value type passed in `with:` (`b: "notabool"` for a boolean
  passes) or a missing `description` (measured, actionlint 1.7.12).

Severity: MUST for `type` and `required`-or-`default`; SHOULD for
`description` (house policy).

**GHA-UNIT-03 — Never rely on an action input's `required: true`.** Give
optional inputs a `default`. Enforce mandatory inputs in code
(`core.getInput(name, { required: true })`) or in a first step that exits
non-zero when the input is empty.

Rationale: the docs say "Actions using `required: true` will not
automatically return an error if the input is not specified". A missing
input then becomes a silent empty string.
[metadata-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax).
Reproduced under act 0.2.99 by two dives.

Verification:
- `git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -n -E 'required:[[:space:]]*true'`.
  For each hit, find the code-side or first-step check.
- `actionlint` on a calling workflow in the same repo reports
  `missing input "<x>" which is required by action`.

Severity: MUST.

**GHA-UNIT-04 — Return data from a reusable workflow only through
`on.workflow_call.outputs`, mapped from job outputs.** Never expect caller
`env:`, callee `env:` or `$GITHUB_ENV` to cross the call. Read inputs from
the `inputs` context.

Rationale: the docs say caller env is not propagated, "you cannot ... use
`GITHUB_ENV` to pass values to job steps in the caller workflow", and
`with:` inputs "are not available as environment variables".
[reusing-workflow-configurations](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations).

Verification:
`git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -l -E '^[[:space:]]+workflow_call:' | xargs -r grep -n 'GITHUB_ENV'`.
No caller step may read what a hit writes. actionlint flags undefined output
names at the caller.

Severity: MUST.

**GHA-UNIT-05 — Give every declared composite-action output a
`value: ${{ steps.<id>.outputs.<name> }}`, and give the referenced step that
`id`.**

Rationale: an output without `value` is always empty, and actionlint 1.7.12
and zizmor 1.33.1 are both silent about it. The dive measured this
(gha-action-authoring §8.2, variant v2).

Verification (prints nothing; each line names an output without `value`):

```sh
git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -l -E "using:[[:space:]]*['\"]?composite" | grep -v '/fixtures/' | xargs -r -n 1 awk '
/^outputs:/{o=1;ind="";next}
o&&/^[^[:space:]#]/{if(k!=""&&!v)print FILENAME": output "k" has no value";k="";o=0}
o&&ind==""&&/^[[:space:]]+[^[:space:]#]/{match($0,/^[[:space:]]+/);ind=substr($0,1,RLENGTH)}
o&&index($0,ind)==1&&substr($0,length(ind)+1)~/^[A-Za-z0-9_-]+:/{if(k!=""&&!v)print FILENAME": output "k" has no value";k=substr($0,length(ind)+1);sub(/:.*/,"",k);v=($0~/value:/);next}
o&&/^[[:space:]]+value:/{v=1}
END{if(o&&k!=""&&!v)print FILENAME": output "k" has no value"}'
```

Observed red on a composite with two value-less outputs (one of them last
in the block), silent on the fixed twin (revision 2026-12-11). Then, by
reading, check that each `value:` names a step `id` that exists.

Severity: MUST.

**GHA-UNIT-06 — Declare every secret a reusable workflow uses under
`on.workflow_call.secrets`, set `required: true` on each one the callee
cannot run without, and re-pass it explicitly at each nested call.** A
composite or JavaScript action receives secrets only as inputs or step
`env:`.

Rationale:
- Secrets reach "only ... directly called workflow".
  [how-to](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)
- A secret that is not passed resolves to an empty string. Only
  `required: true` on the declared secret fails the run (same how-to).
- actionlint flags a caller that passes an undeclared secret
  (`secret "<x>" is not defined in ... reusable workflow`, measured with
  1.7.12 by the refute pass).
- "The `secrets` context is not available for composite actions"
  ([contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts);
  fetched in consolidation, which settles the gha-action-authoring dive's
  UNVERIFIED).

Verification:
- `git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -n -E '\$\{\{[^}]*secrets\.'`
  prints nothing.
- Reading heuristic: each `uses:` inside a callee that needs a secret lists
  it under `secrets:`.

Severity: MUST.

**GHA-UNIT-07 — Set `permissions:` on the calling job as the ceiling, and
keep every callee job's `permissions:` a subset of it.** Treat a raised
callee permission as a breaking change (GHA-UNIT-21).

Rationale: the docs say callee permissions "can be only downgraded (not
elevated)" along the whole chain.
[reusing-workflow-configurations](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations).
No local tool catches a callee asking for more: actionlint exit 0 and
zizmor silent, measured (gha-reusable-workflows §4). How the runtime fails is
UNVERIFIED, but the doc statement is unconditional.

Verification: reading heuristic. For every job-level `uses:`, list the
calling job's grants. Then check that each `permissions:` key in every job
of the callee is at or below them.

Severity: MUST.

**GHA-UNIT-08 — Give a reusable workflow and its caller different
`concurrency.group` names whenever either sets `cancel-in-progress: true`.**

Rationale: a shared group cancels the running workflow
([reusing-workflow-configurations](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)).

Verification:
`git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -n -E '^[[:space:]]*group:'`.
Compare the caller's string with each callee's string.

Severity: MUST.

**GHA-UNIT-09 — Reference same-repository actions and reusable workflows
with `$/path` on github.com.** Keep `./path` in three cases, and suppress
zizmor `self-repository` deliberately there:
- on GHES;
- on self-hosted runners older than 2.336.0 (workflows) or 2.338.0 (action
  manifests);
- in the same-repo test callers of GHA-UNIT-16, while actionlint is at
  1.7.12. actionlint does not resolve a `$/` target, so it checks no
  inputs there (measured: an unknown `with:` key is reported at the `./`
  call site and not at the `$/` one).

While actionlint is at 1.7.12, add two scoped ignores with a date. The
first covers step-level `uses:`, the second job-level reusable-workflow
`uses:`:
`-ignore 'invalid format because ref is missing' -ignore 'is not following the format "owner/repo/path/to/workflow.yml@ref"'`.
Measured on 2026-12-11: with only the first ignore, actionlint exits 1 on a
job-level `uses: $/.github/workflows/x.yml`. With both, it exits 0.

Rationale: `$/` resolves to the running commit with no checkout. It follows
the caller's pinned SHA and counts as a pin, so GHA-PIN must exempt `$/`
(and `./`) from its 40-character-SHA rule. Without that exemption, catalog
rust-cargo CI-02 reads as conflicting. `./` depends on what is on disk in
the workspace.
[changelog 2026-07-30](https://blog.github.com/changelog/2026-07-30-reference-same-repository-actions-with-self-repository-syntax/),
[runner v2.338.0](https://github.com/actions/runner/releases/tag/v2.338.0),
[zizmor self-repository](https://docs.zizmor.sh/audits/#self-repository).
As of 2026-12, `$/` works in workflows from runner 2.336.0 and in action
manifests from 2.338.0.

Verification:
- `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' '*action.yml' '*action.yaml' | xargs -0 -r grep -n -E 'uses:[[:space:]]+\./'`
  lists the leftovers.
- `zizmor --offline .` reports `self-repository` for the same lines.

Severity: SHOULD.

### Action metadata and runtime

**GHA-UNIT-10 — Declare `runs.using: node24` on every JavaScript action.**
The only valid values as of 2026-12 are `node24`, `composite` and `docker`.
`node20` is still listed in the docs but is retired.

Rationale: Node 20 was retired on 2026-09-23, JavaScript actions now run on
Node 24, and `ACTIONS_ALLOW_USE_UNSECURE_NODE_VERSION` is removed
([changelog](https://blog.github.com/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/)).
actionlint 1.7.12 and zizmor 1.33.1 do not flag `node20` (measured,
gha-action-authoring §8.2).

Verification (prints nothing):

```sh
git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -n -E "^[[:space:]]+using:" | grep -v -E "using:[[:space:]]*['\"]?(node24|composite|docker)['\"]?[[:space:]]*(#.*)?$" | grep -v '/fixtures/'
```

Severity: MUST.

**GHA-UNIT-11 — Do not declare `pre:`, `post:`, `pre-if:` or `post-if:` in
a composite action.** When cleanup is needed, use a JavaScript action
(`post:` plus `core.saveState` and `core.getState`), or let a nested action
carry its own post step.

Rationale: the docs define `pre` and `post` for JavaScript and Docker only.
[actions/runner#1478](https://github.com/actions/runner/issues/1478) has
been open since 2021-11-12 with the label `future` (as of 2026-12). Linters
are silent about a composite `post:` (gha-action-authoring §8.2, variant v4).

Verification (prints nothing):

```sh
git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -l -E "using:[[:space:]]*['\"]?composite" | grep -v '/fixtures/' | xargs -r -n 1 awk '
/^runs:/{r=1;ind="";next}
r&&/^[^[:space:]#]/{r=0}
r&&ind==""&&/^[[:space:]]+[^[:space:]#]/{match($0,/^[[:space:]]+/);ind=substr($0,1,RLENGTH)}
r&&index($0,ind)==1&&substr($0,length(ind)+1)~/^(pre|post)(-if)?:/{print FILENAME":"FNR": "$0}'
```

The check reads only the direct children of `runs:`, so inputs named
`post` or `pre-if` do not trip it. Observed red on `runs.post`, silent on
a composite with such inputs (revision 2026-12-11).

Severity: MUST.

**GHA-UNIT-12 — In a composite action, reach bundled scripts and files
through `${{ github.action_path }}` (or `$GITHUB_ACTION_PATH`).** Pass inputs
into `run:` through step `env:`. Do not rely on `INPUT_*`.

Rationale: the working directory is the caller's workspace, so a relative
`./script.sh` resolves to the consumer's repository
([create-a-composite-action](https://docs.github.com/en/actions/tutorials/create-actions/create-a-composite-action)).
`INPUT_*` was empty in composites under act; real-runner behaviour is
UNVERIFIED, so do not depend on it. The injection side of `${{ inputs.x }}`
in `run:` belongs to SH-CI-07 and GHA-SEC.

Verification:
`git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -n -E '(run:[[:space:]]*|^[[:space:]]+)((bash|sh)[[:space:]]+)?\./[A-Za-z]' /dev/null`
(the `/dev/null` forces file names). Observed red on `run: ./x.sh`,
`run: bash ./x.sh` and a `./x.sh` line inside `run: |`. Silent on
`${{ github.action_path }}/x.sh` and on `uses: ./other` (revision
2026-12-11). Each hit must be rewritten through `action_path`. `grep -n 'INPUT_'` in
composite files must print nothing.

Severity: SHOULD.

**GHA-UNIT-13 — Spell the input deprecation key `deprecationMessage`, in
exactly that camelCase.**

Rationale: `deprecation-message` is an invalid key. actionlint rejects the
whole metadata file, and zizmor accepts it silently, so the warning never
shows. A real exemplar defect exists at
`gh-gradle-actions/setup-gradle/action.yml:70,261`
([github-exemplars §1](ci-audit/github-exemplars.md)).

Verification:
`git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -n -i -E 'deprecation[-_]message'`
prints nothing.

Severity: MUST.

**GHA-UNIT-14 — A JavaScript action commits its bundled `dist/`, and CI
rebuilds it and fails on drift.** Use
`npm ci --ignore-scripts && npm run build && git diff --exit-code -- dist/`,
and pass path inputs through `env:`.

Rationale: consumers run the committed bundle, not `src/`. Lifecycle scripts
are a supply-chain path. In 16 of 16 exemplars the bundle is committed and
13 of 16 guard it ([github-exemplars §2](ci-audit/github-exemplars.md)).
The shared `actions/reusable-workflows` check-dist interpolates
`${{inputs.dist-path}}` into `run:` (`check-dist.yml:48`), so copy its shape
but not that line.

Verification:
- `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -n -E 'git diff .*--exit-code'`
  finds the guard.
- `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -n -E 'npm ci' /dev/null | grep -v -- '--ignore-scripts'`
  prints nothing.

Severity: SHOULD.

**GHA-UNIT-15 — The final stage of a Docker action's Dockerfile sets no
`USER`. It should also set no `WORKDIR`, and it should use a wrapper-script
entrypoint when it needs shell expansion.** A builder stage in a
multi-stage build may use both.

Rationale: the docs say "Do not use the `USER` instruction in your
`Dockerfile`, because you won't be able to access the `GITHUB_WORKSPACE`
directory". For `WORKDIR` they say only "It's recommended to not use" it,
because GitHub mounts `GITHUB_WORKSPACE` over that path and makes it the
working directory. Exec-form `args` "won't run in a command shell".
[dockerfile-support](https://docs.github.com/en/actions/reference/workflows-and-actions/dockerfile-support)
(quotes re-fetched 2026-12-11). Pinning `runs.image` by digest is a GHA-PIN
concern. The docs are silent on it.

Verification (prints nothing). This reads only the Dockerfile named by
`runs.image`, and only after its last `FROM`:

```sh
git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -l -E "using:[[:space:]]*['\"]?docker" | while IFS= read -r f; do
  img=$(sed -n -E "s/^[[:space:]]+image:[[:space:]]*['\"]?([^'\" #]+).*/\1/p" "$f" | head -n 1)
  case $img in ''|docker://*) continue ;; esac
  awk 'toupper($1)=="FROM"{s="";next} toupper($1)~/^(USER|WORKDIR)$/{s=s FILENAME":"FNR": "$0"\n"} END{printf "%s", s}' "$(dirname "$f")/$img"
done
```

Observed red on a final-stage `user nobody` and `WORKDIR /app`. Silent when
`WORKDIR` and `USER` sit only in the builder stage (revision 2026-12-11). A
`USER` hit is a MUST failure, a `WORKDIR` hit a SHOULD finding.

Severity: MUST for `USER`; SHOULD for `WORKDIR` and the wrapper
entrypoint.

### Testing a unit

**GHA-UNIT-16 — Give every shared action and reusable workflow at least one
executed test at the commit under review. Prefer a workflow in the same
repository that calls the unit through a local reference.**
- Actions: use `./`, preceded by checkout. Move to `$/` only once
  actionlint resolves it (GHA-UNIT-09).
- Reusable workflows: use `uses: ./.github/workflows/<callee>.yml`.
- Each output and each behaviour-changing input gets an assert step that
  exits non-zero, with values passed via `env:`.
- The OS matrix covers every OS the README claims.

Rationale: an untested shared unit breaks every consumer at once. Only a
same-repo caller lets actionlint check the interface statically (missing
required inputs, deprecated inputs, undefined outputs;
gha-unit-test-release §2). Testing through a remote `owner/repo@<old-sha>`
tests the past, not the change. Measured practice: 19 of 24 exemplars use a
local reference and 16 of 24 run an OS matrix
([github-exemplars §3](ci-audit/github-exemplars.md)). Good exemplars break
a MUST here: `release-please-action` relies on unit tests, and
`harden-runner` has no local-reference caller. So the local reference is
the preferred form, not the only one, and the rule is SHOULD.

Verification:
- `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -n -E 'uses:[[:space:]]+(\./|\$/)'`
  returns at least one hit per unit, or the unit names its other executed
  test.
- Plant a wrong expected value and expect red.
- Run `actionlint` with cwd = repo root.

Severity: SHOULD.

**GHA-UNIT-17 — Never present an `act` run as test evidence for OS
coverage, `permissions`, `environment`, OIDC, `concurrency`,
`timeout-minutes`, required-input enforcement, outputs, or GitHub-API
steps.** Use act only as a fast logic smoke test. The real runner is the
gate.

Rationale: in host mode act ran macOS and Windows matrix legs on Linux and
reported success. It leaked an undeclared inner output and ignored the
permissions ceiling.
([act not_supported](https://nektosact.com/not_supported.html); measured
under act 0.2.99 by all three dives.)

Verification: reading heuristic. A PR or skill claim of "tested" must link a
GitHub run on the same SHA. A release gate never names `act`.

Severity: SHOULD.

### Versioning and releasing a unit

**GHA-UNIT-18 — Publish a GitHub release only for full `vX.Y.Z` tags.**
`vMAJOR` is a plain git tag with no release, force-moved only by the release
workflow, after the `vX.Y.Z` release is published. Never move it from a
laptop or from a dispatch input that takes a free-text target.

Rationale: an immutable release's tag "cannot be deleted while the release
exists" and its name cannot be reused, so a release named `v1` freezes `v1`
([immutable releases](https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/immutable-releases),
[using immutable releases and tags](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/using-immutable-releases-and-tags-to-manage-your-actions-releases)).

Verification:
- `gh release list --limit 1000 --json tagName --jq '.[].tagName' | grep -E '^v[0-9]+$'`
  prints nothing.
- `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -n -E 'git tag -f|git push[^|]*(--force|-f[[:space:]])'`
  hits only the release workflow.
- That workflow's tag target is `$GITHUB_SHA` or the published tag, never
  `${{ github.event.inputs.* }}`.

Severity: MUST.

**GHA-UNIT-19 — Cut each release as a draft with release immutability
enabled, then publish it from a workflow.** Before
`gh release edit "$TAG" --draft=false`, the workflow checks three things:
- `isDraft` is true;
- `targetCommitish == $GITHUB_SHA`;
- the unit's test workflow succeeded on `$GITHUB_SHA`.

Put the publish job behind a protected `environment`.

Rationale: GitHub recommends drafting first so all assets are in place
"before the release becomes immutable"
([preventing changes to releases](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/establish-provenance-and-integrity/preventing-changes-to-your-releases)).
A wrong publish cannot be undone. The SHA and test checks come from
exemplar practice (setup-uv `release.yml:73-110`), so the rule is SHOULD,
not MUST.

Verification:
- `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -n -E 'targetCommitish|--draft=false|gh run list .*--commit'`
  shows all three checks in one workflow.
- `gh release verify vX.Y.Z` exits 0.

Severity: SHOULD.

**GHA-UNIT-20 — Do not use `actions/publish-immutable-action` (immutable
actions on ghcr).**

Rationale: its roadmap item
[github/roadmap#592](https://github.com/github/roadmap/issues/592) was
closed "not planned" on 2025-12-11, and its
[README](https://github.com/actions/publish-immutable-action) says it is
"not ready for public use". Immutable releases replaced it.

Verification:
`git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r grep -n 'publish-immutable-action'`
prints nothing.

Severity: MUST.

**GHA-UNIT-21 — Release a new MAJOR for any of these interface changes:**
- a new required input, or a default that is removed or changed;
- an input or output that is removed or renamed;
- a changed output format or changed accepted input values;
- a `runs.using` bump;
- a dropped OS, architecture or runner label;
- a raised token permission, or a new secret;
- new side effects (cache, `PATH`, files);
- a renamed repository or unit path (GitHub follows no redirects for actions
  or reusable workflows).

Deprecate first: in a minor release, add the replacement and set
`deprecationMessage` on the old input, honouring both. Remove the old input
in the next MAJOR.

Rationale: SemVer honesty is the consumer's only protection. A new required
input breaks quietly, because `required` is not enforced (GHA-UNIT-03).
Sources:
[manage custom actions](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/manage-custom-actions),
[reusing-workflow-configurations](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)
("does not support redirects").

Verification: `git diff <previous-tag> -- action.yml .github/workflows/` on
the release PR. Every removed key, new `required: true`, changed `default:`
or `using:` line requires a MAJOR bump.

Severity: SHOULD.

**GHA-UNIT-22 — Publish no floating `vMAJOR` tag while the unit is below
1.0.** At 1.0 and later, publish `vMAJOR` only. Do not publish `vMAJOR.MINOR`
unless consumers ask for it.

Rationale: every `0.x` minor may break, so `v0` promises nothing. Each
floating tag is one more mutable surface. setup-uv ships no floating tag at
all. This is an argued position, so it ships as CONSIDER.

Verification: `git tag -l 'v[0-9]'` is empty while the highest tag is
`v0.*`.

Severity: CONSIDER.

### Dated facts

| fact | value | URL | source date |
|---|---|---|---|
| Reusable-workflow nesting and count limits | 10 levels, 50 unique reusable workflows per top-level file (was 4 and 20) | https://blog.github.com/changelog/2025-11-06-new-releases-for-github-actions-november-2025/ | 2025-11-06 |
| `workflow_dispatch` inputs | 25 top-level inputs (was 10) | https://blog.github.com/changelog/2025-12-04-actions-workflow-dispatch-workflows-now-support-25-inputs/ | 2025-12-04 |
| Node 20 runtime | retired 2026-09-23; JavaScript actions run on Node 24; opt-out removed | https://blog.github.com/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/ | 2026-09-23 |
| `runs.using` values listed | `node20`, `node24`, `composite`, `docker` (node20 listed, retired) | https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax | fetched 2026-12-11 |
| `$/` self-repository syntax | github.com, not GHES; runner 2.336.0 for workflows, 2.338.0 for action manifests | https://blog.github.com/changelog/2026-07-30-reference-same-repository-actions-with-self-repository-syntax/ , https://github.com/actions/runner/releases/tag/v2.338.0 | 2026-07-30, 2026-10-06 |
| actionlint support for `$/` | latest release v1.7.12 (2026-03-30); PR #732 open, unmerged; last `main` commit 2026-04-19. 1.7.12 rejects `$/` with two messages (step and job level), needing two ignores, and checks no interface at a `$/` call site | https://github.com/rhysd/actionlint/pull/732 | checked 2026-12-11 (`gh api`; ignores measured 2026-12-11) |
| zizmor `self-repository` audit | since zizmor 1.30.0; measured with 1.33.1 | https://docs.zizmor.sh/audits/#self-repository | 2026-07 / 2026-11-22 |
| Composite `pre`/`post` | unsupported; actions/runner#1478 open, label `future` | https://github.com/actions/runner/issues/1478 | as of 2026-12-11 |
| Immutable releases | GA; applies to future releases only once enabled | https://github.blog/changelog/2025-10-28-immutable-releases-are-now-generally-available/ | 2025-10-28 |
| Immutable actions (ghcr) | roadmap #592 closed "not planned" | https://github.com/github/roadmap/issues/592 | 2025-12-11 (`closed_at` 2025-12-11T18:44:49Z) |
| Scoped secrets (no implicit inheritance) | announced, preview due 3-6 months later; no GA changelog found | https://blog.github.com/news-insights/product-news/whats-coming-to-our-github-actions-2026-security-roadmap/ | 2026-03-26; status as of 2026-12-11 |
| act fidelity | act 0.2.99 ignores permissions, concurrency, timeouts, OIDC, environments; host mode fakes OS legs | https://nektosact.com/not_supported.html | measured 2026-12-11 |

## Applied to the fleet

The fleet is read-only, so these rows are findings for the owner, not
changes. Citations point into the grounding audits or are re-measured with
the command shown.

| rule | status | evidence |
|---|---|---|
| GHA-UNIT-02 | satisfied | All 56 `workflow_call` inputs are typed (string 41, boolean 9, number 6) ([fleet-github-shape.md:65](ci-audit/fleet-github-shape.md)) |
| GHA-UNIT-03 | satisfied | `ocx-sh/conventions` setup action: 7 inputs, all `required: false` with defaults ([fleet-github-posture.md:164](ci-audit/fleet-github-posture.md)) |
| GHA-UNIT-10 | satisfied | The only JavaScript action declares `node24` (`ocx-sh/website/.github/actions/deploy/action.yml:42`, [fleet-github-shape.md:95](ci-audit/fleet-github-shape.md)). Every `node20` hit fleet-wide is a code-docs-reference test fixture, e.g. `ocx-sh/ocx/.claude/skills/code-docs-reference/checks/fixtures/interface_leak/output/fail-action.yml:11` (re-measured). That is why the GHA-UNIT-10 and GHA-UNIT-11 verifications exclude `/fixtures/` |
| GHA-UNIT-11 | satisfied | The conventions setup action has no `post:`. Callers invoke it twice, the second time with `if: always()` ([fleet-github-posture.md:166](ci-audit/fleet-github-posture.md)). By GHA-UNIT-01 this is the signal for a JavaScript wrapper; recorded as a design note, not a violation |
| GHA-UNIT-16 | **violated** (SHOULD) | conventions tests its own composite through a remote, old pin, not a local reference: `ocx-sh/conventions/.github/workflows/verify-basic.yml:27,47,54` and `verify-deep.yml:31,38` use `ocx-sh/conventions/.github/actions/setup@bc40a05… # v0`. CI therefore exercises an old commit, not the change under review, and actionlint cannot check its interface. Re-measured: `grep -n -E 'uses:' .github/workflows/verify-*.yml`. The pytest contract tests exist (posture:165) but do not run the action on a runner |
| GHA-UNIT-09 | violated (SHOULD) | 109 local `./` references, 0 `$/` ([fleet-github-shape.md:76](ci-audit/fleet-github-shape.md), [:158](ci-audit/fleet-github-shape.md)); zizmor `self-repository` 36 in core ([fleet-github-shape.md:185](ci-audit/fleet-github-shape.md)). This is blocked by the fleet's actionlint gate, so it is a new commitment that needs the two scoped ignores; test callers keep `./` |
| GHA-UNIT-19 | **violated** | The conventions release is a tag push (`ocx-sh/conventions/.github/workflows/publish.yml:8`, `tags: ['v*']`), with no draft, SHA check or test gate. `main` is unprotected and has 0 rulesets ([fleet-github-posture.md:141](ci-audit/fleet-github-posture.md)). 8 of 9 fleet tag-push releases skip any ancestry check (same line) |
| GHA-UNIT-18 | partial | `ocx-sh/www-setup/.github/workflows/release.yml:66-69` moves `vMAJOR` with `git tag -f` from the release workflow, after `softprops/action-gh-release` creates a `vX.Y.Z` release. That shape is right, but the workflow is triggered by any `v*` tag push and is not a reuse unit (re-measured) |
| GHA-UNIT-22 | satisfied | conventions has 17 tags `v0.1.0`…`v0.3.7` and no floating major ([fleet-github-posture.md:167](ci-audit/fleet-github-posture.md)). However, consumer pin comments say `# v0`, a tag that does not exist (`verify-basic.yml:27`), which is a GHA-PIN finding |
| GHA-UNIT-06 | satisfied, with a GHA-TOK note | 7 `secrets: inherit` sites, all to same-repo callees, e.g. `grimoire-rs/grimoire/.github/workflows/release.yml:334,347` ([fleet-github-posture.md:116](ci-audit/fleet-github-posture.md)). Legal today; the ban decision belongs to GHA-TOK |
| GHA-UNIT-07, -08 | not measured | No audit compared callee grants with caller ceilings, or caller and callee concurrency groups, for the 48 job-level `uses:` ([fleet-github-shape.md:87](ci-audit/fleet-github-shape.md)) |
| GHA-UNIT-05 | n/a, smell | 16 of 17 composites declare no outputs at all ([fleet-github-shape.md:95](ci-audit/fleet-github-shape.md)). Nothing is mis-declared, but callers get no typed results |
| GHA-UNIT-20 | satisfied | 0 fleet hits for `publish-immutable-action` (re-measured; the 7 hits are in exemplars, [github-exemplars.md:66](ci-audit/github-exemplars.md)) |
| Reuse by copy | context | There is no cross-repo reuse of fleet reusable workflows. `ocx` and `ocx-mirror` `release.yml` differ by 311 lines after renaming ([fleet-github-shape.md:87-91](ci-audit/fleet-github-shape.md)). GHA-UNIT-01 would make `release` a shared reusable workflow; an owner decision |

## AI-agent failure modes

Ranked by how often each bites, grouped by mechanism.

1. **Stale-era recall (most frequent).** Symptoms:
   - `runs.using: node20` or `node16`;
   - reusable-workflow limits of "4 levels / 20 workflows";
   - adding `actions/publish-immutable-action` because exemplars carry it;
   - `::set-output`;
   - "fixing" a `$/` actionlint error by reverting to `./`.

   Check: the GHA-UNIT-10 and GHA-UNIT-20 greps, the dated-facts table, and
   `grep -n '::set-output'`.
2. **Metadata that looks enforced but is not.** Symptoms:
   - treating `required: true` as validation;
   - declaring a composite output without `value`;
   - `deprecation-message` in kebab case;
   - `post:` in a composite.

   Check: the GHA-UNIT-03, -05, -11 and -13 checks, plus actionlint through
   a same-repo caller. zizmor is a security linter and is silent on all four.
3. **Boundary-crossing assumptions.** Symptoms:
   - expecting caller `env:` or `$GITHUB_ENV` to cross a `workflow_call`;
   - expecting `secrets.X` inside a composite;
   - expecting a callee to raise permissions;
   - expecting nested callees to receive secrets automatically.

   Check: GHA-UNIT-04, -06 and -07. The permission ceiling has no tool;
   reading is the only check.
4. **Tests that prove nothing.** Symptoms:
   - echoing an output instead of asserting it;
   - testing through `owner/repo@<old-sha>`;
   - `uses: ./` without a checkout;
   - reporting an act run as OS coverage.

   Check: GHA-UNIT-16 (plant a wrong value, expect red) and GHA-UNIT-17.
5. **Release-tag mishandling.** Symptoms:
   - creating a GitHub release named `v1`;
   - moving `v1` by hand with `git push -f --tags` (the docs' own snippet);
   - a dispatch input that interpolates `${{ github.event.inputs.* }}` into
     `git tag` (checkout's `update-main-version.yml`);
   - publishing straight from a tag push.

   Check: GHA-UNIT-18 and -19; zizmor `template-injection`.
6. **Silent tool failure read as a pass.** Symptoms:
   - zizmor prints `failed to validate … as action` (composite `run:`
     without `shell:`) and drops the file, so 0 findings;
   - actionlint run against `action.yml` directly, or from the wrong cwd,
     which resolves `./` against another repo and gives 17 phantom findings
     ([fleet-github-shape.md:172](ci-audit/fleet-github-shape.md)).

   Check: treat that zizmor WARN as a failure; run actionlint with cwd = repo
   root and only on workflows. Gate configuration belongs to GHA-GATE.

## Conflicts resolved

1. **`required` inputs: two dives, two answers.** The reusable-workflows dive
   says "explicit `default` unless `required: true`". The action-authoring
   dive says to prefer `default` because `required` is not enforced. Both are
   right for different units. `workflow_call` validates its inputs; an
   action's `required` is documentation only. Hence two rules, GHA-UNIT-02
   and GHA-UNIT-03.
2. **`secrets` context in composite actions** (gha-action-authoring §5
   marked it UNVERIFIED; gha-reusable-workflows §9 cited the contexts page).
   Settled by fetching the contexts page in consolidation: "not available for
   composite actions due to security reasons". MUST in GHA-UNIT-06.
3. **`./` versus `$/` in tests and same-repo calls** (gha-unit-test-release:
   "whichever both linters accept"; gha-action-authoring: prefer `$/`).
   Decided for `$/` plus two dated actionlint ignores, except in test
   callers. Reason: `$/` follows the caller's SHA and needs no checkout. The
   actionlint gap is a tool lag: PR #732 is still open, rechecked
   2026-12-11. Test callers keep `./` because actionlint 1.7.12 checks no
   interface at a `$/` call site, so "whichever both linters accept" wins
   there. Kept at SHOULD because GHES and older runners lack `$/`.
4. **Immutable actions as a pattern.** github-exemplars "Patterns worth
   encoding" lists an "immutable-actions publish on `release: published`".
   gha-unit-test-release shows the feature was abandoned (roadmap #592
   closed "not planned"). The dive wins on primary evidence, so GHA-UNIT-20
   is MUST. The audit's count of 7 measures leftovers, not adoption.
5. **check-dist mechanics.** Exemplars split between
   `git diff --ignore-space-at-eol dist/ | wc -l` and `git diff --exit-code`.
   Decided `--exit-code`: it fails the step directly, while `wc -l` needs a
   second comparison that agents omit.
6. **Topic-map conflict 12 (limits)** settled by the dive: 10 levels, 50
   unique. It is kept as a dated fact, not a rule, because no measured
   caller comes near it (the heaviest has 5).
7. **Topic-map conflict 14 (composite `required`)** settled: not enforced at
   runtime (doc plus act), but caught statically by actionlint at same-repo
   call sites.
8. **Ownership overlap with GHA-TOK.** The reusable-workflows dive proposes
   "never `secrets: inherit`" as a GHA-UNIT rule. The map assigns secrets
   scope to GHA-TOK. GHA-UNIT-06 keeps only the contract mechanics
   (declare, re-pass, no composite secrets context). The ban and its
   severity stay with GHA-TOK, which should cite GHA-UNIT-06 rather than
   restate it.

## Open questions

### Needs an owner decision

- Should the fleet's `ocx-sh/conventions` CI test its composite through a
  local reference (GHA-UNIT-16), replacing the `@bc40a05… # v0` self-pin in
  `verify-basic.yml` and `verify-deep.yml`?
- Should conventions move from tag-push publishing to draft-plus-dispatch
  (GHA-UNIT-19), and add a `v*` tag ruleset and `main` protection (it is the
  fleet trust root)?
- Should the fleet adopt `$/` now, with two dated actionlint ignores, or wait
  for actionlint #732? This is a GHA-GATE config change in the conventions
  `workflows:lint` task.
- Should the `ocx` and `ocx-mirror` release pipelines, a 311-line diff by
  copy, become one reusable workflow?

### Deserves another research round

- **gha-reusable-workflows**: what check-run name a called job gets
  (`caller / callee`), which required-check settings depend on; act shows
  `[caller/callee/job]`. A real github.com run is needed. Hand to GHA-FLOW.
- **gha-reusable-workflows**: whether the runtime rejects a callee
  `permissions:` above the caller ceiling or silently clamps it. This decides
  whether GHA-UNIT-07 failures are loud or silent.
- **gha-action-authoring**: whether `INPUT_*` env vars exist for composite
  and Docker actions on the real runner, and whether zizmor
  `unpinned-images` covers `runs.image`.
- **gha-unit-test-release**: whether a draft release creates its tag at
  publish time. Also, which API field exposes "release immutability enabled",
  so GHA-UNIT-19's setting becomes checkable by
  `gh api repos/OWNER/REPO`.
- **gha-unit-test-release**: whether `check-jsonschema` against the
  SchemaStore `github-action.json` catches the metadata defects that both
  linters miss (output without `value`, composite `post:`, kebab
  deprecation key, `node20`). If it does, it replaces four greps.
- **ci-local-execution**: act in container mode versus host mode for OS
  legs, so GHA-UNIT-17 can say which mode, if any, is worth running.

## Sub-artifacts

- [ci-gha-reuse/gha-reusable-workflows.md](ci-gha-reuse/gha-reusable-workflows.md):
  the `workflow_call` contract (typed inputs, env and outputs, the
  permission ceiling, secrets, references and re-run), the reusable versus
  composite table, and an actionlint, zizmor and act experiment.
- [ci-gha-reuse/gha-action-authoring.md](ci-gha-reuse/gha-action-authoring.md):
  unit-kind selection, `action.yml` metadata traps, the Node 20 retirement,
  `$/` settlement, the JavaScript `dist/` guard, Docker constraints, and a
  linter-gap matrix over planted variants.
- [ci-gha-reuse/gha-unit-test-release.md](ci-gha-reuse/gha-unit-test-release.md):
  minimum test per unit kind, act fidelity table, immutable-release
  mechanics, major-tag policy, the draft-first release workflow, the
  breaking-change list, and deprecation.
- Scratch fixtures and raw tool output:
  `ci-gha-reuse/scratch/{gha-reusable-workflows,gha-action-authoring,gha-unit-test-release}/`.

## Key sources

1. https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax
2. https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations
3. https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
4. https://docs.github.com/en/actions/reference/workflows-and-actions/contexts
5. https://docs.github.com/en/actions/concepts/workflows-and-actions/custom-actions
6. https://blog.github.com/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/
7. https://blog.github.com/changelog/2026-07-30-reference-same-repository-actions-with-self-repository-syntax/
8. https://github.com/actions/runner/releases/tag/v2.338.0
9. https://docs.zizmor.sh/audits/#self-repository
10. https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/immutable-releases
11. https://docs.github.com/en/actions/how-tos/create-and-publish-actions/using-immutable-releases-and-tags-to-manage-your-actions-releases
12. https://github.com/github/roadmap/issues/592
13. https://github.com/actions/runner/issues/1478
14. https://nektosact.com/not_supported.html
15. https://blog.github.com/changelog/2025-11-06-new-releases-for-github-actions-november-2025/

## Revision log

Date: 2026-12-11. Inputs:
[refute-facts.md](ci-gha-reuse/refute-facts.md) (F) and
[refute-checks.md](ci-gha-reuse/refute-checks.md) (C). Every rule ID is
unchanged, and no ID is retired. Replacement checks were run against
planted wrong and right fixtures in a session scratch directory. Each one
went red on the wrong fixture and stayed silent on the right one.

| # | target | decision | change |
|---|---|---|---|
| F-R1 | GHA-UNIT-20, Verdict 6, dated facts | accepted | Re-ran `gh api repos/github/roadmap/issues/592`: `closed_at` is 2025-12-11T18:44:49Z. Replaced 2025-12-18 with 2025-12-11 in all three places. |
| F-R2 | GHA-UNIT-06 | accepted | Dropped the uncited "passing an undeclared secret is an error". Replaced it with the documented behaviour: a missing secret is empty, and `required: true` fails the run. Added the measured actionlint finding for an undeclared secret. The rule now requires `required: true` on secrets the callee needs. |
| F-R3 | GHA-UNIT-15 | accepted in part | Severity split: MUST for `USER`, SHOULD for `WORKDIR` (the docs only "recommend" against it). Rejected the claim that the `GITHUB_WORKSPACE` rationale is missing. The re-fetched page says `USER` means "you won't be able to access the `GITHUB_WORKSPACE` directory", and it describes the workspace mount. The rationale now quotes both. |
| F-R4 | GHA-UNIT-09 | accepted | The runner floor now reads 2.336.0 for workflows and 2.338.0 for action manifests. |
| F-R5 | dated facts, `workflow_dispatch` | accepted | Removed the uncited 65,535-character payload figure. |
| F-R6 | GHA-UNIT-02 | accepted | `type` and `required`-or-`default` stay MUST. `description` is labelled house policy at SHOULD. The rationale states that the platform requires only `type`. |
| F-R7 | GHA-UNIT-01, "Docker is Linux-only" | rejected | Fetched the custom-actions concept page: "Docker container actions can only execute on runners with a Linux operating system". Added the quote to the rationale. The rule is unchanged. |
| F-note | GHA-UNIT-09 versus rust-cargo CI-02 | accepted as a note | The UNIT-09 rationale now says GHA-PIN must exempt `$/` and `./` from the 40-character-SHA rule. |
| C-12 | GHA-UNIT-12 verification | accepted | Replaced the regex with `(run:[[:space:]]*\|^[[:space:]]+)((bash\|sh)[[:space:]]+)?\./[A-Za-z]` and added `/dev/null` so file names print. Observed red on `run: ./x`, `run: bash ./x` and the multi-line form. Observed silent on `action_path` and `uses: ./other`. |
| C-11 | GHA-UNIT-11 verification | accepted | Replaced the grep with an awk check that reads only the direct children of `runs:` (indent-detecting, not fixed at two spaces) and prints the file name. Observed red on `runs.post`. Observed silent on inputs named `post` and `pre-if`. |
| C-14 | GHA-UNIT-14 verification | accepted | The second bullet is now a full standalone command, with `/dev/null` for file names. Observed red on `npm ci` and silent on `npm ci --ignore-scripts`. |
| C-09 | GHA-UNIT-09 actionlint ignore | accepted, extended | Reproduced with actionlint 1.7.12. One ignore leaves the job-level `$/` error at exit 1, and two ignores give exit 0. The rule and the Verdict now give both ignores. The same run showed that actionlint checks no interface at a `$/` call site: an unknown `with:` key is reported only at the `./` site. So test callers (GHA-UNIT-16) keep `./` until actionlint #732. Verdict 4 and 5, conflict 3, the fleet row, the open question and the dated facts were updated to match. |
| C-02 | GHA-UNIT-02 actionlint claim | accepted | Removed "wrong-typed". The rule now states what actionlint catches (missing `type`, unknown keys, missing required inputs) and what it misses (value type, `description`). |
| C-05 | GHA-UNIT-05 verification | accepted | Replaced the `grep -c` count, which had no pass/fail, with an awk check over composite files. It prints each output with no `value`. Observed red on two value-less outputs, including the last one in the block, and silent on the fixed twin. The step-`id` check stays a reading heuristic. |
| C-15 | GHA-UNIT-15 check | accepted | The check now reads only the Dockerfile named by `runs.image`, and only after its last `FROM`, so builder stages and unrelated Dockerfiles do not trip it. Observed red on a final-stage `user nobody` and `WORKDIR`. Observed silent with both only in the builder stage. |
| C-16 | GHA-UNIT-16 severity | accepted | Demoted MUST to SHOULD. The rule now asks for at least one executed test, with a local reference as the preferred form. The rationale names the exemplars that break it (release-please-action, harden-runner). The fleet row is now "violated (SHOULD)". |
| C-07 | GHA-UNIT-07 cross-reference | accepted | Changed GHA-UNIT-20 to GHA-UNIT-21. |
| C-22 | GHA-UNIT-22 glob (noted, not refuted) | no change | `v[0-9]` misses `v10`. That is harmless, because the check only applies below 1.0. |

Validation round 1 (2026-12-11), author skill only. No rule row changed and no ID was added. `github-action-author` changed from the literal-run and held-out reports: the reference resolves through a loop and exports `CHECKS`; a project install is excluded through `.git/info/exclude`; the actionlint shim, zizmor config and SchemaStore schema are created before the Gate (raw URL, blob `659b89cf`); the self-test template split into action and workflow forms with `push`, `workflow_dispatch` and a one-line `zizmor: ignore[self-repository]` (GHA-UNIT-09); a JavaScript starter and `dist-check.yaml` (GHA-UNIT-14); step 5 file lists read untracked files; an entrypoint-evaluation grep and a cache off-switch input are author checklist items. Both are single-repository observations (hadolint-action, cli setup-go), so they are not rule rows. Candidate rows for the rule owner: author-side no-eval of inputs (GHA-SEC-02 counterpart), signing-identity pin, OIDC request token forwarding.

Validation round 1 (2026-12-11), reference skill. New GHA-UNIT-23 (SHOULD: an action entrypoint never evaluates text built from its inputs; one repository measured, hadolint-action `hadolint.sh`), with a grep cell over unit scripts and sources. GHA-UNIT-09: the bare `actionlint -ignore ...` line is commented and names a caller file. GHA-UNIT-14: the `npm ci` scan covers `action.yml` as well as workflows.

Validation round 2 (2026-12-11), author skill only. No rule row changed and no ID was added by this fixer. `github-action-author`: the `.github/zizmor.yml` copy is replaced by a test over every spelling and both places (`find . .github -maxdepth 1 -name 'zizmor.y*ml'`; actionlint the same under `.github`), because a second file beside `.github/zizmor.yaml` silently replaced its policy (data-platform-workflows, 54 findings became 66; zizmor 1.33.1 and actionlint 1.7.12 both read both spellings, measured on a scratch tree, red without the config and green with each); the stale "No rule row owns this yet" sentence now cites GHA-UNIT-23 and a second measured repository (s3-sync-action `sh -c "aws s3 sync ... $*"`), so two repositories now back the row; with no network the schema layer runs from `check-jsonschema --builtin-schema vendor.github-actions` (blob `83068c48`, not the recorded `659b89cf`), which flagged the same four planted classes on a bad twin and printed `ok` on the good one; `USER root` is read as a note (the GitHub Dockerfile-support page says a Docker action runs as root and forbids a `USER` that is not root); the self-test step reads an actionlint `property "X" is not defined` as a finding and bars skipping a check job by actor identity (changed-files `test.yml`, one repository: skill sentence, not a row). Rejected: U2 (state file in the caller workspace, trivy-action; one repository, the file is recreated first), U5 (EOL base image of s3-sync-action; one repository, the pin half is GHA-PIN-04), D07 as a check change (`docker_final_stage.sh` belongs to the reference fixer; the skill sentence is aligned with the docs). Candidate for the rule owner: GHA-UNIT-23 can move to MUST (two repositories, hadolint-action and s3-sync-action).

Validation round 2 (2026-12-11). GHA-UNIT-12's `INPUT_` grep reads composite files only and drops the `INPUT_X: ${{ inputs.x }}` env mapping the row recommends (trivy-action 18 lines). GHA-UNIT-15: `docker_final_stage.sh` no longer flags `USER root`, `0` or `root:root` (yq; GitHub recommends root). GHA-UNIT-23 moves to MUST (three repositories: hadolint-action, s3-sync-action, yq) and its cell scans only the directories that hold an `action.yml` with `runs:` (1,732 irrelevant lines on one application tree before). GHA-UNIT-16 treats an actionlint "property not defined" on an assert step as a finding (changed-files).

Validation round 3 (2026-12-11), author skill only. No rule row changed and no ID was added by this fixer. `github-action-author`: the local-exclude command asks git for the path (`git rev-parse --git-path info/exclude`), because `.git` is a file in a linked worktree (cli D02, measured: `not a directory`); the step 5 entrypoint grep skips `exec.exec(` of `@actions/exec` (an argv array, the compliant form) and prints the `child_process` import instead (peaceiris, JamesIves, hashicorp; the old pattern printed 23 of 24 lines for one action; red on bare `exec(`, `execSync(` and `child_process`, green on a file holding only `exec.exec(` and `RegExp.exec(`); step 2 gains "no `env:` at the top of `action.yml`" (schema layer: `Additional properties are not allowed ('env' was unexpected)`, measured; langchain `uv_setup`) and a case line for a repository-local composite that calls a repository-root script (GHA-UNIT-12, SHOULD; otel `setup-go-tools`); step 4 says to commit the built bundle on the default branch (peaceiris and JamesIves build at release, so the `./` self-test fails with actionlint `file ... does not exist`); step 6 extends GHA-FLOW-51 to a release made by `GITHUB_TOKEN` (`release: [released]` follower, read from peaceiris, not run) and the wrong-list names a checkout of the unit's own repository at a defaulted published ref (JamesIves). *Rejected:* gh-cli D01 and gh-units D1 (bare `uses: ./` read as `./-`) name `local_actions.sh`, owned by another fixer: the shipped self-test template now passes it (checked on a scratch repository, rc 0). Trusted-publishing, remote-URL-token and branch-push release candidates name depth files this fixer does not own.

Validation round 3, fixer gha (2026-12-11). GHA-UNIT-12 cell reads `./.github/...` paths and `chmod +x`, and a repo-local composite owes `action_path` as SHOULD at most; GHA-UNIT-14 notes two actions that commit the bundle only to a tag; GHA-UNIT-23 cell drops `exec.exec(`, `RegExp.exec(` and comments, and the duplicated unscoped pair is deleted; GHA-UNIT-16 checker accepts a literal `repository:` equal to origin and reads a bare `uses: ./`.
