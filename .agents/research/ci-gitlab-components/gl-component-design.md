---
title: GitLab CI/CD component layout, hygiene and context (as of 2026-12)
topic: How a GitLab CI/CD component is laid out and written so it merges into any consumer pipeline without side effects
agent: gl-component-design (ci-gitlab-components, wave 1)
model: sonnet
date_researched: 2026-12-11
sources_count: 19
scope: |
  Covers component project layout, `templates/` forms, limits, forbidden global keywords, job-name/stage/image
  inputs, hidden jobs, merge collisions, host variables, component context (`$[[ component.* ]]`) incl.
  conflict 25 (issue 601160), the breaking-change taxonomy mapped to SemVer, and the three expression syntaxes.
  Not covered: consuming/pinning (gl-component-consume), testing and release jobs (gl-component-test-release),
  `inputs` typing/regex depth (gl-inputs-contract), GitLab Functions internals (Functions dives).
---

# GitLab component layout, hygiene and context (as of 2026-12)

## Table of contents

- [Summary](#summary)
- [Findings](#findings)
  1. [Layout and limits](#1-layout-and-limits)
  2. [Components merge into the consumer pipeline](#2-components-merge-into-the-consumer-pipeline)
  3. [Local experiment: collisions and global keywords](#3-local-experiment-collisions-and-global-keywords)
  4. [Forbidden top-level keys](#4-forbidden-top-level-keys)
  5. [Job name, stage, image and host as inputs](#5-job-name-stage-image-and-host-as-inputs)
  6. [Hidden jobs: extends versus !reference](#6-hidden-jobs-extends-versus-reference)
  7. [Component context and conflict 25](#7-component-context-and-conflict-25)
  8. [Breaking-change taxonomy mapped to SemVer](#8-breaking-change-taxonomy-mapped-to-semver)
  9. [Three expression syntaxes](#9-three-expression-syntaxes)
  10. [When to split](#10-when-to-split)
  11. [Reference component and validation](#11-reference-component-and-validation)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

- A component is one `templates/<name>.yml` (single file) or `templates/<name>/template.yml` (directory, only when sidecar files such as Dockerfile or tests live beside it); only `template.yml` ships.
- A component body defines only jobs and hidden jobs; no top-level `default`, `image`, `stages`, `workflow`, `variables`, `cache`, `before_script`, `after_script`, `services`.
- Included configuration is deep-merged with the consumer's, so two same-named jobs become one job and a `default:` hits every job in the pipeline; the experiment shows the first component's `script` silently lost.
- Every job key is `"$[[ inputs.job_name ]]"` (default = the natural name) and every job takes `stage: $[[ inputs.stage ]]`; both inputs exist so the consumer can resolve collisions and fit its stage list.
- Image is `image: <repo>:$[[ inputs.image_tag ]]` with a pinned, non-`latest` default; the registry prefix is an input too.
- Hosts are `$CI_SERVER_FQDN` and `$CI_API_V4_URL`, never `gitlab.com`; token for private APIs is an optional input.
- Hidden jobs get a component-unique prefix (`.<component>:<purpose>`); a plain `.setup` collides across components and the last include wins.
- `rules` is an array input defaulting to `[{when: on_success}]`; consumers replace the whole array (no item merge).
- Conflict 25 settled: `$[[ component.* ]]` does NOT interpolate inside `spec:inputs:*:default`; issue 601160 was closed 2026-06-02 as a docs clarification, not a fix. Put component context in the job body, or use `default(component.x)` at the use site (GA 19.7 per docs).
- `component.version` is `null` when the consumer pins a SHA or branch (the pin GitLab recommends), so `image: x:$[[ component.version ]]` yields an invalid reference; chain `| default(component.sha)`.
- Breaking (MAJOR): new required input, removed input, tighter validation (regex/type/options), renamed job or input, new `before_script`/`after_script`/`variables` node a consumer overrides, newer runner or higher tier.
- Three syntaxes, three times: `$[[ ]]` at pipeline creation, `rules:if` expressions at pipeline creation over variables, `$VAR` at job run; `${{ }}` (Functions) at step run, after `$[[ ]]` has been resolved.
- Split by versioning cadence: components in one project share one version; different cadence means a different project. Split by job when a consumer could want one job without the other.
- spec is capped at 256 KiB (publish blocked beyond it; docs history 19.7) and 100 components per project (18.5); `spec:include` is forbidden.
- Verify with `check-jsonschema --builtin-schema vendor.gitlab-ci` on the body document (after the `---`) plus a merge preview; expect a false positive on `rules: $[[ inputs.rules ]]`.

## Findings

### 1. Layout and limits

Official page, fetched 2026-12-11 ([components docs](https://docs.gitlab.com/ci/components/); raw source read via API [doc/ci/components/_index.md](https://gitlab.com/api/v4/projects/278964/repository/files/doc%2Fci%2Fcomponents%2F_index.md/raw?ref=master)):

- Repository needs a top-level `README.md` and a top-level `templates/` directory. In it, either single files `templates/secret-detection.yml` or subdirectories `templates/secret-detection/template.yml`. "Only the `template.yml` file is used by other projects using the component. Other files in these directories are not released with the component, but can be used for things like tests or building container images."
- Names may contain letters, digits, `_`, `-`, `.` (`templates/secret-detection.enterprise.yml` is valid).
- Also expected: `LICENSE.md`, and a `.gitlab-ci.yml` that tests and releases.
- Limits: "a maximum of 100 components per project" (raised from 30 in 18.5); "The `spec` section of a component must be 256 KiB or smaller. If the `spec` section is larger, you cannot publish a new release" (history note: introduced 19.7); "You cannot use `spec:include` in components."
- Versioning: "All components in the project are versioned together ... If a component requires different versioning from other components, the component should be moved to a dedicated component project."

Exemplar evidence ([audit](../ci-audit/gitlab-exemplars.md) section 2): 21 of 23 projects use single-file `templates/x.yml`; only dependency-scanning (`templates/main/template.yml`) and package use directories. Re-measured here on the clones still in the cache (33 template files: opentofu, ruby, markdownlint, secret-detection, tbc-python): `grep -rlE '\$\[\[ *component\.' gl-c-*/templates gl-tbc-python/templates | wc -l` gives 0. No exemplar uses component context although it is GA since 18.7; opentofu still carries a `version` input "Has to be the same as the one in the component include entry" (gl-c-opentofu/templates/validate.yml:16).

```text
# correct: sidecar files justify the directory form
templates/
  lint.yml                  # single file, nothing else needed
  scan/
    template.yml            # shipped
    Dockerfile              # not shipped, used by the project's own CI
    test.sh                 # not shipped
README.md
LICENSE.md
.gitlab-ci.yml
```

### 2. Components merge into the consumer pipeline

[Use a component](https://docs.gitlab.com/ci/components/#use-a-component): "Pipeline configuration and component configuration are not processed independently ... two jobs with the same name would merge together into a single job. Similarly, a component using `extends` for configuration with the same name as a job in your pipeline could extend the wrong configuration."

Merge rules ([includes](https://docs.gitlab.com/ci/yaml/includes/#merge-method-for-include)):

- Files merge in listed order; later wins on overlap; the main file merges last.
- Deep merge on hashes at any depth; "Key exists in both ... one of the values is not a hash map, use the value from B." Arrays are replaced whole, "you cannot add or modify individual items in an array" (`script`, `rules`, `before_script`, `tags`, `needs`).
- A `default:` in an included file "applies to all jobs in the pipeline" ([includes, default section](https://docs.gitlab.com/ci/yaml/includes/#use-default-configuration-from-an-included-configuration-file)).
- Duplicate includes: "The last time the configuration is included overrides any previous times" ([nested includes](https://docs.gitlab.com/ci/yaml/includes/)). Include the same component twice with different `job_name` inputs instead.
- `extends` performs a reverse deep merge and supports up to 11 levels ("avoid using more than three") ([yaml reference](https://docs.gitlab.com/ci/yaml/#extends)). `extends` also deep-merges hashes only, never arrays ([yaml_optimization](https://docs.gitlab.com/ci/yaml/yaml_optimization/)).

### 3. Local experiment: collisions and global keywords

Tool: gitlab-ci-local 4.78.0 (`npm i gitlab-ci-local` into `~/.cache/research-lang/ci-tools/glcl`), `gitlab-ci-local --preview` in a throwaway git repo (needs a git toplevel; copies under the session scratchpad). check-jsonschema 0.40.0 (`pip --target ~/.cache/research-lang/ci-tools/cjs`). Fixtures and captured output: `.agents/research/ci-gitlab-components/scratch/gl-component-design/` (`wrong/`, `right/`, `right-collide/`, `hidden-wrong/`, `hidden-right/`, `reference/`, `preview-*.txt`, `check-jsonschema.txt`). Caveat: gitlab-ci-local is a re-implementation of the merge, not GitLab's server-side compiler; it uses `include: local` with `inputs:` (identical merge path), not `include: component`. The CI Lint API was not used (needs a token; none supplied). Treat output as strong illustration, confirm on a real instance.

**Wrong** (`wrong/templates/lint.yml` and `scan.yml`: both define global `default:` with different `image` and `before_script`, both define job `test`; consumer defines `build-app`). Command: `gitlab-ci-local --preview` in `wrong/`. Observed merged result (`preview-wrong.txt`):

```yaml
test:
  stage: test
  script:
    - echo "scan component test"        # lint's script is gone
  variables: { SCAN_LEVEL: high }
  image: { name: busybox }              # lint's image alpine:latest is gone
  before_script: &ref_0
    - echo "scan component default before_script"
build-app:                               # the consumer's own job
  stage: build
  script: [ 'echo "consumer build"' ]
  image: { name: busybox }              # silently inherited from a component
  before_script: *ref_0                 # silently inherited from a component
```

Three side effects at once: the `lint` job vanished (no error, no warning), the last-included `default:` decided the image for everyone, and the consumer's `build-app` now runs a component's `before_script`.

**Right** (`right/`: both components use `"$[[ inputs.job_name ]]"` defaults `lint`/`scan`, `stage`/`image` inputs, no `default:`). `preview-right.txt`: `lint` (alpine:3.22), `scan` (busybox:1.37) and `build-app` stay independent; `build-app` has no `image` or `before_script`.

**Right but defaulting to the same name** (`right-collide/`: scan's `job_name` default changed to `lint`). `preview-right-collide.txt` shows a single `lint` job with scan's image and script: the inputs only help if defaults are distinct. Rule: default `job_name` is the component's own natural, specific name, never `test`/`build`/`lint` alone when the project ships several components.

**Hidden jobs** (`hidden-wrong/`: both components define `.setup` and `extends: .setup`; `hidden-right/`: `.comp-a:setup`, `.comp-b:setup`). `preview-hidden-wrong.txt`: both `job-a` and `job-b` print `echo "setup from b"` and both carry `TOOL_a` and `TOOL_b` (hashes merged, arrays replaced, last wins). `preview-hidden-right.txt`: each job keeps its own `before_script` and variable.

`check-jsonschema --builtin-schema vendor.gitlab-ci bodies/*.yml */.gitlab-ci.yml` passes on every fixture body (`check-jsonschema.txt`: `ok -- validation done`), including the wrong ones: schema validity does NOT detect collisions. The tool can only read the body document: component files are two YAML documents (`spec` header, `---`, body), and the schema validator rejects multi-document input ("but found another document"), so split first (see the scripts note in section 11).

### 4. Forbidden top-level keys

[Avoid using global keywords](https://docs.gitlab.com/ci/components/#avoid-using-global-keywords): "Using these keywords in a component affects all jobs in a pipeline, including jobs directly defined in the main `.gitlab-ci.yml` or in other included components." Alternatives: put the config on each job, or `extends` a uniquely named hidden job. The YAML reference lists the global keywords: `default`, `include`, `stages`, `variables`, `workflow` ([yaml reference](https://docs.gitlab.com/ci/yaml/)). `default` does not merge with job config: "Default configuration does not merge with job configuration", the job's own keyword wins (same page).

Decision: a component body may contain only (a) jobs, (b) hidden jobs, (c) `include:` of its own project's files (local or pinned) when it composes. It must not contain `default`, `image`, `before_script`, `after_script`, `cache`, `services`, `variables`, `stages`, `workflow`. The docs name "global keywords" and `default` explicitly; `variables`, `stages`, `workflow` follow from the docs' own global-keyword table and the leakage reason. The exemplars confirm the practice but show exceptions (measured with `scratch/.../globalkeys.py` over the 33 cached files, result in `exemplar-global-keys.txt`): `default:` 0, `image:` 0, `before_script:` 0; `include:` 21 (composition, fine); `stages:` 5 (opentofu `full-pipeline`-style aggregate components, `$[[ inputs.stage_* ]]`-driven, and tbc-python); top-level `variables:` 6 (secret-detection sets two `SECRET_DETECTION_*` globals from inputs, secret-detection.yml:32-34; tbc-python 5 files); top-level `workflow:` 1 (tbc-python, gitlab-ci-python.yml:339). The tbc components deliberately mimic legacy templates (one include path serves both `include: project` and `include: component`, [audit section 2](../ci-audit/gitlab-exemplars.md)) and are not a model for new components; secret-detection's global `variables` leaks two names into every job, which the rule forbids (put them on a hidden job).

Wrong and right:

```yaml
# WRONG: leaks into the consumer's jobs
spec: { inputs: {} }
---
default:
  image: alpine:latest
stages: [build, test]
test:
  script: [echo hi]

# RIGHT: nothing outside jobs
spec:
  inputs:
    job_name: { default: lint }
    stage:    { default: test }
    image_tag: { default: "3.22" }
---
"$[[ inputs.job_name ]]":
  stage: $[[ inputs.stage ]]
  image: alpine:$[[ inputs.image_tag ]]
  script: [echo hi]
```

### 5. Job name, stage, image and host as inputs

- Stage: "If a component job's stage is hardcoded, all pipelines using the component must either define the exact same stage, or override" ([replace hardcoded values](https://docs.gitlab.com/ci/components/#replace-hardcoded-values-with-inputs)). Use `stage: $[[ inputs.stage ]]`; exemplars: `stage` input in 46 of 82 files, `job_name` or `as` in 42 ([audit section 2](../ci-audit/gitlab-exemplars.md)). That means 36 of 82 template files hard-code the stage or have none: the exemplars do not follow the docs uniformly; the rule here is stricter than the median.
- Job name: "When your component's users can customize job names, they can prevent conflicts ... Users could also include a component multiple times with different input options" ([define job names with inputs](https://docs.gitlab.com/ci/components/#define-job-names-with-inputs)). The official example gives `job-prefix` and `job-name` inputs with no default (both required); this research prefers a default so the component works with zero inputs.
- Image: the Go example in [examples](https://docs.gitlab.com/ci/components/examples/) moves a global `image` into jobs and builds `image: golang:$[[ inputs.golang_version ]]`, but defaults `golang_version` to `latest`; exemplars show 19 `:latest` defaults (`grep -rn ":latest" gl-c-*/templates | wc -l` in the audit). Decide: default is a concrete tag, major or minor (`"1.23"`, `"7"`), never `latest`; expose `image_tag` (and `image_prefix` or `image` when mirrors matter; `$CI_TEMPLATE_REGISTRY_HOST` is the exemplar default prefix for mirror-friendliness); an optional digest input (opentofu `image_digest`, default `''`, plan.yml:54) is the only digest pinning seen.
- Host: [avoid hard-coding instance values](https://docs.gitlab.com/ci/components/#avoid-hard-coding-instance-or-project-specific-values): `$CI_SERVER_FQDN` for components used inside components, `$CI_API_V4_URL` for API calls. Add an optional token input because mirrored component projects can be private ([do not assume API resources are public](https://docs.gitlab.com/ci/components/#do-not-assume-api-resources-are-always-public)). Exemplar READMEs: `$CI_SERVER_FQDN/...` 81 lines versus literal `gitlab.com/components/...` 24.
- Input naming: official guide: "use underscores `_` for composite names and hyphens `-` as separators, if necessary" ([development guide](https://docs.gitlab.com/development/cicd/components)). The components page example uses hyphens (`job-prefix`); official exemplars are 754 of 897 underscore, tbc 348 of 363 hyphen. Decide: underscores. Underscore names are valid in `$[[ inputs.job_name ]]`; a hyphenated id also works, but it is the contested form.
- Prefer inputs over CI/CD variables for configuration: "if a required input is not passed ... GitLab returns a pipeline error. By contrast, if a variable is not defined, its value is empty, and there is no error" ([replace custom variables](https://docs.gitlab.com/ci/components/#replace-custom-cicd-variables-with-inputs)).
- `rules`: "Use `inputs` if you want to allow users to configure `rules`" with `default: [{when: on_success}]` "until this issue [440468] is resolved" ([development guide](https://docs.gitlab.com/development/cicd/components)). Issue 440468 is still open as of 2026-11-12 (API: state `opened`, label `backlog::prospective`, `workflow::planning breakdown`), so the workaround stands. That issue concerns documenting `keyword: null` as an unset; it is undocumented behaviour and "nullable inputs" (issue 439524) is still `workflow::blocked`: do not rely on `null` as an input default or as a way to remove a keyword. The opentofu FIXME says the same ([audit](../ci-audit/gitlab-exemplars.md)).

### 6. Hidden jobs: extends versus !reference

- `extends` + hidden job `.name` is the documented way to share config inside a component ([components docs](https://docs.gitlab.com/ci/components/#avoid-using-global-keywords): "use `extends` ... but use unique names"). Exemplars: `extends:` 150 uses versus `!reference` 149 (almost all tbc) in 82 files.
- Component examples use hidden jobs selected by input value: `extends: '.my-component:enable_special_caching:$[[ inputs.enable_special_caching ]]'` ([examples](https://docs.gitlab.com/ci/components/examples/)); the naming there (`.my-component:purpose:value`) is the unique-prefix pattern from section 3.
- `!reference` cannot take an input in its path ("The path segments are read when the YAML file is parsed, before inputs are interpolated") and must not appear in an input value ([yaml_optimization](https://docs.gitlab.com/ci/yaml/yaml_optimization/#reference-tags)). Use `!reference` for script fragments that must concatenate (arrays), because `extends` cannot merge arrays; use `extends` for hash-shaped config; use `inputs` instead of both when the consumer must customize.
- Consumer-side `extends` of a component's hidden job couples the consumer to that name: it is part of the public API (section 8).

### 7. Component context and conflict 25

**Conflict 25** (docs say component context is GA 18.7; glp says literal text passes through in input defaults; 11 silent scheduled failures). Fetched [work item 601160](https://gitlab.com/gitlab-org/gitlab/-/work_items/601160) and its API record (`/api/v4/projects/278964/issues/601160`):

- Title: "CI components: `$[[ component.* ]]` interpolation is not applied inside `spec:inputs:<name>:default` values". Created 2026-05-26, **closed 2026-06-02**, labels `documentation`, `maintenance::refactor`, `priority::4`, `type::maintenance`, `group::pipeline authoring`.
- Reporter's six probes in a public repro: A (nested string in default) and B (bare reference in default) leak the literal `$[[ component.version ]]`; C-F (same expression in `variables:`, `image:`, job body) substitute (`component.sha`, `.reference`, `.name` populated; `.version` is `null` for non-semver pins).
- Resolution: merge request [238820](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/238820), merged 2026-06-02, "Clarify that inputs must be used outside the header": adds "(outside the `spec` section)" to the component-context step. The live page now reads: "Reference the context fields using the CI/CD expression `$[[ component.field-name ]]` in the component template (outside the `spec` section)." The inputs page already said inputs are referenced "outside the header".
- **Verdict as of 2026-12: no, `$[[ component.* ]]` does not interpolate inside `spec:inputs:*:default`. It is documented as by design, not fixed.** The reporter's third ask (fail loudly with a parse-time error) is not reflected in the docs; whether a parse error exists now is UNVERIFIED (no instance to test).
- The supported route: `default(...)` interpolation function ([inputs docs, `default`](https://docs.gitlab.com/ci/inputs/#default)): introduced 19.6, GA 19.7 (issue 578504 closed 2026-11-18). Fallback "can be ... another input or component context field ... Component context fields must be listed in `spec:component`." Pattern:

```yaml
# WRONG: literal "$[[ component.version ]]" reaches the runner (issue 601160)
spec:
  component: [version]
  inputs:
    image:
      default: "registry.example.com/app:$[[ component.version ]]"

# RIGHT (GitLab >= 19.7): empty default, resolve at the use site
spec:
  component: [version, sha]
  inputs:
    image_tag:
      default: ''
---
"$[[ inputs.job_name ]]":
  image: registry.example.com/app:$[[ inputs.image_tag | default(component.version) | default(component.sha) ]]
```

- Order matters: "If you combine `default` with other functions, you must set `default` first" because `truncate` errors on `null`.
- Before 19.7 (self-managed that has not upgraded; the docs' 19.7 history is the master branch, which may be ahead of an instance): `default()` does not exist; use `$[[ component.sha ]]` directly (always populated in probe F) or a plain pinned default. Which GitLab version gitlab.com runs on 2026-12-11 is UNVERIFIED.
- `component.version` is `null` "if the component is not a catalog resource" or "the reference is a branch name or commit SHA" ([yaml reference, `spec:component`](https://docs.gitlab.com/ci/yaml/)). The docs rank a SHA pin first for consumers, so a published-image tag keyed on `component.version` breaks exactly for consumers who follow the docs. `reference` returns the literal text after `@` (`~latest`, `1.0`), which is never a safe image tag; `name` is the component name.
- Pinning the component's own helper image: build and push the image in the release job tagged both `$CI_COMMIT_TAG` and `$CI_COMMIT_SHA`, then reference it by `$[[ component.version ]]` with the SHA fallback, as in the [docs example](https://docs.gitlab.com/ci/components/examples/#use-component-context-to-reference-versioned-resources) (`image: $CI_REGISTRY_IMAGE/my-tool:$[[ component.version ]]`, which has no fallback and breaks on SHA pins; the SHA tag is this research's inference, not documented).
- Do not mirror the version by hand (opentofu's `version` input pre-dates GA and silently drifts; 0 exemplar files use `component.*`).

### 8. Breaking-change taxonomy mapped to SemVer

Source: [development guide, Tag and release](https://docs.gitlab.com/development/cicd/components) (MAJOR list: "Breaking API changes", "Removal of deprecated features", "Fundamental architecture changes"; non-obvious: input modifications, YAML node conflicts, runner requirements, license dependencies; MINOR "New functionality that maintains backwards compatibility"; PATCH "backwards compatible bug fixes, documentation updates, dependency updates that don't affect the public API"). The public API of a component is: its component name, the input ids, types, defaults, options and regex, the job names it emits at default inputs (consumers `needs:` or `extends` them), the stage default, the hidden job names, artifacts and `dotenv` variables it produces, and the runner and tier it needs. Combining the docs list with the merge semantics of section 2:

| Change | Bump | Why |
|---|---|---|
| New input without `default` (required) | MAJOR | every existing include fails pipeline creation; docs list it |
| Remove or rename an input | MAJOR | unknown input id is a pipeline error (consumers pass it explicitly) |
| New input with a default | MINOR | invisible to existing consumers |
| Tighten `regex`, `options`, `type`, or lower-bound a number | MAJOR | docs: "more restrictive"; new `options` list removing a value breaks users of that value |
| Loosen validation, add an option value | MINOR | |
| Change an input default value | MAJOR if behaviour changes (image tag, rules, stage); PATCH only if bug-equivalent | defaults are the zero-input contract; the docs do not say this: inference |
| Rename the default `job_name`, hidden job, or default `stage` | MAJOR | consumers `needs:`, `extends:`, `!reference` and override by that name |
| Add `before_script`, `after_script`, `variables`, `cache`, `image` node to a job or new top-level key | MAJOR | docs: "YAML node conflicts"; array nodes replace a consumer's override (section 2) |
| Add a new job emitted at default inputs | MAJOR if it can collide or lengthen the pipeline, MINOR otherwise (inference) | merge collisions are silent (section 3) |
| Require newer GitLab Runner or a self-managed minimum GitLab version (e.g. `default()` fallback 19.7, `spec:inputs:rules` 18.7) | MAJOR | docs: "Runner requirements" and "CI syntax compatibility" |
| Require a higher licence tier | MAJOR | docs: "License dependencies" |
| Bug fix, image patch bump inside the default tag range, docs | PATCH | |
| New component in the project | MINOR | all components share the project's version |

Consequence of shared versioning: a breaking change in one component forces a MAJOR for the whole project; a reason to split (section 10).

Consumer-safe partial versions only work if authors honour this ([partial semantic versions](https://docs.gitlab.com/ci/components/#partial-semantic-versions)): `1` and `1.2` select the latest `1.*.*` or `1.2.*`, and "Pre-release versions are never fetched when using partial version selection."

### 9. Three expression syntaxes

| Syntax | Resolved | Where it works in a component | Source |
|---|---|---|---|
| `$[[ inputs.x ]]`, `$[[ component.x ]]`, `$[[ matrix.x ]]` | pipeline creation, before any job exists; "static", no runtime job state | any value in the body; never in the `spec` header; inputs only in the file that declares them | [expressions](https://docs.gitlab.com/ci/yaml/expressions/), [inputs](https://docs.gitlab.com/ci/inputs/) |
| `$VAR` / `${VAR}` | job run (shell or runner) for `script`, `variables`; pipeline creation for `rules:if` expression operands | in `rules:if` as `$CI_PIPELINE_SOURCE == "merge_request_event"`; in `script` as shell variable | [includes, variables with include](https://docs.gitlab.com/ci/yaml/includes/): includes are evaluated before jobs, so job variables are not available to `include` |
| `${{ vars.X }}`, `${{ steps.n.outputs.o }}` | step run, after `$[[ ]]` is resolved, inside a `run:` job | only in `run:` steps (Functions, Experiment) | [functions docs](https://docs.gitlab.com/ci/functions/) |

Rules for authors:

- An input interpolated "as part of a larger string ... is always interpolated as a string" ([inputs](https://docs.gitlab.com/ci/inputs/)); a whole-value `$[[ inputs.tags ]]` keeps its array type (`tags: $[[ inputs.runner_tags ]]`).
- CI/CD variables are NOT expanded inside `spec:inputs`; `expand_vars` expands them at the use site, only for non-masked variables ([inputs, interpolation functions](https://docs.gitlab.com/ci/inputs/)). `posix_escape` is not a security boundary.
- `$[[ ]]` in `rules:if` embeds the input text before expression evaluation, so a string input inside `rules:if` needs quoting: exemplar gl-c-container-scanning uses `"$[[ inputs.x ]]" == "true"`. A boolean input compares as `== true`-style text; test with the preview.
- Component body hosting a Functions job: the docs show both syntaxes in one file; `$[[ inputs.go_version ]]` resolves at creation into the `func:` input string, `${{ steps.install_go.outputs.go_binary }}` is left for the step runner. Job-level `script`, `before_script`, `after_script` cannot sit beside `run:`; step-level `script:` can ([functions docs](https://docs.gitlab.com/ci/functions/)). Maturity: Experiment, "subject to breaking changes": do not make a component's default path depend on a `run:` job as of 2026-12 (route detail to the Functions dives).
- No `$[[ ]]` in `!reference` paths or in array positions combined with other text ("`- prefix-$[[ inputs.tags ]]`" becomes one string).

### 10. When to split

- Share one version: same lifecycle and release cadence, same minimum runner and tier. Split into a new component project when cadence, runner/tier requirement or maintainer differs ("If a component requires different versioning from other components, the component should be moved to a dedicated component project").
- Split into several components (files) in one project when a consumer could reasonably want one job without the other: the Go migration example separates `build`, `format` ("to increase pipeline efficiency") and `test` ([examples](https://docs.gitlab.com/ci/components/examples/)); official `components/ruby` does `lint`, `test`, `all-jobs` (the last an aggregate that `include`s the others, 3 of 4 ruby files carry `include`).
- Aggregate "full pipeline" components are legitimate but belong in their own file and own the only `stages:` the project emits; opentofu `full-pipeline.yml` does so with stage inputs, with the `stages:` block behind `trigger_in_child_pipeline` (full-pipeline.yml:587-592). Treat such a component as high collision risk; document it.
- Size signal: opentofu has 22 template files, 670 inputs total (112 unique) and 21 of 22 files `include:` shared job templates ([audit](../ci-audit/gitlab-exemplars.md)); the 256 KiB `spec` ceiling and one version for all 100 are the hard limits, shared hidden-job files via `include: local` are the sanctioned way to avoid duplication ("using `include:local` is a good way to ensure the same Git SHA is used across multiple files").
- Soft heuristic (not from docs, UNVERIFIED as a norm): when an input applies to only a subset of the jobs, that subset is a component.

### 11. Reference component and validation

`scratch/gl-component-design/reference/templates/scan.yml` (merge preview in `preview-reference.txt`): job-name/stage/image-tag/server_url/rules inputs, hidden job `.scan-component:base`, no global keys. Included twice with different `job_name` and `rules`; preview shows `scan` with `rules: - when: on_success` and `scan-mr` with the merge-request rule, both on `busybox:1.37`, `stage: test`. check-jsonschema 0.40.0 result on this body:

```text
$['$[[ inputs.job_name ]]'].rules: '$[[ inputs.rules ]]' is not of type 'array', 'null'
```

That is a false positive of the vendor schema on whole-value interpolation of an array-typed keyword (same for `tags`, `needs`); every other body and consumer file passed. Expect it; do not "fix" it by wrapping the value in a string. Validation recipe: split the file at the first `\n---\n` into header and body (header keys `spec`, `inputs`, `component`), validate the body with `check-jsonschema --builtin-schema vendor.gitlab-ci`, and run the merge preview with at least two includes of the component. The `spec` header itself has no vendor schema coverage seen here (UNVERIFIED whether the `vendor.gitlab-ci` schema knows `spec`: it errors on the multi-document file, so header validation is a gap; the server-side Lint API or `glab ci lint` is the check).

## Normative guidance candidates

1. **Layout**: Use `templates/<name>.yml` by default; use `templates/<name>/template.yml` only when sidecar files exist; no other file under `templates/` is a component. Rationale: only `template.yml` ships; stray `.yml` files in `templates/` become components. Verify: `git ls-files -z 'templates/*' | xargs -0 -n1 echo` and check every `templates/*/` directory contains `template.yml`; `git ls-files -z 'templates/*/*' | xargs -0 -r grep -lE '^spec:'` lists only `template.yml` files.
2. **Required project files**: `README.md`, `LICENSE.md`, and a self-testing `.gitlab-ci.yml` exist; project description is set. Rationale: catalog release requirements. Verify: `git ls-files README.md LICENSE.md .gitlab-ci.yml | wc -l` equals 3.
3. **No global keys in a component body**: no column-0 `default:`, `image:`, `before_script:`, `after_script:`, `cache:`, `services:`, `variables:`, `stages:`, `workflow:` in the body. Rationale: they hit every job in the pipeline (sections 3-4). Verify: `git ls-files -z 'templates/*.yml' 'templates/*/template.yml' | xargs -0 -r grep -nE '^(default|image|before_script|after_script|cache|services|variables|stages|workflow):'` returns nothing (documented exception: an aggregate component with `stages:` built from inputs, allowed only if listed in the README).
4. **Job names are inputs**: every emitted job key is `"$[[ inputs.job_name ]]"` (or a name prefixed by an input), default is specific to the component. Rationale: same-name jobs merge silently (section 3). Verify: `git ls-files -z 'templates/*.yml' 'templates/*/template.yml' | xargs -0 -r grep -nE '^[A-Za-z0-9_-]+:' | grep -vE ':(spec|include|---):'` returns nothing (all column-0 keys other than `spec:`/`include:` are quoted `"$[[`, or start with `.`, which this grep skips because they begin with a dot or quote).
5. **Stage is an input**: every job sets `stage: $[[ inputs.stage ]]`. Rationale: hard-coded stages force the consumer's stage list. Verify: `git ls-files -z 'templates/*.yml' 'templates/*/template.yml' | xargs -0 -r grep -LE 'stage: *\$\[\[ *inputs\.[a-z_-]*stage'` lists no component file with jobs.
6. **Images are pinned inputs**: `image:` is `<repo>:$[[ inputs.image_tag ]]` (or a full `image` input) with a non-`latest` default; offer an optional `image_digest` when supply chain matters. Rationale: reproducibility; exemplars show 19 `:latest` defaults. Verify: `git ls-files -z 'templates/*' | xargs -0 -r grep -nE 'latest'` returns nothing in a component file (docs example `golang_version: latest` is the thing to avoid).
7. **No literal hosts**: use `$CI_SERVER_FQDN` and `$CI_API_V4_URL`; offer an optional token input for private API calls. Rationale: self-managed and mirrors. Verify: `git ls-files -z 'templates/*' | xargs -0 -r grep -nE 'https?://gitlab\.com|component: *gitlab\.com|api/v4'` shows only lines containing `CI_API_V4_URL`.
8. **Hidden jobs are component-prefixed**: hidden job names match `.<component>:<purpose>[:value]`. Rationale: a plain `.setup` merges across components (section 3). Verify: `git ls-files -z 'templates/*' | xargs -0 -r grep -nE '^\.[A-Za-z0-9_-]+:( *#.*)?$'` returns nothing (names must contain a second `:` segment or the component prefix).
9. **`extends` for hash config, `!reference` for array fragments; no input in a `!reference` path**. Rationale: extends does not merge arrays; reference paths resolve before inputs. Verify: `git ls-files -z 'templates/*' | xargs -0 -r grep -nE '!reference.*\$\[\['` returns nothing.
10. **`rules` is an array input defaulting to `[{when: on_success}]`**; never `null`. Rationale: development guide; 440468 open. Verify: `git ls-files -z 'templates/*' | xargs -0 -r grep -nE 'rules: *\$\[\[ *inputs\.rules'` hits have a matching `default: \[\{when: on_success\}\]` in the same file.
11. **Component context only in the body**: no `$[[ component.` between the file start and the first `---` line. Rationale: conflict 25 / issue 601160 (closed 2026-06-02 as docs-only); the literal leaks at runtime. Verify: `git ls-files -z 'templates/*' | xargs -0 -r awk 'FNR==1{h=1} /^---$/{h=0} h&&/\$\[\[ *component\./{print FILENAME": "FNR": "$0}'` returns nothing. Preferred: use `$[[ inputs.x | default(component.version) | default(component.sha) ]]` in the body on GitLab >= 19.7.
12. **Every `component.*` field used is declared in `spec:component`**. Rationale: undeclared fields do not resolve. Verify (reading heuristic): list `component\.[a-z]+` uses (`grep -on 'component\.[a-z]*'`) and compare to the header list.
13. **Never key a helper-image tag on `component.version` alone**: chain `| default(component.sha)` (19.7+) or tag the image with both release tag and commit SHA. Rationale: `version` is null for SHA/branch pins. Verify: `git ls-files -z 'templates/*' | xargs -0 -r grep -nE 'component\.version' | grep -v 'default(component\.sha)'` returns nothing.
14. **No `spec:include`**; `spec` stays under 256 KiB; at most 100 components. Rationale: publishing is blocked otherwise. Verify: `git ls-files -z 'templates/*' | xargs -0 -r grep -nE '^ *include:' ` inside the header range is empty; size: `for f in templates/*.yml; do awk '/^---$/{exit} {print}' "$f" | wc -c; done` each < 262144; `git ls-files 'templates/*.yml' 'templates/*/template.yml' | wc -l` <= 100.
15. **Config is inputs, not variables**; every input has `description:` and a `default:` unless required on purpose. Rationale: unset variables are silent; undescribed inputs are blank in the catalog (exemplars: 93% described, 97% defaulted). Verify: `git ls-files -z 'templates/*' | xargs -0 -r grep -cE '^ {4}description:'` against input count.
16. **Input ids use underscores** (`job_name`); hyphen only as separator (`service_x-project_name`). Rationale: official development guide; underscore dominates official components (754/897). Verify: `git ls-files -z 'templates/*' | xargs -0 -r grep -nE '^ {4}[a-z0-9_]*-[a-z0-9_-]*:$'` lists only deliberate separators.
17. **Breaking-change gate**: before tagging, diff the input ids, types, defaults, options, regexes, default job names, hidden job names, default stage, top-level nodes added and runner/tier needs against the previous tag; any removal, rename, new required input, tighter validation, new `before_script`/`after_script`/`variables` node, or newer runner/tier is MAJOR (table in section 8). Rationale: partial-version consumers (`1`, `1.2`) auto-receive MINOR and PATCH. Verify: `git diff <prev-tag>..HEAD -- templates` reading heuristic against the table; new `default:` lines for non-optional inputs are suspect.
18. **Split by cadence and consumer need**: components sharing a version live in one project; a different cadence, runner or tier requirement is a different project. Rationale: shared version means one breaking change bumps all. Verify: reading heuristic (`git log --format=%s -- templates/<a> templates/<b>` shows diverging release triggers means split).
19. **Merge-preview in CI**: the component's own pipeline includes it twice with distinct `job_name` inputs and also with a hostile fixture (a consumer job named like the default and a consumer `default:`), and asserts the job count via the pipeline jobs API (docs pattern with `CI_JOB_TOKEN`). Rationale: collisions are silent. Verify: the test `.gitlab-ci.yml` contains `@$CI_COMMIT_SHA` and two `component:` entries for the same name.
20. **Do not rely on a `run:` (Functions) job as the default path** while Functions are Experiment. Rationale: "subject to breaking changes". Verify: `git ls-files -z 'templates/*' | xargs -0 -r grep -nE '^ {2}(run|func):'` hits require a README note and an input switching it off.

## AI-agent angle

| Mistake an LLM makes | Why | Smallest mechanical check |
|---|---|---|
| Starts a component with `default: image: ...` and `stages:` copied from an app pipeline | training data is app `.gitlab-ci.yml`, where globals are normal | rule 3 grep |
| Hard-codes job names `test`, `build`, `lint`, and `stage: test` | works in a single-pipeline demo | rules 4 and 5 greps; add the preview with two includes |
| Writes `$[[ component.version ]]` as an input default | symmetry with `$[[ inputs.x ]]`; the docs example only shows body use | rule 11 awk; literal leaks (issue 601160) |
| Uses `image: x:$[[ component.version ]]` and believes it is safe | docs example has no fallback; SHA pin yields empty | rule 13 grep |
| Uses `${{ }}` (GitHub syntax) or `$[[ ]]` interchangeably, or `${{ inputs.x }}` in a component | GitHub Actions bias | `git ls-files -z 'templates/*' \| xargs -0 -r grep -nE '\$\{\{'` should be empty except a deliberate `run:` job |
| Adds an input with no default as a "required" input in a PATCH release | does not see inputs as API | rule 17 diff of `spec:inputs` |
| Writes `rules: null` or `default: null` to "unset" | `null` unsetting is undocumented (issue 440468 open) | rule 10 grep |
| Defines `.setup` or `.defaults` hidden jobs | generic names | rule 8 grep |
| Uses `only:`/`except:` | outdated idiom; exemplars show 0 uses vs 229 `rules:` | `grep -nE '^ *(only|except):'` |
| Hard-codes `https://gitlab.com/api/v4` | common in training data | rule 7 grep |
| Pins `image: foo:latest` in examples copied from the docs (docs example default `latest`) | docs example itself | rule 6 grep |
| Treats a clean `check-jsonschema` run as proof of safety | schema validity ignores merging | rule 19 preview; the wrong fixtures pass the schema |
| Assumes `include: component` with a variable `@$[[ inputs.version ]]` always resolves in `spec` | confuses header and body | `$[[` before first `---` grep (rule 11 pattern, widen to `inputs.`) |

## Contested / evolving

- **Component context in defaults**: docs-only closure (2026-06-02) versus a "fail loudly" ask; `default(component.x)` GA 19.7 (issue 578504 closed 2026-11-18) is the new route. Trending: more interpolation functions (19.2 `split`, 19.6/19.7 `default`); direction as of 2026-12. Instances older than 19.7 lack it.
- **Input id naming**: underscores (development guide, 754/897 official) versus hyphens (components page example, tbc 348/363). The docs contradict themselves; decided: underscores.
- **Stage and job-name inputs**: the docs' official example makes `job-prefix`/`job-name` required, while exemplars do not follow it uniformly (stage input in 46/82 files). Trend: adoption of the stricter shape in new official components.
- **Nullable inputs and `null` unsetting**: issues 439524 (`workflow::blocked`) and 440468 (`backlog::prospective`, still open 2026-11-12) mean `rules: [{when: on_success}]` stays the workaround.
- **Component versus Function**: Functions (`run:`/`func:`) are Experiment as of 2026-12; components stay the reuse unit for job-level composition. Revisit when Functions leave Experiment.
- **Global `variables:` in a component**: docs list it among globals to avoid; secret-detection uses it for two inputs-derived variables. Decided against; a grey area until a lint exists.
- **Whether a mixed `include: local` composition inside a component shares one SHA**: docs say yes ("ensure the same Git SHA is used across multiple files"); not tested here (UNVERIFIED).

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.gitlab.com/ci/components/ | Components reference: layout, limits, practices, context | fetched 2026-12-11; 18.7 GA context, 19.7 spec cap | the layout and hygiene rules |
| https://gitlab.com/api/v4/projects/278964/repository/files/doc%2Fci%2Fcomponents%2F_index.md/raw?ref=master | raw doc source of the above (history blocks) | master, 2026-12-11 | exact version history and quotes |
| https://docs.gitlab.com/ci/components/examples/ | Examples: testing, hidden-job inputs, context, Go migration | 2026-12-11 | official patterns, including `latest` default |
| https://docs.gitlab.com/development/cicd/components | Official component development guide: naming, `rules` default, SemVer and breaking-change list | 2026-12-11 | the breaking-change taxonomy |
| https://docs.gitlab.com/ci/yaml/includes/ | Include merge method, defaults, duplicates | 2026-12-11 | merge semantics |
| https://docs.gitlab.com/ci/inputs/ | Inputs reference: types, interpolation, functions, `default()` | 2026-12-11; 19.7 `default` | expression timing, component-context fallback |
| https://docs.gitlab.com/ci/yaml/ | YAML keyword reference: global keywords, `spec:component`, `extends` | 2026-12-11 | version null semantics |
| https://docs.gitlab.com/ci/yaml/yaml_optimization/ | `extends`, `!reference` rules | 2026-12-11 | `!reference` and inputs interaction |
| https://docs.gitlab.com/ci/yaml/expressions/ | `$[[ ]]` expression contexts | 2026-12-11 | when each context resolves |
| https://docs.gitlab.com/ci/functions/ | GitLab Functions (ex Steps): `run:`, `func:`, `${{ }}` | 2026-12-11; Experiment | where `${{ }}` meets a component |
| https://gitlab.com/gitlab-org/gitlab/-/work_items/601160 | Issue: `component.*` not applied in input defaults | opened 2026-05-26, closed 2026-06-02 | conflict 25 evidence (probes A-F) |
| https://gitlab.com/gitlab-org/gitlab/-/merge_requests/238820 | MR: docs clarification closing 601160 | merged 2026-06-02 | the actual resolution |
| https://gitlab.com/gitlab-org/gitlab/-/issues/440468 | Issue: `null` removes parent node | opened 2024-02-05, open 2026-11-12 | why the `rules` workaround stands |
| https://gitlab.com/gitlab-org/gitlab/-/issues/438275 | Issue: component context proposal | closed 2025-11-10 | origin of `spec:component` |
| https://gitlab.com/gitlab-org/gitlab/-/issues/578504 | Issue: `default()` interpolation function | closed 2026-11-18 | fix path for null `version` |
| https://gitlab.com/gitlab-org/gitlab/-/issues/439524 | Issue: nullable input types | open, `workflow::blocked` | why `null` defaults are not available |
| https://gitlab.com/components/opentofu (clone `gl-c-opentofu`, e.g. templates/validate.yml, full-pipeline.yml) | Official exemplar | cloned 2026-12-11 | real `version` input workaround, aggregate component |
| https://gitlab.com/components/secret-detection (clone `gl-c-secret-detection`, templates/secret-detection.yml:32-34) | Official exemplar | cloned 2026-12-11 | global `variables` counter-example |
| `.agents/research/ci-audit/gitlab-exemplars.md` | Grounding audit of 23 projects | 2026-12-11 | counts for stage/job_name/latest/FQDN |

Tool versions recorded: gitlab-ci-local 4.78.0, check-jsonschema 0.40.0 (builtin schema `vendor.gitlab-ci`), Node 26.13.1 / npm 11.20.0, Python 3.14.10. UNVERIFIED items: GitLab version on gitlab.com on 2026-12-11; whether a parse-time error now exists for `component.*` in input defaults; CI Lint API result (no token); closing comment text of 601160 (notes require authentication; the closing MR was read instead); `rules:if` variable-availability rules (not fetched).
