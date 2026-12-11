---
title: "`spec:inputs` as a typed, validated contract (GitLab 19.x)"
topic: GitLab CI/CD components and pipelines - input declaration, interpolation, validation
agent: gl-inputs-contract (wave 1, group ci-gitlab-components)
model: sonnet
date_researched: 2026-12-11
sources_count: 14
scope: |
  Covers: `spec:inputs` keywords (type, default, description, options, regex, rules), interpolation functions,
  limits, pipeline-level inputs, injection, naming, and what offline tools catch. Docs read are the GitLab
  `master` docs source (19.x, mentions 19.7), fetched 2026-12-11.
  Not covered: component layout, versioning, release, catalog (other dives); GitLab Functions (`func.yml`,
  `${{ }}`). The GitLab CI Lint API did NOT run (no token, no `glab`). The fleet is GitHub-only; this serves any GitLab team.
---

# `spec:inputs` as a typed, validated contract

## Table of contents

1. Summary
2. Findings (1 declaration keywords, 2 typing, 3 defaults and mandatory inputs, 4 regex and issue 477707,
   5 options and rules, 6 limits and conflict 23, 7 interpolation functions, 8 injection and `posix_escape`,
   9 `rules:if`, `!reference`, variables, 10 inputs versus variables, pipeline-level inputs, 11 naming,
   12 experiment: what each tool catches)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Declare every input with an explicit `type`, a `default` and a `description`; a typed, defaulted input is the contract GitLab validates at pipeline creation.
- An input that replaces a whole YAML value keeps its type; inside a larger string it is a string. Never quote a typed input to "make it a string" unless you want a string.
- No `default` means mandatory. Mandatory is acceptable only for a component that is always included with `include:inputs`; pipeline-level inputs in `.gitlab-ci.yml` always need a default or automatic pipelines fail.
- `default: ''` is the documented way to say "no value" (it keeps the input optional).
- Do not put `/` around a `regex`; RE2 syntax, `type: string` only, anchor it (`^...$`). The "empty string rejected by regex" bug (issue 477707) was fixed in 18.1; the opentofu `FIXME` is stale.
- `options` allows at most 50 values, the `default` must be one of them, and `boolean` cannot use `options`.
- `posix_escape` is documented as unsafe for untrusted input. Replace it with a constrained type (`number`, `boolean`), `options`, or an anchored `regex`; keep values out of shell source by passing them through a non-expanding job variable.
- The two limits in conflict 23 are different: 500 inputs per `spec:inputs` section (components: enforced at publish), and "a pipeline can take up to 20 inputs" (pipeline-level run). The pipeline-side count limit is behind `ci_limit_spec_inputs_count`, disabled by default.
- Function chains: at most 3 functions per block, run left to right. Put `default(...)` first, `expand_vars` before `posix_escape`.
- Interpolation block must be under 1 KB; a string containing one under 1 MB; the whole component `spec` under 256 KiB (19.7).
- `$VARIABLE` in an input `default` stays literal text; `$VARIABLE` in `spec:inputs:rules:if` is `null`. Project and group variables never change an input.
- Inside `rules:if`, quote the interpolation: `'"$[[ inputs.x ]]" == "value"'`; an unquoted string value fails with a rules-expression error.
- Never pass `!reference` as an input value or default: inputs are interpolated before tags resolve.
- An empty `spec:inputs:` (key with no children) breaks component release; write an empty `spec:` instead.
- Use `snake_case` input names (official components: 754 of 897 names underscore, 0 hyphen); hyphen works but is the minority and the `to-be-continuous` convention only.
- `check-jsonschema --builtin-schema vendor.gitlab-ci` cannot read a two-document component file and false-positives on typed interpolation; `gitlab-ci-local --preview` is the useful offline check; the Lint API is the only real one.

## Findings

### 1. Declaration keywords and structure

`spec:inputs` lives in a header document separated from jobs by `---`; interpolation uses `$[[ inputs.input-id ]]` outside the header
([inputs docs](https://docs.gitlab.com/ci/inputs/), raw source `doc/ci/inputs/_index.md`, read 2026-12-11). Inputs are available only in the file that
defines them; included files get values explicitly through `include:inputs`. The configured keys are `default`, `description`, `options`, `regex`, `type`, `rules`
([inputs docs, "Input configuration"](https://docs.gitlab.com/ci/inputs/#input-configuration)). GA in 17.0 ([inputs docs history](https://docs.gitlab.com/ci/inputs/)).

Version history of what is safe to rely on (all quoted from the fetched pages; dates are GitLab release numbers, not calendar dates):

| Feature | Since | Flag state (docs, 2026-12) |
|---|---|---|
| `spec:inputs` | GA 17.0 | none |
| Pipeline-level inputs (`.gitlab-ci.yml` header) | 17.11 | none ([inputs docs, "For a pipeline"](https://docs.gitlab.com/ci/inputs/#for-a-pipeline)) |
| `spec:include` external input files | 18.6 flag `ci_file_inputs`, GA 18.9 | flag removed; not allowed in components |
| `spec:inputs:rules` | 18.7 | none |
| `posix_escape` | 18.6 | none |
| `spec:component` context (`name`, `sha`, `version`, `reference`) | beta 18.6, GA 18.7 | flag removed ([yaml docs `spec:component`](https://docs.gitlab.com/ci/yaml/#speccomponent)) |
| `default: null` in input rules | 18.9 | none |
| Array index `inputs.x[0]` | 18.10 flag `ci_inputs_array_index_operator`, GA 18.11 | flag removed |
| `options` on array inputs | 19.0 | none |
| `split(...)` function | 19.2 flag `ci_interpolation_split_function`, GA 19.2 | flag removed |
| `default(...)` function | 19.6 flag (on by default), GA 19.7 | flag removed |
| `spec:description` (catalog page text) | 18.10 | none |
| `spec` section size cap 256 KiB | 19.7 | enforced at release ([components docs](https://docs.gitlab.com/ci/components/)) |

Rule of thumb that follows: anything GA in 17.x or 18.x is safe for a self-managed instance on 18.x; `split`, `default()`, array-`options` need 19.x (check `$CI_SERVER_VERSION`; this is a version gate, not a runtime check).

### 2. Typing: whole value versus embedded

Types are `string` (default), `number`, `boolean`, `array`. "When an input replaces an entire YAML value in the CI/CD configuration, it is interpolated into the configuration as its specified type"; "When an input is inserted into a YAML value as part of a larger string, the input is always interpolated as a string" ([inputs docs, "Input types"](https://docs.gitlab.com/ci/inputs/#input-types)).

```yaml
# right: whole value, keeps type number / boolean / array
test_job:
  allow_failure: $[[ inputs.boolean_input ]]
  needs: $[[ inputs.array_input ]]
  parallel: $[[ inputs.number_input ]]
  script: curl "https://gitlab.com:$[[ inputs.port ]]"   # embedded: string "8080"
```

```yaml
# wrong: quoting turns the value into a string and the key rejects it (UNVERIFIED on a live instance: gitlab-ci-local does not distinguish)
job:
  parallel: "$[[ inputs.parallel_count ]]"
```

Array inputs: when an array input is the whole array item its items are spliced into the surrounding array (`tags: [ $[[ inputs.tags ]], extra ]`); `- prefix-$[[ inputs.tags ]]` makes a string ([inputs docs, "Extend an array input"](https://docs.gitlab.com/ci/inputs/#extend-an-array-input-with-additional-items)). Used in a `script:` string the array becomes its string representation. Experiment: `script: echo $[[ inputs.args ]]` rendered `echo ["a","b"]` in gitlab-ci-local 4.78.0 (`scratch/gl-inputs-contract/gitlab-ci-local.out`, case `array-script-wrong`); index access (`inputs.args[0]`) rendered `first=["a","b"]` there because gitlab-ci-local has no index operator (GitLab 18.11+ returns `a`; UNVERIFIED locally). Arrays passed manually (UI, API, push options, schedules) must be JSON ([inputs docs](https://docs.gitlab.com/ci/inputs/#array-type)).

An untyped input given a non-string default is invalid: `default: false` without `type: boolean` fails (check-jsonschema: `{'default': False} is not valid under any of the given schemas`; gitlab-ci-local: ``dry_run` input: provided value is not a string.``; case `bool-wrong`). This is the cheapest catch of the "untyped boolean" mistake.

### 3. Defaults, mandatory inputs, `$VAR` in defaults

- "Inputs are mandatory if `default` is not specified"; "Use `default: ''` to have no default value" ([inputs docs](https://docs.gitlab.com/ci/inputs/#define-input-parameters-with-specinputs), [yaml docs `spec:inputs:default`](https://docs.gitlab.com/ci/yaml/#specinputsdefault)). The YAML reference adds: "Avoid mandatory inputs unless you only use inputs with `include:inputs`" ([yaml docs `spec:inputs`](https://docs.gitlab.com/ci/yaml/#specinputs)).
- "You should always set default values when using inputs to configure new pipelines with any method other than `include`. Otherwise the pipeline could fail to start if a new pipeline triggers automatically" (merge request, branch, tag pipelines) ([inputs docs](https://docs.gitlab.com/ci/inputs/#define-input-parameters-with-specinputs)). "You cannot manually set inputs for merge request pipelines" ([inputs docs, "For a pipeline"](https://docs.gitlab.com/ci/inputs/#for-a-pipeline)).
- Experiment: a mandatory input not passed fails: ``target` input: required value has not been provided.` (gitlab-ci-local, case `nodefault-wrong`); the same file with `default: ''` renders `echo "target="` (case `nodefault-right`).
- "CI/CD variables are not expanded in the `spec:inputs` section. For example, a `$VARIABLE` in `default` is kept as literal text, and a `$VARIABLE` in `rules:if` evaluates to `null`. To expand variables in an input value, use the `expand_vars` function where you use the input" ([inputs docs](https://docs.gitlab.com/ci/inputs/#define-input-parameters-with-specinputs)). `expand_vars` expands only variables usable in `include` and not masked; environment-scoped variables are not seen; no nested expansion ([inputs docs, `expand_vars`](https://docs.gitlab.com/ci/inputs/#expand_vars)).
- The official `branch: default: $CI_DEFAULT_BRANCH` example works only because the expression `$CI_COMMIT_REF_NAME == $CI_DEFAULT_BRANCH` is valid after interpolation ([inputs docs, Troubleshooting](https://docs.gitlab.com/ci/inputs/#yaml-syntax-errors-when-using-inputs-in-rules)).

### 4. `regex` and conflict 24 (issue 477707)

Docs: "Do not enclose the regular expression with the `/` character. For example, use `regex.*`, not `/regex.*/`"; RE2; `type: string` only; "Validation ... happens before variable expansion" so the raw `$VAR` text is validated ([yaml docs `spec:inputs:regex`](https://docs.gitlab.com/ci/yaml/#specinputsregex)). The default is validated too: it fails if "the default value does not match the regular expression" ([yaml docs `spec:inputs:default`](https://docs.gitlab.com/ci/yaml/#specinputsdefault)).

Issue 477707 ("match? method of the ::Gitlab::UntrustedRegexp class preventing the validation of empty strings as the default value", opened 2024-08-07): state **closed 2025-06-02**, milestone **18.1**, labels `severity::2`, `workflow::complete` ([issue page](https://gitlab.com/gitlab-org/gitlab/-/issues/477707); state read from the [issues API](https://gitlab.com/api/v4/projects/gitlab-org%2Fgitlab/issues/477707), saved `scratch/gl-inputs-contract/issue477707.json`). Fix: MR !192082 "Allow empty string matching in RegEx", merged **2025-05-29**; `string_input.rb#validate_regex` now calls `safe_regex.match?(value, allow_empty_string: true)` while `UntrustedRegexp#match?` still rejects empty strings by default and `nil` always ([MR](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/192082), [diff via API](https://gitlab.com/api/v4/projects/278964/merge_requests/192082/changes)).

**Settlement of conflict 24:** the glx claim is true historically but stale. On GitLab 18.1 and later, an input regex that matches the empty string (`^(@sha256:[a-z0-9]{64})?$`) validates `''` for both default and provided values. The `# FIXME` in the official `gl-c-opentofu/templates/plan.yml:55-58` (commented-out `regex: '^(@sha256:[a-z0-9]{64})?$'`) is still present at clone HEAD (2026-12-11) and cites a bug fixed 18 months earlier. The glc claim (no `/` wrapping) is also true. Evidence for the slash rule: gitlab-ci-local treats the slashes as literal pattern characters (`/^v\d+\.\d+$/ ... v1.0 does not match required regex: /^v\d+\.\d+$/`, case `regex-slash`; the same file without slashes passes, `regex-plain`). UNVERIFIED on a live instance: that the regression has not returned after 18.1 (the docs page lists no empty-string caveat; the Lint API did not run); the upstream `master` source file could not be fetched (Cloudflare challenge).

Planted `regex-empty.yml` (`regex: ^(/[\w-]+){0,2}$`, `default: ''`) passes gitlab-ci-local, but gitlab-ci-local uses a JavaScript regex engine, not RE2, so that proves nothing about GitLab; treat as `did not exercise RE2`.

### 5. `options` and `rules`

- `options`: limit 50 per input; types `string` or `number`, "but not `boolean`"; a `default` outside the list is a pipeline validation error ([yaml docs `spec:inputs:options`](https://docs.gitlab.com/ci/yaml/#specinputsoptions)). Experiment: ``env` input: `staging` cannot be used because it is not in the list of allowed options.` (case `options-baddefault`, gitlab-ci-local; matches the doc).
- `rules` (18.7): ordered, first matching `if` wins, a rule without `if` is the fallback and "must define `options` with at least one value"; "All rules with `options` must also define a `default` ... in the `options` list"; "You cannot use both `rules` and top-level `options` or `default` for the same input" ([yaml docs `spec:inputs:rules`](https://docs.gitlab.com/ci/yaml/#specinputsrules)). `default: null` without `options` makes the field user-entered, 18.9 ([inputs docs](https://docs.gitlab.com/ci/inputs/#allow-user-entered-values-with-default-null)). Boolean comparison in input rules uses literals: `if: $[[ inputs.publish ]] == true`.
- Note the difference: inside `spec:inputs:rules:if` the boolean literal `== true` is correct; inside a job `rules:if` the interpolated value is text, so use the quoted string form (section 9).

### 6. Limits and conflict 23

Quotes, all from the fetched pages:

- Inputs page: "A pipeline can take up to 20 inputs." ([inputs docs, "For a pipeline"](https://docs.gitlab.com/ci/inputs/#for-a-pipeline)).
- YAML page: "A `spec:inputs` section can declare at most 500 inputs. Publishing a CI/CD component version with more inputs fails. For pipelines, the limit is behind the `ci_limit_spec_inputs_count` feature flag, which is disabled by default." ([yaml docs `spec:inputs`](https://docs.gitlab.com/ci/yaml/#specinputs)).

**Settlement of conflict 23:** both are current and measure different things. 500 = declarations per `spec:inputs` section; hard at component publish, opt-in (flag, off) for pipeline files. 20 = values a pipeline-level run accepts (the pipeline-input feature, 17.11). UNVERIFIED: whether the 20 is enforced as a declaration-count error or only as a run-time value count; no flag name is given for it, and the Lint API did not run. Practical rule: keep a component under about 20 inputs anyway (the audit's largest, opentofu, has 112 unique); keep a pipeline-level header under 20.

Other numeric limits (fetched): 50 options per input; interpolation block under 1 KB; a string containing an interpolation under 1 MB ([inputs docs](https://docs.gitlab.com/ci/inputs/#define-input-parameters-with-specinputs)); up to 5 chained array indices per segment; `spec` of a component under 256 KiB, else release fails (19.7) ([components docs](https://docs.gitlab.com/ci/components/)).

### 7. Interpolation functions

Syntax: `$[[ inputs.id | f1 | f2 | f3 ]]`; "A maximum of 3 functions may be specified in a single interpolation block"; executed in the order written ([inputs docs](https://docs.gitlab.com/ci/inputs/#specify-functions-to-manipulate-input-values)).

| Function | Since | Rule |
|---|---|---|
| `expand_vars` | pre-17 | expands unmasked include-usable variables; literal if not found |
| `truncate(offset,length)` | pre-17 | `0123456789 | truncate(3,5)` gives `34567`; errors on `null` |
| `posix_escape` | 18.6 | best effort only; not a security control; run after `expand_vars` |
| `split('sep')` | 19.2 | string to array; trims, drops empties; use for `tags:` from a comma string |
| `default('x')` / `default(inputs.y)` / `default(component.version)` | 19.7 GA | replaces `null` or `''` (not `false`, `0`, `[]`); fallback has no `'`, `|`, `]]`; must come first |

Order rules from the page: "If you combine `default` with other functions, you must set `default` first" and "If you combine `posix_escape` with `expand_vars`, you must set `expand_vars` first. Otherwise `posix_escape` would escape the `$`". Experiment: gitlab-ci-local 4.78.0 prints `WARN interpolation functions is currently not supported ... Functions will just be a no-op` and renders the input unchanged (`fnorder-wrong`, `escape-wrong`, `array-script-right`): offline preview cannot validate any function chain.

### 8. Injection and `posix_escape`

The docs warn: "Do not rely on `posix_escape` for security purposes with untrusted input values." Even escaped, "Shell code included in the string might be executed", quotes might escape surrounding quoting, variable references could read protected variables, redirection could read or write files, and unescaped spaces split arguments. The documented remedy is to "ensure that your inputs are trusted" with `type: number|boolean`, `regex`, or `options` ([inputs docs, `posix_escape`](https://docs.gitlab.com/ci/inputs/#posix_escape)).

Mechanism: interpolation is textual substitution into the YAML before parsing, so an input value becomes part of `script:` source. Whoever can set the input (`include:inputs` author, a pipeline run by a Developer, API/trigger caller, schedule owner) can inject shell. Wrong versus right:

```yaml
# wrong: value is shell source; posix_escape is "best effort"
spec:
  inputs:
    msg:
      default: hello
---
job:
  script: sh -c "echo $[[ inputs.msg | posix_escape ]]"
```

```yaml
# right (1): constrain the value so no metacharacter can pass
spec:
  inputs:
    msg:
      regex: ^[A-Za-z0-9 ._-]{0,64}$
      default: hello
      description: Message; restricted charset.
---
job:
  script: echo "$[[ inputs.msg ]]"
```

```yaml
# right (2): free-form text must reach the shell as DATA, not source
spec:
  inputs:
    msg:
      default: hello
---
job:
  variables:
    MSG:
      value: $[[ inputs.msg ]]
      expand: false     # `variables:expand`: value is not re-expanded
  script: printf '%s\n' "$MSG"
```

Right (2) is an engineering inference, not a quoted GitLab recommendation, and it has a gap: the input text still lands in the YAML scalar, so it must survive YAML quoting (a value containing a newline, `: ` or a leading `*` may change the document shape). Combine it with a `regex` that forbids newlines and quote characters whenever the input can be set by anyone but the pipeline owner. `variables:expand: false` is documented ([yaml docs `variables:expand`](https://docs.gitlab.com/ci/yaml/#variablesexpand)). UNVERIFIED: that GitLab quotes the interpolated scalar at YAML level (not tested; Lint API did not run). Hence the rule priority: type/options/regex first, `variables` plus quoted use second, `posix_escape` only as a convenience for trusted values.

`posix_escape` plus a quoted context is also wrong on its face: the escape inserts backslashes, which inside double quotes become literal backslashes.

### 9. `rules:if`, `!reference`, variables

- Quoting in `rules:if`: "Expressions in `rules:if` expect a CI/CD variable compared to a quoted string or another variable"; `if: $CI_COMMIT_REF_NAME == $[[ inputs.branch2 ]]` with `branch2: main` becomes `== main`, which is invalid ([inputs docs, Troubleshooting](https://docs.gitlab.com/ci/inputs/#yaml-syntax-errors-when-using-inputs-in-rules)). Fix: `if: $CI_COMMIT_REF_NAME == "$[[ inputs.branch2 ]]"`, and with functions quote the whole expression: `if: '"$[[ inputs.environment | expand_vars ]]" == "production"'`. Experiment reproduces the error: gitlab-ci-local `"main" == main` (case `varliteral`, the consumer passes `branch: main`). But the quoted form breaks the default `$CI_DEFAULT_BRANCH` idiom (it would compare against the literal text). Pick one idiom per input and document it in `description`.
- Boolean in `rules:if`: `if: $[[ inputs.dry_run ]] == true` is wrong (renders `false == true`, a bare literal on the left of the expression; not exercised on a live instance, UNVERIFIED); right: `if: '"$[[ inputs.dry_run ]]" == "true"'` (rendered `"false" == "true"` in case `bool-right`).
- `!reference` as an input value or `default`: "Inputs are interpolated before reference tags, so the input resolves to the reference tag's internal object" (a string like `#<Gitlab::Ci::Config::Yaml::Tags::Reference:0x...>`). Alternative: array input in an external `spec:include` file extended with `- $[[ inputs.x ]]` items (not available inside components) ([inputs docs](https://docs.gitlab.com/ci/inputs/#input-value-looks-like-gitlabciconfigyamltagsreferencepath)). Experiment: gitlab-ci-local rejects `args: !reference [.shared]` for an array input (``args` input: provided value is not a array.``); real GitLab gives the string above (docs only).
- `$VAR` default stays literal (section 3); `expand_vars` is the opt-in.

### 10. Inputs versus variables, pipeline-level inputs

The variables page: "Inputs are not CI/CD variables and take no part in this order of precedence. GitLab replaces inputs with their values when the pipeline is created, so a project, group, or instance variable cannot change an input value." ([variables docs](https://docs.gitlab.com/ci/variables/), precedence section). The inputs page: "To define specific values when the pipeline runs, use inputs instead of CI/CD variables"; use variables "for values that need to be accessible in the job's runtime environment" ([inputs docs](https://docs.gitlab.com/ci/inputs/)). Components page: "if a required input is not passed to the component, GitLab returns a pipeline error. By contrast, if a variable is not defined, its value is empty, and there is no error" ([components docs](https://docs.gitlab.com/ci/components/)).

Pipeline-level inputs (17.11): defined in the main `.gitlab-ci.yml` header only; "Unexpected inputs are rejected"; set via manual run, triggers API, pipelines API, push options, schedules, `trigger:inputs`; recommended over pipeline variables since 17.7 and you "should disable pipeline variables when using inputs" ([inputs docs, "For a pipeline"](https://docs.gitlab.com/ci/inputs/#for-a-pipeline)). Input values cannot be read after the pipeline starts: echo or save them as an artifact if safe.

Decision: use an input for anything that selects or shapes the configuration at creation time (image tag, stage, job name, rules, flags); use a variable for anything a job reads at run time or that a user legitimately overrides in the project UI; bridge with `variables: NAME: $[[ inputs.name ]]` (as to-be-continuous does) when scripts need an env var.

### 11. Naming (underscore versus hyphen)

Measured in the exemplar audit (`.agents/research/ci-audit/gitlab-exemplars.md` section 2, command `an.py`): official `gitlab.com/components`: 754 of 897 input names use underscore, 0 hyphen; to-be-continuous: 348 of 363 hyphen, 0 underscore. The GitLab docs themselves mix both (`job-stage`, `job-prefix` and `export_results`, `job_name`, `array_input` on the same pages: [inputs docs](https://docs.gitlab.com/ci/inputs/)); no page states a convention. Experiment: hyphen and underscore names both interpolate (`hyphen.yml`, gitlab-ci-local; `stage: test`, `echo "test"`).

Decision: **`snake_case`**. Reasons: it is what GitLab's own maintained components use at 0 hyphens, an input maps one-to-one to an env var name (`image_tag` to `IMAGE_TAG`) with no mental rewrite, and the examples in the interpolation function docs (`inputs.runner_tags`, `inputs.image_tag`) use it. Hyphen is not wrong (it is valid and the older docs examples use it); an existing hyphenated library keeps its names (renaming is a breaking change for consumers). Component filenames and directories allow `_`, `-`, `.` ([components docs](https://docs.gitlab.com/ci/components/)); that is unrelated to input names.

### 12. Experiment: what each tool catches

Setup: 17 planted templates under `scratch/gl-inputs-contract/fx/templates/` (wrong and right pairs) plus a consumer `.gitlab-ci.yml` per case (`fx/consume-*.yml`, local include with `inputs:`). Tool versions: `check-jsonschema 0.40.0` (pip `--target ~/.cache/research-lang/ci-tools/cjs-pkg`), `gitlab-ci-local 4.78.0` (npm in `~/.cache/research-lang/ci-tools/glcl`; needs a git repo with an `origin` remote, so it ran in a throwaway repo copy under the session scratchpad, output saved to `gitlab-ci-local.out`). GitLab CI Lint API: **did not run** (no token, no `glab`). Commands:

```sh
PYTHONPATH=~/.cache/research-lang/ci-tools/cjs-pkg python3 -m check_jsonschema --builtin-schema vendor.gitlab-ci fx/templates/X.yml   # whole file
gitlab-ci-local --preview        # run in the repo whose .gitlab-ci.yml is consume-X.yml
```

| Planted defect | check-jsonschema whole file | check-jsonschema header / body split | gitlab-ci-local `--preview` | Lint API |
|---|---|---|---|---|
| any component file (two YAML documents) | fails to parse every file (`expected a single document`) | n/a | parses | did not run |
| untyped input with `default: false` | cannot run | header: `{'default': False} is not valid under any of the given schemas` | ``provided value is not a string`` | did not run |
| typed `parallel: $[[ ]]` / `tags: $[[ ]]` (correct code) | cannot run | body: FALSE POSITIVE (`'$[[ inputs.parallel_count ]]' is not valid under any of the given schemas`, `... is not of type 'array'`) | renders `parallel: 2`, `tags: [a, b]` | did not run |
| quoted typed input `parallel: "$[[ ]]"` | cannot run | same false positive as the right form | renders `parallel: 2` (does not distinguish) | did not run |
| missing default | cannot run | passes | `required value has not been provided` (with consumer that passes no input) | did not run |
| `regex` wrapped in `/` | cannot run | passes | `v1.0 does not match required regex: /^v\d+\.\d+$/` | did not run |
| `regex` without `/`, and empty-matching regex | cannot run | passes | passes (JS regex, not RE2) | did not run |
| `options` with a default outside the list | cannot run | passes | `staging cannot be used because it is not in the list of allowed options` | did not run |
| array input spliced into `script` | cannot run | passes | renders `echo ["a","b"]` silently | did not run |
| `posix_escape` misuse / wrong function order | cannot run | passes | WARN functions are no-ops; output unchanged | did not run |
| unquoted string in `rules:if` (consumer passes `main`) | cannot run | passes | `Error attempting to evaluate the following rules ... "main" == main` | did not run |
| `inputs:` with no children (release breaker) | cannot run | header: `$.spec.inputs: None is not of type 'object'` | passes silently | did not run (and the break is at release time) |
| `!reference` as input value | cannot run | n/a | `provided value is not a array` (differs from GitLab) | did not run |

Takeaways: (a) no offline tool validates the interpolated result against the job schema; (b) check-jsonschema is useful only on the split header (empty `spec:inputs`, non-string default); (c) gitlab-ci-local gives real checks for mandatory, options, regex, type of provided values and rules-expression syntax, none for functions; (d) typed interpolation false-positives mean the body must never be fed to check-jsonschema. The only complete validator is the Lint API (`POST /projects/:id/ci/lint` with `content`), recorded here as `did not run`.

## Normative guidance candidates

1. **Declare type, default and description on every input.** Rationale: the type and default are the validated contract; the description feeds the catalog page. Verify: for each `templates/*.yml`, every key under `spec.inputs` has `description:`; a short script (`python3 -I` with PyYAML on the header) or `git ls-files -z 'templates/*.yml' | xargs -0 -r grep -E -c '^    [a-z_]+:'` compared with the `description:` count in the same file must match.
2. **Give every input a `default` except when the component is only ever included with `include:inputs` and the input has no sane default.** Never leave an input mandatory in a pipeline-level (`.gitlab-ci.yml`) `spec:inputs`. Rationale: MR, branch and tag pipelines cannot supply values and fail. Verify: reading heuristic: each `spec:inputs` key without `default:` in `.gitlab-ci.yml` is a defect; use `Lint API` or `gitlab-ci-local --preview` with no `inputs` and expect no `required value has not been provided`.
3. **Use `default: ''` for "no value", `type: boolean` / `number` / `array` for non-strings, and never an untyped input with a non-string default.** Rationale: untyped input with `default: false` is rejected. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -E -n 'default: (true|false|[0-9]+)$'` and check each hit has `type:` on a neighbouring line; header check with `check-jsonschema --builtin-schema vendor.gitlab-ci` on the split header.
4. **Never wrap an input in quotes when it replaces a whole typed value** (`parallel`, `allow_failure`, `needs`, `tags`, `rules`). Rationale: a quoted input is a string. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -E -n '"\$\[\[ inputs\.[a-z_]+ \]\]"$'` and judge each hit against the key's type.
5. **Quote inputs inside `rules:if` and compare booleans as strings:** `if: '"$[[ inputs.flag ]]" == "true"'`; never `== true`. Rationale: unquoted strings produce an invalid expression. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -E -n 'if: .*\$\[\[ inputs\.' ` then confirm every hit has `"` immediately around `$[[`; `gitlab-ci-local --preview` with a string value (error `"x" == x` means a defect).
6. **Do not rely on `posix_escape` as a control.** For an input reaching a shell: first `type: number|boolean` or `options`, else an anchored `regex` on a closed charset, else pass through `variables:` with `expand: false` and quote `"$VAR"` in the script. Rationale: the page says it is not a security control. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -E -n 'inputs\.[a-z_]+ \| *posix_escape'` must be empty or each hit must also be on an input with `options`/`regex`/`type`; no `$[[ inputs.* ]]` unquoted in `script:`, `before_script:`, `after_script:` for a free-form string input.
7. **`regex`: no `/` delimiters, `^...$` anchors, `type: string` only, RE2 syntax, and the default must match.** Empty-matching patterns are allowed on 18.1+. Rationale: documented rule plus issue 477707 fix. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -E -n 'regex: *[/'"'"'"]?/'` must be empty; remove stale `# FIXME ... 477707` comments when the minimum GitLab is 18.1.
8. **`options`: at most 50, default must be a listed value, no `boolean` options.** Verify: `gitlab-ci-local --preview` on the template with no inputs (fails with `not in the list of allowed options`); `rules`-based inputs need a fallback rule with `options`.
9. **Order function chains `default` then `expand_vars` then `truncate`/`split`/`posix_escape`; at most 3 functions.** Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -E -n '\| *(posix_escape|truncate|split)[^]]*\| *(expand_vars|default)'` must be empty; a block with more than two `|` is a defect.
10. **Never pass `!reference` as an input value or default; inputs do not read project or group variables.** Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -E -n 'inputs:|default:' ` then look for `!reference` on the following lines; or `grep -n '!reference' ` inside any `inputs:` block.
11. **Use `$[[ component.* ]]` (declare `spec:component`) instead of a `version` input mirroring the include ref.** Rationale: GA since 18.7; the opentofu "has to be the same as the include entry" input is the antipattern. Verify: `git ls-files -z 'templates/*.yml' | xargs -0 -r grep -E -n 'inputs\.version'` reviewed against `spec:component`.
12. **Never leave `spec:inputs:` empty.** Use `spec:` followed by `---` when a template has no inputs. Rationale: empty `spec:inputs` breaks release with `Spec must be a valid json schema`. Verify: `git ls-files -z 'templates/*.yml' | xargs -0 -r grep -E -A1 '^  inputs: *$'` and check the next line is an indented key.
13. **Name inputs in `snake_case`; keep an existing library's convention; one convention per repo.** Verify: `git ls-files -z 'templates/*.yml' | xargs -0 -r grep -E -n '^    [a-z0-9]+-[a-z0-9-]+:'` is empty in a snake_case repo (scope the grep to the header lines before `---`).
14. **Inputs for creation-time shape; variables for run-time values; do not expect a variable to change an input.** Verify: reading heuristic; flag `$[[ inputs.* ]]` used to hold secrets (inputs are visible in pipeline UI and logs).
15. **Keep a pipeline-level `spec:inputs` header under 20 inputs and a component under 500 (aim far lower); keep an interpolation block under 1 KB.** Verify: count keys under `spec.inputs` with PyYAML (`python3 -I -c` script) and fail above 20.
16. **Validate with the Lint API, not `check-jsonschema`, for any file with `$[[ ]]`.** Verify: CI runs `POST /api/v4/projects/:id/ci/lint` (or `glab ci lint`) against a consumer file with `include:inputs`; offline `gitlab-ci-local --preview` is a smoke test only and must not be treated as proof that functions work.
17. **Never `echo` or log an input that can hold a secret.** Rationale: input values are not masked. Verify: reading heuristic.

## AI-agent angle

| Typical mistake | Why it appears | Smallest mechanical check |
|---|---|---|
| Writing `spec:inputs` as variables: `variables: STAGE: $[[ inputs.stage ]]` without defaults, or `$STAGE` inside the header | variables are the dominant training idiom | gitlab-ci-local `--preview` with no inputs (`required value has not been provided`) |
| Untyped `default: true/false/3` | JSON-style defaults; the docs example for typed inputs is easy to miss | `check-jsonschema` on the split header; `grep -E 'default: (true|false|[0-9]+)$'` |
| `if: $[[ inputs.flag ]] == true` or `== "true"` unquoted | generalising from variable expressions | grep rule 5 in Normative guidance; preview with value `main` |
| Wrapping `regex` in `/.../` as in JavaScript or PCRE | habit from other languages | `regex: */` grep; gitlab-ci-local shows the literal-slash mismatch |
| Using `posix_escape` as the safety fix for shell injection | the function name suggests it | grep `posix_escape`; require `options`/`regex`/`type` beside it |
| Splicing an array input into a `script` string | assumes `join` semantics; yields `["a","b"]` | preview output contains `["` in a `script` line |
| Treating the "20 inputs" or "500" limit as one fact | conflict between pages | none; document both |
| `!reference` as an input value | works in `extends`/`script` | grep inside `inputs:` blocks |
| Treating an empty-string regex as unsupported (copying the opentofu FIXME) | stale comment in a popular component | grep `477707` and compare to GitLab version |
| Inventing a `required: true` keyword (GitHub Actions habit) | GitHub inputs use `required` | grep `required:` under `spec.inputs`: not a valid key; mandatory means no `default` |
| Inventing input `type: choice`/`env`/`int` (workflow_dispatch or Jenkins habit) | GitHub `choice`; real types are `string,number,boolean,array` | `check-jsonschema` on the split header |
| `${{ inputs.x }}` (GitHub syntax) or `${{ }}` Functions/Moa syntax in a component | cross-platform confusion | grep `\$\{\{` in `templates/*.yml` |
| Feeding a `$[[ ]]` body to `check-jsonschema` and "fixing" the false positive by quoting | tool disagrees with GitLab | rule 16 |

## Contested / evolving

- **Hyphen versus underscore**: unsettled upstream; GitLab docs use both, official components use underscore (0 hyphen in 897 names), to-be-continuous uses hyphen. Trend: no change signalled. As of 2026-12.
- **How much to trust `posix_escape`**: introduced 18.6, the page still carries the warning. Trend: stays "convenience, not control".
- **Pipeline input limit**: the page says 20 (feedback issue 533802 linked); the YAML page says 500 per section behind a disabled flag. Expect the pipeline side to converge; unresolved as of 2026-12.
- **`spec:include` for shared input definitions**: GA 18.9 for pipelines, explicitly unsupported in components; 19.4/19.7 changed resolution to the including file's own project. Trending towards external shared inputs for pipelines only.
- **Functions in input values** (`split`, `default`, array index) arrived in 18.10 to 19.7; code written for 18.x cannot use them. Offline tools lag: gitlab-ci-local does not run functions.
- **Regex empty strings**: fixed in 18.1, but ecosystem comments (opentofu) were never cleaned up. Expect LLMs to repeat the old claim.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.gitlab.com/ci/inputs/ | CI/CD inputs docs (primary) | 19.x, fetched 2026-12-11 | defines types, functions, limits, troubleshooting |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/inputs/_index.md | Raw source of the page above (primary, read in full) | master, 2026-12-11 | exact wording, history blocks, flags |
| https://docs.gitlab.com/ci/yaml/#spec | YAML reference `spec` section (primary) | 19.x | the 500-input line, `regex`/`options`/`rules` details |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md | Raw source of the YAML reference (primary) | master | `spec:inputs*`, `variables:expand`, `include:inputs` |
| https://docs.gitlab.com/ci/components/ | Components docs (primary) | 19.x | empty `spec:inputs` release error, spec size cap, inputs vs variables |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/components/_index.md | Raw source (primary) | master | exact wording |
| https://docs.gitlab.com/ci/variables/ | Variables docs (primary) | 19.x | inputs outside precedence sentence |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/variables/_index.md | Raw source (primary) | master | exact wording (line 578) |
| https://gitlab.com/gitlab-org/gitlab/-/issues/477707 | Bug: regex rejects empty default (primary) | opened 2024-08-07, closed 2025-06-02, milestone 18.1 | settles conflict 24 |
| https://gitlab.com/api/v4/projects/gitlab-org%2Fgitlab/issues/477707 | Issue state/metadata via API (primary) | read 2026-12-11 | state, milestone, labels |
| https://gitlab.com/gitlab-org/gitlab/-/merge_requests/192082 | Fix MR "Allow empty string matching in RegEx" (primary) | merged 2025-05-29 | shows `allow_empty_string: true` in `validate_regex` |
| https://gitlab.com/api/v4/projects/278964/merge_requests/192082/changes | MR diff via API (primary) | read 2026-12-11 | code evidence |
| https://github.com/firecow/gitlab-ci-local | gitlab-ci-local 4.78.0 (tool) | npm, installed 2026-12-11 | preview and validation behaviours measured above |
| https://github.com/python-jsonschema/check-jsonschema | check-jsonschema 0.40.0 with `vendor.gitlab-ci` schema (tool) | pip, installed 2026-12-11 | schema behaviour measured above |
| `.agents/research/ci-audit/gitlab-exemplars.md` and `~/.cache/research-lang/exemplars/ci/gl-c-opentofu/templates/plan.yml:54-58` | Local grounding audit and clone | 2026-12-11 | naming counts, stale FIXME |

Linked by the docs but not fetched (not counted): RE2 syntax wiki https://github.com/google/re2/wiki/Syntax; the pipeline-inputs feedback issue 533802; `lib/gitlab/ci/config/interpolation/inputs/string_input.rb` on `master` (Cloudflare challenge blocked it).
