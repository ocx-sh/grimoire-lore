---
title: GitHub Actions expression coercion, unsound conditions and YAML traps
topic: ci-gha-workflow / gha-expressions-yaml
agent: gha-expressions-yaml (deep-dive researcher, ci-gha-workflow, wave 1)
model: sonnet
date_researched: 2026-12-11
sources_count: 19
scope: |
  Covers expression typing and truthiness, `if:` semantics, context availability per key, status
  functions, filter-glob quoting, YAML 1.2 / anchor behaviour, and which of these actionlint 1.7.12
  and zizmor 1.33.1 catch (planted twin fixtures, all run locally).
  Not covered: injection via untrusted inputs (gha-untrusted-input), shell inside `run:`
  (rules/shell-quality.md), trigger semantics beyond the filter cheat sheet.
---

# GitHub Actions expression coercion, unsound conditions and YAML traps

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [The rules of the evaluator](#1-the-rules-of-the-evaluator)
   2. [`if:` unsound forms](#2-if-unsound-forms)
   3. [Truthiness and string coercion](#3-truthiness-and-string-coercion)
   4. [Context availability per key](#4-context-availability-per-key)
   5. [Status functions, `needs`, `outcome` versus `conclusion`](#5-status-functions-needs-outcome-versus-conclusion)
   6. [Pseudo-ternary and `case()`](#6-pseudo-ternary-and-case)
   7. [YAML traps: `on`, floats, colons, scalars](#7-yaml-traps-on-floats-colons-scalars)
   8. [Filter globs](#8-filter-globs)
   9. [Anchors and merge keys](#9-anchors-and-merge-keys)
   10. [Experiment: trap by linter table](#10-experiment-trap-by-linter-table)
   11. [Fleet evidence](#11-fleet-evidence)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Expression `==` is loose and case-insensitive: mismatched types coerce to numbers, strings compare ignoring case ([expressions](https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/expressions.md)). Compare strings to string literals, booleans to booleans.
- Output, `env`, `github.event.inputs.*` and composite-input values are always strings; the string `'false'` is truthy. Never use one as a bare condition; write `== 'true'`. Neither linter catches this (measured, fixture t03).
- `github.event.inputs.dry == false` is never true (string `'false'` becomes NaN, `false` becomes 0). `inputs.dry == 'false'` on a boolean input is never true either. Use `${{ !inputs.dry }}` or `inputs.dry == false` on the typed `inputs` context. No linter flags either (t18).
- `if: |` with `${{ ... }}` inside is always true because the trailing newline sits outside the expression. Bare-expression `if: |` is fine. actionlint `if-cond` and zizmor `unsound-condition` both catch it.
- Any `if:` without a status function gets an implicit `success()`. `if: needs.a.result == 'failure'` therefore never runs. Add `!cancelled() &&` (or `failure() &&`). No linter catches it (t17).
- `contains('a,b', x)` is a substring test. Pass an array: `contains(fromJSON('["a","b"]'), x)`. zizmor `unsound-contains` catches it at error severity; actionlint does not.
- `cond && '' || other` is not a ternary. GitHub added `case(cond, a, b)` on 2026-01-29 (github.com only per the docs source); zizmor `unsound-ternary` catches the falsy-literal form.
- `secrets` in `if:` and `env` in job-level `if:` are context-availability errors. actionlint catches them, zizmor does not; run actionlint on every workflow.
- `hashFiles` is legal only in step keys. `matrix` is not legal in job `if:`; `runs-on` is not legal on a `uses:` job. actionlint catches all three.
- `steps.x.outcome` is pre-`continue-on-error`, `conclusion` post. Using `conclusion == 'failure'` on a `continue-on-error` step never fires. No linter catches it (t10).
- YAML anchors and aliases are accepted since 2025-09-18; merge keys `<<:` are not (actionlint and act both reject; GitHub staff confirm). Stance: anchors allowed for `env`, steps and `paths` lists, never `<<:`, and never in generated workflows.
- Quote any filter pattern starting `*`, `[` or `!`, and any flow-sequence pattern containing `[`. Unquoted forms are parse errors; actionlint reports them, zizmor aborts with "no inputs collected".
- Quote numeric-looking versions (`'3.10'`, `'22.10'`). YAML turns `3.10` into 3.1. No linter catches it (t12).
- Plain scalars containing `: ` in `run:` / `name:` break the parse. actionlint catches it; quote or use `|`.
- Prefer `${{ !cancelled() }}` over `always()`; the docs say so. Fleet is 2:1 the other way.
- zizmor does not report parse or schema failures as findings; a multi-file run only warns. Gate with actionlint first, zizmor second.

## Findings

Tools and versions used: actionlint 1.7.12 (`~/.local/bin/actionlint`), zizmor 1.33.1 (`--offline --format plain`, personas `regular`, `--pedantic`, `--persona auditor`), act v0.2.99 (`-n` dry run), PyYAML 6.0.4, yamllint 1.38.0. Fixtures: `.agents/research/ci-gha-workflow/scratch/gha-expressions-yaml/fx/`, raw output: `.../out/`, fetched docs: `.../src/`.

### 1. The rules of the evaluator

From the expressions reference ([source markdown](https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/expressions.md), rendered at [docs.github.com](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions)):

- Falsy in a conditional: "`false`, `0`, `-0`, `""`, `''`, `null`". Everything else is truthy, including the strings `'false'` and `'0'`.
- "If the types do not match, GitHub coerces the type to a number." Boolean `true` becomes 1, `false` 0, null 0, string "Parsed from any legal JSON number format, otherwise `NaN`. Note: empty string returns `0`", array and object `NaN`.
- "When `NaN` is one of the operands of any relational comparison (`>`, `<`, `>=`, `<=`), the result is always `false`." The same page says GitHub "ignores case when comparing strings".
- A string literal inside `${{ }}` needs single quotes; double quotes throw an error. Hex (`0xff`) and octal (`0o17`) number literals exist; prefixes must be lowercase.
- For functions that stringify (`contains`, `startsWith`, `format`): null becomes `''`, booleans `'true'`/`'false'`, arrays and objects are "not converted to a string". `contains` "is not case sensitive". With a string `search`, it is a substring test.
- `fromJSON('false')` returns boolean `false`; the doc example converts `env.continue` and `env.time` that way for `continue-on-error` and `timeout-minutes`.
- `hashFiles` returns "an empty string" when nothing matches. The test `hashFiles(...) != ''` is the existence check.
- Object filter `*`: `fruits.*.name` returns an array.

actionlint adds the surprising consequences ([checks.md, strict type checks](https://github.com/rhysd/actionlint/blob/main/docs/checks.md#check-comparison-types)): `0 == null`, `'0' == null`, `false == null`, `'0' == false` and `0 == false` are all true; objects and arrays compare equal only as the same instance; ordering booleans, null, objects or arrays "makes no sense" and is reported (`inputs.timeout > 60` on a boolean input). It does not report a string-versus-boolean `==`.

### 2. `if:` unsound forms

Docs: omitting `${{ }}` is allowed in `if:` because GitHub "automatically evaluates the `if` conditional as an expression"; the exception is a leading `!`, where you "must always use the `${{ }}` expression syntax or escape" because `!` is YAML notation ([reusable text](https://github.com/github/docs/blob/main/data/reusables/actions/expression-syntax-if.md)).

actionlint explains the mechanism ([checks.md, constant conditions](https://github.com/rhysd/actionlint/blob/main/docs/checks.md#if-cond-constant)): if `${{ }}` is the whole string and evaluates to boolean, the condition is that boolean; "Otherwise the condition is treated as string hence it is **always** evaluated to `true`." A block scalar adds `\n`, so `if: |\n  ${{ false }}` equals `"${{ false }}\n"`.

Wrong and right (fixtures t01, t02, t24):

```yaml
# WRONG: always true, trailing newline is outside ${{ }}   (t01-if-block-wrong.yml)
- run: echo deploy
  if: |
    ${{ github.ref == 'refs/heads/main' }}

# WRONG: text around ${{ }} makes it a string, always true   (t02-if-mix-wrong.yml)
  if: ${{ github.ref == 'refs/heads/main' }} && github.event_name == 'push'

# WRONG: leading ! is a YAML tag                            (t24-bang-wrong.yml)
  if: !cancelled()

# RIGHT
  if: github.ref == 'refs/heads/main' && github.event_name == 'push'
  if: ${{ !cancelled() }}
  if: |-
    ${{ github.ref == 'refs/heads/main' }}
```

Observed (t01 wrong): actionlint `if: condition "${{ github.ref == 'refs/heads/main' }}\n" is always evaluated to true because extra characters are around ${{ }} [if-cond]`; zizmor regular `unsound-condition`. t24 wrong: actionlint `string should not be empty [syntax-check]` and `unexpected end of input while parsing ... [expression]`; zizmor aborts (schema failure). The `|-` form is zizmor's second remediation ([audits, unsound-condition](https://docs.zizmor.sh/audits/#unsound-condition)).

Nuance the brief gets half wrong: a bare multi-line `if: |` (no `${{ }}`) is correct and common. The fleet has five (`grimoire-rs/grimoire/.github/workflows/claude.yml:14`, `ocx-sh/ocx/.github/workflows/claude-write.yml:26`, ...). actionlint's own sample marks it "OK". Only the fenced-expression-in-block form is wrong.

### 3. Truthiness and string coercion

Step and job outputs, `env`, and `github.event.inputs.*` are strings. The `inputs` context "preserves Boolean values as Booleans instead of converting them to strings" while `github.event.inputs` does not ([reusable note](https://github.com/github/docs/blob/main/data/reusables/actions/inputs-vs-github-event-inputs.md)). Composite-action `inputs.*` are strings (the fleet compares them with `== 'true'`, `ocx-sh/ocx/.github/actions/build-rust/action.yml:56`).

```yaml
# WRONG: 'false' is a non-empty string, job always runs        (t03-false-string-wrong.yml)
b:
  needs: a
  if: ${{ needs.a.outputs.dry }}

# RIGHT
  if: needs.a.outputs.dry == 'false'
  if: ${{ fromJSON(needs.a.outputs.dry) }}          # fromJSON('false') is boolean false

# WRONG: string 'false' -> NaN, false -> 0; never true         (t18-bool-input-wrong.yml)
  if: github.event.inputs.dry == false
# WRONG: boolean false -> 0, 'false' -> NaN; never true
  if: inputs.dry == 'false'

# RIGHT (typed context)
  if: ${{ !inputs.dry }}
```

Measured: actionlint and zizmor (regular, pedantic, auditor) report nothing for t03, t18, t21 and t22. The first two are the most expensive silent failures in the set. Case-insensitivity (`github.ref == 'refs/heads/MAIN'` matches `main`) is also silent (t21); do not rely on it, but do not believe case differences protect a gate either.

### 4. Context availability per key

The table is in [contexts, "Context availability"](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts) (source: [contexts.md](https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/contexts.md)). The rows that bite:

| Key | Contexts | Special functions |
|---|---|---|
| `jobs.<id>.if` | `github, needs, vars, inputs` | `always, cancelled, success, failure` |
| `jobs.<id>.steps.if` | `github, needs, strategy, matrix, job, runner, env, vars, steps, inputs` (no `secrets`) | `always, cancelled, success, failure, hashFiles` |
| `jobs.<id>.env` | `github, needs, strategy, matrix, vars, secrets, inputs` (no `env`) | none |
| `jobs.<id>.runs-on` | `github, needs, strategy, matrix, vars, inputs` | none |
| `jobs.<id>.strategy` | `github, needs, vars, inputs` (no `matrix`) | none |
| `jobs.<id>.with.<input_id>` | `github, needs, strategy, matrix, inputs, vars` | none |
| `jobs.<id>.outputs.<output_id>` | adds `job, runner, env, secrets, steps` | none |
| `env` (workflow) | `github, secrets, inputs, vars` | none |
| `on.workflow_call.inputs.<id>.default` | `github, inputs, vars` | none |

Also: the job-level `if` is "evaluated before `strategy.matrix` is applied" ([job-if reusable](https://github.com/github/docs/blob/main/data/reusables/actions/jobs/section-using-conditions-to-control-job-execution.md)). `hashFiles` is a step-key-only function. "Secrets cannot be directly referenced in `if:` conditionals. Instead, consider setting secrets as job-level environment variables" ([using secrets](https://github.com/github/docs/blob/main/content/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets.md)); an unset secret evaluates to an empty string.

Wrong and right (t06-t09):

```yaml
# WRONG: secrets in if                                         (t06)
- run: echo have token
  if: ${{ secrets.TOKEN != '' }}
# RIGHT
env:
  HAS_TOKEN: ${{ secrets.TOKEN != '' }}      # job-level env
steps:
  - run: echo have token
    if: env.HAS_TOKEN == 'true'

# WRONG: env at job-level if (env context absent)               (t07)
if: env.DEPLOY == 'true'
# RIGHT
if: vars.DEPLOY == 'true'

# WRONG: hashFiles in a job key                                 (t08)
if: hashFiles('Cargo.lock') != ''
# RIGHT: move to a step `if:` after checkout

# WRONG: runs-on / strategy on a job that has `uses:`           (t09)
call:
  strategy: { matrix: { os: [ubuntu-24.04, ubuntu-22.04] } }
  runs-on: ${{ matrix.os }}
  uses: ./.github/workflows/reusable.yml
# RIGHT: matrix is allowed, runs-on is not; pass the value as an input
call:
  strategy: { matrix: { os: [ubuntu-24.04, ubuntu-22.04] } }
  uses: ./.github/workflows/reusable.yml
  with: { os: "${{ matrix.os }}" }
```

Observed: t06 `context "secrets" is not allowed here. available contexts are "env", "github", "inputs", "job", "matrix", "needs", "runner", "steps", "strategy", "vars"`; t07 `context "env" is not allowed here. available contexts are "github", "inputs", "needs", "vars"`; t08 `calling function "hashFiles" is not allowed here. "hashFiles" is only available in "jobs.<job_id>.steps.continue-on-error", ...`; t09 wrong `when a reusable workflow is called with "uses", "runs-on" is not available. only following keys are allowed: "name", "uses", "with", "secrets", "needs", "if", and "permissions" in job "call" [syntax-check]`. zizmor reports nothing for any of the four. The t09 right twin lints clean (rc=0) once the called file resolves; evidence `out/t09-right-resolved.actionlint.txt`. Note the actionlint message omits `strategy`, `concurrency` and `timeout-minutes`, which the reusable-workflow docs allow; see the gha-reusable-workflows dive.

### 5. Status functions, `needs`, `outcome` versus `conclusion`

- "A default status check of `success()` is applied unless you include one of these functions" ([expressions, status functions](https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/expressions.md)). So `needs.a.result == 'failure'` is `success() && ...`: with `a` failed, the job is skipped, not run.
- `always()` "returns `true`, even when canceled". The docs warn against it for "getting sources, otherwise the workflow may hang until it times out" and recommend `if: ${{ !cancelled() }}`.
- `failure()` in a job `if` is true if any ancestor job fails.
- `steps.<id>.outcome` is "before `continue-on-error` is applied", `conclusion` "after". With `continue-on-error: true` and a failing step, `outcome == 'failure'`, `conclusion == 'success'` ([contexts, steps](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)).

```yaml
# WRONG: never runs; implicit success() gates it                (t17-needs-skipped-wrong.yml)
b: { needs: a, if: "needs.a.result == 'failure'" }
# RIGHT
b: { needs: a, if: "${{ !cancelled() && needs.a.result == 'failure' }}" }   # or failure() && ...

# WRONG: conclusion is 'success' after continue-on-error        (t10-outcome-wrong.yml)
if: steps.flaky.conclusion == 'failure'
# RIGHT
if: steps.flaky.outcome == 'failure'
```

All of t10, t16 (`always()` vs `!cancelled()`) and t17 are silent in actionlint and zizmor under every persona. These need a rule and a reading heuristic, not a tool.

A typo in a step output property is the one status-adjacent case actionlint does catch. `steps.<id>.output` (missing `s`) yields `property "output" is not defined in object type {conclusion: string; outcome: string; outputs: {string => string}} [expression]`. Real fleet instance: `grimoire-rs/grimoire/.github/workflows/release.yml:242:59` (the expression is on line 244 inside a `path: |` block; actionlint anchors on the scalar start) with `${{ steps.cargo-cyclonedx.output.paths }}`; re-run live from `/home/mherwig/dev/grimoire-rs/grimoire` it fires today. In an `upload-artifact` `path:` list the typo expands to an empty line, so the SBOMs are silently not uploaded.

### 6. Pseudo-ternary and `case()`

`a && b || c` returns `c` whenever `b` is falsy (`''`, `0`, `false`, `null`). zizmor `unsound-ternary` (since v1.26.0) flags a statically falsy true arm ([audits](https://docs.zizmor.sh/audits/#unsound-ternary)). The remediation is `case(...)`, documented in the expressions reference (`case( pred1, val1, pred2, val2, ..., default )`) inside an `{% ifversion fpt or ghec %}` block, i.e. github.com / GHEC, not GHES, per the docs source. Announced in the [2026-01-29 changelog](https://blog.github.com/changelog/2026-01-29-github-actions-smarter-editing-clearer-debugging-and-a-new-case-function/) which does not state plan or GHES availability.

```yaml
# WRONG: yields 'fallback' on push                               (t05-ternary-wrong.yml)
V: ${{ github.event_name == 'push' && '' || 'fallback' }}
# RIGHT (github.com)                                             (t05-ternary-case.yml)
V: ${{ case(github.event_name == 'push', '', 'fallback') }}
# RIGHT (portable to GHES): make the true arm non-falsy
V: ${{ github.event_name == 'push' && 'x' || 'fallback' }}
```

Observed: zizmor regular `help[unsound-ternary]: ... pseudo-ternary has falsy true value` (low severity, confidence High); actionlint 1.7.12 is silent on the wrong form and accepts `case()` without error (`out/t05-ternary-case.actionlint.txt` empty). A safe pseudo-ternary (non-empty true arm), as used in the fleet's `bazel-cache: ${{ secrets.BAZEL_CACHE_WRITE_AUTH != '' && 'trusted' || 'read' }}` (`ocx-sh/ocx-mirror/.github/workflows/acceptance.yml:106`), is correct.

### 7. YAML traps: `on`, floats, colons, scalars

- **`on:` as boolean.** GitHub parses workflows as YAML 1.2, where `on` is a plain string. YAML 1.1 parsers read it as `true`. Measured with PyYAML 6.0.4 (a 1.1 parser): `yaml.safe_load("on: push\njobs: {}")` gives `{True: 'push', 'jobs': {}}` (`out/pyyaml-on.txt`). Any tool built on PyYAML (custom lint scripts, `pre-commit` hooks, converters, Python `workflow["on"]` lookups) breaks or sees key `True`. yamllint default `extends: default` warns `truthy value should be one of [false, true] (truthy)` on every `on:` key (`out/yamllint-default.txt`); configure `truthy: {check-keys: false}` rather than quoting `"on"`. Do not rewrite `on:` to `"on":` in committed workflows; GitHub accepts both, tools do not need it.
- **Version floats.** The same PyYAML run gives `3.10 -> 3.1` and `22.10 -> 22.1` (`out/pyyaml-on.txt`), and `yes/no/on/off` become booleans under 1.1 rules. The failure mode in CI is documented for matrices: "When `3.10` is added to YAML ... it's interpreted as a float" ([hugovk](https://hugovk.dev/blog/2021/the-python-3-1-problem/)); the fix is quoted strings. Observed: t12 (`python: [3.9, 3.10, 3.11]`) passes actionlint and zizmor clean. Fleet: 0 unquoted `python-version:` floats (`out/fleet-greps.txt`).
- **`: ` in a plain scalar.** `- run: echo note: done` is a YAML error: actionlint `could not parse as YAML: mapping values are not allowed in this context [syntax-check]` (t20). Quote the whole scalar or use a block. `name: Check: result` has the same fault. The HANDOFF's `grim build` rejection (topic map row) is this class.
- **`>` versus `|` in `run:`.** `run: >` folds lines into one space-separated line, so `echo one` / `echo two` run as `echo one echo two` (t13). Both linters are silent (shellcheck inside actionlint sees one command). Use `|` for scripts; `>-` only for a single long command or an `if:` expression.
- **Trailing-newline matrix.** A `|` scalar passed to `with:` or `env:` carries a final `\n`; use `|-` when the consumer is not a shell (see section 2).

### 8. Filter globs

Cheat sheet ([workflow-syntax, filter pattern cheat sheet](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#filter-pattern-cheat-sheet), source [workflow-syntax.md](https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/workflow-syntax.md)):

- `*` "Matches zero or more characters, but does not match the `/` character"; `**` "Matches zero or more of any character"; `?` matches zero or one of the preceding character; `+` one or more of the preceding; `[]` one alphanumeric character from the set, ranges only `a-z`, `A-Z`, `0-9`; `!` negates "at the start of a pattern", no special meaning otherwise.
- "The characters `*`, `[`, and `!` are special characters in YAML. If you start a pattern with `*`, `[`, or `!`, you must enclose the pattern in quotes." In a flow sequence a pattern containing `[` or `]` must be quoted too.
- Path patterns "must match the whole path, and start from the repository's root". `'*.js'` matches only root-level `.js`; `'**.js'` or `'**/*.js'` matches any depth. `docs/*` is one level, `docs/**` is recursive.
- A negated pattern is checked sequentially; one that negates a previous pattern re-includes. `branches` and `branches-ignore` cannot filter the same event, and a `!` pattern needs at least one positive pattern.
- Diff cap: "If a push contains more than 1,000 commits, the workflow will **always** run"; if diff generation times out it will always run; "If the generated diff contains more than 3,000 files and the files the workflow filter matches are not in the first 3,000 returned by the filter, the workflow will **not** run" (300 on GHES without the flag) ([events, git diff comparisons](https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/events-that-trigger-workflows.md)). A path-filtered required check on a huge PR therefore never reports.

```yaml
# WRONG: parse errors                                           (t14-glob-wrong*.yml)
paths:
  - **/*.md              # alias syntax
  - !docs/skip.md        # YAML tag
branches: [ main, release/v[0-9].[0-9] ]   # ] ends the flow sequence

# RIGHT                                                         (t14-glob-right.yml)
paths:
  - '**/*.md'
  - '!docs/skip.md'
branches: [ main, 'release/v[0-9].[0-9]' ]

# WRONG (valid, silent): misses release/1.2/hotfix              (t15-glob-star-wrong.yml)
branches: ['release/*']
# RIGHT
branches: ['release/**']
```

Observed: t14 wrong: actionlint `could not parse as YAML: yaml: unknown anchor '*/*.md' referenced [syntax-check]` (position 0:0) and `did not find expected ',' or ']' [syntax-check]`; zizmor on a single such file exits fatal `no inputs collected`. t15 both: actionlint `both "branches" and "branches-ignore" filters cannot be used for the same event "push" [events]`; the `'release/*'` depth miss is silent. Always quote all patterns even when not required; quoting is never wrong.

### 9. Anchors and merge keys

- Support: "GitHub Actions now supports YAML anchors, a top request from the GitHub community", enabled automatically for all users ([changelog 2025-09-18](https://blog.github.com/changelog/2025-09-18-actions-yaml-anchors-and-non-public-workflow-templates/)); no restrictions are listed in that entry. The docs page ([reusing-workflow-configurations, "YAML anchors and aliases"](https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/reusing-workflow-configurations.md)) shows an anchored `env:` mapping and a whole anchored job (`test: &base_job` then `alt-test: *base_job`). Closed tracker item [actions/runner#1182](https://github.com/actions/runner/issues/1182): support added August 2025.
- Merge keys are not supported. Staff said in April 2025 that supporting them "would need custom code", and in August 2025 that they are YAML 1.1 rather than 1.2 ([community discussion 185877](https://github.com/orgs/community/discussions/185877), opened 2026-01-29, no staff reply at fetch). A blog test reports `<<: *defaults` "silently fail[s] with syntax errors" and that anchors worked in `env`, `steps`, `services`, `paths` and whole jobs ([frenck.dev, 2025-10-10](https://frenck.dev/github-actions-yaml-anchors-aliases-merge-keys/)).
- actionlint 1.7.12 checks anchors: reports unused anchors, recursive aliases and dangling aliases as `syntax-check`, and `GitHub Actions does not support YAML merge key "<<"`; errors under an anchor are reported once per alias use ([checks.md, YAML anchors](https://github.com/rhysd/actionlint/blob/main/docs/checks.md#yaml-anchors)).
- Which keys reject anchors: no primary source I fetched lists any; UNVERIFIED. I could not run a real workflow (no pipelines may be triggered). act v0.2.99 dry-run accepted anchors on `env`, a whole job, a step and the `on:` key, and rejected `<<:` with `Unknown Property <<` (`out/act-anchors.txt`); act is a third-party parser and not authority for GitHub.

Fixture results (t19): `env: &e` / `*e`, whole-job `&base` / `*base`, and step `&s` / `*s` lint clean in actionlint and zizmor. `<<: *base` fails: actionlint `GitHub Actions does not support YAML merge key "<<" [syntax-check]`, plus missing `runs-on`/`steps`; zizmor `failed to validate ... as workflow: input does not match expected validation schema`. Unused `&e` yields `anchor "e" is defined but not used`. An anchor on the `on:` value parsed in actionlint (only the unused warning) and act.

Stance: anchors are legal and cheap for repeated `env`, `paths` and step blocks in hand-written workflows; they reduce diff noise but two things are lost. Tools that do not expand aliases (grep-based verification, older `yq`, Dependabot parsers, PyYAML-based scripts need `safe_load` which does resolve aliases) may miss content, and an error is reported at the anchor location, not the use. Where a generator produces the YAML (the fleet's `ocx-sh/conventions` workflows), emit expanded YAML, not anchors. Never use `<<:`.

### 10. Experiment: trap by linter table

Command: `actionlint -no-color <f>`; `zizmor --offline --no-progress --format plain [--pedantic | --persona auditor] <f>` per fixture in `fx/`; outputs in `out/<fixture>.{actionlint,zizmor-regular,zizmor-pedantic,zizmor-auditor}.txt`. zizmor's `anonymous-definition` and `concurrency-limits` (pedantic) fire on every fixture and are omitted. "silent" means no relevant finding.

| Trap (fixture) | actionlint 1.7.12 | zizmor 1.33.1 regular / pedantic / auditor | Reading only |
|---|---|---|---|
| `if: \|` + `${{ }}` (t01) | `if-cond` | `unsound-condition` in all | no |
| `${{ }} && x` mix (t02) | `if-cond` | `unsound-condition` in all | no |
| leading `!` in `if:` (t24) | `syntax-check` + `expression` | fatal, no audit | no |
| `'false'` output as bare cond (t03) | silent | silent / silent / silent | yes |
| `== false` on `github.event.inputs` or `== 'false'` on `inputs` (t18) | silent | silent in all | yes |
| `contains('a,b', x)` (t04) | silent | `unsound-contains` (error) in all | no for zizmor users |
| `a && '' \|\| b` (t05) | silent | `unsound-ternary` (help, low) in all | no |
| `secrets` in `if:` (t06) | `expression` | silent | no, actionlint |
| `env` in job-level `if:` (t07) | `expression` | silent | no, actionlint |
| `hashFiles` in job `if:` (t08) | `expression` | silent | no, actionlint |
| `runs-on` on a `uses:` job (t09) | `syntax-check` | silent (`self-repository` noise on `./`) | no, actionlint |
| `conclusion` vs `outcome` (t10) | silent | silent | yes |
| `steps.x.output` typo (t11) | `expression` | `template-injection` (collateral) | no, actionlint |
| unquoted `3.10` (t12) | silent | silent (pedantic: collateral `template-injection`) | yes |
| `run: >` folding (t13) | silent | silent | yes |
| unquoted `*`/`!`/`[` glob (t14) | `syntax-check` | fatal, no audit | no, actionlint |
| `release/*` depth miss (t15) | silent | silent | yes |
| `branches` + `branches-ignore` (t15) | `events` | silent | no, actionlint |
| `always()` where `!cancelled()` intended (t16) | silent | silent | yes |
| `needs.a.result == 'failure'` w/o status fn (t17) | silent | silent | yes |
| case-insensitive compare, NaN (t21) | silent | silent | yes |
| `: ` in plain scalar (t20) | `syntax-check` | fatal, no audit | no, actionlint |
| anchors `env`, job, step (t19) | clean | clean | no |
| merge key `<<:` (t19) | `syntax-check` | schema failure, no audit | no, actionlint |
| unused anchor (t19) | `syntax-check` | clean | no |

Reading of the table: actionlint owns context availability, syntax, `if-cond` and property typos; zizmor owns `unsound-contains`, `unsound-ternary` and (duplicating actionlint) `unsound-condition`. Nine of 23 rows need a human or an agent rule: t03, t18, t10, t12, t13, t15 (depth), t16, t17, t21. zizmor's auditor persona added nothing for any trap. On parse failure zizmor with one file exits fatal (`error: no inputs collected`); in a multi-file run it only logs `WARN collect_inputs ... failed to parse input`, so a broken file silently drops out of the zizmor report.

### 11. Fleet evidence

Greps run over 1,443 workflow and composite-action files under `ocx-sh` and `grimoire-rs` (script and output: `out/fleet-greps.txt`):

- `always()` outnumbers `!cancelled()` 2:1 at job and step level, 0 `!cancelled()` in contrib ([fleet-github-shape.md:140](../ci-audit/fleet-github-shape.md)); the docs recommend `!cancelled()`.
- One `steps.<id>.output` typo: `release.yml:242` (grep shows the expression at `:244`), confirmed by running actionlint on that file today.
- 1 YAML anchor (`ocx-sh/www-setup/.github/workflows/_changes.yml:64`, a paths-filter key, not a workflow anchor); 0 merge keys ([fleet-github-shape.md:154](../ci-audit/fleet-github-shape.md)).
- 0 hits for `contains('...'`, `&& '' ||`, `if: !`, `<<:`, `case(`, unquoted `python-version` floats, and `${{ }} &&` mixing. 5 bare multi-line `if: |` (all correct, e.g. `grimoire-rs/grimoire/.github/workflows/claude.yml:14`).
- 3 `hashFiles` in step `if:` (`ocx-sh/ocx/.github/workflows/shell-activation-deep.yml:225,236,252`), correct placement.
- 2 `secrets.X != ''` inside `with:` (legal; `acceptance.yml:106`, `basic-repo.yml:66`).
- 18 `.outcome` uses (all with `continue-on-error` gate steps) versus 0 `steps.*.conclusion`; correct choice, but nothing enforces it.

## Normative guidance candidates

1. **Compare outputs and `github.event.inputs.*` as strings, never bare.** Write `needs.a.outputs.x == 'true'` or `fromJSON(...)`. `'false'` is truthy. Verify: `git ls-files -z '.github/*' | xargs -0 -r grep -n -E "if: *(\\$\\{\\{ *)?(needs|steps)\\.[a-z_.-]+\\.outputs\\.[a-zA-Z_-]+ *(\\}\\})? *$"` returns nothing; reading: any `if:` whose whole body is a single `outputs`/`env`/`github.event.inputs` reference.
2. **Use the typed `inputs` context for boolean inputs, with `!inputs.x` or `inputs.x == true`; never compare to `'true'`/`'false'` or use `github.event.inputs` with booleans.** Rationale: string-to-NaN mismatch makes the test constantly false. Verify: `git ls-files -z '.github/*' | xargs -0 -r grep -n -E "github\\.event\\.inputs\\.[A-Za-z_-]+ *(==|!=) *(true|false)"` is empty; for workflow_dispatch `type: boolean` inputs grep `inputs\.<name> *(==|!=) *'(true|false)'`. Composite-action inputs are strings: `== 'true'` is correct there.
3. **Never put `${{ }}` inside a block scalar `if:` and never mix `${{ }}` with text in `if:`.** Use a bare expression, a single `${{ ... }}` on one line, or `|-`. Rationale: the condition becomes a string, always true. Verify: `actionlint` (rule `if-cond`) and `zizmor` (`unsound-condition`) both green; grep fallback `git ls-files -z '.github/*' | xargs -0 -r grep -n -E "if: *\\$\\{\\{.*\\}\\} *(&&|\\|\\|)"`.
4. **Wrap an `if:` that starts with `!` in `${{ }}`.** `if: ${{ !cancelled() }}`. Rationale: a bare `!` is a YAML tag. Verify: actionlint (`syntax-check`); `grep -n -E "if: *!"` empty.
5. **Give every `if:` that must run after a failed or skipped dependency an explicit status function.** `if: ${{ !cancelled() && needs.a.result == 'failure' }}` or `failure() && ...`. Rationale: implicit `success()` is ANDed otherwise. Verify (reading): every job `if:` containing `needs.*.result` also contains `always()`, `!cancelled()`, `failure()` or `success()`; grep to list: `grep -n -E "if:.*needs\\.[a-z_-]+\\.result"` then eyeball for a status function.
6. **Prefer `!cancelled()` to `always()`; allow `always()` only on cleanup, log or report steps that cannot suffer from a critical earlier failure, and never on checkout or setup.** Rationale: `always()` runs after cancel and can hang until timeout. Verify: `git ls-files -z '.github/*' | xargs -0 -r grep -n -E "if: *(\\$\\{\\{ *)?always\\(\\)"` lists candidates; each needs a reason comment or a swap.
7. **Use `steps.<id>.outcome` to test whether a `continue-on-error` step failed; `conclusion` only when the final status is wanted.** Rationale: `conclusion` is `success` after `continue-on-error`. Verify (reading): any `steps.X.conclusion == 'failure'` where step X has `continue-on-error: true` is a bug; grep `steps\\.[a-z_-]+\\.conclusion`.
8. **Test list membership with an array: `contains(fromJSON('["a","b"]'), x)`; never `contains('a,b', x)`.** Rationale: substring match bypassable (branch `mai`, actor-name prefixes). Verify: `zizmor --persona regular .github/workflows/` shows no `unsound-contains`; fallback `grep -n -E "contains\\('"`.
9. **Do not use `cond && '' || x`, `cond && 0 || x`, `cond && false || x` or `cond && null || x`; use `case(cond, a, b)` on github.com or make the true arm non-empty.** Rationale: falls through to the else arm. Verify: zizmor `unsound-ternary` absent; `grep -n -E "&& *('' *\\|\\||0 *\\|\\||false *\\|\\||null *\\|\\|)"` empty. On GHES (docs gate `case()` to fpt/ghec) use the non-falsy rewrite.
10. **Never reference `secrets` in `if:`; copy the test to a job-level `env:` boolean (`HAS_X: ${{ secrets.X != '' }}`) and test `env.HAS_X == 'true'` in the step `if:`.** Rationale: not in the availability table; error at parse. Verify: `actionlint` zero `[expression]` findings naming `"secrets" is not allowed here`.
11. **Respect the context-availability table: job-level `if` has only `github, needs, vars, inputs`; `hashFiles` only in step keys; `runs-on` is not allowed on a `uses:` job.** Rationale: parse errors or empty values that fail late. Verify: `actionlint` clean on every workflow, run as a required check (`actionlint -color` exits 1 on any finding).
12. **Run actionlint as a hard gate before zizmor, and treat a zizmor "failed to parse input" warning as a failure.** Rationale: zizmor drops unparseable files with a WARN; only actionlint reports syntax. Verify: CI log grep `WARN collect_inputs` fails the job; actionlint step precedes zizmor.
13. **Quote every filter pattern (`paths`, `branches`, `tags`, workflow names) in single quotes, mandatory when it starts with `*`, `[`, `!` or sits in a flow sequence with `[`.** Rationale: parse error that disables the whole workflow. Verify: actionlint (`syntax-check`); grep `git ls-files -z '.github/*' | xargs -0 -r grep -n -E "^ *- +[*!\\[]"` returns nothing.
14. **Use `**` where depth is intended (`'release/**'`, `'**/*.md'`); `*` stops at `/`.** Rationale: `release/*` misses `release/1.2/hotfix`. Verify (reading): every `branches`/`paths` glob with a single `*` is checked against the depth of the names it must match.
15. **Never combine `branches` and `branches-ignore` (or `paths` and `paths-ignore`) on one event; use `!` negation.** Rationale: invalid. Verify: actionlint `[events]` clean.
16. **Do not rely on path filters for a required check on PRs that can exceed 3,000 changed files; give required checks an always-running gate job with `needs` and `if: ${{ !cancelled() }}` (or a changes job) instead.** Rationale: filtered workflows beyond the diff cap do not run, so the required check never reports (and always runs at over 1,000 pushed commits). Verify (reading): required status checks are produced by jobs without `paths:` on the trigger.
17. **Quote version-like and numeric-like scalars (`'3.10'`, `'22.10'`, `'1.20'`, `'0123'`).** Rationale: YAML number rules turn `3.10` into 3.1. Verify: `git ls-files -z '.github/*' | xargs -0 -r grep -n -E "(python|node|go|java|dotnet|ruby|rust)-version: *\\[?[^'\\\"]*[0-9]+\\.[0-9]*0\\b"` is empty and matrix lists under `strategy` are quoted.
18. **Quote any `run:`/`name:`/`description:` plain scalar that contains `: `, `#` after a space or starts with an indicator; prefer `|` for scripts, `|-` when a trailing newline would leak into a non-shell consumer, and `>`-folded text only for prose.** Rationale: parse error or one-line collapse. Verify: actionlint `could not parse as YAML` absent; `grep -n -E "run: *>$"` reviewed.
19. **Anchors and aliases are allowed in hand-written workflows (since 2025-09-18) for repeated `env`, `paths` lists, steps and whole jobs; merge keys `<<:` are forbidden; generated workflows must be emitted fully expanded; anchors must be used (no unused anchors).** Rationale: GitHub rejects `<<:`, and many tools do not resolve aliases. Verify: `git ls-files -z '.github/*' | xargs -0 -r grep -n -E "<<:"` empty; actionlint `syntax-check` (unused or dangling anchor) clean.
20. **Never edit `on:` to `"on":` and never parse workflows with a YAML 1.1 loader; use a YAML 1.2 loader (`ruamel.yaml` typ `rt`/`safe`, Go `yaml.v3`, `yq` v4) or read `True` as the `on` key.** Rationale: PyYAML turns `on` into boolean `True`. Verify: grep tooling code for `yaml.safe_load` over workflow files and require a handling note; yamllint config sets `truthy: {check-keys: false}`.
21. **Keep expression comparisons type-honest: no `<`/`>` on booleans, null, arrays, objects or untrusted strings; do not depend on case-insensitive equality for security gates (compare normalised lowercased literals).** Rationale: NaN makes ordering always false; `==` ignores case. Verify: actionlint (`expression`, strict comparison check) clean; reading for string `>`.
22. **Guard every `fromJSON` on a step output against empty output (`fromJSON(x || 'null')`, or a default) and parse booleans and numbers explicitly.** Rationale: `fromJSON('')` fails at evaluation, after the job was scheduled. Verify (reading): each `fromJSON(needs.X.outputs.Y)` has a producing step that always writes a value; UNVERIFIED against live GitHub here, taken from docs example behaviour only.
23. **Do not use `steps.<id>.output.<name>`; the property is `outputs`; always set `id:` on the producing step and reference by `outputs`.** Rationale: the typo expands to the empty string in `with:`/`path:`. Verify: actionlint (`[expression]` "property "output" is not defined"); grep `git ls-files -z '.github/*' | xargs -0 -r grep -n -E "steps\\.[A-Za-z0-9_-]+\\.output[^s]"`.

## AI-agent angle

| Characteristic mistake | Why it happens | Smallest mechanical check |
|---|---|---|
| `if: ${{ needs.build.outputs.skip }}` or `if: steps.x.outputs.changed` for booleans | Training data treats outputs as typed; they are strings, so `'false'` runs | rule 1 grep, plus reading `outputs.` in `if:` |
| `if: github.event.inputs.dry_run == false` / `== 'false'` on a boolean input | Mixes `github.event.inputs` (strings) and `inputs` (typed) | rule 2 grep; no linter |
| `if: |` with `${{ ... }}` inside, or `${{ a }} && b` | Copies multi-line condition style from YAML conventions | `actionlint` `if-cond` |
| `contains('refs/heads/main refs/heads/dev', github.ref)` | Familiar from shell/JS idiom | `zizmor` `unsound-contains` |
| `cond && 'x' || ''`, `a && '' || b` | Pre-2026 ternary idiom; unaware of `case()` | `zizmor` `unsound-ternary`; for GHES pick the rewrite |
| `if: always()` for "run even on failure", including on upload and deploy | Old docs advice; current docs say `!cancelled()` | rule 6 grep |
| `if: needs.build.result == 'failure'` with no status function | Forgets implicit `success()` | rule 5 reading; no linter |
| `if: secrets.X` / `${{ secrets.X != '' }}` in `if:` | Common StackOverflow answer from before the restriction was enforced | `actionlint` `[expression]` |
| `env.X` in a job-level `if:` or `hashFiles` outside steps | Context table is not memorised | `actionlint` `[expression]` |
| `runs-on: ${{ matrix.os }}` next to `uses:` | Treats a reusable-workflow call like a normal job | `actionlint` `syntax-check` |
| `steps.id.conclusion` for `continue-on-error` | `conclusion` sounds more final than `outcome` | rule 7 reading |
| Unquoted `python-version: [3.9, 3.10]`, `node: 22.10` | Examples from versions that were not floats | rule 17 grep |
| `<<: *defaults` merge key and `on:` rewritten to `"on":` | Carries over GitLab / YAML 1.1 habits | rule 19 grep; actionlint `syntax-check` |
| Unquoted `paths: - **/*.md` or `- !docs/x` | Matches shell glob style | `actionlint` `syntax-check` |
| `steps.x.output.y` (typo), `steps.x.outputs.y` before `x` ran | One-letter typos survive review | `actionlint` `[expression]` |
| Over-quoting: wraps `if:` expressions in `"${{ }}"` plus trailing text, or writes `if: "${{ x }} "` | Confuses quoting with fencing | `actionlint` `if-cond` |
| Assumes `case()` exists on GHES or in older actionlint | New 2026-01 feature, github.com docs only | rule 9; actionlint 1.7.12 accepts `case(`, so check target host |

## Contested / evolving

- **`always()` versus `!cancelled()`.** GitHub's docs now recommend `!cancelled()` and warn that `always()` can hang; the fleet is 2:1 on `always()` (shape.md:140). The trend is toward `!cancelled()`; `always()` stays correct for cleanup and "report even when cancelled" (the fleet's `setup` action's second call). Decision here: `!cancelled()` default, `always()` justified.
- **`case()` adoption.** Announced 2026-01-29; docs gate it to github.com / GHEC. zizmor already recommends it (1.33.1). As of 2026-12 GHES availability is UNVERIFIED (docs source uses `ifversion fpt or ghec`; changelog silent). Trend: replaces pseudo-ternary on github.com.
- **Merge keys.** GitHub staff call them YAML 1.1 and "custom code"; request open (discussion 185877, 2026-01-29, no staff reply at fetch). Treat as unsupported; revisit if a changelog entry appears.
- **Anchors in tooling.** actionlint 1.7.12 handles anchors; the fixes for source positions depend on an upstream go-yaml release (`yaml/go-yaml#191`, noted in actionlint docs). Third-party tools lag; check each tool before adopting anchors in a shared workflow set.
- **Which keys reject anchors.** No primary source lists restrictions; the 2025-09-18 changelog and docs list none. UNVERIFIED beyond the fixtures above.
- **Quoting `on:`.** Linters (yamllint `truthy`) and YAML 1.1 tools push for `"on":`; GitHub and actionlint do not need it. Trend: configure the linter, keep `on:`.
- **Pseudo-ternary severity.** zizmor classes `unsound-ternary` as low/help; it is a correctness bug, not a security one, but the same mechanism makes a security gate fall through when the true arm is falsy.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/expressions.md (rendered: https://docs.github.com/en/actions/reference/workflows-and-actions/expressions) | Expressions reference, source markdown (primary) | main, fetched 2026-12-11 | Literals, coercion table, falsy set, status functions, `case`, object filters |
| https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/contexts.md (rendered: https://docs.github.com/en/actions/reference/workflows-and-actions/contexts) | Contexts reference with the availability table (primary) | main, 2026-12-11 | Exact per-key contexts and special functions; `outcome`/`conclusion` |
| https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/workflow-syntax.md (rendered: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | Workflow syntax, filter cheat sheet (primary) | main, 2026-12-11 | `*`, `**`, `?`, `+`, `[]`, `!`, quoting rule |
| https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/events-that-trigger-workflows.md | Events reference: path-filter diff limits (primary) | main, 2026-12-11 | 1,000-commit, timeout and 3,000-file behaviour |
| https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/reusing-workflow-configurations.md | "YAML anchors and aliases" section (primary) | main, 2026-12-11 | Documented anchor forms (env mapping, whole job) |
| https://github.com/github/docs/blob/main/data/reusables/actions/expression-syntax-if.md | Reusable text: `if` without `${{ }}`, leading `!` (primary) | main, 2026-12-11 | The `!` YAML-tag rule |
| https://github.com/github/docs/blob/main/data/reusables/actions/inputs-vs-github-event-inputs.md | Reusable note: `inputs` vs `github.event.inputs` (primary) | main, 2026-12-11 | Booleans preserved only in `inputs` |
| https://github.com/github/docs/blob/main/content/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets.md | Using secrets: no `secrets` in `if:` (primary) | main, 2026-12-11 | The documented workaround |
| https://blog.github.com/changelog/2025-09-18-actions-yaml-anchors-and-non-public-workflow-templates/ | Changelog: YAML anchors (primary) | 2025-09-18 | Date and "enabled automatically" |
| https://blog.github.com/changelog/2026-01-29-github-actions-smarter-editing-clearer-debugging-and-a-new-case-function/ | Changelog: `case` function (primary) | 2026-01-29 | Date; no GHES statement |
| https://github.com/rhysd/actionlint/blob/main/docs/checks.md | actionlint checks 1-38 incl. context availability, `if-cond`, YAML anchors (primary) | main, fetched 2026-12-11 (tool 1.7.12) | Exact messages, anchor and merge-key behaviour |
| https://github.com/zizmorcore/zizmor/blob/main/docs/audits.md (rendered: https://docs.zizmor.sh/audits/) | zizmor audit docs: `unsound-condition`, `unsound-contains`, `unsound-ternary`, `obfuscation` (primary) | main, tool 1.33.1 | Mechanism, remediation, introduced-in versions |
| https://github.com/actions/runner/issues/1182 | Runner issue "Support YAML Anchors" (primary tracker) | closed 2025-08 | Staff timeline, scope |
| https://github.com/orgs/community/discussions/185877 | Community request for merge keys (primary tracker) | 2026-01-29 | Staff statements on merge keys |
| https://frenck.dev/github-actions-yaml-anchors-aliases-merge-keys/ | Third-party tested summary of anchor support | 2025-10-10 | Which positions worked, merge-key failure |
| https://hugovk.dev/blog/2021/the-python-3-1-problem/ | Write-up of YAML float coercion in CI matrices | 2021 (still valid) | `3.10` to 3.1, quote fix |
| https://github.com/nektos/act/releases/tag/v0.2.99 | act release used for the anchor dry run (tool) | v0.2.99, 2026 | Third-party parser comparison |
| https://pyyaml.org/ | PyYAML 6.0.4 (YAML 1.1) used for the `on`/`3.10` measurements (tool) | 2026 | Shows the 1.1 vs 1.2 gap |
| https://github.com/adrienverge/yamllint | yamllint 1.38.0 used for the `truthy` observation (tool) | 2026 | Why `on:` is flagged and how to configure |
