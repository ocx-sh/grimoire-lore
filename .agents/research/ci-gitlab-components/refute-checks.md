# Refute (verification lens): ci-gitlab-components.md

Scratch: `ci-gitlab-components/scratch/refute-checks/` (`w/` wrong repo, `r/` right repo, `t/` lint fixtures, `lint.py` extracted verbatim from the ruleset, run with PYTHONPATH=~/.cache/research-lang/ci-tools/py, PyYAML 6.0.4).

## GL-COMP-03: verify goes red on a RIGHT single-component repo
Problem: `grep -nE '^[A-Za-z0-9_-]+:' | grep -vE ':[0-9]+:(spec|include):'` assumes grep prints a filename. With one template file, `xargs -0 grep -n` prints `1:spec:` and the filter (leading `:`) misses it.
Evidence: `r/` (one valid `templates/greet.yml`) printed `1:spec:`. Same command on 2 files filters correctly.
Fix: add `-H` (or a trailing `/dev/null` arg): `tpl | xargs -0 -r grep -nH -E '^[A-Za-z0-9_-]+:' | grep -vE ':[0-9]+:(spec|include):'`. Same for any other single-file `grep -n | grep -v` chain.

## GL-COMP-08: verify contradicts GL-INPUT-06's own recommended form
Problem: GL-INPUT-06 tells to write `$[[ inputs.x | default(component.version) ]]`. GL-COMP-08 verify `grep component\.version | grep -v 'default(component\.sha)'` flags exactly that line.
Evidence: `r/templates/second.yml:27:  image: alpine:$[[ inputs.v | default(component.version) ]]` was printed (right file, red).
Fix: scope COMP-08 verify to image-tag / name positions, or allow `inputs\.[a-z_]+ *\| *default\(component\.version\)` when the default is only a display value. State which form is legal in INPUT-06.

## GL-CAT-12: verify misses the shorthand remote include
Problem: the `^[[:space:]]*-?[[:space:]]*remote:` count only sees the `remote:` key. `include: 'https://...'` and list items `- 'https://...'` / `- https://...` are remote includes with no `remote:` key.
Evidence: `w/other.gitlab-ci.yml` (`include: 'https://example.com/ci.yml'`) and `w/b.gitlab-ci.yml` (two URL list items) both counted `0`, so the sum is 0 and the rule passes.
Fix: also grep `^[[:space:]]*(-[[:space:]]+|include:[[:space:]]+)["']?https?://` and count those with the `remote:` hits.

## GL-CAT-01: verify goes red on a RIGHT quoted include
Problem: the `-o` regex requires `component:[[:space:]]*\$CI_SERVER_FQDN` with no quote, and `${CI_SERVER_FQDN}` braces.
Evidence: `component: "$CI_SERVER_FQDN/$CI_PROJECT_PATH/greet@$CI_COMMIT_SHA"` and the `${...}` form each counted 0 (expected 1); plain form counted 3 of 3.
Fix: allow `["']?` after `component:[[:space:]]*` and `\$\{?CI_SERVER_FQDN\}?` etc., or normalise with `tr -d "\"'{}"` before counting.

## GL-COMP-01: MUST on `LICENSE.md` is broken by 4 of 5 exemplars
Problem: the file list requires `LICENSE.md`; verify `git ls-files README.md LICENSE.md .gitlab-ci.yml | wc -l` must print 3. GitLab does not require that file name (the catalog requires README.md and a project description).
Evidence (exemplars, `git ls-files README.md LICENSE.md .gitlab-ci.yml | wc -l`): gl-c-markdownlint 2 (has `LICENSE`), gl-c-opentofu 2 (`LICENSE`), gl-c-secret-detection 2 (`LICENSE`), gl-tbc-python 2 (`LICENSE`), gl-c-ruby 3 (`LICENSE.md`). The official docs layout shows `LICENSE.md` as an example only (design doc line 64: "Also expected").
Fix: demote the license part to SHOULD and accept `LICENSE*`: `git ls-files 'LICENSE*' | grep -c .` is at least 1; keep README.md and `.gitlab-ci.yml` as the MUST count (2).

## GL-INPUT-05: verify checks only the slash, not "anchored", "string only" or "default matches"
Problem: the rule is MUST on `^...$`, `type: string` and default-matches-pattern. `gl-spec-lint.py` has only REGEXSLASH.
Evidence: `t/i.yml` (`regex: abc`, `default: zzz`, unanchored, default does not match) gave no regex finding and `rc=0`.
Fix: add to the linter: `if 'regex' in v: if not str(v['regex']).startswith('^') or not str(v['regex']).endswith('$'): out('REGEXANCHOR')`; `if 'default' in v and isinstance(d,str) and not re.search(v['regex'], d): out('REGEXDEFAULT')`; `type` other than string with `regex`: `out('REGEXTYPE')`. (Python `re` is close enough to RE2 for the default check; say so.)

## GL-COMP-07: verify goes red on a RIGHT block-style default
Problem: the second grep needs the flow form `default: [{when: on_success}]`. The equivalent block list is valid YAML.
Evidence: `t/g.yml` (`default:\n  - when: on_success`, `rules: $[[ inputs.rules ]]`) was listed by the `-L` stage as a violation.
Fix: parse with PyYAML in the shared linter (`v.get('default') == [{'when':'on_success'}]` for any input referenced by `rules: $[[ inputs.rules ]]`) instead of grepping one spelling.

## GL-CAT-11: "branch" is verified only for `main` and `master`
Problem: the MUST says "a branch", the verify lists `~latest`, `@1`, `@1.2`, `main`, `master`.
Evidence: `component: $CI_SERVER_FQDN/acme/x/y@develop` in `w/.gitlab-ci.yml` is not printed by the GL-CAT-11 command (printed only `@~latest` and `@1`). GL-CAT-10 catches it for third-party components only; owned components on the allowlist (exact tag allowed) escape both.
Fix: invert it: every `component:` ref must be 40-hex, `\$CI_COMMIT_SHA`, or a full `[0-9]+\.[0-9]+\.[0-9]+(-[A-Za-z0-9.]+)?`; print anything else.

## Notes, not refutations (evidence is weaker)
- GL-COMP-02 (MUST, `variables:`): gl-tbc-python, the largest component library, has a column-0 `variables:` in 3 of 5 templates (`templates/gitlab-ci-python-pypi.yml:14`, `-gcp.yml:17`, `-aws-codeartifact.yml:25`) and unprefixed hidden jobs (`.python-base`, `gl-c-ruby/templates/base.yml:6 .ruby-base`). GL docs back the ban, so it stays MUST. The claim "documented grey area" in the design doc (line 316) is not carried into the ruleset: consider naming namespaced global `variables:` as a known exemption, or the 3 MUST greps (COMP-02, COMP-03 x2) print hits on every real tbc repo.
- GL-CAT-04: verify `release:` count `1` prints `0` on gl-tbc-python (publishes through an included template); acceptable only if the rule says "in the repo that owns the release job".
- GL-CAT-03 count compare mismatches on flow-style `trigger: {project: x, strategy: mirror}` (1 vs 0). Untested on a live repo, low risk.

## Checked and could NOT refute (verification ran red on wrong, green on right)
GL-INPUT-01, GL-INPUT-02 (lint), GL-INPUT-03, GL-INPUT-04 (listing only, human step), GL-INPUT-06 (HEADERCTX flags `$[[ component.version ]]` and `!reference`), GL-INPUT-07 (flags `== true` and `== $[[ inputs.branch ]]`, passes quoted form), GL-INPUT-08 (flags `posix_escape | expand_vars` and 4 pipes, passes `expand_vars | posix_escape`), GL-INPUT-09, GL-INPUT-10, GL-COMP-02, GL-COMP-04, GL-COMP-05 (verify; exemplar hits are README-only, already noted in the ruleset), GL-COMP-06, GL-CAT-02, GL-CAT-03 (basic), GL-CAT-04 (basic), GL-CAT-05 (flags `cli:latest`, passes `cli:v1.138.0`), GL-CAT-06, GL-CAT-07, GL-CAT-10 (all 5 non-SHA lines flagged; `*.gitlab-ci.yml` pathspec does match root `.gitlab-ci.yml`), GL-CAT-13 (flags `ref: main`), spec:include awk in GL-COMP-01, GL-COMP-01 template.yml-dir check, GL-COMP-01 size check.
Not run (procedural or need a live host): GL-COMP-09, GL-COMP-10, GL-CAT-08, GL-CAT-09, GL-CAT-14, GL-CAT-15, GL-CAT-16.
