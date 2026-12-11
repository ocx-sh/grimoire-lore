---
title: Component and Pipeline Inputs
summary: The GL-INPUT rows for spec:inputs headers, typing, defaults, regex, options, interpolation functions, component context, posix_escape, and inputs versus CI/CD variables
---

# Component and Pipeline Inputs

Owns the `spec:inputs` header of a component or a `.gitlab-ci.yml`, and `$[[ inputs.* ]]` interpolation. An input is a typed, defaulted contract that is resolved when the pipeline is created, and it is never a security control. Template layout, job names and versioning are the GL-COMP rows. Self-test and release are the GL-CAT rows. How a consumer pins a component is GL-CAT-10 to GL-CAT-16. The lint gate is the GL-GATE rows.

Contents: [Dates and Versions](#dates-and-versions) · [Scope and Canary](#scope-and-canary) ·
[Types, Defaults and Descriptions](#types-defaults-and-descriptions) ·
[Validation and Injection](#validation-and-injection) · [Interpolation](#interpolation) ·
[Inputs Versus Variables](#inputs-versus-variables) · [Wrong and Right](#wrong-and-right) ·
[What Agents Get Wrong Here](#what-agents-get-wrong-here)

## Dates and Versions

Measured on a live GitLab CE 19.6.3 with Runner 19.6.2 (docker executor, Linux amd64) [GL-F48]. gitlab.com 19.7 was not measured. Every block below was run on a planted file and its clean twin on 2026-12-11 under GNU tools, mawk and busybox (grep, xargs, awk, sed and sh). The `gl_lint.py` run read the planted header. Re-check a row when GitLab ships a minor release, or after 6 months. Dated facts live in [references/facts.md](references/facts.md).

| Fact | Value (as of 2026-12) | Rows |
|---|---|---|
| `spec:inputs`; pipeline-level inputs | GA 17.0; 17.11 [GL-F01] | 01, 02 |
| `spec:inputs:rules`; `posix_escape`; `spec:component` | 18.7; 18.6; GA 18.7 [GL-F02] | 04, 06 |
| Interpolation functions | `default()` GA 19.7 (flag from 19.6); `split()` 19.2; array index GA 18.11; `options` on arrays 19.0 [GL-F03] | 06, 08 |
| Interpolation limits | at most 3 functions per block; block under 1 KB; at most 50 `options` per input [GL-F04] | 08 |
| Input limits | 500 per `spec:inputs` section; 20 inputs per pipeline run [GL-F05] | 02 |
| `component.*` in an input default | not interpolated, by design [GL-F07] | 06 |
| Regex rejecting the empty string | fixed in 18.1 (issue 477707, closed 2025-06-02) | 05 |
| RE2 lookahead and lookbehind | rejected at lint on CE 19.6.3 (`input: invalid regular expression`) | 05 |
| `== true` in a job `rules:if` | accepted and evaluated correctly on CE 19.6.3 | 07 |

No ID is retired in this file. GL-INPUT-01 to GL-INPUT-10 are all shipped.

## Scope and Canary

Run every block from the repository root. `CHECKS=.claude/skills/gitlab-ci-quality-reference/checks` (the rule's Gate section pins it). A file list that matches nothing prints nothing, which reads as a pass. Run these canaries first. Any output means the scope is empty.

```sh
git ls-files --cached --others --exclude-standard -- ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' | awk 'END { if (NR == 0) print "canary: no component templates listed" }'
git ls-files --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' | awk 'END { if (NR == 0) print "canary: no pipeline files listed" }'
```

## Types, Defaults and Descriptions

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GL-INPUT-01 | Declare `type: boolean`, `number` or `array` on every input that is not a string. Never give an untyped input a non-string default. Only four types exist: string, number, boolean and array. There is no `required`, `choice` or `int`. | An untyped `default: false` is rejected (`provided value is not a string`). An implicit string also hides intent: 59% of 1,260 inputs in an audit of public components are untyped. | See block GL-INPUT-01: no line carries `UNTYPED`, `BADTYPE` or `UNKNOWNKEY`. | MUST |
| GL-INPUT-02 | Give every input in a pipeline-level `spec:inputs` (the `.gitlab-ci.yml` header, GitLab 17.11 and later [GL-F01]) a `default`. In a component, leave out `default` only for an input with no safe value. Write `default: ''` to mean "no value". | Merge-request, branch and tag pipelines cannot supply inputs, so they fail to start when an input has no default. | See block GL-INPUT-01: no line carries `NODEFAULT`. | MUST |
| GL-INPUT-03 | Give every input a `description:`. | The description is the input's Catalog documentation and the single source for a generated README (GL-CAT-09). 11 files in the audit have inputs and no description. | See block GL-INPUT-01: no template line carries `NODESC`. | SHOULD |

```sh
# GL-INPUT-01: run once over components and pipeline files. UNTYPED, BADTYPE and UNKNOWNKEY are GL-INPUT-01. NODEFAULT is GL-INPUT-02. NODESC is GL-INPUT-03. VARDEFAULT is information, never a finding. Exit 2 with "did not run: FILE" means the file was not read
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' ':(glob)**/.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r python3 -I "$CHECKS"/gl_lint.py spec
```

## Validation and Injection

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GL-INPUT-04 | Never treat `posix_escape` as an injection control. Constrain every input that reaches `script:`, `before_script:` or `after_script:` with `type: number` or `boolean`, with `options`, or with an anchored `regex` over a closed character set. When free text must reach a shell, pass it as data through a job variable with `expand: false` and quote `"$VAR"` (a fallback that is an inference, not a measured control). | The docs say "Do not rely on `posix_escape` for security purposes with untrusted input values" [GL-F02]. Interpolation is textual, so whoever sets the input writes shell source. | See block GL-INPUT-04: each listed input has a non-string `type`, `options` or `regex` in its header. | MUST |
| GL-INPUT-05 | Write `regex:` without `/` delimiters, on `type: string` only, in RE2 syntax, anchored `^...$`. The default must match the pattern. Never use lookahead or lookbehind. An empty default is legal when the pattern matches the empty string. | A slash becomes a literal pattern character (measured: `v1.0 does not match required regex: /^v\d+\.\d+$/`). RE2 rejects `(?=` and `(?<=` at lint. A pattern such as `^(x)?$` is valid since GitLab 18.1 (as of 2026-12), so delete a workaround that cites issue 477707. | See block GL-INPUT-05. REGEXDEFAULT uses Python `re`, which approximates RE2 for anchored closed-set patterns. The CI Lint API is the proof (GL-GATE-09). | MUST |

```sh
# GL-INPUT-04: every input that reaches a shell (read each hit against its header), then every posix_escape use (same test)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' | xargs -0 -r grep -n -H -E -e '(script:|^[[:space:]]+-).*\$\[\[ *inputs\.' --
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' | xargs -0 -r grep -n -H -E -e '\| *posix_escape' --
# GL-INPUT-05: REGEXSLASH, REGEXANCHOR, REGEXTYPE and REGEXDEFAULT come from the GL-INPUT-01 run. Then lookahead and lookbehind in a regex line (prints nothing), then the stale workaround (prints nothing when the minimum GitLab is 18.1 or later)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' ':(glob)**/.gitlab-ci.yml' | xargs -0 -r grep -n -H -E -e '^[[:space:]]+regex:.*\(\?(=|!|<=|<!)' --
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.md' | xargs -0 -r grep -n -H -F -e '477707' --
```

## Interpolation

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GL-INPUT-06 | Never put `$[[ component.* ]]` or a `!reference` tag anywhere in the `spec` header. Resolve component context in the body: `$[[ inputs.x \| default(component.version) \| default(component.sha) ]]` on GitLab 19.7 and later (as of 2026-12, [GL-F03]), or body-only `$[[ component.sha ]]` before that. One `default(component.version)` is not enough, because `component.version` is empty for a SHA or branch pin (GL-COMP-08). Treat a `$VAR` default as literal text that only a body position that expands variables resolves. | Component context does not interpolate inside `spec:inputs:*:default` [GL-F07]. The server lints it as valid, and the literal text reaches the job. Inputs are interpolated before reference tags, so a `!reference` input becomes `#<Gitlab::Ci::Config::Yaml::Tags::Reference...>`. `$VAR` in `spec:inputs:rules:if` is `null`. | See block GL-INPUT-06: no `HEADERCTX` line, and `$[[` never appears in `merged_yaml` (GL-GATE-16). For each `VARDEFAULT` line, read the use site. | MUST |
| GL-INPUT-07 | Inside a job `rules:if`, quote an interpolated string input: `if: '"$[[ inputs.flag ]]" == "true"'`. Pick this idiom or the unquoted `$CI_DEFAULT_BRANCH`-style variable default for each input, and record the choice in `description`. A bare boolean `== true` is a style difference, not a defect. | `== $[[ inputs.branch ]]` with `main` renders `== main`, an invalid expression that fails pipeline creation. A bare `$[[ inputs.flag ]] == true` was accepted and evaluated correctly on CE 19.6.3 (as of 2026-12, [GL-F48]), and the docs show the literal form. | See block GL-INPUT-07. Each hit is a string input in an unquoted comparison (a defect), a boolean (a style hit), or an input whose default is a `$VARIABLE` reference. | SHOULD |
| GL-INPUT-08 | Use at most 3 functions per interpolation block [GL-F04]. Put `default(...)` first and `expand_vars` before `posix_escape`. Use `split` (19.2), `default()` (19.7) and array `options` (19.0) only when the minimum supported GitLab has them (as of 2026-12, [GL-F03]). | The docs make the order mandatory ("you must set `default` first"): otherwise `posix_escape` escapes the `$`. `truncate` errors on `null`. gitlab-ci-local treats every function as a no-op, so an offline preview cannot catch this. | See block GL-INPUT-08: both greps print nothing. | SHOULD |

```sh
# GL-INPUT-06: HEADERCTX comes from the GL-INPUT-01 run. Server leg: the static CI Lint call fails the gate when merged_yaml holds the literal (GL-GATE-16)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.sh' ':(glob)**/.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r grep -n -H -F -e '$[[' --
# GL-INPUT-07: unquoted interpolations in an if: line. Read each hit
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' | xargs -0 -r grep -n -H -E -e 'if:.*[^"]\$\[\[ *inputs\.' --
# GL-INPUT-08: wrong function order (prints nothing), then more than 3 functions in one block (prints nothing)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' | xargs -0 -r grep -n -H -E -e '\$\[\[[^]]*\| *(posix_escape|truncate|split)[^]]*\| *(expand_vars|default)' --
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' | xargs -0 -r grep -n -H -E -e '\$\[\[([^]|]*\|){4}' --
```

## Inputs Versus Variables

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GL-INPUT-09 | Use inputs for values that shape configuration at creation time (image tag, job name, stage, rules, flags). Use CI/CD variables for values a job reads at run time, or that an admin overrides in project settings. Never expect a project or group variable to change an input. Never put a secret value in an input: a token input carries a variable reference (`default: $CI_JOB_TOKEN`, literal text that the shell expands at run time). | "Inputs are not CI/CD variables and take no part in this order of precedence". A missing required input is a pipeline error, while a missing variable is a silent empty string. Masking applies to variables, not to input text interpolated into a script. | Reading heuristic: see block GL-INPUT-09. For each hit, the `default` is `''` or a `$VARIABLE` reference, and the README says "pass a variable name or reference". | SHOULD |
| GL-INPUT-10 | Name inputs in `snake_case`. A library that already uses hyphens keeps its convention, because renaming an input is MAJOR (GL-COMP-09). | Official components use underscores in 754 of 897 input names and hyphens in 0, and the development guide says "underscores `_` for composite names". The components page example and to-be-continuous (348 of 363) use hyphens, so the docs contradict each other. | See block GL-INPUT-10: prints nothing in a snake_case repository. | CONSIDER |

```sh
# GL-INPUT-09: inputs named like a secret. Reading heuristic: open each hit and read its default
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' | xargs -0 -r grep -n -H -E -e '^    [a-z0-9_-]*(token|password|passwd|secret|api_key)[a-z0-9_-]*:' --
# GL-INPUT-10: hyphenated input names inside the spec header (the header ends at the first ---)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' | xargs -0 -r awk 'FNR == 1 { h = 1 } /^---[[:space:]]*$/ { h = 0 } h && /^    [a-z0-9]+-[a-z0-9_-]*:/ { print FILENAME ":" FNR ": " $0 }'
```

## Wrong and Right

```yaml
# GL-INPUT-01: an untyped non-string default is rejected
spec:
  inputs:
    flag:
      default: false          # wrong
    verbose:
      type: boolean           # right
      default: false
```

```yaml
# GL-INPUT-05: no slashes, RE2 syntax, anchored, default matches
    tag:
      regex: /^v\d+$/         # wrong: slashes are literal, \d is a Perl habit
    tag:
      regex: ^v[0-9]+$        # right
      default: v1
```

```yaml
# GL-INPUT-06: spec is a static zone. Resolve component context in the body
spec:
  inputs:
    ref:
      default: $[[ component.version ]]        # wrong: the literal reaches the job
---
image: x:$[[ inputs.ref | default(component.version) | default(component.sha) ]]   # right, GitLab 19.7 and later
```

```yaml
# GL-INPUT-07: quote a string input. A bare boolean literal is style only
    - if: $CI_COMMIT_BRANCH == $[[ inputs.branch ]]       # wrong: renders == main
    - if: '"$[[ inputs.branch ]]" == "main"'              # right
    - if: '"$[[ inputs.flag ]]" == "true"'                # right, one idiom per input
```

## What Agents Get Wrong Here

1. **A wrong evaluation-time model.** `$[[ component.version ]]` in a default, `!reference` as an input value, a `$VAR` default expected to expand, `posix_escape` as the injection fix, an array input spliced into `script` (it renders `["a","b"]`), `posix_escape | expand_vars` in the wrong order, `image: x:$[[ component.version ]]` with no SHA fallback. Checks: `HEADERCTX` and `VARDEFAULT`, the GL-INPUT-04 and GL-INPUT-08 greps, and a preview line that holds `["` (GL-INPUT-04, 06, 08).
2. **GitHub Actions syntax.** `${{ inputs.x }}`, `required: true`, `type: choice`. Checks: `UNKNOWNKEY` and `BADTYPE`, and a grep for `\$\{\{` in templates, which is allowed only inside a deliberate `run:` job (GL-INPUT-01).
3. **Stale-era workarounds.** The "regex rejects the empty string" workaround from before 18.1, and a commented-out `regex:` on a stale FIXME. Check: the issue 477707 grep (GL-INPUT-05).
4. **A tool run read as proof.** A green check-jsonschema run on a component body, "fixing" its false positive on `rules: $[[ inputs.rules ]]` by quoting it, and trusting gitlab-ci-local on `posix_escape`, `default()` or `split()`. Route to GL-GATE-03 and run the CI Lint API (GL-GATE-09).
5. **An input as a secret channel.** A token value as a default, and a project variable expected to override an input. Check: the GL-INPUT-09 grep.
