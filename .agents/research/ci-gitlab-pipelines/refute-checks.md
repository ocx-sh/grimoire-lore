# Refute (verification lens): ci-gitlab-pipelines.md

Scratch: `.agents/research/ci-gitlab-pipelines/scratch/refute-checks/` (`w/` wrong repo, `r/` right twin, `run.sh`, `cjs` wrapper for check-jsonschema 0.40.0, `v18.sh`). The `glf` helper was used verbatim. Exemplar greps ran against `~/.cache/research-lang/exemplars/ci/gl-*`.

## Refuted

### GL-FLOW-03 (verify green on wrong file; MUST contradicted by exemplars)
- Problem A: the awk+`grep -c` count of 2 is satisfied by a workflow that drops tags and has no open-MR guard. It counts lines, not semantics.
- Evidence A: wrong workflow with `- if: $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` (no `when: never`) and `- if: $CI_COMMIT_TAG` + `when: never` printed `2` (green). A comment line `# CI_COMMIT_TAG CI_OPEN_MERGE_REQUESTS` also counts as a hit.
- Problem B: "MUST ... admits tag pipelines" is broken by good projects. `gl-step-runner/.gitlab-ci.yml` (GitLab's own) workflow is MR + `$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH`: one pipeline per push with no open-MR guard and no tag clause. `gl-c-markdownlint` and `gl-c-ruby` have no `workflow:` at all. `gl-c-script` (`$CI_COMMIT_BRANCH` only) is marked "satisfied" by the doc itself despite no tag clause. The count check goes red on step-runner.
- Fix: state the MUST as the outcome ("exactly one pipeline per push; every pipeline type the project has jobs for is admitted"). Make the tag clause conditional on the project having tag-gated jobs or Catalog release. Replace the verify by reading, or by a context matrix (GL-FLOW-19). If a grep stays, match whole rules: `grep -A1 CI_OPEN_MERGE_REQUESTS` must show `when: never`, and the tag line must have no `when: never`.

### GL-FLOW-07 (MUST contradicted by exemplar)
- Problem: `gl-c-opentofu/.gitlab-ci.yml` has 11 bare `- changes:` rules with no `compare_to` and no pipeline-type `if:`. Examples: lines 39, 55, 74, 171, 184, 197, 295, 311, 384, 416, 584. Many follow only `if: $CI_COMMIT_TAG` or the schedule anchor `*rule_skip_when_state_cleaner`. The workflow admits only MR, schedule, tag and protected refs, so the usage is reasonable: tags are excluded earlier, and the extra runs on web or new-branch pipelines are harmless for image and test jobs. The rule's own verify ("every hit must show an `if:` naming the pipeline type") fails 11 times on a mature project.
- Evidence: `git ls-files -z -- '*.gitlab-ci.yml' ... | xargs -0 -r grep -n -B3 -E '^[[:space:]]*-?[[:space:]]*changes:'` in gl-c-opentofu prints those hits. Line 311 shows `- *rule_skip_when_state_cleaner` above, which is a schedule guard, not a pipeline-type guard.
- Fix: downgrade to SHOULD. Make the MUST narrower: a job that gates merging, or runs in a workflow that admits web, schedule or API pipelines, needs the guard. Accept an earlier `if: $CI_COMMIT_TAG` + `when: never` as a guard.

### GL-FLOW-08 (verify false positive and false negatives)
- Problem: the regex flags every list item that starts with `./`, such as script lines, so it goes red on a right file. It also misses the `//`, trailing-slash and unquoted-`*` cases the rule names.
- Evidence: right file with `script:` items `- ./gradlew build` and `- ./scripts/test.sh` and `changes: ["src/**"]` gave hits on lines 3 and 4. Wrong file with `changes: [- src//x/**, - dir/, - *.md]` gave no hit (only the `["./src/**"]` line was caught).
- Fix: scope to the `changes:` / `paths:` blocks, for example `awk '/changes:|paths:/{f=1;next} /^[[:space:]]*[a-z_]+:/{f=0} f' | grep -E '(^|[[:space:]"-])\./|//|/[[:space:]"]*$|^[[:space:]]*-[[:space:]]+\*'`. Or mark the rule "reading heuristic".

### GL-FLOW-09 (verify context window; MUST contradicted by exemplar)
- Problem A: `grep -A2` shows only following lines. A rule that writes `allow_failure:` before `when: manual` shows no `allow_failure`, so the reader sees a false red on a right file.
- Evidence A: right file with `allow_failure: true` then `when: manual` printed `6: when: manual` with no allow_failure in view.
- Problem B: `gl-c-opentofu/templates/apply.yml:110`, `destroy.yml:107`, `delete-state.yml:78`, `full-pipeline.yml:187,226,232`, `validate-plan-apply.yml:163` and `validate-plan-destroy.yml:160,166` default `rules` to `[{when: manual}]` with no `allow_failure`. This is deliberate: the blocking default gates apply and destroy. A MUST to state it explicitly is good style, but a real project reasonably relies on the blocking default.
- Fix: use `-B2 -A2`, or an awk per rule block. Downgrade to SHOULD for rules inside `rules:`, with the carve-out "a deliberately blocking manual gate may rely on the default; add a comment".

### GL-FLOW-10 (verify false negatives and false positives; quoted-regex claim contradicted)
- Problem A: the first grep drops a whole line if any valid source value appears on it. A wrong value next to a valid one is hidden. It also misses reversed operands.
- Evidence A: wrong file with `if: $CI_PIPELINE_SOURCE == "tag" || $CI_PIPELINE_SOURCE == "push"`, `== "merge_request" && $CI_COMMIT_BRANCH == "web"` and `'"tag" == $CI_PIPELINE_SOURCE'` produced no output (rc=1). Single-value wrong lines were caught.
- Problem B: the second grep (`=~[[:space:]]*[^/[:space:]$]`) also matches shell `[[ ... =~ ... ]]` inside `script:` lines. `gl-c-script/.gitlab-ci.yml:27,35` are hits, and they are valid bash.
- Problem C: `gl-tbc-python/templates/gitlab-ci-python.yml:313,315,317,319,321` use `=~ "/\[(ci skip|...)\]/"` (quoted string wrapped in slashes). to-be-continuous ships this in production. The grep flags all 5, and the rule text ("a quoted right-hand side is a substring test") overstates this form. I did not run it on a server. The form `"/regex/"` in a quoted string works in the field, and the docs quote of `"23" =~ "1234"` concerns plain strings.
- Fix: loop per `CI_PIPELINE_SOURCE` literal, for example `grep -o -E 'CI_PIPELINE_SOURCE[[:space:]]*[!=]=[[:space:]]*"[^"]*"'` and test each match, and add reversed-operand and `=~` source forms. Restrict the `=~` grep to `if:` lines: `grep -E "^[[:space:]-]*if:.*=~[[:space:]]*['\"]?[^/[:space:]\$'\"]"`. Qualify the regex claim: plain quoted strings are substring tests; `"/re/"` is accepted by GitLab as a regex (cite a docs line before keeping a claim either way).

### GL-FLOW-13 (verify red on right file, and on component templates)
- Problem: `check-jsonschema --builtin-schema vendor.gitlab-ci` as written cannot parse `!reference`, which GL-FLOW-12 prescribes. It also fails on multi-document component templates (`spec:` + `---`), and `glf` pulls in non-CI files such as `.gitlab/changelog_config.yml`.
- Evidence (right twin using `script: [!reference [.x, script]]`): `ConstructorError: could not determine a constructor for the tag '!reference'`, rc=123. With `--data-transform gitlab-ci` the right file prints `ok -- validation done` and the wrong file (`script: *shared`) still fails with `ComposerError: found undefined alias 'shared'`. On `gl-c-opentofu`, `glf | xargs -0 -r cjs --builtin-schema vendor.gitlab-ci --data-transform gitlab-ci` still fails: `ComposerError: expected a single document in the stream ... found another document` for `tests/unit.gitlab-ci.yml` and every `templates/*.yml`, plus schema errors for `.gitlab/changelog_config.yml`.
- Fix: add `--data-transform gitlab-ci`. For component files use the GL-FLOW-18 style PyYAML loader with `yaml.load_all` and report `ComposerError` or `could not find expected` yourself. Narrow `glf` for schema checks to files that are pipeline files, or document the false hits. The same applies to the GL-FLOW-18 script verify.

### GL-FLOW-17 (verify noise)
- Problem: regex `(local|project|remote|file|ref|component):.*\$` is unanchored. `var_file: $[[ inputs.var_file ]]` matches via the suffix `file:`, as do `project:`/`ref:` under `trigger`/`rules`. The doc's allowed list omits `CI_SERVER_FQDN` and `$[[ inputs.* ]]`, which are legitimate.
- Evidence: `gl-c-opentofu` gives 135 hits. The first 19 include `var_file: $[[ inputs.var_file ]]`, `lockfile: $[[ inputs.lockfile ]]`, `project: $CI_PROJECT_PATH`, and `component: $CI_SERVER_FQDN/...@5.2.0`. Almost none is a real finding. The doc's list is "include-time variables", which does not include `CI_SERVER_FQDN` as written.
- Fix: anchor with `^[[:space:]]*-?[[:space:]]*(local|project|remote|file|ref|component):`, exclude `\$\[\[`, restrict to lines under `include:`, and add `CI_SERVER_FQDN`, `CI_SERVER_*` and `inputs.*` to the allowed list.

### GL-FLOW-18 (MUST "every" value contradicted; script verify shares the GL-FLOW-13 bug)
- Problem A: "Quote every `variables:` value" is broken by a good project, and the doc's own loader flags it. The harm is only YAML 1.1 retyping (leading zero, dotted number, `yes/no/on/off`, sexagesimal).
- Evidence A: `v18.sh` on `gl-c-opentofu` prints `templates/plan.yml GITLAB_TOFU_PLAN_WITH_JSON True` (`GITLAB_TOFU_PLAN_WITH_JSON: true`) and `tests/integration-tests/ProviderRelease.gitlab-ci.yml GIT_DEPTH 0` (`GIT_DEPTH: 0`). Both are harmless. On planted fixtures the check works (wrong file prints `OCT 5349`, `VER 1.1`, `Y True`, `P 493`; right file rc=0).
- Problem B: the one-liner needs PyYAML, which is not stdlib (`ModuleNotFoundError: No module named 'yaml'` on this machine without the cached wheel). Dict-form `variables: {X: {value: 5}}` leaves are skipped.
- Problem C: the `check-jsonschema` script verify fails on any file with `!reference` and on multi-doc components (see GL-FLOW-13).
- Fix: MUST for values that YAML 1.1 retypes lossily (leading zero, dotted numerics, bool words, `0x`/sexagesimal, `1e3`). SHOULD for plain integers and `true`/`false`. Declare the PyYAML dependency, or print a not-found message. Use `--data-transform gitlab-ci`.

## Checked, not refuted

GL-FLOW-01 (works on planted fixtures; misses inline `{only: main}` only), GL-FLOW-02 (reading), GL-FLOW-04 (planted fixture: `x.gitlab-ci.yml` hit, root `grep -c` = 0, goes red as intended), GL-FLOW-05 (`grep -A1` prints `when: never` on the exemplar), GL-FLOW-06 (grep lists bare `- when:`; hits `gl-c-secret-detection` line 46 as a justified hit), GL-FLOW-11 (CONSIDER, reading), GL-FLOW-12 (`gitlab-ci-local --preview` ran: child `script` replaced the base array as claimed), GL-FLOW-14 (grep catches `variables: {}` and `needs: []`; misses `{ }` and multi-line `{}`, minor; `needs: []` is a legal idiom, but the doc only calls `variables` hits findings), GL-FLOW-15 (reading), GL-FLOW-16 (reading; schema accepts the mix per doc), GL-FLOW-19 (process rule).

## Could not verify
- GL-FLOW-10 claim that `"/re/"` quoted-slash regex is a substring test: not run on a server, no CI Lint access.
- GL-FLOW-15 creation failure and GL-FLOW-03 tag loss: documented only; need a live 19.x CI Lint.
- Portability: all greps use `-E -n -c -A -B -l`, `xargs -0 -r` (GNU/BSD recent), no `-r`/`-P`/`--include`/`rg`. `git ls-files -z` with `*` crossing `/` confirmed on git 2.43.0.
- `glf` misses includes outside the listed patterns (for example `ci/jobs.yml`, `.gitlab-ci-namespaced.yml` in gl-tbc-python). Not run as a violation, only noted.
