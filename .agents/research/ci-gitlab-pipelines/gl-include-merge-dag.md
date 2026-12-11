---
title: GitLab CI configuration composition (include, extends, anchors, !reference) and job ordering (needs, stages, matrix)
topic: gl-include-merge-dag
agent: gl-include-merge-dag (wave 1 deep dive, group ci-gitlab-pipelines)
model: sonnet
date_researched: 2026-12-11
sources_count: 14
scope: |
  Covers how `.gitlab-ci.yml` is composed (include merge, extends, anchors, `!reference`, `null` unset), ordered (`needs`, stages, `dependencies`, matrix) and which YAML quoting traps a parser can catch, as of GitLab 19.x docs (2026-12-11).
  Not covered: shell content of `script:` (owned by SH-CI-28, SH-CI-29, SH-CI-33), component `spec:inputs` (gl-inputs-contract), `rules` semantics (gl-rules-workflow), the CI Lint API (no token; gl-lint-calibration).
---

# GitLab config composition and job ordering (as of 2026-12-11)

## Table of contents
- [Summary](#summary)
- [Findings](#findings)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary
- Included files merge in listed order (nested includes first), last wins, and the main file merges last, so the consumer always beats the template.
- Hash maps deep-merge at any depth; arrays (`script`, `rules`, `tags`, `needs`) are replaced whole, never appended. A consumer that wants "template script plus one command" must repeat the whole array or use `!reference`.
- `extends` merges hashes and replaces arrays, same as include; use three levels at most (hard limit eleven).
- YAML anchors work only inside the file that defines them; an alias to an anchor in an included file is a parse error, not a warning.
- `!reference` is the only array-reuse tool that crosses include boundaries; nest at most 10 deep in `script`/`before_script`/`after_script`.
- `null` removes an inherited key at runtime, but the official JSON schema and gitlab-ci-local's schema check reject it, and the keyword is still undocumented (issue 440468 open).
- `variables: {}` does NOT unset inherited variables inside `extends`; `variables: null` does. In a job without `extends`, `variables: {}` blocks the global defaults.
- `needs` on a job that `rules` may remove fails pipeline creation unless `optional: true`; no local tool reproduces this error.
- `needs` limit is 50 per job; `needs: []` starts the job at pipeline creation; do not combine `needs` with `dependencies`; use `needs:[{job, artifacts: false}]` or `dependencies: []` to skip downloads.
- `$[[ matrix.X ]]` (GitLab 18.6) pairs matrix jobs 1:1 in `needs:parallel:matrix`; a matrix is capped at 200 permutations and job names at 255 characters.
- `needs:parallel:matrix` cannot be combined with `needs:optional`.
- Unquoted `012345` is read as octal 5349 by GitLab's YAML 1.1 parser; quote every variable value. gitlab-ci-local reads it as 12345, so the local preview hides the bug.
- `echo Result: ok` in `script` is a YAML mapping, rejected by the schema; quote the whole command or use `|`.
- Include limits: 150 files per pipeline (duplicates count), 30 s to resolve all, `include:cache` only for `remote` (TTL 1 minute to 1 day, GA 19.0).
- Includes may use only predefined, project/group/instance and trigger/schedule variables, never job- or file-level `variables:`.

## Findings

### 1. Include merge order and what is replaced
The docs state: files are read in listed order and merged in that order; nested `include` merges first; on overlap "the last included file takes precedence"; then "the main configuration is merged with the included configuration" ([includes raw, merge method](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/includes.md)). The merge is a deep merge on hashes; "When the key exists in both A and B, and one of the values is not a hash map, use the value from B" (same page). The docs example concludes "`rules` is an array so it cannot be merged. The top-level file takes precedence." and "you cannot add or modify individual items in an array" ([includes](https://docs.gitlab.com/ci/yaml/includes/)). The docs' own example: a `script` that omits `install_dependencies` and `deploy` leaves "only `notify_owner`".

Experiment (fixtures `fx/.gitlab-ci.yml`, `fx/inc/base.yml`, `fx/inc/override.yml`; command `gitlab-ci-local --preview`, v4.78.0; output `preview.out`). `base.yml` has `script: [echo base-1, echo base-2]`, a `rules:` for `main`, variables `A,B`; `override.yml` (included after) has one script line, a merge-request rule, variables `B,C`, `artifacts.expire_in`. Merged result observed:

```yaml
build:
  script: [echo override-only]            # both base lines LOST
  rules:  [{if: $CI_PIPELINE_SOURCE == "merge_request_event"}]   # main rule LOST
  variables: {A: base, B: override, C: override}                 # hashes merged
  artifacts: {paths: [a/], expire_in: 1 day}                     # hashes merged
```

Wrong (silently drops the template's commands) versus right (repeat everything, or reference):

```yaml
# WRONG: consumer thinks it appends
include: {component: $CI_SERVER_FQDN/org/comp/build@1.2.3}
build:
  script: [echo notify]       # template script gone
# RIGHT: !reference keeps the template array (cross-include, see 3)
build:
  script:
    - !reference [build, script]   # NOT valid for the job itself, see note
    - echo notify
```
Note: a job cannot `!reference` its own key (circular). Template authors must expose the array on a hidden job (`.build-script: {script: [...]}`) and reference that; the consumer then writes `script: [!reference [.build-script, script], echo notify]`. Duplicates: the same file may be included repeatedly; "The last time the configuration is included overrides any previous times" ([includes](https://docs.gitlab.com/ci/yaml/includes/)), and duplicates count toward the limit ([keyword reference](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md)).

### 2. Include limits, timing, variables, cache
- "You can have up to 150 includes per pipeline by default, including nested"; duplicated nested includes "count towards the limit"; "The time limit to resolve all files is 30 seconds" ([keyword reference](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md)). Self-managed admins can change both-ish: the includes limit via [limits](https://docs.gitlab.com/administration/cicd/limits/); the 30 s is not stated as configurable (UNVERIFIED either way).
- Allowed in `include`: project, group, instance variables, project predefined `CI_PROJECT_*`, trigger/scheduled/manual run variables, `CI_PIPELINE_SOURCE`, `CI_PIPELINE_TRIGGERED`, `CI_COMMIT_REF_NAME`. "You cannot use variables defined in jobs, or in a global variables section" ("Includes are evaluated before jobs"), and no CI/CD variables in the `include` of a dynamic child pipeline ([includes](https://docs.gitlab.com/ci/yaml/includes/)).
- `include:cache`: only for `include:remote`; `true` is a 1 hour TTL, strings accept 1 minute to 1 day; experiment in 18.9, GA in 19.0 (flag removed); until TTL expiry "the cached version continues to be used" even if the remote changed ([keyword reference](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md), section `include:cache`). `include:integrity` (17.9) takes a base64 sha256 of the remote file and fails the pipeline on mismatch (same page). Pinning trust belongs to gl-component-consume.
- `rules:exists` in an `include` checks the other project and ref when the include is cross-project; use `rules:exists:paths` with `rules:exists:project` to change that ([includes](https://docs.gitlab.com/ci/yaml/includes/)).
- Job rerun reuses the include content fetched at pipeline creation; a pipeline rerun refetches ([keyword reference](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md)).
- Other limits (defaults): 2 MB per YAML file, depth 100, 500 deployment jobs, jobs-in-pipeline limits disabled by default ([admin limits](https://docs.gitlab.com/administration/cicd/limits/)).

### 3. `extends`, anchors, `!reference`, `null`
- `extends`: "You can use extends to merge hashes but not arrays"; keys from the last member win; "avoid using more than three levels ... you can use as many as eleven" ([yaml_optimization](https://docs.gitlab.com/ci/yaml/yaml_optimization/)).
- Experiment (`fx/.gitlab-ci3.yml`, `experiment4.out`): `child` extends `.base` with its own `script` and `tags`; result keeps `before_script` (hash/absent key inherited) but `script: [echo child]` and `tags: [special]` replace the parent arrays. `child2` with `variables: {}` kept the inherited `A: '1'`, matching the docs ("`variables: {}` does not remove them").
- Anchors: "You cannot use YAML anchors across multiple files when using the include keyword. Anchors are only valid in the file they were defined in" ([yaml_optimization](https://docs.gitlab.com/ci/yaml/yaml_optimization/)). Experiment (`fx/.gitlab-ci2.yml`, `experiment2.out`): alias `*shared` defined in `inc2/lib.yml` and used in the main file:
  - gitlab-ci-local: `YAMLException: unidentified alias "shared" (13:15)`
  - check-jsonschema: `ComposerError: found undefined alias 'shared'`
  GitLab itself reports a YAML syntax error at lint time (UNVERIFIED here, CI Lint not run).
- `!reference`: "Unlike YAML anchors, you can use `!reference` tags to reuse configuration from included configuration files"; "You can nest `!reference` tags up to 10 levels deep in `script`, `before_script`, and `after_script`"; works for whole `variables:` too ([yaml_optimization](https://docs.gitlab.com/ci/yaml/yaml_optimization/)). Fixture `.gitlab-ci2.yml` used `!reference [.setup, script]` against the include; check-jsonschema fails only on the dead alias (the `!reference` lines parsed after check-jsonschema's PyYAML loader accepted the tag; the failure listed is the alias). UNVERIFIED: end-to-end expansion on a GitLab server.
- `null`: "To exclude an inherited key, ... you must assign it to `null`", example `variables: null`; `variables: {}` does not unset ([yaml_optimization](https://docs.gitlab.com/ci/yaml/yaml_optimization/)). Status as of 2026-12-11: [issue 440468](https://gitlab.com/gitlab-org/gitlab/-/issues/440468) "Implement support for "null" value to remove parent node" is open; it asks to document the behaviour, test it and update the CI Editor schema; initial scope `needs`, `image`, `rules`, `tags`. Observed: the community vendor schema rejects it (`check-jsonschema`: `$.child.image: None is not of type 'string'`, `$.child.variables: None ... 'object'`, `$.child.needs: None ... 'array'`; `experiment2.out`), and gitlab-ci-local rejects it too unless `--json-schema-validation=false`, after which it keeps the literal `null` instead of unsetting (`experiment4.out`). So `null` is correct on GitLab but invisible to local tooling.

### 4. `needs`, stages and artifacts
- "`needs: []` ... run immediately"; max 50 jobs per `needs` array (GitLab.com 50, self-managed default 50, limit page error `job can only need 0 others` when set to 0) ([keyword reference](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md), [limits](https://docs.gitlab.com/administration/cicd/limits/)). Jobs may need jobs in the same stage. A `needs` target that `rules`/`only`/`except` may exclude "might fail to create" the pipeline; use `needs:optional`; the troubleshooting error is `'compile' does not exist in the pipeline` ([needs](https://docs.gitlab.com/ci/yaml/needs/)).
- Experiment (`fx/.gitlab-ci.yml`): `unit` needs `gated`, whose only rule never matches. `gitlab-ci-local --list` showed `needs [gated]` and `gitlab-ci-local unit` PASSED (`experiment5.out`). The local tool does not model the creation failure; the right twin is:

```yaml
unit:                     # WRONG: pipeline creation fails when gated is rule-removed
  needs: [gated]
safe:                     # RIGHT
  needs: [{job: gated, optional: true}]
# or give both jobs the same rules (docs' second remedy) or an include-level shared `.rules`
```
- `needs` disables the default "download all earlier artifacts": "you can only download artifacts from the jobs listed" ([keyword reference](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md)). `needs[].artifacts: false` skips one job's artifacts. A `needs` on a `parallel` job depends on all instances and downloads all artifacts; same-named artifacts overwrite each other (same page).
- `dependencies`: omitted means all earlier-stage jobs' artifacts; `[]` means none; the listed jobs must be in earlier stages; "You should not combine `dependencies` with `needs` in the same job" (both in the keyword reference). If an earlier job is manual and did not run, the dependent still runs; expired artifacts make it fail. Fixture `.gitlab-ci4.yml` `t1` combines `needs: [b]` with `dependencies: []`: schema valid, gitlab-ci-local accepts it; neither warns, so the rule must be a reading rule.
- `needs:project` downloads artifacts from up to five jobs of other pipelines, needs Premium, and requires `job`, `ref`, `artifacts: true` (same page). `needs:pipeline` mirrors an upstream pipeline status (gl-downstream owns details).
- `needs:parallel:matrix` cannot be combined with `needs:optional`; matrix identifier order must match the needed job's order (keyword reference).

### 5. Matrix
- `parallel:matrix`: identifiers only letters, digits, `_`; values strings (or `value`/`alias`, 19.7, flag `ci_parallel_matrix_value_alias`, off by default); "The number of permutations cannot exceed 200"; names get the values appended, "long values can cause job names to exceed the 255-character limit" ([keyword reference](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md)). Two entries with identical values but different identifier names generate identical job names and overwrite each other (same page).
- Matrix expressions: `$[[ matrix.IDENTIFIER ]]`, "Introduced in GitLab 18.6", only inside `needs:parallel:matrix`, resolved at pipeline creation, string replacement only, no CI/CD variables or inputs, current job's matrix only ([matrix_expressions](https://docs.gitlab.com/ci/yaml/matrix_expressions/)). Fixture `.gitlab-ci4.yml` job `mt` passes schema (`ok -- validation done`) and gitlab-ci-local previews it unchanged (`$[[ matrix.OS ]]` stays literal), so only GitLab proves the 1:1 mapping.
- Matrix variables in `rules:if` have no nested expansion (`$FILE` stays literally `"$GLOBAL_FILE"`) ([job_control](https://docs.gitlab.com/ci/jobs/job_control/)).

### 6. YAML quoting
- Octal: "`VAR1: 012345` is interpreted as an octal value, so the value becomes `5349`"; octal only when all digits are 0-7; "you should always put variable values in single or double quotes" ([variables](https://docs.gitlab.com/ci/variables/)). The YAML 1.1 octal pattern is `[-+]?0[0-7_]+` ([yaml.org int](https://yaml.org/type/int.html)). Experiment: PyYAML 6.0.4 (YAML 1.1) `a: 012345` gives `5349`, `'089'` and `'08'` stay strings (`experiment1.out`); gitlab-ci-local 4.78.0 renders the fixture `OCT: 012345` as `'12345'` (`preview.out`), i.e. a different number, so the preview is not evidence for GitLab. A parser check must therefore use a YAML 1.1 loader (PyYAML) and flag integer-typed leaf values under `variables:` keys.
- Colon: "commands that contain a colon (`:`) must be wrapped in single quotes" and "you must wrap the entire command" ([script](https://docs.gitlab.com/ci/yaml/script/)). Experiment (`experiment1.out`/`experiment3.out`): `- echo Result: ok` gives `[{'echo Result': 'ok'}] is not of type 'string'` from check-jsonschema, and `j script contains non string value` from gitlab-ci-local; `'echo Result: ok'` and a `|` block both validate. Note: `echo "a: b"` with leading plain scalar `echo` is also a mapping if `: ` follows an unquoted word; the colon-plus-space is the trigger.
- Block scalars: `|` keeps newlines (each line a command); `>` folds, and "treats empty lines between sections as the start of a new command"; with neither, "GitLab concatenates non-empty lines to form the command"; a multi-command string reports only the last command's status ([script](https://docs.gitlab.com/ci/yaml/script/)). Shell semantics belong to SH-CI-28/29/33.
- `$` expansion: variable values containing `$` are expanded as references; `variables:expand` controls it per variable in YAML ([variables](https://docs.gitlab.com/ci/variables/)). UNVERIFIED: the `$$` literal escape (not on the fetched variables page).
- Precedence inside `.gitlab-ci.yml`: `rules:variables` over job `variables` over `workflow:rules:variables` over top-level (same page).

## Normative guidance candidates
1. Never expect an include to append to `script`, `rules`, `tags`, `needs`, `before_script`, `after_script`. Template authors expose per-array hidden jobs (`.name-script`); consumers reference them with `!reference`. Why: arrays replace. Verify: planted two-file include rendered with `gitlab-ci-local --preview`; reviewer greps consumers: `git ls-files -z '*.yml' | xargs -0 -r grep -n -B1 -A3 '^[a-z].*:$'` and reads whether an overriding job re-declares a template array without `!reference`.
2. Use `extends` for hash reuse (variables, image, artifacts, cache) and `!reference` for array reuse; nest `extends` at most 3 deep. Why: `extends` replaces arrays; 11 is the hard limit. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -c '^ *extends:'` and a depth walk with PyYAML (script in scratch is a loader; depth > 3 fails the review).
3. Never use YAML anchors/aliases across files. Anchors only within one file, and prefer `!reference` even there when arrays are shared. Why: parse error otherwise. Verify: `python3 -I -c 'import yaml,sys; yaml.safe_load(open(sys.argv[1]))' file` per file (undefined alias exits non-zero) plus `check-jsonschema --builtin-schema vendor.gitlab-ci file`.
4. Keep `!reference` nesting at or under 10 in `script`/`before_script`/`after_script`. Why: documented limit. Verify: reading heuristic; follow reference chains.
5. Do not unset inherited keys with `{}` or `[]` for `variables`; use `null` where GitLab supports it and annotate with a comment pointing at issue 440468. Why: `{}` keeps inherited variables; null is undocumented but works. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE '^ +(variables|needs|image|tags|rules): *(null|~)? *$'`; note that schema validation will fail on null and must be configured to expect it.
6. Every `needs` entry whose target job carries `rules`, `only`/`except` or `workflow:rules`-dependent presence either sets `optional: true` or shares the same `rules`. Why: pipeline creation failure `'<job>' does not exist in the pipeline`. Verify: CI Lint (needs a token; gl-lint-calibration) against a branch where the rule is false; no local tool catches it.
7. Never combine `needs` and `dependencies` in one job; skip artifact downloads with `needs: [{job: X, artifacts: false}]` or, for stage-ordered jobs, `dependencies: []`. Why: docs say "should not combine". Verify: PyYAML walk flagging jobs having both keys; grep `git ls-files -z '*.yml' | xargs -0 -r grep -n -E '^ +dependencies:'` and read each.
8. Keep `needs` arrays under 50 and prefer `needs: []` only for jobs with no upstream input. Why: limit 50; `needs: []` ignores stage order and `.pre`. Verify: count list items per job in a PyYAML walk.
9. Do not use `needs:parallel:matrix` together with `optional: true`; use `$[[ matrix.X ]]` for 1:1 mapping (GitLab 18.6+) and keep identifier order identical to the needed job. Why: documented incompatibility. Verify: PyYAML walk; reading heuristic for order.
10. Keep matrix permutations at or under 200 and generated job names under 255 characters; use `value`/`alias` only on 19.7+ with the flag. Why: limits. Verify: product of list lengths in a PyYAML walk.
11. Quote every `variables:` value that is a number-like string, especially leading-zero ones (`'012345'`, `'0755'`). Why: YAML 1.1 octal turns `012345` into 5349. Verify: PyYAML loader check that every `variables.*` leaf is `str` (an `int`/`float`/`bool` leaf fails); do not use gitlab-ci-local preview as evidence (YAML 1.2 differs).
12. Quote the whole command for any `script` item containing `: `; otherwise use a `|` block. Why: a mapping is not a string. Verify: `check-jsonschema --builtin-schema vendor.gitlab-ci <file>` fails on `is not of type 'string'`.
13. Use `|` for multi-line commands; use `>` only for one long command and never with blank lines inside. Why: `>` splits at blank lines. Verify: grep `grep -n -E '^ +- *>[-+]?$'` then read.
14. Use only allowed variables in `include:` values (project, group, instance, predefined `CI_PROJECT_*`, `CI_COMMIT_REF_NAME`, `CI_PIPELINE_SOURCE`); never a file-level `variables:`/job variable. Why: includes resolve before jobs. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -n -E '(local|project|remote|file|ref): .*\$'` and compare each variable with the allowed list in finding 2.
15. Keep includes shallow: fewer than 150 total including nested and duplicates, resolution under 30 s; use `include:cache` (19.0+, `remote` only) with an explicit TTL only for non-security-critical remotes. Why: limits and stale cache. Verify: count nested `include:` entries by script; read cache usage.
16. A mandatory reviewer step: render the merged configuration (`gitlab-ci-local --preview`, or the pipeline editor "full configuration") and read the merged `script`/`rules` of every overridden job. Why: arrays replace silently. Verify: the diff of the rendered output exists in the PR description or CI artifact.

## AI-agent angle
- Agents assume `script:` in the consumer appends to the template's (as in Docker `ENTRYPOINT` or GitHub composite steps). Check: render merged output and grep the template's command in it.
- Agents write `extends` plus `script:` expecting merge; the parent's `before_script`/`script` vanish. Check: same render.
- Agents copy an anchor (`&defaults`) from one file to another or into a component. Check: `yaml.safe_load` per file; undefined alias fails.
- Agents write `variables: {}` to "reset" a job. Check: grep rule 5; render and confirm inherited keys.
- Agents add `needs: [build]` to jobs while `build` has `rules`. Check: no local tool; rule 6 plus Lint on a branch where the rule is false.
- Agents add both `needs` and `dependencies` out of habit from pre-12.2 pipelines. Check: PyYAML walk (rule 7).
- Agents write `OCTAL: 0755` or `VERSION: 1.10` (parsed as float 1.1) unquoted. Check: rule 11 loader check; `'1.10'` also shows as float 1.1 in PyYAML.
- Agents write `- echo Result: ok` and `- curl -H Content-Type: json`. Check: check-jsonschema fails.
- Agents trust `gitlab-ci-local --preview` as proof; it is YAML 1.2, accepts unresolved `needs` and leaves matrix expressions literal. Check: always follow with CI Lint.

## Contested / evolving
- `null` unsetting: works, undocumented in the CI YAML reference, issue 440468 open as of 2026-12-11; trend: formalisation planned with nullable inputs, no date found.
- Matrix: value/alias introduced 19.7 behind a default-off flag; matrix expressions 18.6 stable; docs still recommend anchors for sharing matrices ([matrix_expressions](https://docs.gitlab.com/ci/yaml/matrix_expressions/)).
- Includes limit wording differs between pages ("150 includes per pipeline" in the keyword reference, "nested included files" in includes, "up to 150 files" in limits); treat as one limit of 150 including duplicates.
- UNVERIFIED: whether gitlab-ci-local's failure to find `local:` includes under a dot-directory path (`.agents/...`) is a glob dotfile behaviour; observed `Local include file cannot be found /inc/base.yml`, worked after copying the fixtures to a non-dot path.
- Not run: CI Lint API (no token), real GitLab runs; tool versions: gitlab-ci-local 4.78.0, check-jsonschema 0.40.0 (builtin `vendor.gitlab-ci` schema), PyYAML 6.0.4, yamllint 1.38.0 available but unused.

## Sources
| URL | What | Date/era | Why |
|---|---|---|---|
| https://docs.gitlab.com/ci/yaml/includes/ | include behaviour, variables, duplicates, rules:exists | 19.x, fetched 2026-12-11 | primary, merge semantics |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/includes.md | source of the includes page (merge example, array override) | master 2026-12-11 | exact quotes |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md | keyword reference (include limits, cache, integrity, needs, dependencies, matrix) | master 2026-12-11 | exact limits and history notes |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/needs.md | needs page source | master 2026-12-11 | DAG semantics |
| https://docs.gitlab.com/ci/yaml/needs/ | needs page, troubleshooting | 19.x | missing-job error and remedies |
| https://docs.gitlab.com/ci/yaml/yaml_optimization/ | anchors, extends, !reference, null | 19.x | primary reuse rules |
| https://docs.gitlab.com/ci/yaml/script/ | quoting, multi-line, exit codes | 19.x | primary quoting |
| https://docs.gitlab.com/ci/variables/ | octal, expansion, precedence, `variables: {}` | 19.x | primary |
| https://docs.gitlab.com/ci/yaml/matrix_expressions/ | `$[[ matrix.X ]]` | 18.6+ | primary |
| https://docs.gitlab.com/ci/jobs/job_control/ | matrix in rules:if/changes | 19.x | primary |
| https://docs.gitlab.com/administration/cicd/limits/ | 150 includes, 50 needs, size limits | 19.x | primary limits |
| https://gitlab.com/gitlab-org/gitlab/-/issues/440468 | null-unset support issue (open) | 2026-12-11 | status of `null` |
| https://yaml.org/type/int.html | YAML 1.1 int type, octal pattern | 2005 spec | explains 012345 |
| https://docs.gitlab.com/ci/yaml/ | CI/CD YAML reference (rendered) | 19.x | cross-check of keyword page |
