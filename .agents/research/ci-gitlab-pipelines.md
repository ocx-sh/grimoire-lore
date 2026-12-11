---
title: "GitLab pipeline authoring: job selection, composition and ordering (GL-FLOW)"
topic: ci-gitlab-pipelines
model: claude-opus-5-5
consolidates:
  - .agents/research/ci-gitlab-pipelines/gl-rules-workflow.md
  - .agents/research/ci-gitlab-pipelines/gl-include-merge-dag.md
  - .agents/research/ci-audit/gitlab-exemplars.md (grounding)
  - .agents/research/ci-audit/catalog-inventory.md (grounding)
  - .agents/research/ci-audit/fleet-github-shape.md (grounding, scope only)
  - .agents/research/ci-gitlab-components/gl-component-design.md (overlap check)
  - .agents/research/ci-gitlab-components/gl-component-consume.md (overlap check)
date: 2026-12-11
---

# GitLab pipeline authoring (GL-FLOW), as of 2026-12

## Verdict

1. **`rules` only, in every job, under a root `workflow:rules`.** `only`/`except` are deprecated with no removal date, and a pipeline that mixes rule-less jobs with MR rules splits silently between branch and MR pipelines. The schema accepts all of this, so the rule is a reading rule backed by greps.
2. **The hard requirement is the outcome: one pipeline per push, and every pipeline type the project has jobs for is admitted.** The recommended shape is MR pipelines with the open-MR guard; branch-only mode is the named alternative. A project with tag jobs or a Catalog release admits tags. GitLab's documented example drops tag pipelines, so a copied example breaks such a project.
3. **A pipeline's selection logic lives in the root file.** Rules that arrive through `include` or `include:component` cannot turn MR pipelines on. A reusable template ships job rules that are correct in both modes, using the open-MR guard first.
4. **`rules:changes` gets a guard.** It is always true on tags, schedules, web and API runs, and new branches. Pair it with an MR-event `if:`, with `compare_to`, or with earlier `when: never` exclusions. `compare_to` is unreliable on forks and merged-results pipelines (issue 424584 is still open). Mature projects use earlier exclusions, so this is a SHOULD.
5. **An override replaces arrays and merges hashes.** `script`, `rules`, `tags` and `needs` never append. Array reuse goes through `!reference` against a hidden job. YAML anchors never cross files. `variables: {}` never unsets anything.
6. **A `needs` on a job that `rules` can remove carries `optional: true`.** Otherwise pipeline creation fails, and no local tool reproduces the failure.
7. **Quote YAML scalars that a YAML 1.1 parser would retype.** This covers every `variables:` value that reads differently from how it is written, and every `script` item that contains `: `. The `glyaml` parser check catches both.
8. **Local tools are shape checks, not proof of selection.** gitlab-ci-local 4.78.0 and check-jsonschema 0.40.0 miss the workflow drop, the implicit `except: merge_requests`, the always-true `changes`, the include-only MR restriction, `needs` creation failures, octal values and matrix expressions. Selection is proved with a context matrix or a CI Lint dry run. Checkov CKV_GITLABCI_2 is advisory only: it produced 1 false positive and 2 false negatives on 4 fixtures.

## The ruleset

Every grep below assumes this helper. It covers the root file, nested `*.gitlab-ci.yml`, `.gitlab/**` and component templates. Git pathspec `*` crosses `/`. The helper was tested on planted fixtures on 2026-12-11. It misses included files outside these patterns (for example `ci/jobs.yml` in to-be-continuous); add the project's own include paths. It also picks up non-pipeline YAML under `.gitlab/`; read such hits and dismiss them.

```sh
glf() { git ls-files -z -- '*.gitlab-ci.yml' '*.gitlab-ci.yaml' '.gitlab/*.yml' '.gitlab/*.yaml' 'templates/*.yml'; }
```

GL-FLOW-13 and GL-FLOW-18 use one parser check, `glyaml`. It needs PyYAML (`python3 -c 'import yaml'` must succeed; a `ModuleNotFoundError` is not a pass). It composes nodes without constructing them, so `!reference` and multi-document component templates (`spec:` + `---`) parse. It exits non-zero and prints each YAML error (undefined alias, unquoted `*` glob), each `variables:` value whose YAML 1.1 reading differs from its text (also in the `{value: ...}` form), and each `script`/`before_script`/`after_script` item that parsed as a mapping. Tested 2026-12-11: on the wrong fixture it printed `OCT: 012345 is read as 5349`, `VER: 1.10 is read as 1.1`, `Y: yes is read as true`, `P: 0755 is read as 493`, `D: 1.20 is read as 1.2`, one mapping script item, `ComposerError: found undefined alias 'shared'` and a `ScannerError` for `- *.md`. It exited 0 on the right twin and on all 7 GitLab exemplars (`GIT_DEPTH: 0` and `FLAG: true` pass, because they read as written). PyYAML stands in for GitLab's Psych parser; both read YAML 1.1.

```sh
glyaml() { glf | xargs -0 -r python3 -c '
import sys, json, yaml
bad = 0
def leaf(f, k, n):
    global bad
    if isinstance(n, yaml.MappingNode):
        n = next((v for kk, v in n.value if kk.value == "value"), None)
    if not isinstance(n, yaml.ScalarNode) or n.style or n.tag == "tag:yaml.org,2002:str":
        return
    v = yaml.safe_load(n.value)
    if v is not None and json.dumps(v) != n.value:
        bad = 1; print(f"{f}:{n.start_mark.line+1}: {k}: {n.value} is read as {json.dumps(v)}")
def scope(f, m):
    global bad
    for k, v in m.value:
        if k.value == "variables" and isinstance(v, yaml.MappingNode):
            for vk, vv in v.value: leaf(f, vk.value, vv)
        if k.value in ("script", "before_script", "after_script") and isinstance(v, yaml.SequenceNode):
            for it in v.value:
                if isinstance(it, yaml.MappingNode):
                    bad = 1; print(f"{f}:{it.start_mark.line+1}: {k.value} item is a mapping, quote it")
for f in sys.argv[1:]:
    try:
        for d in yaml.compose_all(open(f)):
            if isinstance(d, yaml.MappingNode):
                scope(f, d)
                for _, j in d.value:
                    if isinstance(j, yaml.MappingNode): scope(f, j)
    except yaml.YAMLError as e:
        bad = 1; print(f"{f}: {type(e).__name__}: {str(e).splitlines()[0]}")
sys.exit(bad)'; }
```

### Job selection

**GL-FLOW-01 (MUST).** Write `rules:`. Never write `only:` or `except:`.
- *Why:* both keys are deprecated with no removal date as of 2026-12, and their defaults differ from `rules` ([deprecated keywords](https://docs.gitlab.com/ci/yaml/deprecated_keywords/)). The exemplars show 229 `rules:` against 0 `only`/`except` ([glx] §2).
- *Verify:* `glf | xargs -0 -r grep -n -E '^[[:space:]]+(only|except):'` returns nothing. Read any hit under `spec:inputs` and dismiss it.

**GL-FLOW-02 (MUST).** If any job's rules can match `merge_request_event`, give every job `rules`, set directly or through `extends` or `!reference`.
- *Why:* a job with no rules defaults to `except: merge_requests`, so branch and MR pipelines each run a different half. The schema and Checkov both accept the mix ([job rules](https://docs.gitlab.com/ci/jobs/job_rules/); gl-rules-workflow §2.1, fixture `03-mix`).
- *Verify:* reading heuristic. When `glf | xargs -0 -r grep -l merge_request_event` hits, list the top-level job keys of each file and flag any job without a `rules:` line and without an `extends` that supplies one.

**GL-FLOW-03 (MUST).** Make the root `.gitlab-ci.yml` yield exactly one pipeline per push, and admit every pipeline type the project has jobs for. When any rule can match `merge_request_event`, do this with a `workflow:rules` block. When the project has tag jobs or a Catalog release, that block admits tag pipelines.
- *Recommended block (MR mode), in order:*
  1. `- if: $CI_PIPELINE_SOURCE == "merge_request_event"`
  2. `- if: $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` with `when: never`
  3. `- if: $CI_COMMIT_BRANCH`
  4. `- if: $CI_COMMIT_TAG` (when the project has tag jobs)
- *Branch-mode alternative:* `merge_request_event` with `when: never`, then `$CI_COMMIT_BRANCH`, then `$CI_COMMIT_TAG` if needed. A project with no MR rules and no `workflow:` is already branch-only.
- *Choosing the mode:* use MR mode when the project needs `CI_MERGE_REQUEST_*` variables, merged results, merge trains, or `changes` diffed against the target branch.
- *Why:* rules that match both push and MR start two pipelines on every push to a branch with an open MR. A final bare `when:` is enough to cause this ([job rules](https://docs.gitlab.com/ci/jobs/job_rules/)). The docs' canonical block has no tag clause, and `CI_COMMIT_BRANCH` is unset in tag pipelines ([workflow](https://docs.gitlab.com/ci/yaml/workflow/), [predefined variables](https://docs.gitlab.com/ci/variables/predefined_variables/)). The tag loss is inferred from two documented statements; it was not run on a server. Good projects use other shapes that meet the outcome: `gl-step-runner` admits MR events plus the default branch and has no tag jobs.
- *Verify:* the GL-FLOW-19 context matrix shows one pipeline per row and no missing pipeline type. Grep aid for MR mode, tested 2026-12-11 on planted fixtures and the 7 exemplars. Define `wf() { awk '/^workflow:/{f=1;next} /^[^[:space:]#]/{f=0} f' .gitlab-ci.yml | grep -v -E '^[[:space:]]*#'; }`. Then `wf | grep -A1 CI_OPEN_MERGE_REQUESTS | grep -c -E 'when:[[:space:]]*never'` returns 1. `wf | grep -A1 CI_COMMIT_TAG | grep -c -E 'when:[[:space:]]*never'` returns 0. When the project has tag jobs, `wf | grep -c CI_COMMIT_TAG` returns at least 1. The aid reads one line after each match, so a rule that writes `when:` before `if:` needs a read.

**GL-FLOW-04 (MUST).** Enable MR pipelines in the root file itself. Never expect an `include:` or `include:component` to enable them. A template that offers MR behaviour states in its README that the consumer must add the GL-FLOW-03 block.
- *Why:* "Rules defined in `include:` (for example, with `include:component`) do not satisfy this requirement" ([MR pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)). gitlab-ci-local selects the job anyway, so a local run hides the gap (gl-rules-workflow §2.3).
- *Verify:* if `glf` files other than `.gitlab-ci.yml` mention `merge_request_event`, then `.gitlab-ci.yml` itself must contain `merge_request_event` (check with `grep -c`). A component body never carries `workflow:`; that rule is owned by GL-COMP (gl-component-design rule 3).

**GL-FLOW-05 (SHOULD).** In a reusable template (component or included file), start the rules of any job that can run in MR pipelines with `- if: $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` and `when: never`, or expose a boolean input that selects MR-safe rules.
- *Why:* the template cannot see the consumer's workflow, and this guard is duplicate-safe in both modes. Exemplar: `gl-c-secret-detection/templates/secret-detection.yml:36-43`, toggled by `enable_mr_pipelines` (:53) ([glx] §2).
- *Verify:* `git ls-files -z -- 'templates/*.yml' | xargs -0 -r grep -n -A1 'CI_OPEN_MERGE_REQUESTS'` shows `when: never` for each MR-capable job.

**GL-FLOW-06 (MUST).** Order every `rules` list most-specific first, with `when: never` exclusions before broad accepts. End a list with a bare `- when:` only when the job must run in every pipeline type the workflow admits.
- *Why:* the first matching rule ends evaluation. A broad `if: $CI_COMMIT_BRANCH` placed before `== "main"` plus `when: never` selects the job on main (fixture `08-ordering`). A bare final `when:` also matches MR and push alike ([job rules](https://docs.gitlab.com/ci/jobs/job_rules/)).
- *Verify:* `glf | xargs -0 -r grep -n -E '^[[:space:]]*-[[:space:]]+when:'`. Justify each hit. Reading heuristic: no earlier `if:` subsumes a later `when: never`.

**GL-FLOW-07 (SHOULD).** Guard every `rules:changes`. A guard is one of: `if: $CI_PIPELINE_SOURCE == "merge_request_event"` on the same rule; `compare_to`; or earlier rules in the list (or the workflow) that exclude each pipeline type where an always-true `changes` would run the job wrongly, such as `if: $CI_COMMIT_TAG` with `when: never`. Do not rely on `compare_to` in projects that accept fork MRs or use merged-results pipelines.
- *Why:* `changes` "always evaluates to true" for new branches and for tag, scheduled and manual pipelines ([YAML reference](https://docs.gitlab.com/ci/yaml/), [job troubleshooting](https://docs.gitlab.com/ci/jobs/job_troubleshooting/)). `compare_to` resolves in the fork; [issue 424584](https://gitlab.com/gitlab-org/gitlab/-/issues/424584) was open (Backlog) when re-checked 2026-12-11. SHOULD, not MUST: `gl-c-opentofu/.gitlab-ci.yml` has 11 bare `- changes:` rules (for example :39, :584) behind earlier tag and schedule exclusions, and the extra runs are harmless for image and test jobs. A merge-gating job filtered by `changes` is GL-FLOW-11.
- *Verify:* reading heuristic. List the hits with `glf | xargs -0 -r grep -n -B3 -E '^[[:space:]]*-?[[:space:]]*changes:'`. For each hit, find the same-rule `if:` or `compare_to:`, or read the earlier rules of the list and the workflow for the exclusions.

**GL-FLOW-08 (SHOULD).** Write `changes` paths without a leading `./`, without `//`, and without a trailing slash in path variables. Double-quote globs that start with `*`. Keep at most 50 patterns per rule. Use `changes:regexp` only on GitLab 19.2+ servers (as of 2026-12): anchor it with `\A...\z`, keep it at 255 characters or fewer, and never combine it with `paths`.
- *Why:* "Paths are matched with exact string comparison", so `./` and `//` never match (gl-rules-workflow §2, [YAML reference](https://docs.gitlab.com/ci/yaml/)). An unquoted leading `*` is a YAML alias and fails the parse. After the 50,000th check, rules with patterned globs always match; the page states the 50-pattern cap without saying what happens past it (yaml/_index.md, `rules:changes`, re-read 2026-12-11).
- *Verify:* the command below prints items of `changes:` blocks (inline lists and `paths:` lists) that start with `./`, contain `//`, end in `/`, or start with an unquoted `*`. It ignores `script` and `artifacts:paths` lines. Tested 2026-12-11: it printed all five planted wrong items, nothing on the right twin, and two real items in `gl-c-opentofu/.gitlab-ci.yml:586-587`. The unquoted-`*` case also fails `glyaml`. Then `glf | xargs -0 -r grep -n 'regexp:'`, and confirm the server version.
  ```sh
  glf | xargs -0 -r awk '/changes:/{f=1; if ($0 ~ /\[/) print FILENAME":"FNR": "$0; next} f && /^[[:space:]]*(paths|compare_to):/{next} f && /^[[:space:]]*-[[:space:]]/ && !/:[[:space:]]/{print FILENAME":"FNR": "$0; next} {f=0}' | grep -E '(^|[[:space:]"[,-])\./|//|/"?[[:space:]]*$|-[[:space:]]+\*'
  ```

**GL-FLOW-09 (SHOULD).** State `allow_failure:` on every `when: manual` rule and on every `when: manual` job. A deliberately blocking manual gate (apply, destroy) may rely on the rules default of `false`; it then carries a comment that says so.
- *Why:* inside `rules`, a manual job defaults to `allow_failure: false`. That blocks the pipeline, and a "Pipelines must succeed" MR cannot merge. A job-level `when: manual` defaults to `true` ([YAML `rules:when`](https://docs.gitlab.com/ci/yaml/), [job control](https://docs.gitlab.com/ci/jobs/job_control/)). SHOULD, not MUST: `gl-c-opentofu/templates/apply.yml:110` and seven more templates default `rules` to `[{when: manual}]` on purpose, so apply and destroy block.
- *Verify:* `glf | xargs -0 -r grep -n -B2 -A2 -E 'when:[[:space:]]*manual'`. Each hit shows an `allow_failure:` in the same rule or job (before or after the `when:` line), or a comment naming the blocking intent. Tested 2026-12-11: the window shows `allow_failure: true` written above `when: manual`, which `-A2` alone hid.

**GL-FLOW-10 (MUST).** Compare `$CI_PIPELINE_SOURCE` only with documented values (`merge_request_event`, never `merge_request`). Detect tags with `$CI_COMMIT_TAG`, never with a source value. Give `=~` and `!~` a regular expression on the right: a bare `/regex/`, a variable that holds one, or a quoted string whose whole content is `/regex/`. Never a quoted plain string.
- *Why:* an unknown value or `"tag"` never matches, and nothing reports it. "If the right side of the comparison is not a valid regular expression enclosed with `/` characters", the test is a substring test: `"23" =~ "1234"` is true ([job rules](https://docs.gitlab.com/ci/jobs/job_rules/)). GitLab converts any right-hand string of the form `/.../` into a regex (`Lexeme::Pattern.build_and_evaluate`, called from `gems/gitlab-ci-config/lib/gitlab/ci/pipeline/expression/lexeme/matches.rb`, read on master 2026-12-11). So to-be-continuous's `=~ "/\[(ci skip|...)\]/"` (`gl-tbc-python/templates/gitlab-ci-python.yml:313`) is a regex. That was read from source, not run.
- *Verify:* two greps, both tested 2026-12-11. They went red on planted wrong values: `"tag"` beside a valid `"push"` on one line, `"merge_request"`, reversed operands, and `=~ "abc"`. They returned nothing on the right twin and on all 7 exemplars, including shell `[[ =~ ]]` in `script` and tbc's quoted `"/re/"`.
  - Sources: `glf | xargs -0 -r grep -n -o -E 'CI_PIPELINE_SOURCE[[:space:]]*[!=]=[[:space:]]*"[^"]*"|"[^"]*"[[:space:]]*[!=]=[[:space:]]*\$CI_PIPELINE_SOURCE' | grep -v -E '"(api|chat|external|external_pull_request_event|merge_request_event|ondemand_dast_scan|ondemand_dast_validation|parent_pipeline|pipeline|push|schedule|security_orchestration_policy|trigger|web|webide)"'` returns nothing. Single-quoted literals need a read.
  - Regex operands: `glf | xargs -0 -r grep -n -E "^[[:space:]-]*if:.*[!=]~[[:space:]]*['\"][^/]"` returns nothing.

**GL-FLOW-11 (CONSIDER).** Do not filter a job whose result gates merging out of the pipeline by `changes` alone.
- *Why:* an absent job cannot fail. This is the GitLab twin of the GitHub path-filter trap. It is argued in gl-rules-workflow §2.4 and has no measurement, so it ships as CONSIDER.
- *Verify:* reading heuristic. For each job named in the merge-check policy, confirm that no rule removes it on an MR.

### Composition and ordering

**GL-FLOW-12 (MUST).** Never override an included or extended job's array key (`script`, `before_script`, `after_script`, `rules`, `tags`, `needs`) expecting it to append.
- *How to reuse instead:* the template exposes the array on a hidden job, and the consumer writes `script: [!reference [.name-script, script], ...]`. A job cannot `!reference` its own key.
- *Why:* hashes deep-merge, but "you cannot add or modify individual items in an array". The last file wins, and the main file merges last ([includes](https://docs.gitlab.com/ci/yaml/includes/), [yaml_optimization](https://docs.gitlab.com/ci/yaml/yaml_optimization/)). In the experiment, `preview.out` lost both base script lines and the `main` rule.
- *Verify:* render the merged configuration with the pipeline editor's "Full configuration" view or `gitlab-ci-local --preview`. This preview is faithful for merge order. Read the merged arrays of every overridden job.

**GL-FLOW-13 (MUST).** Never alias a YAML anchor that another file defines. Share configuration across files with `extends` (hashes) or `!reference` (arrays).
- *Why:* anchors "are only valid in the file they were defined in". The result is a parse error, not a warning ([yaml_optimization](https://docs.gitlab.com/ci/yaml/yaml_optimization/); experiment2: `unidentified alias "shared"`).
- *Verify:* `glyaml` prints `ComposerError: found undefined alias` for the file and exits non-zero (tested 2026-12-11; it passes `!reference` and multi-document component templates). Plain `check-jsonschema --builtin-schema vendor.gitlab-ci` is not used here: it fails on `!reference` (`ConstructorError`) and on component templates even with `--data-transform gitlab-ci`.

**GL-FLOW-14 (MUST).** Never write `variables: {}` (or `[]`) to drop inherited keys. Prefer a hidden job that does not carry the key. Where `null` is used, add a comment that names issue 440468, and allowlist that key in schema checks.
- *Why:* `{}` keeps inherited variables. `null` unsets them, but the vendor schema and gitlab-ci-local reject it, and [issue 440468](https://gitlab.com/gitlab-org/gitlab/-/issues/440468) was open (Backlog, `workflow::planning breakdown`) when re-checked 2026-12-11 ([yaml_optimization](https://docs.gitlab.com/ci/yaml/yaml_optimization/); experiment4).
- *Verify:* `glf | xargs -0 -r grep -n -E '^[[:space:]]+(variables|needs|tags|rules):[[:space:]]*(\{\}|\[\])[[:space:]]*$'`. For `variables`, each hit is a finding unless the job has no `extends`.

**GL-FLOW-15 (MUST).** Mark every `needs:` entry whose target job `rules` can remove with `optional: true`, or give both jobs identical rules. `needs:parallel:matrix` cannot be combined with `optional`.
- *Why:* otherwise pipeline creation fails with `'<job>' does not exist in the pipeline` ([needs](https://docs.gitlab.com/ci/yaml/needs/)). gitlab-ci-local ran the dependent job anyway (experiment5).
- *Verify:* reading heuristic. Follow each `needs` target to its `rules`. Then run a CI Lint dry run on the committed file: `GET /projects/:id/ci/lint?content_ref=<branch>&dry_run=true&dry_run_ref=<ref where the rule is false>`. For uncommitted content, `POST /projects/:id/ci/lint` with the JSON body `{"content": ..., "dry_run": true, "ref": ...}` ([lint API](https://docs.gitlab.com/api/lint/); `ref` on the GET form is deprecated).

**GL-FLOW-16 (SHOULD).** Never combine `needs` and `dependencies` in one job. To skip downloads, use `needs: [{job: X, artifacts: false}]`, or `dependencies: []` in stage-ordered jobs.
- *Why:* the docs say "should not combine" ([keyword reference](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md)). The schema and gitlab-ci-local both accept the mix (fixture `.gitlab-ci4.yml`).
- *Verify:* `glf | xargs -0 -r grep -n -E '^[[:space:]]+dependencies:'`. Read each hit for a sibling `needs:`.

**GL-FLOW-17 (SHOULD).** Use only include-time variables in `include:` values: project, group and instance variables, `CI_PROJECT_*`, `CI_COMMIT_REF_NAME`, `CI_PIPELINE_SOURCE`, `CI_PIPELINE_TRIGGERED`, trigger, schedule and manual-run variables, and, for `include:component`, `CI_SERVER_FQDN` and `CI_COMMIT_SHA`. Inside a component template, `$[[ inputs.* ]]` is also fine. Never use file-level or job `variables:`.
- *Why:* "Includes are evaluated before jobs", so the value is empty ([includes](https://docs.gitlab.com/ci/yaml/includes/)). The component docs use `$CI_SERVER_FQDN` and `$CI_COMMIT_SHA` in `include:component` ([components](https://docs.gitlab.com/ci/components/), doc lines 159 and 378 on master, 2026-12-11).
- *Verify:* the command below scans only top-level `include:` blocks and drops allowed variables and inputs. Read each remaining hit. Tested 2026-12-11: it flagged a planted `project: $MYVAR` and left 2 hits in `gl-c-opentofu` (`ref: $CI_COMMIT_SHA` under `include:rules:exists`) for a read, down from 135.
  ```sh
  glf | xargs -0 -r awk '/^include:/{f=1;next} /^[^[:space:]#]/{f=0} f{print FILENAME":"FNR": "$0}' | grep -E '(local|project|remote|file|ref|component):[^#]*\$' | grep -v -E '\$\{?(CI_PROJECT_[A-Z_]+|CI_COMMIT_REF_NAME|CI_PIPELINE_SOURCE|CI_PIPELINE_TRIGGERED|CI_SERVER_FQDN)\b|component:.*CI_COMMIT_SHA|\$\[\['
  ```

### YAML scalars

**GL-FLOW-18 (MUST).** Quote every `variables:` value that YAML 1.1 reads differently from how it is written: leading zeros (`0755`), dotted numbers (`1.10`), `yes`/`no`/`on`/`off`, `0x` and sexagesimal (`1:30`) forms. Wrap any `script` item that contains `: ` in quotes as a whole command, or write it as a `|` block. Quoting the remaining values (plain integers such as `0`, and `true`/`false`) is a SHOULD.
- *Why:* GitLab parses YAML 1.1, so `012345` becomes 5349 and `1.10` becomes 1.1 ([variables](https://docs.gitlab.com/ci/variables/), [yaml.org int](https://yaml.org/type/int.html)). gitlab-ci-local renders `12345`, so its preview hides the bug. `- echo Result: ok` is a mapping, not a command ([script](https://docs.gitlab.com/ci/yaml/script/)). Shell inside the command belongs to SH-CI-28/29/33. The MUST is limited to lossy forms because good projects leave `GIT_DEPTH: 0` and `GITLAB_TOFU_PLAN_WITH_JSON: true` unquoted (`gl-c-opentofu`), and those read back as written.
- *Verify:* `glyaml` exits 0. It prints each lossy `variables` value and each mapping-shaped `script` item (tested 2026-12-11, output in the helper note above).

### Proof

**GL-FLOW-19 (MUST).** Prove job selection with a context matrix: push without MR, push with MR open, MR event, tag, schedule. Fill it by reading the rules, or by running a CI Lint dry run per ref.
- *What is not proof:* gitlab-ci-local, schema validation and Checkov CKV_GITLABCI_2 never prove selection. A Checkov finding is checked against GL-FLOW-03, not auto-suppressed or auto-trusted.
- *Why:* gitlab-ci-local 4.78.0 does not model the items listed in Verdict point 8. CKV_GITLABCI_2 is a string-prefix heuristic, with 1 false positive and 2 false negatives on 4 fixtures (gl-rules-workflow §2.7).
- *Verify:* the change description carries the matrix, or the CI Lint dry-run output.

### Dated facts

| fact | value | URL | source date |
|---|---|---|---|
| `only`/`except` status | deprecated, no removal milestone | https://docs.gitlab.com/ci/yaml/deprecated_keywords/ | fetched 2026-12-11 |
| `rules:changes:regexp` | introduced 19.2; 255 chars; 50 ms per path, 2 s total | https://docs.gitlab.com/ci/yaml/ | 2026-12-11 |
| `rules:changes` limits | 50 patterns per section; 50,000 checks, after which patterned globs always match (the 10,000 to 50,000 change in 17.7 is documented for `rules:exists` only) | https://docs.gitlab.com/ci/yaml/ | 2026-12-11 |
| `compare_to` with variables | since 17.2 | https://docs.gitlab.com/ci/yaml/ | 2026-12-11 |
| issue 424584 (`compare_to` forks) | open, Backlog, `backlog::prospective`, updated 2025-10-08 | https://gitlab.com/gitlab-org/gitlab/-/issues/424584 | API re-check 2026-12-11 |
| issue 440468 (`null` unset) | open, Backlog, `workflow::planning breakdown`, updated 2026-11-12 | https://gitlab.com/gitlab-org/gitlab/-/issues/440468 | API re-check 2026-12-11 |
| `manual_confirmation` | 17.1; environment stop 18.3 | https://docs.gitlab.com/ci/yaml/ | 2026-12-11 |
| `$CI_OPEN_MERGE_REQUESTS` | up to four MRs; branch and MR pipelines only | https://docs.gitlab.com/ci/variables/predefined_variables/ | 2026-12-11 |
| include limits | 150 per pipeline, nested and duplicates counted ("duplicated includes count towards the limit", lines 223-227); 30 s to resolve | https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md | master 2026-12-11 |
| CI Lint dry run | GET takes `content_ref`, `dry_run`, `dry_run_ref` (`ref`, `sha` deprecated); POST takes `content` (required), `dry_run`, `ref` in the body | https://docs.gitlab.com/api/lint/ | master 2026-12-11 |
| quoted `"/re/"` on the right of `=~` | converted to a regex by `Lexeme::Pattern.build_and_evaluate` | https://gitlab.com/gitlab-org/gitlab/-/raw/master/gems/gitlab-ci-config/lib/gitlab/ci/pipeline/expression/lexeme/matches.rb | master 2026-12-11 |
| `include:cache` | `remote` only; experiment 18.9, GA 19.0; `true` = 1 h, range 1 min to 1 day | same | master 2026-12-11 |
| `include:integrity` | introduced 17.9 (trust rule owned by GL-CAT) | same | master 2026-12-11 |
| `needs` per job | 50 | https://docs.gitlab.com/administration/cicd/limits/ | 2026-12-11 |
| `extends` depth | 11 hard, 3 advised | https://docs.gitlab.com/ci/yaml/yaml_optimization/ | 2026-12-11 |
| `!reference` nesting | 10 in `script`/`before_script`/`after_script` | same | 2026-12-11 |
| `parallel:matrix` | 200 permutations; job name 255 chars; `value`/`alias` 19.7 behind default-off flag | https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md | master 2026-12-11 |
| `$[[ matrix.X ]]` | introduced 18.6, only in `needs:parallel:matrix` | https://docs.gitlab.com/ci/yaml/matrix_expressions/ | 2026-12-11 |
| YAML file limits | 2 MB, depth 100 | https://docs.gitlab.com/administration/cicd/limits/ | 2026-12-11 |
| measured tools | gitlab-ci-local 4.78.0, check-jsonschema 0.40.0, Checkov 3.4.14, PyYAML 6.0.4 | dives' scratch | 2026-12-11 |

## Applied to the fleet

**Fleet: not applicable. Every rule is a new commitment.** The fleet has 0 GitLab pipeline files. `find /home/mherwig/dev -maxdepth 7 ( -name node_modules -o -name target -o -name worktrees ) -prune -o ( -name '.gitlab-ci.y*ml' -o -path '*/.gitlab/ci/*' -o -name func.yml ) -print | wc -l` returned 0 (2026-12-11), which matches the frame and the GitHub-only scope of [shape]. All 19 rules apply only when a fleet repository adopts GitLab.

**Catalog (this repository).** The catalog has 0 GitLab job-selection, include or `needs` rows ([cat] line 348). `shell-quality` and `telemetry-quality` load on `.gitlab-ci.yml` ([cat] line 34), but they own only shell (SH-CI-28/29/33) and trace context. GL-FLOW-18 cites SH-CI for shell and adds the YAML-level half.

**The public GitLab corpus.** The frame names it the GitLab grounding. Re-read on 2026-12-11; the findings come from reading, not from runs.

| rule | status | evidence |
|---|---|---|
| GL-FLOW-01 | satisfied | 0 `only`/`except` in 82 templates ([glx] §2) and in 7 root CI files (grep, 2026-12-11) |
| GL-FLOW-02 | **violated** | `gl-c-secret-detection/.gitlab-ci.yml` (9a58299, 2026-11-26): jobs at :16 and :38 carry MR rules, but `check-readme` (:63-65) has no `rules` |
| GL-FLOW-03 | **violated** | Same file: no `workflow:`. `check-description` rules `$CI_SERVER_HOST =~ /gitlab.com/` (:58-59) match both push and MR, so a push with an open MR creates a branch pipeline (`check-description`, `check-readme`) beside the MR pipeline. |
| GL-FLOW-03 | **violated** | `gl-c-opentofu/.gitlab-ci.yml:19-24` (62da55c): the workflow admits MR events and `CI_COMMIT_REF_PROTECTED == "true"` without the open-MR guard, so a protected branch with an open MR gets two pipelines |
| GL-FLOW-03 | satisfied (branch mode) | `gl-c-script/.gitlab-ci.yml:2-4`: `$CI_COMMIT_BRANCH` only, and the project has no tag jobs |
| GL-FLOW-03 | satisfied (other shape) | `gl-step-runner/.gitlab-ci.yml:12-22` (5404b74): MR events plus the default branch, no tag jobs; one pipeline per push |
| GL-FLOW-05 | satisfied | `gl-c-secret-detection/templates/secret-detection.yml:36-43` |
| GL-FLOW-08 | **violated** | `gl-c-opentofu/.gitlab-ci.yml:586-587` (62da55c): `changes` items `./.gitlab/scripts/generate-release-notes.sh` and `./.gitlab/release-notes.md.template` never match, so edits to those files do not select the job (GL-FLOW-08 awk, 2026-12-11) |
| GL-FLOW-12 | adopted widely | 150 `extends` and 149 `!reference` across the templates ([glx] §2) |

## AI-agent failure modes

Ranked by how often each class bites, from the dives' AI-agent tables.

1. **Habits from other CI systems and from stale training data.**
   - Mistakes: writes `only: [main]` or `only: [merge_requests]`; ends a list with `- when: always` "to run everywhere"; writes `changes: ["./src/**"]`; invents `workflow:rules:allow_failure` or `needs`.
   - Catch: GL-FLOW-01, -06 and -08 greps; for workflow keys, the allowed list in GL-FLOW-03.
2. **Assuming composition appends.**
   - Mistakes: expects a consumer `script:` or an `extends` child to add to the template's array (as GitHub composite steps do); writes `variables: {}` to "reset" a job.
   - Catch: render the merged configuration (GL-FLOW-12) and grep it for the template's command; GL-FLOW-14 grep.
3. **Copying a minimal docs example as complete.**
   - Mistakes: pastes GitLab's three-line workflow block and loses tag pipelines; adds an MR rule inside a component and calls MR support done.
   - Catch: GL-FLOW-03 context matrix and tag grep aid; GL-FLOW-04 root-file check.
4. **Plausible but wrong literals.**
   - Mistakes: `$CI_PIPELINE_SOURCE == "merge_request"` or `== "tag"`; `$VAR =~ "regex"`; unquoted `0755` or `1.10`; `- echo Result: ok`.
   - Catch: GL-FLOW-10 greps; the `glyaml` check (GL-FLOW-13, -18).
5. **Trusting a local green.**
   - Mistakes: cites `gitlab-ci-local` or schema validation as proof that selection, `needs`, octal values or MR enablement work; treats a Checkov pass or fail as a verdict.
   - Catch: GL-FLOW-19 context matrix or a CI Lint dry run.
6. **Treating `needs` as harmless.**
   - Mistakes: adds `needs: [build]` while `build` has `rules`; adds `needs` and `dependencies` together, a habit from before GitLab 12.2.
   - Catch: GL-FLOW-15 reading plus a Lint dry run; GL-FLOW-16 grep.

## Open questions

**Needs an owner decision**
- None blocking. The MR-mode default (GL-FLOW-03) is a platform decision made here. Overrule it if the catalog should prefer branch mode for simplicity on fork-heavy projects.

**Deserves another research round**
- *gl-lint-calibration (ci-testing):* run the CI Lint API with a token. Confirm three facts on a live 19.x server: the workflow drop, the creation failure from `needs` on a rule-removed job, and the YAML 1.1 octal reading. All three are documented, but none was run.
- *gl-required-checks (new):* does "Pipelines must succeed", or the setting that treats skipped pipelines as successful, pass an MR whose gating job `changes` filtered out? This would settle GL-FLOW-11.
- *gl-downstream (deferred, next):* the `parent_pipeline` and `pipeline` sources, and the rules a child config needs. GL-FLOW-10 lists them but does not test them.
- *gl-cancel-timeout-retry (deferred, next):* the `interruptible` and `resource_group` interplay with the GL-FLOW-03 modes.

## Conflicts resolved

1. **Docs' canonical workflow block versus the dive's tag clause.** Resolved: add `$CI_COMMIT_TAG`. The docs block is a minimal illustration, and a tag-gated Catalog release needs a tag pipeline.
2. **MR mode versus branch mode** (the dive said "decide by need"). Resolved: MR mode is the default, because `changes` diffing, merged results and merge trains need `merge_request_event`. Branch mode is the named alternative.
3. **Checkov as a gate** (map row gl-lint-reality, scout glp:ci-config-scanners) versus the measured 1 false positive and 2 false negatives. Resolved: advisory only (GL-FLOW-19). GL-GATE owns the gate choice.
4. **gitlab-ci-local as evidence.** The map's ci-local-execution premise and gl-component-consume rule 12 use `--preview`; the dives measured its blind spots. Resolved: the preview is accepted only as a merge renderer (GL-FLOW-12), never as proof of selection or values (GL-FLOW-18, -19).
5. **`null` unset.** The docs say "must assign `null`", but the schema and gitlab-ci-local reject it, and gl-component-design uses `[{when: on_success}]` for `rules` inputs. Resolved: `{}` is never allowed; restructuring is preferred; `null` is allowed with an issue-440468 comment and a schema allowlist; component inputs follow GL-COMP.
6. **Include limit wording** differs across three pages. Resolved: one limit of 150, counting nested includes and duplicates.
7. **gitlab-ci-local's manual-job listing** (`allow_failure: false` for a job-level `when: manual`) versus the docs' default of `true`. Resolved: the docs win, and GL-FLOW-09 removes the dependence on defaults.
8. **Ownership overlap with ci-gitlab-components.** Resolved: GL-COMP owns "no `workflow:` in a component body". GL-FLOW owns root-file MR enablement (-04), the template open-MR guard (-05) and array replacement (-12), which GL-COMP and GL-CAT cite.
9. **Strict MUSTs versus mature exemplars** (refute-checks, 2026-12-11). `gl-step-runner`, `gl-c-opentofu` and `gl-c-markdownlint` broke the literal text of GL-FLOW-03, -07, -09 and -18 while avoiding the failure each rule targets. Resolved: GL-FLOW-03 states the outcome as the MUST; GL-FLOW-18 keeps MUST only for lossy values; GL-FLOW-07 and -09 drop to SHOULD with named carve-outs.

## Sub-artifacts

- [gl-rules-workflow.md](ci-gitlab-pipelines/gl-rules-workflow.md): `rules` versus `only`/`except`, `workflow:rules`, duplicate pipelines, `rules:changes`, manual jobs, pipeline source values, Checkov and gitlab-ci-local calibration.
- [gl-include-merge-dag.md](ci-gitlab-pipelines/gl-include-merge-dag.md): include merge order and limits, `extends`, anchors, `!reference`, `null`, `needs`, `dependencies`, matrix, YAML quoting traps.
- [scratch/](ci-gitlab-pipelines/scratch/): fixtures, the gitlab-ci-local context matrix, Checkov and schema outputs, include experiments.

## Key sources

- https://docs.gitlab.com/ci/jobs/job_rules/
- https://docs.gitlab.com/ci/yaml/workflow/
- https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/
- https://docs.gitlab.com/ci/yaml/deprecated_keywords/
- https://docs.gitlab.com/ci/yaml/
- https://docs.gitlab.com/ci/jobs/job_troubleshooting/
- https://docs.gitlab.com/ci/variables/predefined_variables/
- https://docs.gitlab.com/ci/yaml/includes/
- https://docs.gitlab.com/ci/yaml/yaml_optimization/
- https://docs.gitlab.com/ci/yaml/needs/
- https://docs.gitlab.com/ci/yaml/script/
- https://docs.gitlab.com/ci/variables/
- https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md
- https://gitlab.com/gitlab-org/gitlab/-/issues/424584
- https://gitlab.com/gitlab-org/gitlab/-/issues/440468

[glx]: ci-audit/gitlab-exemplars.md
[cat]: ci-audit/catalog-inventory.md
[shape]: ci-audit/fleet-github-shape.md

## Revision log

**2026-12-11**, after [refute-facts.md](ci-gitlab-pipelines/refute-facts.md) and [refute-checks.md](ci-gitlab-pipelines/refute-checks.md). No rule was deleted and no ID was renumbered; no ID is retired. Every replacement command below was re-run from this file's text on planted wrong and right fixtures and on the 7 GitLab exemplars, and went red and green as stated.

Fact lens:
- *`rules:changes` limits row:* **accepted.** Re-read yaml/_index.md: the 10,000 to 50,000 note sits under `rules:exists`. The row now says so.
- *GL-FLOW-08 Why:* **accepted.** Only the 50,000-check limit "always match"es; the 50-pattern cap has no stated overflow. The Why now quotes the exact-string-comparison text and states both limits as the page does.
- *GL-FLOW-15 CI Lint call:* **accepted.** Re-fetched doc/api/lint.md: GET takes `content_ref`, `dry_run`, `dry_run_ref`; POST needs `content` in the body. Verify rewritten; a Dated facts row added.
- *Could not verify, "duplicates counted":* settled. yaml/_index.md:226-227 says "duplicated includes count towards the limit"; the row now cites it.

Verification lens:
- *GL-FLOW-03:* **accepted, both parts.** The count of 2 went green on a block that dropped tags and lacked the guard. `gl-step-runner` meets the purpose with another shape. The MUST now states the outcome (one pipeline per push, every needed type admitted), with tags required only when the project has tag jobs or a Catalog release. Verify is the GL-FLOW-19 matrix, plus a whole-rule grep aid that strips comments and checks `when: never` after the guard and its absence after the tag line. Fleet row added for `gl-step-runner`.
- *GL-FLOW-07:* **accepted.** `gl-c-opentofu` guards `changes` with earlier tag and schedule exclusions. Demoted to SHOULD; earlier `when: never` exclusions count as a guard; verify is now a named reading heuristic.
- *GL-FLOW-08 verify:* **accepted.** Replaced with an awk that reads only `changes:` blocks. It caught all five planted wrong items, ignored `./gradlew` script lines and `artifacts:paths`, and found a real violation in `gl-c-opentofu/.gitlab-ci.yml:586-587` (new fleet row).
- *GL-FLOW-09:* **accepted.** Verify widened to `-B2 -A2`. Demoted to SHOULD with a commented carve-out for deliberately blocking manual gates (opentofu apply and destroy templates).
- *GL-FLOW-10:* **accepted, all three parts.** Source grep now extracts each literal (`-o`) and covers reversed operands. The `=~` grep is limited to `if:` lines and allows a quoted string that starts with `/`. Part C was settled from GitLab source: `matches.rb` passes any right-hand string through `Lexeme::Pattern.build_and_evaluate`, so a quoted `"/re/"` is a regex. Rule text and a Dated facts row now say so.
- *GL-FLOW-13 verify:* **accepted.** `check-jsonschema` dropped as this rule's check. A shared `glyaml` helper composes YAML nodes, so it handles `!reference` and multi-document component templates. It reports the undefined alias and stays green on all 7 exemplars.
- *GL-FLOW-17 verify:* **accepted.** Scoped to top-level `include:` blocks. `CI_PIPELINE_TRIGGERED`, manual-run variables, and `CI_SERVER_FQDN` / `CI_COMMIT_SHA` for `include:component` (components docs lines 159 and 378) were added to the allowed list. `$[[ inputs.* ]]` is excluded. `gl-c-opentofu` hits fell from 135 to 2, and both need a read. The refuter's broader `CI_SERVER_*` was **rejected**: only `CI_SERVER_FQDN` has a documented include use.
- *GL-FLOW-18:* **accepted, all three parts.** The MUST now covers only values that YAML 1.1 reads differently from their text. Plain integers and `true`/`false` are SHOULD. The check moved to `glyaml`, which flags only lossy values, reads the `{value: ...}` form, declares the PyYAML dependency, and replaces the `check-jsonschema` script check with a mapping-item test. The refuter's `1e3` example was **rejected**: PyYAML reads `1e3` as a string, and we have no Psych run showing a retype, so it is not listed.
- *Note, `glf` misses includes outside its patterns:* **accepted** as a documented limit of the helper. The patterns are unchanged.

Severity after revision: MUST 01, 02, 03, 04, 06, 10, 12, 13, 14, 15, 18, 19; SHOULD 05, 07, 08, 09, 16, 17; CONSIDER 11.
