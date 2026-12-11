---
title: "GitLab pipeline authoring: job selection, composition, ordering, merge gating, downstream pipelines and deploy safety (GL-FLOW)"
topic: ci-gitlab-pipelines
model: claude-opus-5-5
consolidates:
  - .agents/research/ci-gitlab-pipelines/gl-rules-workflow.md
  - .agents/research/ci-gitlab-pipelines/gl-include-merge-dag.md
  - .agents/research/ci-gitlab-pipelines/gl-required-checks.md (wave 2)
  - .agents/research/ci-gitlab-pipelines/gl-downstream.md (wave 2)
  - .agents/research/ci-gitlab-pipelines/gl-cancel-timeout-retry.md (wave 2)
  - .agents/research/ci-gitlab-pipelines/refute-facts.md
  - .agents/research/ci-gitlab-pipelines/refute-checks.md
  - .agents/research/ci-testing/gl-lint-live.md (grounding; settles the wave-1 lint-calibration question)
  - .agents/research/ci-audit/gitlab-exemplars.md (grounding)
  - .agents/research/ci-audit/catalog-inventory.md (grounding)
  - .agents/research/ci-audit/fleet-github-shape.md (grounding, scope only)
  - .agents/research/ci-gitlab-components/gl-component-design.md (overlap check)
  - .agents/research/ci-gitlab-components/gl-component-consume.md (overlap check)
date: 2026-12-11
revised: 2026-12-11 (wave 2)
---

# GitLab pipeline authoring (GL-FLOW), as of 2026-12

## Verdict

1. **`rules` only, in every job, under a root `workflow:rules`.** `only`/`except` are deprecated with no removal date, and a pipeline that mixes rule-less jobs with MR rules splits silently between branch and MR pipelines. The schema accepts all of this, so the rule is a reading rule backed by greps.
2. **The hard requirement is the outcome: one pipeline per push, and every pipeline type the project has jobs for is admitted.** The recommended shape is MR pipelines with the open-MR guard, measured on CE 19.6.3 to give one pipeline per commit. The guard is never written without the MR-event accept rule above it: alone it suppresses the branch pipeline and nothing replaces it. Branch-only mode is the named alternative. A project with tag jobs or a Catalog release admits tags.
3. **A pipeline's selection logic lives in the root file.** Rules that arrive through `include` or `include:component` cannot turn MR pipelines on. A reusable template ships job rules that are correct in both modes, using the open-MR guard first.
4. **`rules:changes` gets a guard.** It is always true on tags, schedules, web and API runs, and new branches. Pair it with an MR-event `if:`, with `compare_to`, or with earlier `when: never` exclusions. `compare_to` is unreliable on forks and merged-results pipelines (issue 424584 is still open).
5. **An override replaces arrays and merges hashes.** `script`, `rules`, `tags` and `needs` never append. Array reuse goes through `!reference` against a hidden job. YAML anchors never cross files. `variables: {}` never unsets anything.
6. **A `needs` on a job that `rules` can remove carries `optional: true`.** Otherwise pipeline creation fails. A CI Lint dry run catches it; static lint and every local tool miss it.
7. **Quote YAML scalars that a YAML 1.1 parser would retype.** The server itself reads `0755` as 493 and `1:30` as 5400 and still answers `valid: true`. The `glyaml` parser check catches these before push.
8. **Local tools are shape checks, not proof.** gitlab-ci-local 4.78.0 and check-jsonschema 0.40.0 miss the workflow drop, the implicit `except: merge_requests`, the always-true `changes`, the include-only MR restriction, `needs` creation failures, octal values and matrix expressions. gitlab-ci-local also ignores `timeout`, `retry`, `interruptible`, `auto_cancel` and `resource_group`. Selection is proved with a context matrix or a CI Lint dry run per ref. Checkov CKV_GITLABCI_2 is advisory only.
9. **The merge gate is the whole pipeline's status, nothing finer.** Turn "Pipelines must succeed" on, keep "Skipped pipelines are considered successful" off, and keep one job that no rule removes. A job that `changes` dropped, a job with `allow_failure: true`, and a child pipeline triggered without `strategy: mirror` never block a merge (16 shapes measured on CE 19.6.3).
10. **Every `trigger:` job sets `strategy: mirror`, and a child file stands alone.** A child does not inherit the parent's `workflow:rules`. Its `CI_PIPELINE_SOURCE` is `parent_pipeline`, so MR logic there uses `$CI_MERGE_REQUEST_ID`. A child whose rules leave no job fails its trigger job.
11. **Deploys are protected by four settings together.** These are `conservative` auto-cancel, explicit `interruptible: false`, one `resource_group` per shared target, and ref rules on the deploy job itself. `resource_group` serialises and never cancels. The MR-mode workflow block does not keep MR code away from a deploy job.
12. **Retry only infrastructure failures, never timeouts.** The legacy timeout values break at 20.0 (May 2027). On runner 19.6 their documented replacements do not match a timeout the runner detects.

Documented gaps, decided here and not open: GitLab Free and Premium cannot require a single job by name. External status checks are Ultimate-only. `resource_group` process modes are set through the API only, not YAML. The first push to a new branch always creates a branch pipeline before any MR exists. All wave-2 behaviour was measured on CE 19.6.3 with runner 19.6.x. gitlab.com ran 19.7 and was not measured.

## The ruleset

Every grep below assumes this helper. It covers the root file, nested `*.gitlab-ci.yml`, `.gitlab/**` and component templates. Git pathspec `*` crosses `/`. The helper was tested on planted fixtures on 2026-12-11. It misses included files outside these patterns (for example `ci/jobs.yml` in to-be-continuous); add the project's own include paths. It also picks up non-pipeline YAML under `.gitlab/`; read such hits and dismiss them.

```sh
glf() { git ls-files -z -- '*.gitlab-ci.yml' '*.gitlab-ci.yaml' '.gitlab/*.yml' '.gitlab/*.yaml' 'templates/*.yml'; }
```

GL-FLOW-13 and GL-FLOW-18 use one parser check, `glyaml`. It needs PyYAML (`python3 -c 'import yaml'` must succeed; a `ModuleNotFoundError` is not a pass). It composes nodes without constructing them, so `!reference` and multi-document component templates (`spec:` + `---`) parse. It exits non-zero and prints each YAML error (undefined alias, unquoted `*` glob), each `variables:` value whose YAML 1.1 reading differs from its text (also in the `{value: ...}` form), and each `script`/`before_script`/`after_script` item that parsed as a mapping. Tested 2026-12-11: on the wrong fixture it printed `OCT: 012345 is read as 5349`, `VER: 1.10 is read as 1.1`, `Y: yes is read as true`, `P: 0755 is read as 493`, `D: 1.20 is read as 1.2`, one mapping script item, `ComposerError: found undefined alias 'shared'` and a `ScannerError` for `- *.md`. Wave 2 added `default=repr` and the empty-value test. It now prints `D: 2026-12-11 is read as "datetime.date(2026, 12, 11)"`, `U: 1_000 is read as 1000` and `T: ~ is read as null`; the earlier version crashed with a `TypeError` on the date. It exited 0 on the right twin and on the GitLab exemplars (`GIT_DEPTH: 0` and `FLAG: true` pass, because they read as written). PyYAML stands in for GitLab's Psych parser; both read YAML 1.1, and the server's `merged_yaml` showed the same readings ([gl-lint-live §8](ci-testing/gl-lint-live.md)).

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
    if n.value != "" and json.dumps(v, default=repr) != n.value:
        bad = 1; print(f"{f}:{n.start_mark.line+1}: {k}: {n.value} is read as {json.dumps(v, default=repr)}")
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

GL-FLOW-21, -23, -26, -27, -29 and -31 to -33 use one job-block check, `gljobs`. It reads each top-level job (quoted names such as `'$[[ inputs.as ]]':` included; hidden `.jobs` and global keys skipped) and prints `file:line: job: finding`.
- *Deploy-class jobs* (`resource_group:` or `environment:`): reports a missing `interruptible: false`, a missing `timeout:`, any `retry:`, and, with `resource_group:`, no `CI_DEFAULT_BRANCH` or `CI_COMMIT_TAG` in its `rules:`.
- *Trigger jobs*: reports a missing `strategy: mirror`, a missing `inherit: variables: false` (or list), `pipeline_variables: true` and `yaml_variables: false`.
- *Retry*: reports a bare `retry: N`, `max` above 2, and `when` values outside the GL-FLOW-32 allow-list.

Its limits: it assumes two-space job indentation. It cannot see keys that arrive through `extends`, `!reference` or `default:`, so read jobs that use them. To cover them, run the awk body on the rendered configuration (CI Lint `include_merged_yaml=true`, or the pipeline editor's "Full configuration"). Tested 2026-12-11:
- the cancel-timeout-retry wrong fixture gave 8 findings, and its right twin 0;
- a planted trigger fixture gave 7, and its right twin 0;
- `gl-c-opentofu` (62da55c), `gl-c-ruby` (4f6db2f) and `gl-c-secret-detection` (9a58299) gave the rows in "Applied to the fleet".

```sh
gljobs() { glf | xargs -0 -r awk '
function out(m){ print fn":"jl": "job": "m }
function flush(){ if (job != "" && (rg || env)) {
  if (!intf) out("deploy job without interruptible: false")
  if (!to) out("deploy job without timeout")
  if (rt) out("deploy job with retry")
  if (rg && !guard) out("resource_group job without default-branch or tag rule") }
  if (job != "" && trg) { if (!mir) out("trigger without strategy: mirror"); if (!inh) out("trigger without inherit: variables: false or a list") } }
FNR == 1 { flush(); job = "" }
/^[^[:space:]#-]/ { flush(); job = ($0 ~ /^["\047]?(\.|default:|workflow:|stages:|variables:|include:|spec:|image:|services:|cache:)/) ? "" : $0; sub(/:[[:space:]]*(#.*)?$/, "", job)
  fn = FILENAME; jl = FNR; rg = env = intf = to = rt = guard = inr = inrules = trg = mir = inh = ininh = 0; next }
job == "" || /^[[:space:]]*#/ { next }
{ ind = match($0, /[^ ]/) - 1 }
ind <= 2 { inr = inrules = ininh = 0 }
/^  resource_group:/ { rg = 1 }
/^  environment:/ { env = 1 }
/^  interruptible:[[:space:]]*false/ { intf = 1 }
/^  timeout:/ { to = 1 }
/^  rules:/ { inrules = 1 }
/^  trigger:/ { trg = 1 }
trg && /strategy:[[:space:]]*mirror/ { mir = 1 }
/pipeline_variables:[[:space:]]*true/ { out("forward: pipeline_variables: true") }
/yaml_variables:[[:space:]]*false/ { out("forward: yaml_variables: false") }
/^  inherit:/ { ininh = 1 }
ininh && /variables:/ && !/variables:[[:space:]]*true/ { inh = 1 }
inrules && /CI_DEFAULT_BRANCH|CI_COMMIT_TAG/ { guard = 1 }
/^  retry:/ { inr = 1; rt = 1; if ($0 ~ /^  retry:[[:space:]]*[0-9]+[[:space:]]*(#.*)?$/) out("bare retry") }
inr && /max:[[:space:]]*[3-9]/ { out("retry max over 2") }
inr && /(^|[^a-z_])(always|script_failure|unknown_failure|runner_configuration_error|runner_unsupported|stuck_or_timeout_failure|job_execution_timeout|server_timeout_[a-z]+|no_updates_[a-z]+|stuck_pending_[a-z_]+)([^a-z_]|$)/ { out("retry when value outside the allow-list") }
END { flush() }'; }
```

### Job selection

**GL-FLOW-01 (MUST).** Write `rules:`. Never write `only:` or `except:`.
- *Why:* both keys are deprecated with no removal date as of 2026-12, and their defaults differ from `rules` ([deprecated keywords](https://docs.gitlab.com/ci/yaml/deprecated_keywords/)). The exemplars show 229 `rules:` against 0 `only`/`except` ([glx] §2).
- *Verify:* `glf | xargs -0 -r grep -n -E '^[[:space:]]+(only|except):'` returns nothing. Read any hit under `spec:inputs` and dismiss it.

**GL-FLOW-02 (MUST).** If any job's rules can match `merge_request_event`, give every job `rules`, set directly or through `extends` or `!reference`.
- *Why:* a job with no rules defaults to `except: merge_requests`, so branch and MR pipelines each run a different half. The schema and Checkov both accept the mix ([job rules](https://docs.gitlab.com/ci/jobs/job_rules/); gl-rules-workflow §2.1, fixture `03-mix`). The same default reaches child pipelines: under an MR parent, a rule-less child job was dropped and the trigger failed with "The resulting pipeline would have been empty" (gl-required-checks §3; GL-FLOW-22).
- *Verify:* reading heuristic. When `glf | xargs -0 -r grep -l merge_request_event` hits, list the top-level job keys of each file and flag any job without a `rules:` line and without an `extends` that supplies one.

**GL-FLOW-03 (MUST).** Make the root `.gitlab-ci.yml` yield exactly one pipeline per push, and admit every pipeline type the project has jobs for. When any rule can match `merge_request_event`, do this with a `workflow:rules` block. When the project has tag jobs or a Catalog release, that block admits tag pipelines. Never write the open-MR guard (rule 2 below) without the MR-event accept rule (rule 1) above it.
- *Recommended block (MR mode), in order:*
  1. `- if: $CI_PIPELINE_SOURCE == "merge_request_event"`
  2. `- if: $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` with `when: never`
  3. `- if: $CI_COMMIT_BRANCH`
  4. `- if: $CI_COMMIT_TAG` (when the project has tag jobs)
- *Branch-mode alternative:* `merge_request_event` with `when: never`, then `$CI_COMMIT_BRANCH`, then `$CI_COMMIT_TAG` if needed. Branch mode carries no open-MR guard. A project with no MR rules and no `workflow:` is already branch-only.
- *Choosing the mode:* use MR mode when the project needs `CI_MERGE_REQUEST_*` variables, merged results, merge trains, or `changes` diffed against the target branch.
- *Why:* rules that match both push and MR start two pipelines on every push to a branch with an open MR. A final bare `when:` is enough to cause this ([job rules](https://docs.gitlab.com/ci/jobs/job_rules/)). Measured on CE 19.6.3 (gl-cancel-timeout-retry §5):
  - Push and MR rules with no guard created a `push` and a `merge_request_event` pipeline for one SHA, and both ran the deploy (D).
  - The recommended block gave exactly one pipeline per commit (E2).
  - A block with the guard but no MR accept rule created no pipeline at all. The push pipeline was evaluated after the MR existed, so the guard dropped it and nothing replaced it. Under "Pipelines must succeed" that MR could not merge (gl-required-checks §3, first `branch-pipeline-only` run).
  - A misspelt `$CI_OPEN_MERGE_REQUESTS` evaluates empty and the rule is skipped without an error (gl-cancel-timeout-retry §5).
  The docs' canonical block has no tag clause, and `CI_COMMIT_BRANCH` is unset in tag pipelines ([workflow](https://docs.gitlab.com/ci/yaml/workflow/), [predefined variables](https://docs.gitlab.com/ci/variables/predefined_variables/)). The tag loss is inferred from those two statements; it was not run on a server. Good projects use other shapes that meet the outcome: `gl-step-runner` admits MR events plus the default branch and has no tag jobs.
- *Verify:* the GL-FLOW-19 context matrix shows one pipeline per row and no missing pipeline type. The grep aid below is for MR mode and was tested 2026-12-11 on planted fixtures and the exemplars. Define `wf() { awk '/^workflow:/{f=1;next} /^[^[:space:]#]/{f=0} f' .gitlab-ci.yml | grep -v -E '^[[:space:]]*#'; }`. Then:
  - `wf | grep -A1 CI_OPEN_MERGE_REQUESTS | grep -c -E 'when:[[:space:]]*never'` returns 1.
  - `wf | grep -A1 CI_COMMIT_TAG | grep -c -E 'when:[[:space:]]*never'` returns 0.
  - When the project has tag jobs, `wf | grep -c CI_COMMIT_TAG` returns at least 1.
  - When the guard is present, `wf | grep -c merge_request_event` returns at least 1, and `wf | grep -A1 merge_request_event | grep -c -E 'when:[[:space:]]*never'` returns 0. Tested on the guard-only block (accept count 0, red), the guard after an MR `when: never` (count 1, red) and the recommended block (green).

  The aid reads one line after each match, so a rule that writes `when:` before `if:` needs a read.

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
- *Why:* inside `rules`, a manual job defaults to `allow_failure: false`. A job-level `when: manual` defaults to `true` ([YAML `rules:when`](https://docs.gitlab.com/ci/yaml/), [job control](https://docs.gitlab.com/ci/jobs/job_control/)). Measured on CE 19.6.3 (gl-required-checks §3):
  - A blocking manual job leaves the pipeline at status `manual`; the docs say "blocked", but the API value is `manual`. Under "Pipelines must succeed" the MR cannot merge (`ci_still_running`) until someone plays the job.
  - A pipeline whose only job is an optional manual job has status `skipped`. It is blocked unless the skipped setting is on.
  - Inside a child pipeline, a blocking manual job holds the `mirror` bridge at `manual` and the parent open (gl-downstream §3).

  SHOULD, not MUST: `gl-c-opentofu/templates/apply.yml:110` and seven more templates default `rules` to `[{when: manual}]` on purpose, so apply and destroy block.
- *Verify:* `glf | xargs -0 -r grep -n -B2 -A2 -E 'when:[[:space:]]*manual'`. Each hit shows an `allow_failure:` in the same rule or job (before or after the `when:` line), or a comment naming the blocking intent. Tested 2026-12-11: the window shows `allow_failure: true` written above `when: manual`, which `-A2` alone hid.

**GL-FLOW-10 (MUST).** Compare `$CI_PIPELINE_SOURCE` only with documented values (`merge_request_event`, never `merge_request`). Detect tags with `$CI_COMMIT_TAG`, never with a source value. Give `=~` and `!~` a regular expression on the right: a bare `/regex/`, a variable that holds one, or a quoted string whose whole content is `/regex/`. Never a quoted plain string.
- *Why:* an unknown value or `"tag"` never matches, and nothing reports it. "If the right side of the comparison is not a valid regular expression enclosed with `/` characters", the test is a substring test: `"23" =~ "1234"` is true ([job rules](https://docs.gitlab.com/ci/jobs/job_rules/)). GitLab converts any right-hand string of the form `/.../` into a regex (`Lexeme::Pattern.build_and_evaluate`, called from `gems/gitlab-ci-config/lib/gitlab/ci/pipeline/expression/lexeme/matches.rb`, read on master 2026-12-11). So to-be-continuous's `=~ "/\[(ci skip|...)\]/"` (`gl-tbc-python/templates/gitlab-ci-python.yml:313`) is a regex. That was read from source, not run. Measured on CE 19.6.3, jobs saw `CI_PIPELINE_SOURCE=parent_pipeline` in a child pipeline and `pipeline` in a multi-project downstream (gl-downstream §5-6). A child config that tests any other source loses its jobs (GL-FLOW-22).
- *Verify:* two greps, both tested 2026-12-11. They went red on planted wrong values: `"tag"` beside a valid `"push"` on one line, `"merge_request"`, reversed operands, and `=~ "abc"`. They returned nothing on the right twin and on all 7 exemplars, including shell `[[ =~ ]]` in `script` and tbc's quoted `"/re/"`.
  - Sources: `glf | xargs -0 -r grep -n -o -E 'CI_PIPELINE_SOURCE[[:space:]]*[!=]=[[:space:]]*"[^"]*"|"[^"]*"[[:space:]]*[!=]=[[:space:]]*\$CI_PIPELINE_SOURCE' | grep -v -E '"(api|chat|external|external_pull_request_event|merge_request_event|ondemand_dast_scan|ondemand_dast_validation|parent_pipeline|pipeline|push|schedule|security_orchestration_policy|trigger|web|webide)"'` returns nothing. Single-quoted literals need a read.
  - Regex operands: `glf | xargs -0 -r grep -n -E "^[[:space:]-]*if:.*[!=]~[[:space:]]*['\"][^/]"` returns nothing.

**GL-FLOW-11 (MUST).** Do not filter a job whose result gates merging out of the pipeline by `changes` alone. The exception is a `changes` list that covers every input of the job: its sources, the CI files it runs, and the lockfiles it reads.
- *Why:* an absent job cannot fail, and GitLab does not name or restore it. This is the GitLab twin of the GitHub path-filter trap. Measured on CE 19.6.3 with "Pipelines must succeed" on (gl-required-checks §3-4): a failing `gate` job filtered by `changes: src/**`, in an MR that touched only `docs/`, left the pipeline `success`, and the MR merged (`gate-changes-dropped`). Raised from CONSIDER in wave 2 because the hole is now measured. When `changes` removes every job, the MR is wedged instead (GL-FLOW-20).
- *Verify:* reading heuristic. For each job named in the merge-check policy, list its `changes:` with `glf | xargs -0 -r grep -n -E '^[[:space:]-]*changes:'`. Confirm that no rule removes it on an MR, or that the path list covers every file its script reads.

### Composition and ordering

**GL-FLOW-12 (MUST).** Never override an included or extended job's array key (`script`, `before_script`, `after_script`, `rules`, `tags`, `needs`) expecting it to append.
- *How to reuse instead:* the template exposes the array on a hidden job, and the consumer writes `script: [!reference [.name-script, script], ...]`. A job cannot `!reference` its own key.
- *Why:* hashes deep-merge, but "you cannot add or modify individual items in an array". The last file wins, and the main file merges last ([includes](https://docs.gitlab.com/ci/yaml/includes/), [yaml_optimization](https://docs.gitlab.com/ci/yaml/yaml_optimization/)). In the experiment, `preview.out` lost both base script lines and the `main` rule.
- *Verify:* render the merged configuration with the pipeline editor's "Full configuration" view, CI Lint's `include_merged_yaml=true`, or `gitlab-ci-local --preview`. This preview is faithful for merge order. Read the merged arrays of every overridden job.

**GL-FLOW-13 (MUST).** Never alias a YAML anchor that another file defines. Share configuration across files with `extends` (hashes) or `!reference` (arrays).
- *Why:* anchors "are only valid in the file they were defined in". The result is a parse error, not a warning ([yaml_optimization](https://docs.gitlab.com/ci/yaml/yaml_optimization/); experiment2: `unidentified alias "shared"`).
- *Verify:* `glyaml` prints `ComposerError: found undefined alias` for the file and exits non-zero (tested 2026-12-11; it passes `!reference` and multi-document component templates). Plain `check-jsonschema --builtin-schema vendor.gitlab-ci` is not used here: it fails on `!reference` (`ConstructorError`) and on component templates even with `--data-transform gitlab-ci`.

**GL-FLOW-14 (MUST).** Never write `variables: {}` (or `[]`) to drop inherited keys. Prefer a hidden job that does not carry the key. Where `null` is used, add a comment that names issue 440468, and allowlist that key in schema checks.
- *Why:* `{}` keeps inherited variables. `null` unsets them, but the vendor schema and gitlab-ci-local reject it, and [issue 440468](https://gitlab.com/gitlab-org/gitlab/-/issues/440468) was open (Backlog, `workflow::planning breakdown`) when re-checked 2026-12-11 ([yaml_optimization](https://docs.gitlab.com/ci/yaml/yaml_optimization/); experiment4).
- *Verify:* `glf | xargs -0 -r grep -n -E '^[[:space:]]+(variables|needs|tags|rules):[[:space:]]*(\{\}|\[\])[[:space:]]*$'`. For `variables`, each hit is a finding unless the job has no `extends`.

**GL-FLOW-15 (MUST).** Mark every `needs:` entry whose target job `rules` can remove with `optional: true`, or give both jobs identical rules. `needs:parallel:matrix` cannot be combined with `optional`.
- *Why:* otherwise pipeline creation fails with `'<job>' does not exist in the pipeline` ([needs](https://docs.gitlab.com/ci/yaml/needs/)). gitlab-ci-local ran the dependent job anyway (experiment5). Measured on CE 19.6.3 ([gl-lint-live](ci-testing/gl-lint-live.md) Q8): static lint said `valid: true`; the dry run said `valid: false` with "'test' job needs 'build' job, but 'build' does not exist in the pipeline"; `optional: true` made it valid.
- *Verify:* reading heuristic. Follow each `needs` target to its `rules`. Then run a CI Lint dry run on the committed file: `GET /projects/:id/ci/lint?content_ref=<branch>&dry_run=true&dry_run_ref=<ref where the rule is false>`. For uncommitted content, `POST /projects/:id/ci/lint` with the JSON body `{"content": ..., "dry_run": true, "ref": ...}` ([lint API](https://docs.gitlab.com/api/lint/); `ref` on the GET form is deprecated). `jq -r '.errors[]'` of the dry call contains no `does not exist in the pipeline`.

**GL-FLOW-16 (SHOULD).** Never combine `needs` and `dependencies` in one job. To skip downloads, use `needs: [{job: X, artifacts: false}]`, or `dependencies: []` in stage-ordered jobs.
- *Why:* the docs say "should not combine" ([keyword reference](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md)). The schema and gitlab-ci-local both accept the mix (fixture `.gitlab-ci4.yml`).
- *Verify:* `glf | xargs -0 -r grep -n -E '^[[:space:]]+dependencies:'`. Read each hit for a sibling `needs:`.

**GL-FLOW-17 (SHOULD).** Use only include-time variables in `include:` values: project, group and instance variables, `CI_PROJECT_*`, `CI_COMMIT_REF_NAME`, `CI_PIPELINE_SOURCE`, `CI_PIPELINE_TRIGGERED`, trigger, schedule and manual-run variables, and, for `include:component`, `CI_SERVER_FQDN` and `CI_COMMIT_SHA`. Inside a component template, `$[[ inputs.* ]]` is also fine. Never use file-level or job `variables:`.
- *Why:* "Includes are evaluated before jobs", so the value is empty ([includes](https://docs.gitlab.com/ci/yaml/includes/)). The component docs use `$CI_SERVER_FQDN` and `$CI_COMMIT_SHA` in `include:component` ([components](https://docs.gitlab.com/ci/components/), doc lines 159 and 378 on master, 2026-12-11). Measured on CE 19.6.3: `trigger:include:component: $CI_SERVER_FQDN/<path>/<name>@$CI_COMMIT_SHA` also resolved, both directly and through a child file (gl-downstream §4).
- *Verify:* the command below scans only top-level `include:` blocks and drops allowed variables and inputs. Read each remaining hit. Tested 2026-12-11: it flagged a planted `project: $MYVAR` and left 2 hits in `gl-c-opentofu` (`ref: $CI_COMMIT_SHA` under `include:rules:exists`) for a read, down from 135.
  ```sh
  glf | xargs -0 -r awk '/^include:/{f=1;next} /^[^[:space:]#]/{f=0} f{print FILENAME":"FNR": "$0}' | grep -E '(local|project|remote|file|ref|component):[^#]*\$' | grep -v -E '\$\{?(CI_PROJECT_[A-Z_]+|CI_COMMIT_REF_NAME|CI_PIPELINE_SOURCE|CI_PIPELINE_TRIGGERED|CI_SERVER_FQDN)\b|component:.*CI_COMMIT_SHA|\$\[\['
  ```

### YAML scalars

**GL-FLOW-18 (MUST).** Quote every `variables:` value that YAML 1.1 reads differently from how it is written. This covers:
- leading zeros (`0755`);
- dotted numbers (`1.10`);
- `yes`/`no`/`on`/`off`;
- the `0x`, underscore (`1_000`) and sexagesimal (`1:30`) forms;
- dates (`2026-12-11`);
- `~`.

Wrap any `script` item that contains `: ` in quotes as a whole command, or write it as a `|` block. Quoting the remaining values (plain integers such as `0`, and `true`/`false`) is a SHOULD.
- *Why:* GitLab parses YAML 1.1, so `012345` becomes 5349 and `1.10` becomes 1.1 ([variables](https://docs.gitlab.com/ci/variables/), [yaml.org int](https://yaml.org/type/int.html)). The server confirmed this on CE 19.6.3 ([gl-lint-live](ci-testing/gl-lint-live.md) Q9). Lint answered `valid: true` while `merged_yaml` showed `MODE: 493`, `PY: 3.1`, `T: 5400`, `N: 1000` and `H: 31`. `~` became nil, and an unquoted date was rejected (`Tried to load unspecified class: Date`). gitlab-ci-local renders `12345`, so its preview hides the bug. `- echo Result: ok` is a mapping, not a command ([script](https://docs.gitlab.com/ci/yaml/script/)). Shell inside the command belongs to SH-CI-28/29/33. The MUST is limited to lossy forms because good projects leave `GIT_DEPTH: 0` and `GITLAB_TOFU_PLAN_WITH_JSON: true` unquoted (`gl-c-opentofu`), and those read back as written.
- *Verify:* `glyaml` exits 0. It prints each lossy `variables` value and each mapping-shaped `script` item (tested 2026-12-11, output in the helper note above). The server-side twin is `merged_yaml` from a CI Lint call; the ci-testing group owns that gate step (gl-lint-live rule 9).

### Proof

**GL-FLOW-19 (MUST).** Prove job selection with a context matrix: push without MR, push with MR open, MR event, tag, schedule. Fill it by reading the rules, or by running a CI Lint dry run per ref.
- *What is not proof:* gitlab-ci-local, schema validation and Checkov CKV_GITLABCI_2 never prove selection. A Checkov finding is checked against GL-FLOW-03, not auto-suppressed or auto-trusted. A CI Lint dry run proves one push or tag ref. It cannot simulate an MR context, so the MR rows are filled by reading. GL-GATE-11 owns the full list of what each tool cannot prove.
- *Why:* gitlab-ci-local 4.78.0 does not model the items listed in Verdict point 8. CKV_GITLABCI_2 is a string-prefix heuristic, with 1 false positive and 2 false negatives on 4 fixtures (gl-rules-workflow §2.7). CI Lint refused a merge-request ref, and a tag `dry_run_ref` flipped a fixture from invalid to valid ([gl-lint-live](ci-testing/gl-lint-live.md) §4).
- *Verify:* the change description carries the matrix, or the CI Lint dry-run output. A project with deploy jobs adds a column that shows the deploy job is not selected in any MR row (GL-FLOW-29). A merge-gated project adds a row for "MR event, change outside every `changes` list" that shows at least one job (GL-FLOW-20).

### Merge gating

GitLab gates a merge on the whole pipeline, never on one named job (Free and Premium, as of 2026-12). The two project settings below are server state, not YAML. Whether such settings ship in the rule file or in the reference skill only is the same owner decision as for the GL-SEC settings rows.

**GL-FLOW-20 (MUST).** On every project whose pipeline gates merging, follow all four of these:
- Set `only_allow_merge_if_pipeline_succeeds` to `true` and `allow_merge_on_skipped_pipeline` to `false`.
- Keep at least one job in every MR pipeline that no `changes`, `exists` or `when: never` rule can remove.
- Never turn the skipped setting on to free a wedged MR. Add the always-present job instead.
- Never count a job with `allow_failure: true` as a gate.
- *Why:* measured on CE 19.6.3 over 16 pipeline shapes ([gl-required-checks](ci-gitlab-pipelines/gl-required-checks.md) §3):
  - With both settings at their default (`false`), every shape merged, including a failed pipeline.
  - With "Pipelines must succeed" on, an MR with no pipeline was blocked (`ci_must_pass`, HTTP 405). That happened when `workflow:rules` matched nothing, when `changes` removed every job, or when every rule was `when: never`. The docs say the same: "A merge request with no pipelines at all is not considered to have a successful pipeline" ([auto_merge](https://docs.gitlab.com/user/project/merge_requests/auto_merge/)).
  - The skipped setting let two shapes merge: `[ci skip]` in a commit message, and a pipeline of only optional manual jobs. Both are bypasses a contributor controls.
  - A failed `allow_failure: true` job left the pipeline `success` under every setting.
- *Verify:*
  - Settings: `curl -s -H "PRIVATE-TOKEN: $T" "$GL/api/v4/projects/$ID" | jq -c '[.only_allow_merge_if_pipeline_succeeds, .allow_merge_on_skipped_pipeline]'` prints `[true,false]`. The dive read these fields with REST. The `glab api projects/:id --jq ...` form is the same request but was not run. A group-level value can apply through `inherit_group_setting` (`merge_request.rb`, not measured), so also read the group.
  - Always-present job: the GL-FLOW-19 row "MR event, change outside every `changes` list" shows at least one job.
  - Per MR: `detailed_merge_status` read together with `head_pipeline.status`. `ci_must_pass` on a null head pipeline means "no pipeline", not "failed".

### Downstream pipelines

A child pipeline is created by `trigger:include` (a file, an artifact, or a component) in the same project. A multi-project pipeline is created by `trigger:project`. Every rule below was measured on CE 19.6.3 over 60 trigger cells (5 trigger types x 3 strategies x 4 child scenarios) plus 16 extra triggers. All 5 trigger types behaved identically ([gl-downstream](ci-gitlab-pipelines/gl-downstream.md) §2-3).

**GL-FLOW-21 (MUST).** Set `strategy: mirror` on every `trigger:` job (GitLab 18.2+, as of 2026-12). Use `depend` only on an older server, with a comment that names the server version. A fire-and-forget trigger, whose result must never gate, carries a comment that says so.
- *Why:* with no strategy, the trigger job is `success` the moment the child exists.
  - 12 of 12 failing-child cells left the parent green (gl-downstream §3).
  - An MR whose child failed merged under "Pipelines must succeed" (gl-required-checks `trigger-default-fail`, measured twice).
  - A third-level trigger that failed with `reached_max_descendant_pipelines_depth` left its ancestors `success` (gl-downstream §8).

  With `mirror` the bridge copies the child status, and a failed child blocked the merge. `depend` is "not recommended", not deprecated, and matched `mirror` in 3 of 4 scenarios. The exception is a blocking manual child job, where `depend` stayed `running` forever and `mirror` showed `manual` ([downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/), [trigger:strategy](https://docs.gitlab.com/ci/yaml/#triggerstrategy)). GL-CAT-03 is the self-test instance of this rule.
- *Verify:* `gljobs` prints no `trigger without strategy: mirror` line, except for hits that carry a fire-and-forget comment. Each hit of `glf | xargs -0 -r grep -n -E 'strategy:[[:space:]]*depend'` carries a server-version comment.

**GL-FLOW-22 (MUST).** Write every file that a `trigger:include` reaches as a pipeline of its own:
- give each job explicit `rules:`, for example `if: $CI_PIPELINE_SOURCE == "parent_pipeline"`;
- express MR-only logic with `if: $CI_MERGE_REQUEST_ID`, never with `merge_request_event`;
- copy no `workflow:rules` from the parent;
- make every input or variable combination the parent can send select at least one job;
- leave out blocking manual jobs (`when: manual` with `allow_failure: false`) unless the parent must wait for a human;
- nest at most two levels of child pipelines.
- *Why:* measured (gl-downstream §5, §8; gl-required-checks §3):
  - The child does not inherit the parent's `workflow:rules`. Its `CI_PIPELINE_SOURCE` is `parent_pipeline`.
  - Job rules or a child `workflow:rules` that tested `merge_request_event` dropped every job.
  - Rule-less child jobs under an MR parent were dropped (the GL-FLOW-02 default).
  - A child with no job does not run as an empty pipeline. Its trigger job fails with `downstream_pipeline_creation_failed`, under every strategy (15 of 15 cells).
  - `if: $CI_MERGE_REQUEST_ID` ran under an MR parent, because the parent's `CI_MERGE_REQUEST_*` variables reach the child.
  - A blocking manual child job holds a `mirror` bridge at `manual` and keeps the parent and the MR open.
  - The third level fails with `reached_max_descendant_pipelines_depth`.
- *Verify:* list the child files with `glf | xargs -0 -r grep -h -A6 -E '^[[:space:]]+trigger:' | grep -o -E '[A-Za-z0-9_./$-]+\.ya?ml' | sort -u`. Expand a path that holds a variable by hand: for a `parallel:matrix` trigger, list the matrix values, or `git ls-files` the directory. Then grep those files with `grep -n -E 'merge_request_event|^workflow:'`, which returns nothing. Tested 2026-12-11 on a planted wrong child pair (3 hits) and its right twin (0). For the depth limit, a file reached after two `trigger:include` hops contains no `trigger:` (reading). Per variant: after a push, every trigger job of the pipeline is `success`. Read it from `GET /projects/:id/pipelines/:pid/trigger_jobs`; `bridges` has been deprecated since 19.2.

**GL-FLOW-23 (SHOULD).** Pass values to a downstream pipeline by name: in the trigger job's `variables:`, or as `trigger:include:inputs` / `trigger:inputs` (17.11+, as of 2026-12). Set `inherit: variables:` to `false` or to an explicit list when the parent's top-level `variables:` hold values the child must not receive or must not have overridden. Never use `forward: yaml_variables: false` to send fewer variables. Keep `forward: pipeline_variables` at `false` unless a comment names the pipeline variables the child needs.
- *Why:* measured on child and multi-project pipelines (gl-downstream §6). By default the parent's global `variables:` and the trigger job's own variables reach the child, and API-supplied pipeline variables do not. Forwarded values arrive as trigger variables, which take precedence over the child's own YAML `variables:` ([variables](https://docs.gitlab.com/ci/variables/)). `yaml_variables: false` dropped the trigger job's own variables too (`JV=[]`). `inherit: variables: false` dropped only the globals. SHOULD, not MUST: `gl-c-opentofu` runs 23 trigger jobs without `inherit:` and forwards pipeline variables on purpose (fleet rows). Secrets and multi-project hand-off are GL-SEC-13 (MUST), which this rule does not restate.
- *Verify:* in `gljobs` output, each `forward: yaml_variables: false` line is a finding. Each `forward: pipeline_variables: true` line needs a comment that names the variables. Read each `trigger without inherit` line against the parent's top-level `variables:`.

**GL-FLOW-24 (SHOULD).** To pass artifacts to a child, set `PARENT_PIPELINE_ID: $CI_PIPELINE_ID` in the trigger job's `variables:`. In the child, write `needs: [{pipeline: $PARENT_PIPELINE_ID, job: <producer>}]`. Never write `pipeline: $CI_PIPELINE_ID` in the child. A multi-project downstream uses `needs:project` (Premium) instead.
- *Why:* measured: the child downloaded the parent artifact through `needs:pipeline:job` (`t-need`). `needs:pipeline:job` cannot be used on a trigger job, does not reach multi-project pipelines, and needs the producer finished with `success` first ([needs](https://docs.gitlab.com/ci/yaml/#needs); gl-downstream §7).
- *Verify:* `git ls-files -z | xargs -0 -r grep -n -E 'pipeline:[[:space:]]*\$\{?CI_PIPELINE_ID'` returns nothing.

### Deploy safety: cancel, lock, timeout and retry

A *deploy-class job* changes something outside the pipeline (deploys, publishes, pushes to a registry, applies infrastructure), or holds a `resource_group:` or `environment:`. Every rule below cites the CE 19.6.3 experiments A to J in [gl-cancel-timeout-retry](ci-gitlab-pipelines/gl-cancel-timeout-retry.md). In those experiments, commits were pushed 2 to 8 seconds apart while a deploy slept.

**GL-FLOW-25 (MUST).** In a pipeline with a deploy-class job, write `workflow: auto_cancel: on_new_commit: conservative` in the root file. Use `on_new_commit: interruptible` only when no `interruptible: true` job runs after a deploy-class job. Use `none` only with a comment that gives the reason.
- *Why:* `conservative` is the default as of 2026-12. Once an `interruptible: false` job has started, the whole pipeline is no longer cancellable.
  - A: the superseded pipeline ran to the end, and its deploy finished.
  - C: a deploy that had not started was cancelled with its pipeline, which costs nothing.
  - B: `interruptible` mode let the running deploy finish but cancelled every interruptible job around it. A post-deploy smoke test marked `interruptible: true` would die mid-run.

  Written out, the value survives a later edit that would switch modes. Auto-cancel works only while the project setting "Auto-cancel redundant pipelines" is on; a new 19.6.3 project had it `enabled` ([yaml](https://docs.gitlab.com/ci/yaml/#workflowauto_cancelon_new_commit), [settings](https://docs.gitlab.com/ci/pipelines/settings/#auto-cancel-redundant-pipelines)).
- *Verify:* `wf | grep -c -E 'on_new_commit:[[:space:]]*conservative'` returns 1 (`wf` from GL-FLOW-03). Read each hit of `wf | grep -E 'on_new_commit:[[:space:]]*(interruptible|none)'`. `curl -s -H "PRIVATE-TOKEN: $T" "$GL/api/v4/projects/$ID" | jq -r .auto_cancel_pending_pipelines` prints `enabled`.

**GL-FLOW-26 (MUST).** Set `interruptible: false` explicitly on every deploy-class job, including the jobs of a component template. Never rely on the default or on `default:`.
- *Why:* "Deployment jobs usually shouldn't be canceled, to prevent partial deployments." A running pipeline is cancelled when all its running jobs are `interruptible: true` ([yaml interruptible](https://docs.gitlab.com/ci/yaml/#interruptible)). A deploy that inherits `true` from `default:` is therefore cancellable mid-run. This is documented; the mid-run cancel was not run here. A consumer's `default:` reaches the jobs that a component adds. A component deploy job that relies on the `false` default becomes cancellable as soon as its consumer adopts GL-FLOW-27.
- *Verify:* `gljobs` prints no `deploy job without interruptible: false` line. Run it on the merged configuration when deploy jobs come through `include` or `extends`.

**GL-FLOW-27 (SHOULD).** Put `interruptible: true` under `default:` so that build, lint and test jobs can be cancelled. Add it only after GL-FLOW-26 holds for every deploy-class job in the merged configuration, including included and component jobs.
- *Why:* the default is `false`. One started unmarked job (I: a `plain` job with no keyword) freezes the whole superseded pipeline under `conservative`, so nothing is saved.
- *Verify:* `awk '/^default:/{f=1;next} /^[^[:space:]#]/{f=0} f' .gitlab-ci.yml | grep -c -E '^[[:space:]]+interruptible:[[:space:]]*true'` returns 1. `gljobs` on the merged configuration prints no `deploy job without interruptible: false` line.

**GL-FLOW-28 (MUST).** Give each shared deploy target one `resource_group:` key, used by every job and pipeline that changes that target. Never key a shared target by ref, MR, pipeline or job (`$CI_COMMIT_REF_SLUG`, `$CI_MERGE_REQUEST_IID`, `$CI_PIPELINE_ID`, `$CI_JOB_ID`).
- *Why:* a group makes its jobs "mutually exclusive across different pipelines for the same project". Each key is its own lock ([resource_group](https://docs.gitlab.com/ci/yaml/#resource_group)). The second deploy showed `waiting_for_resource` until the first ended (A, B, D, E2, H). A per-ref key gives each ref its own lock, so two refs deploy to one target at once. `resource_group` never cancels anything; only auto-cancel removes a superseded waiter (H).
- *Verify:* `glf | xargs -0 -r grep -n -E '^[[:space:]]+resource_group:.*(CI_COMMIT_REF|CI_COMMIT_BRANCH|CI_MERGE_REQUEST|CI_PIPELINE_ID|CI_JOB_ID)'`. A hit is a finding when the target is shared. A per-branch review environment is its own target, so its hit is not a finding.

**GL-FLOW-29 (MUST).** Give every job that changes a shared target `rules:` that name the refs allowed to run it: the default branch (`$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH`) and/or tags (`$CI_COMMIT_TAG`). An MR pipeline may run it only as `when: manual`, with a comment that names the apply-before-merge intent. Never rely on `workflow:rules` to keep MR pipelines away from a deploy.
- *Why:* in E2 the recommended GL-FLOW-03 block gave one pipeline per commit, and every one of those MR pipelines ran the rule-less `deploy` job with MR code. In D, push and MR pipelines deployed one SHA twice, one after the other. GL-SEC-05 owns the credential half (protected refs, no MR pipelines for jobs that hold a credential). This rule covers deploys that hold no credential the pipeline can see. In a component, the same shape is a SHOULD: the default of the `rules` input carries the guard, or the README names it, as in the GL-SEC-05 precedent.
- *Verify:* `gljobs` lists `resource_group job without default-branch or tag rule` candidates. Two kinds of hit pass on reading: a job that only locks and changes nothing (opentofu `plan`, `fetch-mr-plan`), and a manual MR job with an intent comment. The GL-FLOW-19 matrix shows no deploy job selected without `when: manual` in an MR row.

**GL-FLOW-30 (SHOULD).** Choose each group's `process_mode` through the API (`PUT /projects/:id/resource_groups/:key`), and record the choice in the README. Use `oldest_first` for tag or release deploys, where no version may be skipped. Keep `unordered`, or use `newest_ready_first`, for idempotent branch deploys. When a parent and its child need the same group, put `resource_group` on the parent's trigger job, with `strategy: mirror`, not in the child.
- *Why:* process modes are set through the API only; YAML cannot set them (as of 2026-12). The default is `unordered`, and the `PUT` was measured to take effect. With `conservative` auto-cancel on one ref, the queue held one waiter (H: 4 commits gave 2 deploys, the first and the last). So the mode matters across refs, tags and manual reruns. The `newest_*` modes require idempotent jobs. A parent and child that both need one group deadlock under `oldest_first` ([resource groups](https://docs.gitlab.com/ci/resource_groups/)). Run order per mode was not measured.
- *Verify:* `curl -s -H "PRIVATE-TOKEN: $T" "$GL/api/v4/projects/$ID/resource_groups" | jq -r '.[] | "\(.key) \(.process_mode)"'` matches the README. No file in the GL-FLOW-22 child list holds `resource_group:` for a group that its parent also uses.

**GL-FLOW-31 (SHOULD).** Set `default: timeout:`, and an explicit `timeout:` on every deploy-class job. Size each at about twice the p95 of recent green runs. Starting values, as in GHA-FLOW-12: lint or gate 10 minutes, unit tests 30, multi-OS or multi-arch leg 45, deploy 15. A value above 60 minutes carries a comment that names the measured p95. Write the value in words (`15 minutes`).
- *Why:* the effective limit is `min(runner maximum_timeout, job timeout or else project timeout)`. Measured in F:
  - A job `timeout` of 70 s beat a shorter 40 s project timeout and ran 71 s.
  - A runner `maximum_timeout` of 30 s capped both, with no warning.

  The project timeout defaults to 60 minutes ([settings](https://docs.gitlab.com/ci/pipelines/settings/#set-a-limit-for-how-long-jobs-can-run), [configure runners](https://docs.gitlab.com/ci/runners/configure_runners/#set-the-maximum-job-timeout)). So a hung deploy can hold its `resource_group` for an hour. SHOULD, not MUST: GitLab's 60-minute project default already bounds every job, unlike GitHub's 360 minutes, and `gl-c-opentofu` sets no `timeout:` anywhere.
- *Verify:* `awk '/^default:/{f=1;next} /^[^[:space:]#]/{f=0} f' .gitlab-ci.yml | grep -c -E '^[[:space:]]+timeout:'` returns 1. `gljobs` prints no `deploy job without timeout` line.

**GL-FLOW-32 (MUST).** Write `retry` only as the map `{max: 1 or 2, when: [...]}`. Draw the `when` values from this list:
- `runner_system_failure`
- `runner_interrupted`
- `runner_external_dependency_failure`
- `scheduler_failure`
- `api_failure`

`script_failure` is allowed only on a non-test job, with a comment that names the transient network step it retries. Never write:
- a bare `retry: N`;
- `when: always`, `unknown_failure` or `runner_configuration_error`;
- any timeout or stuck value (`job_execution_timeout`, `stuck_or_timeout_failure`, `server_timeout_*`, `no_updates_*`, `stuck_pending_*`);
- `max` above 2.
- *Why:* measured in G, with run counts that include the first attempt:
  - A bare `retry: 2` ran `exit 1` 3 times.
  - A bare `retry: 1` retried a bad image tag, a failure that cannot pass on retry, recorded as `runner_configuration_error`.
  - Runner 19.6.0 recorded a timeout it detected as `job_execution_timeout`. `server_timeout_running`, the documented replacement, did not match it.
  - CI Lint rejects `max: 3` and unknown values. It warns on the legacy values, which are deprecated in 19.1 and removed in 20.0 ([deprecations](https://docs.gitlab.com/update/deprecations/), [yaml retry:when](https://docs.gitlab.com/ci/yaml/#retrywhen)).

  Retrying a test hides a flaky test and multiplies its cost. Retrying a timeout doubles the time burned. The five allowed values are infrastructure failures by their documented text; none could be triggered locally, so no positive match was observed. The `script_failure` exception exists because `gl-c-opentofu/tests/unit.gitlab-ci.yml:47-51` retries a registry download for a stated reason. Network failures inside a script are recorded as `script_failure`.
- *Verify:* in `gljobs` output, every `bare retry` and `retry max over 2` line is a finding. A `retry when value outside the allow-list` line passes only when it is `script_failure` on a non-test job with the comment. `glf | xargs -0 -r grep -n -E 'stuck_or_timeout_failure|job_execution_timeout|server_timeout_'` returns nothing. The CI Lint `.warnings` contain no "deprecated `when` value(s)".

**GL-FLOW-33 (CONSIDER).** Put no `retry` on a deploy-class job. If a deploy flakes, make it idempotent and rerun it by hand.
- *Why:* an automatic second attempt re-enters a half-applied deployment. This is argued, not measured. The docs require idempotence only for the `newest_*` process modes.
- *Verify:* `gljobs` prints no `deploy job with retry` line.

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
| CI Lint on CE 19.6.3 | the dry run catches the workflow drop and `needs` on a removed job, static lint does not; MR refs refused; `merged_yaml` shows YAML 1.1 readings | .agents/research/ci-testing/gl-lint-live.md | measured 2026-12-11 |
| quoted `"/re/"` on the right of `=~` | converted to a regex by `Lexeme::Pattern.build_and_evaluate` | https://gitlab.com/gitlab-org/gitlab/-/raw/master/gems/gitlab-ci-config/lib/gitlab/ci/pipeline/expression/lexeme/matches.rb | master 2026-12-11 |
| `include:cache` | `remote` only; experiment 18.9, GA 19.0; `true` = 1 h, range 1 min to 1 day | https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md | master 2026-12-11 |
| `include:integrity` | introduced 17.9 (trust rule owned by GL-CAT) | same | master 2026-12-11 |
| `needs` per job | 50 | https://docs.gitlab.com/administration/cicd/limits/ | 2026-12-11 |
| `extends` depth | 11 hard, 3 advised | https://docs.gitlab.com/ci/yaml/yaml_optimization/ | 2026-12-11 |
| `!reference` nesting | 10 in `script`/`before_script`/`after_script` | same | 2026-12-11 |
| `parallel:matrix` | 200 permutations; job name 255 chars; `value`/`alias` 19.7 behind default-off flag | https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md | master 2026-12-11 |
| `$[[ matrix.X ]]` | introduced 18.6, only in `needs:parallel:matrix` | https://docs.gitlab.com/ci/yaml/matrix_expressions/ | 2026-12-11 |
| YAML file limits | 2 MB, depth 100 | https://docs.gitlab.com/administration/cicd/limits/ | 2026-12-11 |
| merge settings | `only_allow_merge_if_pipeline_succeeds` and `allow_merge_on_skipped_pipeline` both `false` on a new CE 19.6.3 project; group value can apply (`inherit_group_setting`) | https://docs.gitlab.com/user/project/merge_requests/auto_merge/ | measured 2026-12-11 |
| named required checks | external status checks, Ultimate only; on CE the field is absent and the endpoint 404s | https://docs.gitlab.com/user/project/merge_requests/status_checks/ | 2026-12-11 |
| `trigger:strategy` | `mirror` introduced 18.2; `depend` "not recommended", no removal; default = success once the child exists | https://docs.gitlab.com/ci/yaml/#triggerstrategy | 2026-12-11 |
| `trigger:include:component` | 15.9 behind a flag, flag removed 16.3; `trigger:include:inputs` and `trigger:inputs` 17.11 | https://docs.gitlab.com/ci/inputs/ | 2026-12-11 |
| child depth | 2 levels of child pipelines; 1000 downstream pipelines per hierarchy; multi-project has no nesting limit | https://docs.gitlab.com/ci/pipelines/downstream_pipelines/ | 2026-12-11 |
| `trigger:forward` defaults | `yaml_variables: true`, `pipeline_variables: false` | https://docs.gitlab.com/ci/yaml/#trigger | 2026-12-11 |
| `needs:pipeline:job` `optional` | 19.5 | https://docs.gitlab.com/ci/yaml/#needs | 2026-12-11 |
| jobs API `bridges` | deprecated 19.2, use `trigger_jobs` | https://docs.gitlab.com/api/jobs/ | 2026-12-11 |
| `interruptible` / `auto_cancel` defaults | `interruptible: false`; `on_new_commit: conservative` (values `conservative`, `interruptible`, `none`); `on_job_failure: none` (values `all`, `none`) | https://docs.gitlab.com/ci/yaml/#interruptible | 2026-12-11, measured on CE 19.6.3 |
| project timeout | default 60 min, minimum 10 min, below one month; pending jobs dropped after 24 h; a job silent for 1 h is dropped | https://docs.gitlab.com/ci/pipelines/settings/ | 2026-12-11 |
| runner `maximum_timeout` | minimum 600 s; caps every job `timeout` | https://docs.gitlab.com/ci/runners/configure_runners/ | 2026-12-11, measured |
| `retry` | `max` 0 to 2; default retries every failure type; `exit_codes` GA 17.5 | https://docs.gitlab.com/ci/yaml/#retry | 2026-12-11 |
| legacy `retry:when` values | `stuck_or_timeout_failure`, `job_execution_timeout` deprecated 19.1, removal 20.0 (May 2027); CI Lint warns | https://docs.gitlab.com/update/deprecations/ | 2026-12-11 |
| runner-detected timeout reason | runner 19.6.0 records `job_execution_timeout`, not `server_timeout_running` | .agents/research/ci-gitlab-pipelines/gl-cancel-timeout-retry.md §7 | measured 2026-12-11 |
| `resource_group` process modes | API only; default `unordered`; `oldest_first`, `newest_first`, `newest_ready_first` | https://docs.gitlab.com/api/resource_groups/ | 2026-12-11 |
| "Skip branch pipelines for merge requests" | beta since 19.2; projects API 19.4 | https://docs.gitlab.com/ci/pipelines/settings/#skip-branch-pipelines-for-merge-requests | 2026-12-11 |
| outdated-deployment retries | flag `ci_prevent_unsuccessful_outdated_deployment_retries`, 19.7, default off | https://docs.gitlab.com/ci/environments/deployment_safety/ | 2026-12-11 |
| measured servers | wave 2: CE 19.6.3, runner 19.6.0 and 19.6.2; gitlab.com ran 19.7, not measured | https://hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?page_size=50&name=19. | 2026-12-11 |
| measured tools | gitlab-ci-local 4.78.0, check-jsonschema 0.40.0, Checkov 3.4.14, PyYAML 6.0.4 (6.0.2 for the wave-2 `glyaml` re-test) | dives' scratch | 2026-12-11 |

## Applied to the fleet

**Fleet: not applicable. Every rule is a new commitment.** The fleet has 0 GitLab pipeline files. `find /home/mherwig/dev -maxdepth 7 ( -name node_modules -o -name target -o -name worktrees ) -prune -o ( -name '.gitlab-ci.y*ml' -o -path '*/.gitlab/ci/*' -o -name func.yml ) -print | wc -l` returned 0 (2026-12-11), which matches the frame and the GitHub-only scope of [shape]. All 33 rules apply only when a fleet repository adopts GitLab.

**Catalog (this repository).** The catalog has 0 GitLab job-selection, include, `needs`, trigger, retry or deploy-safety rows ([cat] line 348). `shell-quality` and `telemetry-quality` load on `.gitlab-ci.yml` ([cat] line 34), but they own only shell (SH-CI-28/29/33) and trace context. GL-FLOW-18 cites SH-CI for shell and adds the YAML-level half.

**The public GitLab corpus.** The frame names it the GitLab grounding. Wave 1 rows come from reading on 2026-12-11. Wave 2 rows come from `gljobs` and greps on fresh shallow clones made the same day. The clones are `gl-c-opentofu` 62da55c, `gl-c-ruby` 4f6db2f and `gl-c-secret-detection` 9a58299, the same SHAs as wave 1.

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
| GL-FLOW-21 | satisfied | `gl-c-opentofu`: 23 `trigger:` jobs, 23 `strategy: mirror`, 0 `depend` (for example `tests/integration.gitlab-ci.yml:22`) |
| GL-FLOW-21 | **violated** (low harm) | `gl-c-ruby/.gitlab-ci.yml:4` (4f6db2f): `strategy: depend` on a `parallel:matrix` trigger (:1-10). It differs from `mirror` only for a blocking manual child job, and that job would hang the self-test |
| GL-FLOW-23 | **violated** | `gl-c-opentofu/templates/full-pipeline.yml:676`, `validate-plan.yml:392`, `validate-plan-apply.yml:563`, `validate-plan-destroy.yml:561`: `forward: pipeline_variables: true` with no comment naming the variables. GL-SEC-13 rates the same lines not applicable for masking, because they target a same-project child |
| GL-FLOW-23 | not adopted (SHOULD part) | `gl-c-opentofu`: 23 trigger jobs without `inherit:`; `gl-c-ruby/.gitlab-ci.yml:1` likewise |
| GL-FLOW-26 | **violated** | `gl-c-opentofu/templates/apply.yml:276`, `destroy.yml:222`, `delete-state.yml:95`, `plan.yml:264`, `detect-drift.yml:263`, `fetch-mr-plan.yml:242`: `resource_group` and `environment` with no `interruptible:`. They rely on the `false` default, so a consumer that writes `default: interruptible: true` makes apply and destroy cancellable mid-run |
| GL-FLOW-28 | satisfied | `gl-c-opentofu/templates/apply.yml:289`: group keyed by state name (`resource_group_name` default `$GITLAB_TOFU_STATE_NAME`, :84), not by ref |
| GL-FLOW-29 | partly satisfied | `gl-c-opentofu/templates/apply.yml:110`: `rules` input default `[{when: manual}]`, so an MR pipeline offers a blocking manual apply (the apply-before-merge form) with no intent comment. The ref choice is left to the consumer. `plan` and `fetch-mr-plan` hold the group as a state lock and correctly run on MRs |
| GL-FLOW-31 | **violated** (SHOULD) | `gl-c-opentofu`: no `timeout:` in any pipeline file; `gljobs` flags the 6 deploy-class template jobs above |
| GL-FLOW-32 | satisfied (exception) | `gl-c-opentofu/tests/unit.gitlab-ci.yml:47-51`: `{max: 2, when: [script_failure, runner_system_failure]}`, with the transient-registry reason commented at :45-46. This is the only `retry:` in the three repositories |

## AI-agent failure modes

The list is ranked by how often each class bites, using the dives' AI-agent tables. Wave 2 added one new class, number 3 (assuming a result reaches the merge gate). It added new instances to classes 1, 2, 4, 5 and 6. The old classes 3 to 6 moved down one place; their content is unchanged.

1. **Habits from other CI systems and from stale training data.**
   - Mistakes:
     - writes `only: [main]` or `only: [merge_requests]`;
     - ends a list with `- when: always` "to run everywhere";
     - writes `changes: ["./src/**"]`;
     - invents `workflow:rules:allow_failure` or `needs`;
     - adds `retry: 2` "for flaky tests";
     - copies `when: [runner_system_failure, stuck_or_timeout_failure]` from an old docs example;
     - writes GitHub's `concurrency:` or `cancel-in-progress:`;
     - expects `resource_group` to cancel the older deploy;
     - writes `strategy: depend` from older tutorials;
     - ports GitHub's aggregate gate job but leaves "Pipelines must succeed" off.
   - Catch: GL-FLOW-01, -06 and -08 greps; for workflow keys, the allowed list in GL-FLOW-03; `gljobs` (GL-FLOW-21, -32); CI Lint `.errors` for unknown keys; the GL-FLOW-20 settings read.
2. **Assuming composition appends or inherits.**
   - Mistakes:
     - expects a consumer `script:` or an `extends` child to add to the template's array (as GitHub composite steps do);
     - writes `variables: {}` to "reset" a job;
     - copies the parent's `workflow:rules` or `merge_request_event` test into a child file, as if the child shared the parent's context;
     - uses `forward: yaml_variables: false` to "send fewer" variables;
     - misses that `default: interruptible: true` also reaches deploy jobs and component jobs.
   - Catch: render the merged configuration (GL-FLOW-12) and grep it for the template's command; GL-FLOW-14 grep; the GL-FLOW-22 child-file grep; `gljobs` on the merged configuration (GL-FLOW-23, -26).
3. **Assuming a result reaches the merge gate.** This class is new in wave 2. Its mechanism: the agent believes the gate sees each job, but GitLab gates only on the pipeline's own status. That status ignores absent jobs, `allow_failure` jobs, and children triggered without `mirror`.
   - Mistakes:
     - triggers a child without `strategy`;
     - calls a `changes`-filtered job a "required check";
     - relies on an `allow_failure: true` job to block;
     - assumes "Pipelines must succeed" is on by default;
     - turns on "Skipped pipelines are considered successful" to free a wedged MR, which opens `[ci skip]`;
     - nests a third child level whose failure never surfaces.
   - Catch: GL-FLOW-20 settings read and always-job matrix row; `gljobs` (GL-FLOW-21); GL-FLOW-11 reading.
4. **Copying a minimal docs example as complete.**
   - Mistakes:
     - pastes GitLab's three-line workflow block and loses tag pipelines;
     - copies only the open-MR guard line, so the MR pipeline that should replace the branch pipeline is never accepted;
     - adds an MR rule inside a component and calls MR support done;
     - leaves the deploy job rule-less because "the workflow is set up".
   - Catch: GL-FLOW-03 context matrix and grep aids; GL-FLOW-04 root-file check; `gljobs` plus the GL-FLOW-19 deploy column (GL-FLOW-29).
5. **Plausible but wrong literals.**
   - Mistakes:
     - `$CI_PIPELINE_SOURCE == "merge_request"` or `== "tag"`;
     - `$VAR =~ "regex"`;
     - unquoted `0755`, `1.10` or `2026-12-11`;
     - `- echo Result: ok`;
     - "migrating" to `server_timeout_running` to keep retrying timeouts;
     - `retry: 3`;
     - `needs: [{pipeline: $CI_PIPELINE_ID}]`;
     - a misspelt `$CI_OPEN_MERGE_REQUESTS`, which evaluates empty without an error.
   - Catch: GL-FLOW-10 greps; the `glyaml` check (GL-FLOW-13, -18); the GL-FLOW-32 and -24 greps; the GL-FLOW-19 matrix.
6. **Trusting a local green.**
   - Mistakes:
     - cites `gitlab-ci-local` or schema validation as proof that selection, `needs`, octal values or MR enablement work;
     - treats a Checkov pass or fail as a verdict;
     - cites a gitlab-ci-local run as proof of `timeout`, `retry`, `interruptible`, `auto_cancel` or `resource_group` (measured: it ran 20 s under `timeout: 5 seconds` and made one attempt under `retry: 2`).
   - Catch: GL-FLOW-19 context matrix or a CI Lint dry run; GL-GATE-11 (a hosted pipeline id).
7. **Treating `needs` as harmless.**
   - Mistakes: adds `needs: [build]` while `build` has `rules`; adds `needs` and `dependencies` together, a habit from before GitLab 12.2.
   - Catch: GL-FLOW-15 reading plus a Lint dry run; GL-FLOW-16 grep.

## Open questions

**Needs an owner decision**
- *MR-mode default (GL-FLOW-03).* This is a platform decision made here. Overrule it if the catalog should prefer branch mode for simplicity on fork-heavy projects.
- *Server-settings rules (GL-FLOW-20, the auto-cancel setting in GL-FLOW-25, and GL-FLOW-30).* These rules prescribe project or API state that no file shows. Decide whether they ship in the rule file or only in the reference skill. This is the same decision as for GL-SEC-07/10/11/14/21.

**Deserves another research round**
- *gl-hosted-19.7 (new):* re-run the three wave-2 experiments against a gitlab.com 19.7 scratch group with the fixtures kept in `scratch/`. They are merge-gating `detailed_merge_status` labels, the child-pipeline matrix, and the cancel, timeout and retry fixtures. Above all, find out whether a newer runner still records `job_execution_timeout` for timeouts it detects. GL-FLOW-32 bans both reason families either way.
- *gl-retry-infra (new):* get a positive match for each of the five GL-FLOW-32 allow-list values, for example by killing the runner process or by a registry outage during an image pull. The allow-list rests on the docs' value text only.
- *gl-deploy-cancel (new):* three questions. Is a running deploy that inherits `interruptible: true` cancelled mid-run (GL-FLOW-26 rests on the docs)? Does `workflow:auto_cancel:on_job_failure: all` cancel a running deploy? (It cancelled siblings and later stages in J. Until this is settled, do not set it in a pipeline with deploy-class jobs.) In what order do the process modes run under `on_new_commit: none`?
- *gl-skip-branch-pipelines (new):* "Skip branch pipelines for merge requests" (beta since 19.2) may replace the open-MR guard of GL-FLOW-03. It may also remove the branch pipeline that the first push makes before the MR exists. Measure it before it reaches GA.
- *gl-merge-settings-inheritance (new):* the effective value of the two GL-FLOW-20 settings when a group sets them (`inherit_group_setting: true`), and merged-results or merge-train parents for merge gating and child pipelines.

The wave-1 questions are closed. gl-lint-calibration was answered by [gl-lint-live](ci-testing/gl-lint-live.md): it showed the workflow drop, the `needs` creation failure and the YAML 1.1 readings on CE 19.6.3. gl-required-checks, gl-downstream and gl-cancel-timeout-retry were folded in above.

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
10. **gl-required-checks rule 8 ("`$CI_OPEN_MERGE_REQUESTS` is racy, drop it") versus GL-FLOW-03 and gl-cancel-timeout-retry E2.** Resolved: rejected. The failing config (`scratch/gl-required-checks/run.py`, case `branch-pipeline-only`) had the guard but no `merge_request_event` accept rule, so the guard did exactly what it says. The push pipeline was evaluated after the MR existed, so it was dropped, and no MR pipeline was allowed to replace it. With the full block, E2 measured one pipeline per commit. GL-FLOW-03 now forbids the guard without the accept rule.
11. **Child-job accept rule: `$CI_PIPELINE_SOURCE == "parent_pipeline"` (gl-required-checks) versus `$CI_MERGE_REQUEST_ID` (gl-downstream).** Resolved: both were measured to work, and they do different jobs. GL-FLOW-22 uses an explicit accept such as `parent_pipeline` for every job and `$CI_MERGE_REQUEST_ID` for MR-only logic.
12. **GL-FLOW-11: the dive's "rewrite as a settings-plus-always-job MUST" versus ID stability.** Resolved: GL-FLOW-11 keeps its meaning (no `changes`-only removal of a gate). It is raised to MUST on the measured hole, with a covering-paths exception. The settings and the always-present job became GL-FLOW-20, because they have their own check (an API read) and their own failure (no pipeline, wedged MR).
13. **Timeout as MUST on every job (CTR-07) versus GHA-FLOW-12/28 and the exemplars.** Resolved: SHOULD (GL-FLOW-31). GitLab bounds every job at the 60-minute project default; GitHub's default is 360 minutes, which is why GHA-FLOW-12 stays MUST. `gl-c-opentofu` sets no timeout.
14. **The `retry:when` allow-list as a blanket ban on `script_failure` (CTR-09) versus `gl-c-opentofu/tests/unit.gitlab-ci.yml:47-51`.** Resolved: an exception for a commented transient network step on a non-test job. Network failures inside scripts are recorded as `script_failure`.
15. **"Every `resource_group` job admits only the default branch or tags" (CTR-05) versus opentofu's `plan` and `fetch-mr-plan`, which use the group as a state lock on MRs, and its manual apply-before-merge.** Resolved: GL-FLOW-29 covers jobs that change a shared target. An MR run is allowed as a commented `when: manual`.
16. **GL-CAT-03 rationale ("`depend` reports success when a downstream `allow_failure` job failed") versus gl-downstream's extra cells.** In those cells, `mirror` also reported success for the same child. Resolved: the only measured difference is a blocking manual child job (`depend` stays `running`; `mirror` shows `manual`). Routed to ci-gitlab-components to correct the GL-CAT-03 rationale. GL-FLOW-21 owns the general rule.
17. **gl-downstream's component self-test rule (trigger at `@$CI_COMMIT_SHA` with per-variant `inputs`) and its conclusion that the file-per-variant form can go.** Resolved: GL-CAT owns self-tests. Routed: GL-CAT-02/03 may drop the file-per-variant form, because the direct and the wrapped `trigger:include:component` forms both resolved and reported status faithfully. `gl-c-ruby` runs `trigger` with `parallel:matrix` in production (reading, not measured).
18. **CTR-14 (gitlab-ci-local ignores `timeout`, `retry`, `interruptible`, `auto_cancel`, `resource_group`).** Resolved: GL-GATE-11 owns this. Routed to ci-testing: add `retry`, `interruptible` and `auto_cancel` to its list, which already names `resource_group` and `timeout`. GL-FLOW-19 and Verdict 8 point to it.
19. **The docs say a blocking manual pipeline is "blocked"; the API measured `manual`.** Resolved: rules and checks read the API value `manual`.
20. **The docs' advice to migrate legacy `retry:when` values to `server_timeout_*` versus runner 19.6.0, which still records `job_execution_timeout` for a timeout it detects.** Resolved: do not migrate. Stop retrying timeouts (GL-FLOW-32). A mechanical migration would silently stop the retries it meant to keep.
21. **Overlap with GL-SEC.** Resolved: GL-SEC-05 owns the credential half of deploy-job ref rules; GL-FLOW-29 covers the deploy target itself. GL-SEC-13 owns secrets and multi-project variable hand-off as a MUST; GL-FLOW-23 is the general SHOULD.
22. **Image-pull failure reason: the docs list it under `script_failure`; 19.6.3 measured `runner_configuration_error`.** Resolved: the measurement holds for 19.6.3. GL-FLOW-32 bans both values from `retry:when`, so the rule does not depend on which one is right.

## Sub-artifacts

- [gl-rules-workflow.md](ci-gitlab-pipelines/gl-rules-workflow.md): `rules` versus `only`/`except`, `workflow:rules`, duplicate pipelines, `rules:changes`, manual jobs, pipeline source values, Checkov and gitlab-ci-local calibration.
- [gl-include-merge-dag.md](ci-gitlab-pipelines/gl-include-merge-dag.md): include merge order and limits, `extends`, anchors, `!reference`, `null`, `needs`, `dependencies`, matrix, YAML quoting traps.
- [gl-required-checks.md](ci-gitlab-pipelines/gl-required-checks.md) (wave 2): what "Pipelines must succeed" and the skipped setting block, across 16 pipeline shapes on CE 19.6.3.
- [gl-downstream.md](ci-gitlab-pipelines/gl-downstream.md) (wave 2): child and multi-project pipelines; a 60-cell strategy matrix, child rules, variable forwarding, `needs:pipeline:job` and depth, on CE 19.6.3.
- [gl-cancel-timeout-retry.md](ci-gitlab-pipelines/gl-cancel-timeout-retry.md) (wave 2): `interruptible`, `workflow:auto_cancel`, `resource_group`, timeout precedence and `retry:when` on CE 19.6.3.
- [refute-facts.md](ci-gitlab-pipelines/refute-facts.md) and [refute-checks.md](ci-gitlab-pipelines/refute-checks.md): the wave-1 fact and verification refutations behind the first revision.
- [scratch/](ci-gitlab-pipelines/scratch/): fixtures, the gitlab-ci-local context matrix, Checkov and schema outputs, include experiments, and the wave-2 server scripts and raw logs.

## Key sources

- https://docs.gitlab.com/ci/jobs/job_rules/
- https://docs.gitlab.com/ci/yaml/workflow/
- https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/
- https://docs.gitlab.com/ci/yaml/
- https://docs.gitlab.com/ci/variables/predefined_variables/
- https://docs.gitlab.com/ci/yaml/includes/
- https://docs.gitlab.com/ci/yaml/yaml_optimization/
- https://docs.gitlab.com/ci/yaml/needs/
- https://docs.gitlab.com/ci/yaml/deprecated_keywords/
- https://docs.gitlab.com/user/project/merge_requests/auto_merge/
- https://docs.gitlab.com/ci/pipelines/downstream_pipelines/
- https://docs.gitlab.com/ci/resource_groups/
- https://docs.gitlab.com/ci/pipelines/settings/
- https://docs.gitlab.com/update/deprecations/
- https://gitlab.com/gitlab-org/gitlab/-/issues/424584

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

**2026-12-11, wave 2**, after [gl-required-checks.md](ci-gitlab-pipelines/gl-required-checks.md), [gl-downstream.md](ci-gitlab-pipelines/gl-downstream.md), [gl-cancel-timeout-retry.md](ci-gitlab-pipelines/gl-cancel-timeout-retry.md), and the grounding [gl-lint-live.md](ci-testing/gl-lint-live.md). No ID was renumbered, reused or retired. New IDs continue at GL-FLOW-20 and end at 33. GL-FLOW-50..54 stay reserved for ci-structure. The `gljobs` helper and the changed `glyaml` were run on planted wrong and right fixtures and on three freshly cloned exemplars, and went red and green as stated in the helper notes.

- *Helper `gljobs`:* **added.** It is one job-block awk for GL-FLOW-21, -23, -26, -27, -29 and -31 to -33, built from the dive's `glcheck.awk`. It also reads quoted template job names and reports the file name correctly across file boundaries; the dive's version credited a job to the next file.
- *Helper `glyaml`:* **changed.** `json.dumps(..., default=repr)` plus the empty-value test: an unquoted date is now reported where it used to crash with a `TypeError`, and `~` is now reported.
- *Verdict:* points 2, 6, 7 and 8 updated with the wave-2 and gl-lint-live measurements. Points 9 to 12 added (merge gating, downstream, deploy safety, retry). A "Documented gaps" paragraph was added.
- *GL-FLOW-02 (changed, evidence only):* the rule-less job default also drops jobs in a child pipeline under an MR parent.
- *GL-FLOW-03 (changed in place, meaning unchanged):* never write the open-MR guard without the MR-event accept rule. The Why now cites measurements (D: duplicate, E2: one pipeline per commit, the guard-only config: no pipeline, the misspelt variable). A fourth grep aid was added and tested.
- *GL-FLOW-09 (changed, evidence only):* the API status `manual`, `ci_still_running`, the optional-manual-only pipeline is `skipped`, and a manual child holds a `mirror` bridge. Still SHOULD.
- *GL-FLOW-10 (changed, evidence only):* `parent_pipeline` and `pipeline` confirmed in running jobs.
- *GL-FLOW-11 (changed in place, raised CONSIDER to MUST):* measured hole (`gate-changes-dropped` merged under "Pipelines must succeed"). An exception for a `changes` list that covers every input was added. Meaning unchanged.
- *GL-FLOW-12 (changed, verify only):* CI Lint `include_merged_yaml=true` added as a renderer.
- *GL-FLOW-15 (changed, evidence only):* the server confirmed static `valid: true` and dry-run `valid: false`. The verify names the error text to look for.
- *GL-FLOW-17 (changed, evidence only):* `trigger:include:component` at `@$CI_COMMIT_SHA` resolved on CE 19.6.3.
- *GL-FLOW-18 (changed in place, list widened):* underscore integers, dates and `~` were added to the lossy forms. The Why cites the server's `merged_yaml` readings.
- *GL-FLOW-19 (changed, scope):* names what a dry run cannot prove (MR context), points to GL-GATE-11, and adds the deploy column and the gating row.
- *GL-FLOW-20 (new, MUST):* merge settings, an always-present job, no skipped-setting cure, no `allow_failure` gate.
- *GL-FLOW-21 (new, MUST):* `strategy: mirror` on every trigger job.
- *GL-FLOW-22 (new, MUST):* child file shape (explicit rules, `$CI_MERGE_REQUEST_ID`, no copied workflow, every variant selects a job, no blocking manual job, depth 2).
- *GL-FLOW-23 (new, SHOULD):* variable hand-off by name or inputs; `inherit`; no `yaml_variables: false`; `pipeline_variables` only with a comment.
- *GL-FLOW-24 (new, SHOULD):* `needs:pipeline:job` through `PARENT_PIPELINE_ID`.
- *GL-FLOW-25 (new, MUST):* `on_new_commit: conservative`, written out.
- *GL-FLOW-26 (new, MUST):* explicit `interruptible: false` on deploy-class jobs, components included.
- *GL-FLOW-27 (new, SHOULD):* `default: interruptible: true`, only after GL-FLOW-26 holds.
- *GL-FLOW-28 (new, MUST):* one `resource_group` key per shared target.
- *GL-FLOW-29 (new, MUST):* ref rules on jobs that change a shared target; a commented manual MR apply is allowed.
- *GL-FLOW-30 (new, SHOULD):* `process_mode` through the API, and the parent/child deadlock.
- *GL-FLOW-31 (new, SHOULD):* timeouts; the dive's MUST was lowered (conflict 13).
- *GL-FLOW-32 (new, MUST):* `retry` form and allow-list, with the `script_failure` exception (conflict 14). It absorbs the dive's CTR-11 (legacy values).
- *GL-FLOW-33 (new, CONSIDER):* no `retry` on deploy-class jobs (argued only).
- *Dive candidates not adopted as rules:*
  - gl-downstream rule 7 (component self-tests) was routed to GL-CAT, and rule 14 (`trigger_jobs` instead of `bridges`) became a Dated facts row.
  - gl-downstream rule 12 (`branch:` on multi-project triggers) was dropped as low yield.
  - gl-required-checks rule 8 was rejected (conflict 10), and rule 10 (named checks are Ultimate-only) moved to the Verdict gaps.
  - From gl-cancel-timeout-retry, CTR-08 (runner `maximum_timeout`) was folded into the GL-FLOW-31 Why. CTR-12 (`on_job_failure`) moved to an open question because its effect on a deploy is unmeasured. CTR-13 (outdated-deployment setting) was dropped: docs-only, and the setting name is unverified. CTR-14 was routed to GL-GATE-11.
- *Applied to the fleet:* 9 rows added for GL-FLOW-21, -23, -26, -28, -29, -31 and -32. Four are violated: GL-FLOW-21 (low harm), -23, -26 and -31 (a SHOULD). One more is a SHOULD part that is not adopted.
- *AI-agent failure modes:* one new class (3, "Assuming a result reaches the merge gate"). New instances were added to classes 1, 2, 4, 5 and 6, and the old classes 3 to 6 moved down one place.
- *Open questions:* gl-lint-calibration was closed by gl-lint-live. gl-required-checks, gl-downstream and gl-cancel-timeout-retry were closed by this revision. Five new rounds were named, and one owner decision was added (server-settings rules).
- *Conflicts resolved:* items 10 to 22 added.
- *Key sources:* job_troubleshooting, script, variables, the raw keyword index and issue 440468 were swapped out for auto_merge, downstream_pipelines, resource_groups, pipelines/settings and deprecations. All five remain cited inline.

Severity after wave 2: MUST 01, 02, 03, 04, 06, 10, 11, 12, 13, 14, 15, 18, 19, 20, 21, 22, 25, 26, 28, 29, 32; SHOULD 05, 07, 08, 09, 16, 17, 23, 24, 27, 30, 31; CONSIDER 33.

**2026-12-11 (validation round 1, fixer gitlab).** Evidence: [heldout-r1-gl-pipelines](ci-audit/heldout-r1-gl-pipelines.md), [heldout-r1-gl-functions](ci-audit/heldout-r1-gl-functions.md), [review-content-gitlab](ci-audit/review-content-gitlab.md), [review-trigger-evals](ci-audit/review-trigger-evals.md). No ID renumbered or retired. Re-run on four public GitLab trees (inkscape, veloren, gitlab-runner, omnibus-gitlab) and on fixtures.
- *New GL-FLOW-34 (CONSIDER):* addressing one leg of a `parallel:matrix` job. Docs read 2026-12-11 (identifier order, no `optional`, generated names `NAME: [value]`); two trees (inkscape, gitlab-runner) showed gitlab-ci-local failing the valid expanded name. No MUST: not measured on a server.
- *New GL-FLOW-35 (SHOULD):* a generated pipeline file is fixed in its source. One tree (a soonix header); the GitHub twin GHA-FLOW-56 carries the primary reasoning.
- *Changed GL-FLOW-03:* an equivalent one-pipeline-per-push block is allowed (veloren's block, proved by the GL-FLOW-19 matrix); `workflow_rules.awk` accepts `$CI_MERGE_REQUEST_IID` as the MR accept and a final `when: always` as the tag accept, and reports job rules on `merge_request_event` under a workflow with no MR accept (the commonest bad form, planted and red).
- *Changed GL-FLOW-06, 21, 26 to 28, 31, 32 and the deploy-class term:* a doubled `if:` key and its `&&` fix; the REST trigger form beside `trigger:`; lock-only jobs (`resource_group:` alone) exempt from 26, 27, 29, 31, and a per-pipeline target is not a GL-FLOW-28 finding (runner `k8s-integration` groups); `gljobs.awk` prints `only`/`except` and `default: retry`, names the retry key's own line, and reports an `environment:` job with no `resource_group` as a read-each-hit line.
- *Changed GL-FLOW-22 and GL-FLOW-51:* new `trigger_files.awk` replaces the grep that listed every `local:` include; never feed `trigger:include` from a cache restore.
- *Changed the Gate (rule and GL-GATE-01, 03, 04, 05, 06):* file lists come from `gl_files.sh` (include:local closure, any letter case of `.gitlab/ci/`, root-anchored `templates/`, files a `func:` names); step 2 prints `SKIP` for two-document and `!reference`-as-value files (check-jsonschema false positive reproduced); steps 3 and 4 run through `local_gate.sh` (the `run:` guard was a comment, not code; three gitlab-ci-local misfires named; network and `.gitlab-ci-local/` cleanup); the exit-code sentence now says `xargs` maps 1 to 123. `gl_lint.py` reads colon keys, wrapped scalars, anchors, aliases and `<<` merges (4 of 5 trees could not be graded before), skips `func.yml` and `step.yml`, and `NODESC` (SHOULD) no longer fails the step.
- *Changed globs:* `templates/*.yml` and `templates/*/template.yml` are root-anchored (TE-1: Helm and docs templates loaded the rule). The `.gitlab/CI/` glob was tried and dropped: the glob-liveness check in `taskfile.yml` finds no file for it.
- *Rejected:* AD-13 (tag pins on `gitlab-org/components` as SHOULD): the delete-and-recreate measurement applies to any publisher, so a clause now says so. AD-15 to AD-17 and D15 name `ci-review` and the author skills, which other fixers own.
- *Validation round 2 (gl-pipelines, gl-components, gl-functions held-out reports):*
- *Changed the Gate (rule, GL-GATE-03, 04, 10):* `gl_files.sh schema` skips `!reference` as any mapping value (variables, image, matrix, rules), not only rules and if (gitaly: 10 schema errors on a valid pipeline); `all` and `scripts` follow `include: local:` from component templates (partials were unseen); new Gate step 7b `local_gate.sh merged` runs `gljobs.awk` over the preview (wireshark: 1 `bare retry` in files, 24 merged); step 8b `func_yml.sh`; `local_gate.sh` prints `ok gitlab-ci-local MODE`, names an HTTP 429 include fetch as rate limiting (9 of 10 back-to-back runs failed), and says a `run:` file's classic jobs get no preview; GL-GATE-17 and the GL-GATE-04 wrong/right fence are `text`, not runnable `sh`.
- *Changed `gljobs.awk`:* `retry: 0` is not a bare retry or a deploy retry; `<<:` jobs get a read-the-anchor suffix on trigger findings; guard accepts `CI_COMMIT_REF_PROTECTED` and `CI_COMMIT_BRANCH` compared with a variable, rules through `!reference` print a read line, and an environment-only deploy now needs a ref rule (GL-FLOW-29 false negative); Pages and publishing `run:` steps are deploy-class; a job that pushes is not lock-only; an `environment:` that only labels a build (artifacts, no url) is read, not deploy-class; `stuck_or_timeout_failure` prints its own read line (GL-FLOW-32).
- *Changed `workflow_rules.awk`:* tag `when: never` prints only when a job selects a tag; a workflow with no `rules:` prints a `read:` line instead of a finding (GL-FLOW-03 accepts job-rules-only designs when the GL-FLOW-19 matrix passes); new finding for a rule-less job under an MR workflow (GL-FLOW-02, a gap seen on two function projects).
- *Changed GL-FLOW-28, 32, 50 and the deploy-class term:* a ref-keyed `resource_group` is correct when the mutation is confined to one ref; `stuck_or_timeout_failure` is a measured-once SHOULD exception with a timeout and a comment; pipeline-created tags from a default-branch commit are the named equivalent of the ancestry job (tag protection is not); Pages and publishing `run:` steps join the deploy-class definition. GL-FLOW-52's count is now a real awk.
- *New GL-FLOW-62 (SHOULD):* a job that pushes back with a pipeline-starting token carries a loop guard (3 projects, one unguarded). *New GL-FLOW-63 (CONSIDER):* a hand-kept `--shallow-since` date (1 project, time bomb by reasoning). *New GL-FLOW-64 (SHOULD):* a deploy wait or verify that ends in `|| true` (1 project; twin of GHA-FLOW-61, so an instance and not a new class).
- *Rejected:* D23 (vendor components by exact tag as SHOULD): same ground as round-1 AD-13, the delete-and-recreate measurement applies to any publisher. N2 (`trigger:branch` takes predefined variables only): one code comment in one repository, and the where-variables-can-be-used page is silent on `trigger:branch`; not run. N4 (`needs:` on a manual job): an instance of GL-FLOW-15, one tree, no check to build. N8 (`StrictHostKeyChecking no`): a shell concern, `shell-quality`. D9 of gl-components (join of `input_script.awk` hits to the header): only a reading burden, the reading step is explicit. D26 and the ci-review items name `skills/ci-review`, which another fixer owns.

- *Validation round 3 (2026-12-11), rule depth files, gitlab fixer.* *New rows:* GL-FLOW-65 (SHOULD, `workflow:rules:variables` takes the first matching rule only: the `rules` page says "When a match is found, no more rules are checked"; one project writes one rule per combination; block lists workflow rules that set `variables:`); GL-FLOW-66 (SHOULD, an uploading or posting `curl` carries `--fail`: measured with curl 8.5.0, an HTTP 501 exits 0 without it and 22 with `--fail-with-body`; about 25 unguarded uploads in one project); GL-FLOW-67 (SHOULD, no release, deploy or publish authorised by commit title, message or MR title; GitHub twin GHA-FLOW-64; one project). *Changed rows:* GL-FLOW-03 drops "or ends in a bare `- when: always`" from the equivalence sentence (it needs the guard above it or a guard in every job) and `workflow_rules.awk` prints a `read:` line for that shape; GL-FLOW-28 states the fact that `CI_PIPELINE_ID` is a persisted variable and `resource_group` expands in GitLab, which does not support persisted variables (where-variables page, read 2026-12-11; use `CI_PIPELINE_IID`); GL-FLOW-50 names the `git branch --contains | grep` substring weakness, and both its blocks also treat a `/releases` API call as a release job; GL-FLOW-26/29 text and `gljobs.awk`: a `docker`, `crane`, `helm`, `oras` push in `script:` and a `run:` step that hands `jobToken`, `password` or `project_token` to a function are deploy-class (registry-push-only findings carry a read note), `environment: action: verify|access|prepare` prints one read line, an `extends` child in a file with `run:` jobs prints a read line, rules that test a variable print a workflow note. *Changed checks:* `local_gate.sh` classifies `tags: []`, `key: null` and a `number` input with `default: null` as `did not run` (all three reproduced with gitlab-ci-local 4.78.0), runs a non-root CI config through `--file`, prints `did not run` instead of the false `SKIP run: job` when no pipeline file is listed (xargs `-r` exits 0 on an empty list), and adds an origin read line to merged findings; `gl_files.sh` follows the shorthand string include and `local:` without a slash, skips `environment: {action: stop}` with no name for check-jsonschema (reproduced), drops `.gitlab-ci.yml` under `templates/` and `examples/` from `pipeline`, and adds the `runs` list; `image_refs.awk` reads only image keys and image variables and ends lines in `[MUST]` or `[SHOULD]`; `workflow_rules.awk` cuts a job name at the final colon; blocks GL-FLOW-13 (YAML-aware anchor regex), GL-FLOW-14 (`needs: []` dropped), GL-GATE-03 (CI files only), GL-GATE-13 (token guard), GL-CAT-01 (closure list, `@$[[ inputs.* ]]` with a read line), GL-CAT-02 (jobs-API curl only, positive `needs:` count), GL-CAT-06 (`git ls-remote --tags`), GL-SEC-09/22/28/29 and GL-COMP-01/05/06/07/08 (see the security and components logs). Gate: steps 7c (`workflow_rules.awk` over every pipeline file) and 7d (`include_ref.awk`, `gl_lint.py trig`) added; step 8 reads the `runs` list. *Rejected:* A-16 as a row change beyond wording (GL-SEC-20 stays SHOULD; the GitLab.com note is added), A-20 steps for `gl_lint.py tags` and `trigger_files.awk` (depth blocks keep them; SHOULD or reading checks), A-13 origin attribution in the tool (the preview carries none; a read line says so).
