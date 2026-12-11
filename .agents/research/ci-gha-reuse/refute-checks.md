# Refutation report (verification lens): ci-gha-reuse.md

Scratch: `scratch/refute-checks/` (`t.sh wrong|right` for the greps, `al/` for actionlint 1.7.12 / zizmor 1.33.1 runs). Plain `/usr/bin/grep`, GNU xargs.

## GHA-UNIT-12 — verification misses the main wrong form
Problem: the regex `(run:|^[[:space:]]+)(\./|bash \./|sh \./)[A-Za-z]` needs `./` directly after `run:` (no space), so `run: ./script.sh` and `run: bash ./script.sh` never match. Only a bare indented `./x` line (multi-line `run: |`) hits.
Evidence: planted composite with `- run: ./script.sh`, `- run: bash ./script.sh` and a `run: |` block containing `./multi.sh`. Output: only `a/b/action.yaml:15:        ./multi.sh`.
Fix: `grep -n -E '(run:[[:space:]]*|^[[:space:]]+)((bash|sh)[[:space:]]+)?\./[A-Za-z]'`.

## GHA-UNIT-11 — verification goes red on a RIGHT file
Problem: `^[[:space:]]+(pre|post)(-if)?:` also matches composite inputs/keys named `post`/`pre-if`. The key check is not scoped to `runs:`.
Evidence: right twin = composite with `inputs: { post: {...}, pre-if: {...} }`, no runs.post. Output: `3:  post:` and `6:  pre-if:` (should print nothing). Also the second-stage output has no filename (xargs hands one file), so the hit cannot be located.
Fix: scope to `runs`, e.g. `awk '/^runs:/{r=1} r && /^  (pre|post)(-if)?:/{print FILENAME": "$0}'` over the composite files (two-space indent under `runs:`); add `-H` to any grep.

## GHA-UNIT-14 — verification cannot run as written
Problem: second bullet is `... | xargs -0 -r grep -n -E 'npm ci' | grep -v -- '--ignore-scripts'`. `...` is a literal ellipsis, and feeding the first grep's output (`path:line:text`) into `xargs -0 grep` treats it as a filename.
Evidence: chained as written on a planted workflow: `grep: .github/workflows/dist.yml:8:      - run: git diff --exit-code -- dist/ : No such file or directory`. The standalone form works (`git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -E 'npm ci' | grep -v -- '--ignore-scripts'` prints `dist.yml:6: - run: npm ci`).
Fix: write the second bullet as its own full command (the standalone form above).

## GHA-UNIT-09 — one ignore does not clear the actionlint errors for `$/`
Problem: the rule says one scoped ignore, `-ignore 'invalid format because ref is missing'`, suffices while actionlint is 1.7.12. That message covers step-level `uses: $/…` only. Job-level reusable-workflow `uses: $/.github/workflows/x.yml` has a different message.
Evidence: actionlint 1.7.12 with that ignore still reports `caller.yml:17:11: reusable workflow call "$/.github/workflows/callee.yml" at "uses" is not following the format "owner/repo/path/to/workflow.yml@ref" nor "./path/to/workflow.yml"`. The step-level one (`caller.yml:23`) was suppressed.
Fix: give two ignores (add `-ignore 'is not following the format "owner/repo/path/to/workflow.yml@ref"'`), or scope the SHOULD to actions and keep `./` for reusable workflows until #732.

## GHA-UNIT-02 — claimed actionlint coverage is wrong
Problem: "actionlint flags wrong-typed ... `with:` keys". It does not check types.
Evidence: callee input `b: {type: boolean}`, caller `with: {b: "notabool"}`: no finding. It does flag unknown keys (`input "unknown" is not defined in ...`) and a missing `type` (`"type" is missing at "notype" input of workflow_call event`). Missing `description` is not flagged (the `description is required` message is for actions only).
Fix: drop "wrong-typed"; state actionlint catches unknown keys, missing required inputs and missing `type`, not value type or `description`.

## GHA-UNIT-05 — verification cannot go red
Problem: `grep -c 'value:'` over all action files gives a number with no pass/fail; it also counts `value:` in any file kind and any key.
Evidence: wrong file (output `o` without value) and right file both print per-file counts (`0`, `0`); no threshold or comparison is defined. Confirmed actionlint is silent on the missing `value` and on `value: ${{ steps.nope.outputs.x }}`.
Fix: ship a runnable check, e.g. `awk '/^outputs:/{o=1;next} /^[a-z]/{o=0} o&&/^  [A-Za-z_-]+:/{n=$1} o&&/^    value:/{n=""} o&&/^[a-z]/{}' ...` or a small python/yq script that fails when an `outputs.*` has no `value`.

## GHA-UNIT-15 — MUST on WORKDIR is too strong, check false-positives
Problem: the docs the rule cites make `USER` the hard limit; `WORKDIR` is advice, and a multi-stage build legitimately has `WORKDIR` in a builder stage. The grep also scans every `*Dockerfile*` in the repo, not only action images.
Evidence: right twin `FROM golang AS build / WORKDIR /src / ... / FROM alpine` prints `2:WORKDIR /src`.
Fix: MUST for `USER` only; WORKDIR SHOULD, and only in the final stage; restrict the grep to the Dockerfile named by `runs.image`.

## GHA-UNIT-16 — MUST that good exemplars break
Problem: MUST says every shared action is tested through a local reference. Two exemplar actions do not.
Evidence: `~/.cache/research-lang/exemplars/ci/gh-release-please-action/.github/workflows/` (`ci.yaml`, `release-please.yaml`) has no `uses: ./` or `$/`; it uses unit tests. `gh-harden-runner/.github/workflows/*.yml` has none either (only pinned remote `step-security/harden-runner@…` and docker images). The rule itself reports 19/24, i.e. 5 projects break it.
Fix: downgrade to SHOULD (MUST only for a unit whose interface is composite/workflow, where actionlint gains a static check), or word it "has at least one executed test of the unit; a local reference is the preferred way".

## GHA-UNIT-07 — wrong cross-reference
Problem: "Treat a raised callee permission as a breaking change (GHA-UNIT-20)". UNIT-20 is `publish-immutable-action`; the breaking-change rule is GHA-UNIT-21.
Evidence: lines 177-179 vs 426 and 441.
Fix: change to GHA-UNIT-21.

## Checked and could NOT refute (verification ran, or no verification command)
- GHA-UNIT-01: docker grep silent on non-docker, pathspec `'*action.yml'` matched nested paths (`a/b/action.yaml`).
- GHA-UNIT-03: `required:` grep hit; actionlint message `missing input "need" which is required by action "c"` confirmed; exemplars carry 0 to 1 `required: true`, support the MUST.
- GHA-UNIT-04, -08, -17, -19, -21, -22: reading heuristics, grep portable; `gh release verify` exists in gh 2.105.0. (-22: `v[0-9]` is a single-digit glob; fine for the below-1.0 case, misses `v10`.)
- GHA-UNIT-06: `${{...secrets.` grep went red on the planted composite, silent on the right twin; actionlint flags undeclared secret (`secret "undeclared" is not defined in ... reusable workflow`).
- GHA-UNIT-10: red on `using: node20`, silent on `using: 'node24' # ok` and quoted forms.
- GHA-UNIT-13: red on `deprecation-message`, silent on right; actionlint rejects the whole file (`could not parse action metadata ... unexpected key "deprecation-messag…`).
- GHA-UNIT-18: grep `^v[0-9]+$` portable and correct (matches `v1`, `v10`, not `v1.2.3`).
- GHA-UNIT-20: grep fine. 7 exemplars still use it, but the action is deprecated per the rule, so MUST stands.
- GHA-UNIT-09 grep part and zizmor `self-repository` (reported for `./` lines in 1.33.1) work; only the ignore claim is refuted above.

Not verified: network claims (roadmap #592 closed, actionlint #732 open, runner versions). Portability note: `xargs -r` is GNU/modern-BSD only, not POSIX.
