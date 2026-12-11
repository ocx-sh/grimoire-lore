# Refute pass: verification lens, ci-testing.md

Scratch: `scratch/refute-checks/` (`t.sh` re-runs every planted case; GNU grep 3.11, git 2.43, actionlint 1.7.12, zizmor 1.33.1 and yamllint 1.38.0 and check-jsonschema 0.40.0 from `~/.cache/research-lang/ci-tools/`).
Exemplar repos: `~/.cache/research-lang/exemplars/ci/` does not exist. The "exemplar violates a MUST" test could not be run.

## GHA-GATE-02: Verify goes green on the commonest unpinned installs
- Problem: regex `(actionlint|zizmor)[^[:space:]]*(@|==|:)(latest|main)` misses the official download script from `main`, bare `pip install zizmor` and `uvx zizmor`.
- Evidence: planted file lines `bash <(curl -s https://raw.githubusercontent.com/rhysd/actionlint/main/scripts/download-actionlint.bash)`, `pip install zizmor`, `uvx zizmor .` all print nothing. Only `actionlint@latest` and `zizmor:latest` hit.
- Fix: add `actionlint/main/`, `/main/scripts/download-actionlint` and a second grep: `(pip|pipx|uvx?|cargo) +(install +|run +)?zizmor( |$)` (no `==`). Keep the reading heuristic.

## GHA-GATE-05: Verify misses the common recursive-grep spellings
- Problem: `grep -r[a-zA-Z]*` needs `r` first. `grep -nr`, `grep -ir`, `grep -R` and `actionlint $(ls .github/workflows/*/*.yml)` all pass. Also `find ... -maxdepth 1` is a hit on a correct form (rule admits it).
- Evidence: `s.sh` with those lines: only `actionlint .github/actions/x/action.yml` and the `find -maxdepth 1` line printed.
- Fix: `grep -[a-zA-Z]*[rR]` for the recursive form (`grep -E -- '(find|grep +-[a-zA-Z]*[rR][a-zA-Z]*)[^|;]*\.github/workflows'`).

## GHA-GATE-09: Verify misses a marker skip that is not `grep -L`
- Problem: only `grep -[..]L..` and `*_ignore` are matched. The common skip is `head -1 f | grep -q 'Code generated'; continue`, or `grep -l 'DO NOT EDIT' ... | xargs rm`. Both print nothing. The `grep -L` hit is the opposite of what the regex author likely meant (lists files lacking a marker) and a legitimate include.
- Evidence: planted `s.sh` with 4 skip forms: only the `grep -L` line and `zizmor_ignore=1` hit.
- Fix: match the marker string itself near a skip verb: `grep -n -E '(Generated|DO NOT EDIT|generated)' <gate script>` plus `continue|exclude|rm`, and keep reading heuristic. State plainly it is a heuristic.

## GL-GATE-01: Verify cannot go red unless all three tools are missing
- Problem: `grep -l -E 'yamllint|check-jsonschema|gitlab-ci-local'` lists any file with any one tool. "finds all three" is not machine-checkable.
- Evidence: `.gitlab-ci.yml` containing only `yamllint -s .` prints `.gitlab-ci.yml` (looks green).
- Fix: three greps, one per tool, each must be non-empty: `for t in yamllint check-jsonschema gitlab-ci-local; do git ls-files -z ... | xargs -0 -r grep -l -e "$t" | grep -q . || echo "missing $t"; done`.

## GL-GATE-02: Verify is red on a correctly pinned repo
- Problem: the pipe lists every line that mentions a tool and lacks `==x.y.z`/`@x.y.z`, so invocation lines (`yamllint -s .`) print. "lists no install line" needs a human to filter.
- Evidence: right file with `pip install yamllint==1.38.0 check-jsonschema==0.40.0`, `npm i -g gitlab-ci-local@4.78.0`, then invocations: output was 3 lines (`yamllint -s .`, `check-jsonschema --builtin-schema ...`, `gitlab-ci-local --preview`).
- Fix: restrict to install verbs: `grep -n -E '(pip3?|pipx|uv|uvx|npm|npx)[^|;]*(yamllint|check-jsonschema|gitlab-ci-local)' | grep -v -E '(==|@)[0-9]+\.[0-9]+\.[0-9]+'`.

## GL-GATE-06: Verify trigger matches every GitHub workflow
- Problem: `grep -l -E '^[[:space:]]+run:'` over `*.yml` matches GitHub `run:` step keys (`        run: echo`), so any repo with a GitHub workflow "has a `run:` job" and the rule would demand a `SKIP gitlab-ci-local` line.
- Evidence: repo with `.github/workflows/ci.yml` (step `run: echo`) and a GitLab job with `script:` only: the grep printed `.github/workflows/ci.yml`.
- Fix: scope to GitLab files: `git ls-files -z '.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r grep -l -E '^  run:'` (a job's `run:` is at job indent, a step list `- run:` is not).

## GHA-GATE-08: Verify recognises only the literal `test -n` spelling
- Problem: regex `test -n "?\$\{?GH_TOKEN` rejects the equally valid `[ -n "$GH_TOKEN" ]`, `[[ -n ... ]]`, `: "${GH_TOKEN:?}"`. A correct gate shows only 2 of 3 checks.
- Evidence: planted `[ -n "$GH_TOKEN" ] || exit 1` plus a `failed to validate` check: only the `failed to validate` line printed.
- Fix: `-n "?\$\{?GH_TOKEN|GH_TOKEN:\?` alternation.

## GHA-GATE-01 and GHA-GATE-08: `grep -lZ` is GNU-only
- Problem: `-Z` means `--null` only in GNU grep. BSD/macOS grep treats `-Z` as decompress. Task says non-portable options are a refutation.
- Evidence: `grep -Z` is the GNU spelling of `--null`; both commands use `-lZ` in a `| xargs -0` pipe.
- Fix: `grep -l --null` (understood by GNU and BSD), or `xargs -0 -r grep -l ... ` with `-print0` free form.

## GHA-GATE-10: pathspec `'*action.yml'` also matches `z-action.yml`
- Problem: the glob is not anchored on a path component, so any `*-action.yml` file (e.g. a workflow) is audited as action metadata. Over-match only.
- Evidence: `sub/z-action.yml` containing `::set-output` printed as a hit.
- Fix: `'action.yml' 'action.yaml' ':(glob)**/action.yml' ':(glob)**/action.yaml'`.

## GL-GATE-12: wrong scope for `--ignore-predefined-vars`
- Problem: rule says to use it "where a predefined variable is overridden". Help text: "predefined pipeline variables for which warnings should be suppressed". It only silences a warning.
- Evidence: `gitlab-ci-local --help | grep ignore-predefined-vars` -> `Comma-seperated list of predefined pipeline variables for which warnings should be suppressed`.
- Fix: word it as "to silence the override warning".

## Checked and could NOT refute (ran the verification, went red on wrong, quiet on right)
GHA-GATE-01 (logic; see portability item above), GHA-GATE-03 (catch-all regex hit on `'.*'`, `".+"`, `.*`; `-verbose` prints `Filtered 1 error(s)` with a correct ignore; ignore regex and `labels` work), GHA-GATE-04 (empty on wrong, hit on right), GHA-GATE-06 (zizmor 1.33.1 accepts `--persona=pedantic --min-severity=low --format=plain`, the config grep shows `disable` under rule names, offline WARN text is `zizmor is running in offline mode by default`, rc 14 with findings), GHA-GATE-10 (hits `using: 'node20'`, `node16`, `::set-output`; `node24` quiet), GHA-GATE-11, GHA-GATE-14 (act not installable here; command-line check is a heuristic), GL-GATE-03 (check-jsonschema accepts the flags, fails a two-document template with `---` as stated), GL-GATE-04 (flag `--validate-dependency-chain` exists, help confirms `--list` is a diagnostic), GL-GATE-05, GL-GATE-07 (`--skip-input-validation` exists), GL-GATE-08 (pathspec `':(glob).gitlab/ci/**/*.yml'` hits root and deep files; no `kics` false hit on `tickets`), GL-GATE-09, GL-GATE-10. Also checked: the yamllint config of GL-GATE-01 flags duplicate keys, `0755` and `yes`, and passes the quoted twin; the check-jsonschema flags pass a valid file and fail a typo key.

## Could not verify
- Every MUST against exemplar repos (directory missing).
- GHA-GATE-02 sha256 value and release dates (network facts, not a Verify).
- GHA-GATE-13, GL-GATE-11, GHA-GATE-12 (reading heuristics or `gh api`, not run; no token).
- GL-GATE-12 claims (naming a job runs `when: never`), GL-GATE-09 `glab` (no token), act claims (act not installed).
- GHA-GATE-05 rationale about config resolved at git root (not re-measured).
- GHA-GATE-07 (not read in the visible output window; the file text for it was truncated in my view).
