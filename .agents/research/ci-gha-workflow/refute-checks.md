# Refute pass: verification lens, ci-gha-workflow.md (GHA-FLOW)

Scratch: `scratch/refute-checks/{t,r,z}` (planted wrong repo `t`, right twin `r`, linter probe `z`). actionlint (PATH) and zizmor 1.33.1 (`~/.cache/research-lang/ci-tools/zizmor/bin/zizmor`) were run. Exemplars: `~/.cache/research-lang/exemplars/ci/gh-*`.

## GHA-FLOW-24: version-float grep false-positives on valid patch versions
- Problem: regex `[0-9]+\.[0-9]*0([^0-9]|$)` also matches `1.21.0`, `20.10.0`, `3.12.0`. These are plain strings, not floats. The rule's "prints nothing" check goes red on a RIGHT file. It flags the most common correct form.
- Evidence: right twin `r/.github/workflows/ok.yml` with `go-version: 1.21.0` and `node-version: 20.10.0`. The command printed `22: go-version: 1.21.0` and `25: node-version: 20.10.0`. Exemplar `gh-setup-uv/.../test.yml:350: python-version: 3.13.1t` is the same class.
- Also misses matrix keys not named `*-version` (`python: [3.9, 3.10]`).
- Fix: anchor to exactly two components: `(python|node|go|java|dotnet|ruby|rust)-version: *\[?[^'"#]*[ [,]([0-9]+\.[0-9]*0)( *[],#]| *$)` or simply `-version: *[0-9]+\.[0-9]*0 *(#.*)?$`. Add a second grep for flow lists `\[[^]]*[ [,][0-9]+\.[0-9]*0[],]`. Or make the YAML 1.2 loader check the primary check (parse, assert str).

## GHA-FLOW-17: verification false-positives on an input named `wait`/`parallel`/`cancel`
- Problem: `^ +(background|wait|wait-all|cancel|parallel):` matches any key at any depth, including `inputs.wait`. A legitimate composite action with an input named `wait` goes red.
- Evidence: right twin `r/action.yml` (`inputs:\n  wait:` plus normal `runs: using: composite` steps). Command printed `3:  wait:`.
- Fix: grep only step-level keys: `^ +- +(background|wait|wait-all|cancel|parallel):|^ {6}(background|wait|wait-all|cancel|parallel):` or use `yq '.runs.steps[] | keys'` filtered. State "step key, not input key".

## GHA-FLOW-04: verification does not check `branches`
- Problem: the rule forbids `paths`, `paths-ignore` and `branches` filters on `pull_request`/`merge_group`. The command only greps `^ +paths(-ignore)?:`. A required workflow with `pull_request: branches: [main]` passes the check.
- Evidence: wrong file `t/.github/workflows/w_nojson.yml` has `branches: [main]` under `pull_request`. The command as written listed it only because it also carried `paths:`. A branches-only file is not listed (second grep, which I added, found line 5). Rule text has no command for it.
- Fix: add `grep -n -E '^ +branches(-ignore)?:'` and read the hits under `pull_request`. Also state `tags` is irrelevant.

## GHA-FLOW-02: gate-name check misses real gate names and does not detect duplicates
- Problem: `grep -h -E '^  [A-Za-z0-9_-]*gate:'` finds only names ending in `gate:`. The exemplar gate is `all-tests-passed`. The ruleset's own Applied section cites `ci-ok`, which the grep also misses. `-h` with no `sort | uniq -d` leaves "prints no name twice" to the reader.
- Evidence: `gh-setup-uv/.github/workflows/test.yml:1128:  all-tests-passed:` does not match the pattern (`grep -nE '^  [A-Za-z0-9_-]*gate:'` returns only `release-gate` at release.yml:51). No duplicate detection in the pipeline.
- Fix: `... | grep -h -E '^  [A-Za-z0-9_-]+:' ` is too broad, so identify gates by their `if: always()` line. Use `grep -h -B3 -E '^    if: *(\$\{\{ *)?always\(\)' ... | grep -E '^  [A-Za-z0-9_-]+:' | sort | uniq -d`. Or name the gate by convention (`gate`) and grep `^  gate:`.

## GHA-FLOW-01: "no gate" grep mislabels real gates
- Problem: `grep -L 'toJSON\(needs\)'` lists any workflow whose gate uses `contains(needs.*.result, 'failure')` as gate-less. The ruleset's own accepted exemplar form (setup-uv `all-tests-passed`) is such a gate.
- Evidence: `gh-setup-uv/.github/workflows/test.yml:1177-1184`: `if: always()` and `contains(needs.*.result, 'failure') || contains(needs.*.result, 'cancelled')`; `grep -c 'toJSON(needs)'` on it gives 0, so the file is reported as "no gate".
- Fix: key on the gate's `if: always()` + `needs:` rather than the body: `grep -L -E 'needs\.\*\.result|toJSON\(needs\)|alls-green'`.

## GHA-FLOW-18: MUST is over-broad for step outputs known to be empty-or-`true`
- Problem: "Never use a string-valued reference as a bare condition ... step and job outputs". The exemplar release-please workflow does exactly that, and the action documents it. `release_created` is empty or `'true'`, so the bare form is correct. Only a producer that can emit `'false'` makes it a bug.
- Evidence: `~/.cache/research-lang/exemplars/ci/gh-release-please-action/.github/workflows/release-please.yaml:55: if: ${{ steps.release.outputs.release_created }}`. The rule's own grep hits it.
- Fix: keep MUST for outputs that can hold `'false'`/`'0'`; for others say "compare explicitly unless the producer documents empty-or-true". Or keep MUST, add this exception text. Verification hit list then reads "each hit needs a producer that never emits 'false'".

## GHA-FLOW-12: MUST contradicted by 4 of 5 exemplars
- Problem: "every job that has runs-on: an explicit timeout-minutes" is MUST. Real good projects break it wholesale. (The count check itself works: it printed equal/unequal counts per file on `t` and `r`.)
- Evidence (`grep -cE '^    runs-on:'` / `^    timeout-minutes:` over each exemplar's workflows): gh-checkout 12 vs 0, gh-harden-runner 14 vs 0, gh-publish-immutable-action 6 vs 0, gh-setup-uv 55 vs 0, gh-install-action 3 vs 3. Only 1 of 5 complies.
- Fix: split. MUST for release, publish, deploy, self-hosted and anything holding secrets/write tokens. SHOULD for CI/test jobs. Also note the `grep -c` check prints bare numbers for a single file and `file:N` for several; say "compare per file".

## Weak verification, not strictly refuted (noted)
- GHA-FLOW-16: `runs-on: *[a-z]+-latest` misses `runs-on: [ubuntu-latest]`, `runs-on: ${{ matrix.os }}` with `os: [ubuntu-latest]`, and list items. Fix: also grep `-E '(ubuntu|windows|macos)-latest'` without the `runs-on:` prefix.
- GHA-FLOW-19: grep does not catch `if: |` with `${{ }}`; actionlint does (`[if-cond]`, confirmed). Fine as written because the rule pairs both.
- GHA-FLOW-23: grep `^ *- +[*!\[]` also hits legal `- *alias` list items (allowed by GHA-FLOW-25) and flow-list items. Read hits.
- GHA-FLOW-01 canonical gate uses `runs-on: ubuntu-26.04`; actionlint 1.7.12 reports `label "ubuntu-26.04" is unknown`. Already covered by GHA-FLOW-27, but a copy of the canonical body fails the repo's own lint gate until the `actionlint.yaml` label entry exists. Add that note to rule 01.

## Checked, NOT refuted (verification goes red on wrong, quiet on right, portable)
GHA-FLOW-05, 06, 07, 08, 09, 10, 11, 13, 14, 15, 20, 21 (zizmor: `unsound-contains` error and `unsound-ternary` confirmed; grep fallback confirmed), 22 (actionlint `[expression]` on `steps.s.output.paths` confirmed, grep confirmed), 25 (actionlint merge-key finding and grep confirmed), 26, 27, 03.
Also confirmed: `if: !cancelled()` rejected by actionlint (rule 19); unquoted `- **/*.md` gives `could not parse as YAML` (rule 23); gate jq body exits 0 for success/skipped, 1 for cancelled/failure (rule 01).
All commands use only `git ls-files -z`, `xargs -0 -r`, `grep -E/-L/-l/-n/-c/-h/-A/-v`, `tr`; no `-r`, `-P`, `--include`, `rg`. `xargs -r` is accepted by macOS/BSD xargs.

Could not verify: rules 03, 07, 09 (reading heuristics and `gh api` against live rulesets, not run); GHA-FLOW-13, 15 are pure reading heuristics (no command to test). Rule 12 exemplar counts are the only evidence for the MUST downgrade; no exemplar was found violating 06, 09, 11, 19, 21, 22, 25.
