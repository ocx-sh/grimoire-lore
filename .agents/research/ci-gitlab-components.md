---
title: "GitLab CI/CD Components: inputs contract, component design, self-test and release, consumption (consolidated, as of 2026-12)"
topic: ci-gitlab-components
model: claude-opus-5-5
date: 2026-12-11
consolidates:
  - .agents/research/ci-gitlab-components/gl-inputs-contract.md
  - .agents/research/ci-gitlab-components/gl-component-design.md
  - .agents/research/ci-gitlab-components/gl-component-test-release.md
  - .agents/research/ci-gitlab-components/gl-component-consume.md
  - .agents/research/ci-gitlab-components/scratch/ (fixtures and tool output, where cited)
  - .agents/research/ci-audit/gitlab-exemplars.md
  - .agents/research/ci-audit/catalog-inventory.md
  - .agents/research/ci-audit/fleet-github-posture.md
  - .agents/research/ci-topic-map.md (Scout conflicts 23-26, 28, 29; Artifact set; ID prefixes)
  - .agents/research/ci-frame.md
---

# GitLab CI/CD Components (consolidated)

## Verdict

1. **A component is an API that merges into a stranger's pipeline.** Its public surface is the input ids, types, defaults and validation, plus the job, hidden-job and stage names it emits, plus the runner, GitLab version and tier it needs. Every rule below protects that surface. Breaking any part of it means a MAJOR version.
2. **The body holds only jobs and uniquely named hidden jobs.** No global keyword is allowed. Job names and stages come from inputs, and job names default to a component-specific name. Merging is silent: in the measured preview, a second component's `default:` and same-named job deleted the first component's `script` and changed the consumer's own job ([design §3](ci-gitlab-components/gl-component-design.md#3-local-experiment-collisions-and-global-keywords)).
3. **Inputs are typed, defaulted contracts, and they are never a security control.** `posix_escape` is documented as unsafe for untrusted input. The control is a constrained input: `number` or `boolean`, `options`, or an anchored `regex`.
4. **The `spec` header is a static zone.** `$[[ component.* ]]` and `!reference` never go there. A `$VAR` default stays literal text. Conflict 25 is settled: it is by design, not a bug ([work item 601160](https://gitlab.com/gitlab-org/gitlab/-/work_items/601160), closed 2026-06-02 by docs [MR 238820](https://gitlab.com/gitlab-org/gitlab/-/merge_requests/238820)).
5. **Self-test means including the component at `@$CI_COMMIT_SHA`.** A test job then depends on the emitted job through `needs`, and a child-pipeline matrix covers input variants with `strategy: mirror`. Publish only through the `release:` keyword, on a pinned `gitlab-org/cli` image, and only for an anchored SemVer tag (conflicts 28 and 29 are decided below).
6. **Consumers pin third-party components to a 40-hex SHA.** This is stricter than GitLab's "SHA (preferred) or release tag". The reason: no GitLab page calls a protected tag or a Catalog version immutable ([consume §3](ci-gitlab-components/gl-component-consume.md#3-is-a-protected-tag-immutable)). `~latest`, partial versions and branches never appear in production. Hosts are always `$CI_SERVER_FQDN`. `include:remote` is out, unless it uses an immutable URL plus `integrity`.
7. **Local tools prove shape, not behaviour.** check-jsonschema cannot read a two-document component and false-positives on typed interpolation. gitlab-ci-local skips interpolation functions, the `release:` keyword and `integrity`. Only the CI Lint API, or a real pipeline, is proof. That gate belongs to `GL-GATE` (group ci-testing).
8. **Where sub-researchers disagreed, these decisions apply:** snake_case input ids (CONSIDER only); README input tables either generated and checked, or replaced by a link, never hand-written; the "quote a typed input and it becomes a string" rule is dropped as unverified; a token input carries a variable reference, never a secret value.

## The ruleset

The verifications run from the component or consumer repository root. Two helpers are used throughout:

```sh
tpl() { git ls-files -z 'templates/*.yml'; }   # every component file; git's pathspec `*` crosses `/`, so templates/x/template.yml is included
gci() { git ls-files -z '*.gitlab-ci.yml' '*.gitlab-ci.yaml' '.gitlab/ci/*.yml'; }   # pipeline files that consume components
```

`gl-spec-lint.py` (shared check, proposed home `skills/gitlab-ci-quality-reference/checks/`) parses only the first YAML document of each file, the `spec` header. It also scans the whole file text for `rules: $[[ inputs.<id> ]]` use sites (RULESDEFAULT). It needs PyYAML (6.0.4 tested). Tested results:

- It flags `bool-wrong` (UNTYPED), `empty-spec` (EMPTYINPUTS), `regex-slash` (REGEXSLASH), `options-baddefault` (OPTDEFAULT), a `component.version` default (HEADERCTX) and a GitHub-style `type: choice` / `required: true` (BADTYPE, UNKNOWNKEY) in the dives' fixtures.
- Revision 2026-12-11: it flags an unanchored `regex: abc` with `default: zzz` (REGEXANCHOR, REGEXDEFAULT), `type: number` with `regex` (REGEXTYPE), and a `rules` input with `default: []` or no default (RULESDEFAULT). It passes `^v[0-9]+$` with `default: v1`, and the flow and block spellings of `default: [{when: on_success}]`.
- It passes the decided `greet.yml`.
- Over the 33 cached exemplar templates it raised 0 parse errors, 31 NODESC and 137 informational VARDEFAULT lines, and none of the revision's codes. The opentofu aggregates default their `*_rules` inputs to real rules lists and pass.

```python
import re, sys, yaml
class L(yaml.SafeLoader): pass
L.add_multi_constructor('!', lambda l, s, n: '!' + s)  # keep !reference visible as text
CTX = re.compile(r'\$\[\[ *component\.')
VAR = re.compile(r'\$\{?[A-Za-z_]')
RULES = re.compile(r'^[ -]*rules: *\$\[\[ *inputs\.([A-Za-z0-9_-]+) *\]\]', re.M)
def walk(x):
    if isinstance(x, dict):
        for v in x.values(): yield from walk(v)
    elif isinstance(x, list):
        for v in x: yield from walk(v)
    else: yield x
rc = 0
for f in sys.argv[1:]:
    text = open(f).read()
    try: h = next(yaml.load_all(text, Loader=L), None)
    except yaml.YAMLError as e: print(f"{f}: PARSE {e.problem}"); rc = 1; continue
    if not isinstance(h, dict) or 'spec' not in h: continue
    spec = h['spec'] or {}
    if 'inputs' in spec and spec['inputs'] is None: print(f"{f}: EMPTYINPUTS"); rc = 1
    pipeline = f.endswith(('.gitlab-ci.yml', '.gitlab-ci.yaml'))
    rules_inputs = set(re.findall(RULES, text))
    for k, v in (spec.get('inputs') or {}).items():
        v = v or {}; d = v.get('default')
        def out(code): global rc; print(f"{f}: {code} {k}"); rc = 1
        if 'default' in v and not isinstance(d, str) and 'type' not in v: out('UNTYPED')
        if 'default' not in v and 'rules' not in v and pipeline: out('NODEFAULT')
        if 'description' not in v: out('NODESC')
        if set(v) - {'type', 'default', 'description', 'options', 'regex', 'rules'}: out('UNKNOWNKEY')
        if v.get('type', 'string') not in ('string', 'number', 'boolean', 'array'): out('BADTYPE')
        if 'regex' in v:
            r = str(v['regex'])
            if r.startswith('/'): out('REGEXSLASH')
            if not (r.startswith('^') and r.endswith('$')): out('REGEXANCHOR')
            if v.get('type', 'string') != 'string': out('REGEXTYPE')
            # Python re approximates RE2 here; the CI Lint API is the proof
            if isinstance(d, str) and not re.search(r, d): out('REGEXDEFAULT')
        if 'options' in v and 'default' in v and d not in v['options']: out('OPTDEFAULT')
        if k in rules_inputs and not (isinstance(d, list) and d): out('RULESDEFAULT')
        strs = [s for s in walk(v) if isinstance(s, str)]
        if any(CTX.search(s) or s.startswith('!') for s in strs): out('HEADERCTX')
        if any(VAR.search(s) for s in strs): print(f"{f}: VARDEFAULT {k} (literal text, review the use site)")
sys.exit(rc)
```

Run it as `{ tpl; gci; } | xargs -0 -r python3 gl-spec-lint.py`.

### GL-INPUT: `spec:inputs`, interpolation, inputs versus variables

**GL-INPUT-01 (MUST).** Declare `type: boolean`, `number` or `array` on every input that is not a string. Never give an untyped input a non-string default. Only `string|number|boolean|array` exist: there is no `required`, `choice` or `int`.
- Rationale: an untyped `default: false` is rejected (`provided value is not a string`). An implicit string also hides intent: 59% of 1,260 exemplar inputs are untyped ([inputs §2](ci-gitlab-components/gl-inputs-contract.md#2-typing-whole-value-versus-embedded), [glx §2](ci-audit/gitlab-exemplars.md)).
- Verify: `gl-spec-lint.py` prints no `UNTYPED`, `BADTYPE` or `UNKNOWNKEY`.

**GL-INPUT-02 (MUST).** Give every input in a pipeline-level `spec:inputs` (the `.gitlab-ci.yml` header, GitLab 17.11+) a `default`. In a component, leave out `default` only for an input with no safe value. Write `default: ''` to mean "no value".
- Rationale: merge-request, branch and tag pipelines cannot supply inputs, so they fail to start ([inputs docs](https://docs.gitlab.com/ci/inputs/#define-input-parameters-with-specinputs)).
- Verify: `gci | xargs -0 -r python3 gl-spec-lint.py` prints no `NODEFAULT`.

**GL-INPUT-03 (SHOULD).** Give every input a `description:`.
- Rationale: the description is the input's Catalog documentation and the single source for a generated README (GL-CAT-09). 11 exemplar files have inputs and zero descriptions ([glx §2](ci-audit/gitlab-exemplars.md)).
- Verify: `tpl | xargs -0 -r python3 gl-spec-lint.py | grep NODESC` is empty.

**GL-INPUT-04 (MUST).** Never treat `posix_escape` as an injection control. Constrain every input that reaches `script:`, `before_script:` or `after_script:` with `type: number|boolean`, `options`, or an anchored `regex` over a closed character set. When free text must reach a shell, pass it as data through a job variable with `expand: false` and quote `"$VAR"` (CONSIDER-grade fallback, an inference).
- Rationale: the docs say "Do not rely on `posix_escape` for security purposes with untrusted input values". Interpolation is textual, so whoever sets the input writes shell source ([inputs §8](ci-gitlab-components/gl-inputs-contract.md#8-injection-and-posix_escape), [inputs docs](https://docs.gitlab.com/ci/inputs/#posix_escape)).
- Verify: `tpl | xargs -0 -r grep -nE '(script:|^[[:space:]]+-).*\$\[\[ *inputs\.'` lists every input that reaches a shell. Check in the header that each one has non-string `type`, `options` or `regex`. `tpl | xargs -0 -r grep -nE '\| *posix_escape'` hits must meet the same test.

**GL-INPUT-05 (MUST).** Write `regex:` without `/` delimiters, on `type: string` only, in RE2 syntax, anchored `^...$`. The default must match the pattern.
- Rationale: slashes become literal pattern characters (measured: `v1.0 does not match required regex: /^v\d+\.\d+$/`).
- An empty-matching pattern such as `^(x)?$` is valid since GitLab 18.1, as of 2026-12. Delete stale workarounds that cite issue 477707 (conflict 24, [inputs §4](ci-gitlab-components/gl-inputs-contract.md#4-regex-and-conflict-24-issue-477707)).
- Verify: `gl-spec-lint.py` prints no `REGEXSLASH`, `REGEXANCHOR`, `REGEXTYPE` or `REGEXDEFAULT`. REGEXDEFAULT uses Python `re`, which approximates RE2 for anchored closed-set patterns; the CI Lint API is the proof (GL-GATE). `git ls-files -z | xargs -0 -r grep -nE '477707'` is empty when the minimum GitLab is 18.1 or later.

**GL-INPUT-06 (MUST).** Never put `$[[ component.* ]]` or a `!reference` tag anywhere in the `spec` header. Resolve component context in the body instead: `$[[ inputs.x | default(component.version) | default(component.sha) ]]` on GitLab 19.7+ (as of 2026-12, the docs' own example), or body-only `$[[ component.sha ]]` before that. A single `default(component.version)` is not enough, because `component.version` is empty for SHA and branch pins (GL-COMP-08). Treat a `$VAR` default as literal text that only body positions that expand variables will resolve.
- Rationale:
  - Component context does not interpolate inside `spec:inputs:*:default`. The literal text reaches the runner (conflict 25, probes A and B in [work item 601160](https://gitlab.com/gitlab-org/gitlab/-/work_items/601160)).
  - Inputs are interpolated before reference tags, so a `!reference` input becomes `#<Gitlab::Ci::Config::Yaml::Tags::Reference...>`.
  - `$VAR` in `spec:inputs:rules:if` is `null` ([inputs docs](https://docs.gitlab.com/ci/inputs/#define-input-parameters-with-specinputs)).
- Verify: `gl-spec-lint.py` prints no `HEADERCTX`. For every `VARDEFAULT` line, read the use site: `script`, `variables`, `image` and `rules:if` expand it later; a job key, `stage` or `needs` does not.

**GL-INPUT-07 (SHOULD).** Inside a job `rules:if`, quote an interpolated input and compare booleans as strings: `if: '"$[[ inputs.flag ]]" == "true"'`. Pick this idiom or the unquoted `$CI_DEFAULT_BRANCH`-style variable default for each input, and record the choice in `description`.
- Rationale: `== $[[ inputs.branch ]]` with `main` renders `== main`, an invalid expression that fails pipeline creation ([inputs docs, troubleshooting](https://docs.gitlab.com/ci/inputs/#yaml-syntax-errors-when-using-inputs-in-rules)). The unquoted boolean form `== true` is UNVERIFIED on a live instance.
- Verify: `tpl | xargs -0 -r grep -nE 'if:.*[^"]\$\[\[ *inputs\.'`. Each hit is either an input whose default is a `$VARIABLE` reference, or a defect. Tested: it flags `bool-wrong` and `varliteral` and passes the quoted forms.

**GL-INPUT-08 (SHOULD).** Use at most 3 functions per interpolation block. Put `default(...)` first and `expand_vars` before `posix_escape`. Use `split` (19.2+), `default()` (19.7+) and array `options` (19.0+) only when the minimum supported GitLab has them (as of 2026-12).
- Rationale: the docs make the order mandatory ("you must set `default` first"; otherwise `posix_escape` escapes the `$`), and `truncate` errors on `null` ([inputs §7](ci-gitlab-components/gl-inputs-contract.md#7-interpolation-functions)). gitlab-ci-local treats every function as a no-op, so offline preview cannot catch this.
- Verify: `tpl | xargs -0 -r grep -nE '\$\[\[[^]]*\| *(posix_escape|truncate|split)[^]]*\| *(expand_vars|default)'` is empty (tested: it flags `fnorder-wrong`). `tpl | xargs -0 -r grep -nE '\$\[\[([^]|]*\|){4}'` is empty.

**GL-INPUT-09 (SHOULD).** Use inputs for values that shape configuration at creation time (image tag, job name, stage, rules, flags). Use CI/CD variables for values a job reads at run time, or that an admin overrides in project settings. Never expect a project or group variable to change an input. Never put a secret value in an input: a token input carries a variable reference (`default: $CI_JOB_TOKEN`, literal text expanded by the shell at run time).
- Rationale:
  - "Inputs are not CI/CD variables and take no part in this order of precedence" ([variables docs](https://docs.gitlab.com/ci/variables/)).
  - A missing required input is a pipeline error, while a missing variable is a silent empty string ([components docs](https://docs.gitlab.com/ci/components/#replace-custom-cicd-variables-with-inputs)).
  - Masking applies to variables, not to input text interpolated into a script.
- Verify: `tpl | xargs -0 -r grep -nE -A3 '^    [a-z0-9_-]*(token|password|passwd|secret|api_key)[a-z0-9_-]*:'`. Each such input's `default` is `''` or a `$VARIABLE` reference, and its README says "pass a variable name or reference".

**GL-INPUT-10 (CONSIDER).** Name inputs in `snake_case`. A library that already uses hyphens keeps its convention, because renaming an input is MAJOR (GL-COMP-09).
- Rationale: official components use underscores in 754 of 897 names and hyphens in 0; the development guide says "underscores `_` for composite names". The components page example and to-be-continuous (348 of 363) use hyphens, so the docs contradict each other ([design §5](ci-gitlab-components/gl-component-design.md#5-job-name-stage-image-and-host-as-inputs)).
- Verify: `tpl | xargs -0 -r awk 'FNR==1{h=1} /^---[[:space:]]*$/{h=0} h&&/^    [a-z0-9]+-[a-z0-9_-]*:/{print FILENAME":"FNR": "$0}'` is empty in a snake_case repository.

### GL-COMP: component layout, hygiene, context, versioning

**GL-COMP-01 (MUST).** Lay out each component as `templates/<name>.yml`. Use the form `templates/<name>/template.yml` only when sidecar files (Dockerfile, test data) sit beside it. Keep `README.md` and a self-testing `.gitlab-ci.yml` at the root. Never use `spec:include` in a component. Stay within 100 components per project and 256 KiB per `spec` section (both limits as of 2026-12). SHOULD: also ship a root license file (`LICENSE` or `LICENSE.md`; GitLab requires neither name).
- Rationale: only `template.yml` ships from a directory. A wrong layout, a `spec:include` or an oversized spec blocks publication ([components docs](https://docs.gitlab.com/ci/components/), [design §1](ci-gitlab-components/gl-component-design.md#1-layout-and-limits)). The docs show `LICENSE.md` only as an example; 4 of 5 cached exemplars ship `LICENSE` instead.
- Verify:
  - `git ls-files README.md .gitlab-ci.yml | wc -l` prints `2`. SHOULD part: `git ls-files 'LICENSE*' | grep -c .` prints at least `1`.
  - `git ls-files 'templates/*/*' | cut -d/ -f2 | sort -u | while IFS= read -r d; do git ls-files --error-unmatch "templates/$d/template.yml" >/dev/null 2>&1 || echo "templates/$d: no template.yml"; done` prints nothing.
  - `git ls-files 'templates/*.yml' | grep -cE '^templates/([^/]+\.yml|[^/]+/template\.yml)$'` is at most 100.
  - `tpl | xargs -0 -r awk 'FNR==1{h=1} /^---[[:space:]]*$/{h=0} h&&/^  include:/{print FILENAME": spec:include"}'` is empty.
  - `git ls-files 'templates/*.yml' | while IFS= read -r f; do printf '%s %s\n' "$(awk '/^---[[:space:]]*$/{exit} {print}' "$f" | wc -c)" "$f"; done | awk '$1 >= 262144'` is empty.

**GL-COMP-02 (MUST).** A component body defines only jobs, hidden jobs and `include:` of its own project's files. It has no top-level `default`, `stages`, `workflow`, `variables`, `image`, `services`, `cache`, `before_script` or `after_script`. The single exception: an aggregate "full pipeline" component that builds `stages:` from inputs and names the exception in its README.
- Rationale: these keywords hit every job in the consumer pipeline. Measured with two components: the last `default:` set the image for all jobs and injected its `before_script` into the consumer's own job ([design §3-4](ci-gitlab-components/gl-component-design.md#4-forbidden-top-level-keys), [components docs](https://docs.gitlab.com/ci/components/#avoid-using-global-keywords)).
- Verify: `tpl | xargs -0 -r grep -nE '^(default|image|services|cache|before_script|after_script|variables|stages|workflow):'` is empty, apart from the documented aggregate. Tested: it flags `wrong/templates/{lint,scan}.yml`.

**GL-COMP-03 (MUST).** Make every name the component adds to the shared namespace collision-safe:
- Each emitted job key comes from an input (`"$[[ inputs.job_name ]]":`), and its default names the component specifically. Never use bare `test`, `build` or `lint` when a project ships several components.
- Each hidden job is prefixed `.<component>:<purpose>`.
- Rationale: same-named jobs and hidden jobs merge silently. Hashes merge and arrays are replaced, so a `script` disappears with no warning. Measured: two `.setup` hidden jobs gave both components the second one's `before_script`. Distinct `job_name` inputs with identical defaults still collided ([design §3](ci-gitlab-components/gl-component-design.md#3-local-experiment-collisions-and-global-keywords), [components docs](https://docs.gitlab.com/ci/components/#define-job-names-with-inputs)).
- Verify: `tpl | xargs -0 -r grep -nHE '^[A-Za-z0-9_-]+:' | grep -vE ':[0-9]+:(spec|include):'` is empty (`-H` keeps the file name when the repository has one template; without it the filter misses `1:spec:`). It lists literal job keys; GL-COMP-02 hits appear here too. `tpl | xargs -0 -r grep -nE '^\.[A-Za-z0-9_-]+:[[:space:]]*(#.*)?$'` is empty. Run the merge preview with two includes (GL-CAT-02).

**GL-COMP-04 (SHOULD).** Set `stage: $[[ inputs.stage ]]` on every emitted job.
- Rationale: a hard-coded stage forces every consumer to declare that stage or override it ([components docs](https://docs.gitlab.com/ci/components/#replace-hardcoded-values-with-inputs)). 36 of 82 exemplar files do not do this ([glx §2](ci-audit/gitlab-exemplars.md)).
- Verify: `tpl | xargs -0 -r grep -LE 'stage: *\$\[\[ *inputs\.[a-z_-]*stage'` lists no file that emits a job.

**GL-COMP-05 (MUST).** Never write a literal instance host in templates, README snippets or consumer `component:` lines. Use `$CI_SERVER_FQDN` for components and `$CI_API_V4_URL` for API calls. Accept an optional token input (GL-INPUT-09) for private APIs.
- Rationale: components resolve only on the instance running the pipeline. A literal `gitlab.com` breaks every mirror and self-managed consumer ([components docs](https://docs.gitlab.com/ci/components/#avoid-hard-coding-instance-or-project-specific-values)). Exemplar READMEs have 24 literal-host lines ([glx §3](ci-audit/gitlab-exemplars.md)).
- Verify: `{ tpl; gci; git ls-files -z README.md; } | xargs -0 -r grep -nE "component:[[:space:]]+[\"']?[a-z0-9.-]+\.[a-z]{2,}/|https?://[a-z0-9.-]+/api/v4"` is empty. Tested: it flags `gitlab.com/acme/comps/test@1.2.3` in `verify/bad`.

**GL-COMP-06 (SHOULD).** Build `image:` from inputs (`<prefix>/<name>:$[[ inputs.image_tag ]]`) with a concrete, non-`latest` default tag. Offer an optional digest input (default `''`).
- Rationale: a component's image runs in every consumer. Exemplars carry 19 `:latest` references and 0 digest defaults, and the docs' own Go example defaults `golang_version: latest` ([design §5](ci-gitlab-components/gl-component-design.md#5-job-name-stage-image-and-host-as-inputs), [glx §2](ci-audit/gitlab-exemplars.md)).
- Verify: `tpl | xargs -0 -r grep -nE '(:|default: *["'"'"']?)latest(["'"'"']|[[:space:]]|$)'` is empty.

**GL-COMP-07 (SHOULD).** Expose `rules` as an `array` input with `default: [{when: on_success}]` (flow or block list). An aggregate component may default a `*_rules` input to a real rules list instead. Never leave a rules input without a default, with `[]`, or with `null`, and never write `keyword: null` to unset a key.
- Rationale: the development guide prescribes this shape. `null` unsetting is undocumented: issue 440468 was open and issue 439524 blocked as of 2026-11-12 ([design §5](ci-gitlab-components/gl-component-design.md#5-job-name-stage-image-and-host-as-inputs)).
- Verify: `gl-spec-lint.py` prints no `RULESDEFAULT` (it parses the default, so both YAML spellings pass). `tpl | xargs -0 -r grep -nE '^ +(rules|default): *null'` is empty.

**GL-COMP-08 (MUST).** Never key an image tag or resource name on `$[[ component.version ]]` alone. Chain `| default(component.sha)` after it (GitLab 19.7+; the legal form is `$[[ inputs.x | default(component.version) | default(component.sha) ]]`, as in GL-INPUT-06), or use `component.sha` directly. Declare every field you use in `spec:component`. Do not hand-maintain a `version` input that mirrors the include ref.
- Rationale: `component.version` is `null` for SHA and branch pins, which is exactly the pin GL-CAT-10 requires. `reference` returns the literal text after `@`, such as `~latest`. The opentofu `version` input "has to be the same as the include entry" and drifts by hand ([design §7](ci-gitlab-components/gl-component-design.md#7-component-context-and-conflict-25), [yaml `spec:component`](https://docs.gitlab.com/ci/yaml/#speccomponent)).
- Verify: `tpl | xargs -0 -r grep -nHE 'component\.version' | grep -v 'default(component\.sha)' | grep -vE '^[^:]+:[0-9]+:[[:space:]]+- echo '` is empty (an `echo` log line may show the version). Tested: it flags `image: x:$[[ inputs.v | default(component.version) ]]`, `image: x:$[[ component.version ]]` and a job key built from it, and passes the chained form. `tpl | xargs -0 -r grep -nE 'inputs\.version'` hits are reviewed against `spec:component`.

**GL-COMP-09 (MUST).** Bump MAJOR for any of these:
- a new input without a default;
- a removed or renamed input;
- tighter `type`, `options` or `regex`;
- a renamed default job name, hidden job or default stage;
- a new consumer-overridable node (`before_script`, `after_script`, `variables`, `cache`, `image`);
- a requirement for a newer runner, a newer GitLab or a higher tier.

Bump MINOR for a new defaulted input or a new component. Bump PATCH for fixes that leave the public surface unchanged.
- Rationale: consumers on `1` or `1.2` receive MINOR and PATCH releases automatically, and every component in a project shares one version ([development guide](https://docs.gitlab.com/development/cicd/components/), table in [design §8](ci-gitlab-components/gl-component-design.md#8-breaking-change-taxonomy-mapped-to-semver)). The rows for a changed default value and a new emitted job are inference; apply them as judgement.
- Verify (named reading heuristic): `git diff "$(git describe --tags --abbrev=0)"..HEAD -- templates/`. Read every header hunk and every column-0 key hunk against the list above.

**GL-COMP-10 (CONSIDER).** Put components with different release cadence, runner or tier needs in separate projects. Split one file into several components when a consumer could want one job without the others.
- Rationale: one project means one version, so a breaking change in one component bumps them all ([components docs](https://docs.gitlab.com/ci/components/), [design §10](ci-gitlab-components/gl-component-design.md#10-when-to-split)).
- Verify (reading heuristic): `git log --format=%s -- templates/<a> templates/<b>` shows divergent change drivers.

### GL-CAT: self-test, release, consumption

**GL-CAT-01 (MUST).** The project's root `.gitlab-ci.yml` includes every component it ships at `$CI_SERVER_FQDN/$CI_PROJECT_PATH/<name>@$CI_COMMIT_SHA`. Never include it at a tag, branch or `~latest` there.
- Rationale: a SHA is the highest-priority version form, so the commit under test is exactly what a consumer gets. A tag does not exist before release ([components docs, test the component](https://docs.gitlab.com/ci/components/#test-the-component)). The dev guide requires a `.gitlab-ci.yml` "that validates all the components".
- Verify: `git ls-files -z .gitlab-ci.yml 'tests/*.yml' | xargs -0 -r cat | tr -d "\"'{}" | grep -oE 'component:[[:space:]]*\$CI_SERVER_FQDN/\$CI_PROJECT_PATH/[A-Za-z0-9._-]+@\$CI_COMMIT_SHA' | sort -u | wc -l` equals `git ls-files 'templates/*.yml' | grep -cE '^templates/([^/]+\.yml|[^/]+/template\.yml)$'`. The `tr` strips quotes and `${...}` braces, so quoted and braced includes count. `git ls-files -z .gitlab-ci.yml 'tests/*.yml' | xargs -0 -r grep -nE 'CI_PROJECT_PATH\}?/[^@[:space:]]+@[^$]'` is empty. Tested: plain, quoted and braced includes of 3 components give 3 = 3; a `@main` include gives 1 against 3 and is listed.

**GL-CAT-02 (SHOULD).** Prove the component emitted its job:
- An assertion job has `needs: [<emitted job>]`, so a vanished job fails pipeline creation.
- A jobs-API count compares `.name == "<job>"`, never `contains(...)`, and sends `JOB-TOKEN: $CI_JOB_TOKEN` with `curl --fail`.
- The test includes the component twice with distinct `job_name` inputs.
- Rationale: measured locally, renaming the job produced `needs: [greet-default] ... could not be found`. The exemplar's `contains("secret_detection")` passes a renamed job and fails a suffixed duplicate. Without a token, a private project returns `null`, which is a wrong verdict ([test-release §4-5](ci-gitlab-components/gl-component-test-release.md#4-what-the-exemplars-do-and-where-they-are-weak)).
- Verify: `git ls-files -z .gitlab-ci.yml | xargs -0 -r grep -nE 'contains\('` is empty. `git ls-files -z .gitlab-ci.yml | xargs -0 -r grep -nE 'curl ' | grep -vE 'JOB-TOKEN.*--fail|--fail.*JOB-TOKEN'` is empty.

**GL-CAT-03 (MUST).** Every `trigger:` job in a self-test sets `strategy: mirror` (GitLab 18.2+, as of 2026-12). Use `depend` only on an older server, with a comment saying so. Never omit the strategy.
- Rationale: with no strategy, the trigger job is green "as soon as the downstream pipeline is created", so the test can never fail. `depend` is "Not recommended" and reports success when a downstream `allow_failure` job failed (conflict 29, [trigger:strategy](https://docs.gitlab.com/ci/yaml/#triggerstrategy), [test-release §3](ci-gitlab-components/gl-component-test-release.md#3-conflict-29-strategy-depend-versus-mirror)).
- Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -cE '^[[:space:]]+trigger:' | awk -F: '{s+=$NF} END{print s}'` equals the same sum for `'^[[:space:]]+strategy:[[:space:]]*(mirror|depend)'`. `git ls-files -z '*.yml' | xargs -0 -r grep -nE 'strategy:[[:space:]]*depend'` hits each carry a version comment.

**GL-CAT-04 (MUST).** In the component project, publish only from one job that uses the `release:` keyword with `tag_name: $CI_COMMIT_TAG` and a `script:`. Run it on an image that has `glab` 1.58.0 or later on `$PATH` (`registry.gitlab.com/gitlab-org/cli`). Never call the Releases API, `glab release create` or `release-cli create` in a script.
- Rationale: "You must use the `release` keyword ... not the Releases API". The Catalog does not publish an API-created release, and the keyword requires glab 1.58.0+ ([components docs](https://docs.gitlab.com/ci/components/#publish-a-new-release), [release keyword](https://docs.gitlab.com/ci/yaml/#release), [releases troubleshooting](https://docs.gitlab.com/user/project/releases/#gitlab-cli-version-requirement)).
- Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE 'api/v4/projects/[^[:space:]]*/releases|glab release create|release-cli create'` is empty. `git ls-files -z '*.yml' | xargs -0 -r grep -cE '^[[:space:]]+release:' | awk -F: '{s+=$NF} END{print s}'` prints `1` in the repository that owns the release job (a project that publishes through an included template, such as gl-tbc-python, prints `0` and is checked in the template's repository).

**GL-CAT-05 (SHOULD).** Pin the release image to an exact `registry.gitlab.com/gitlab-org/cli:vX.Y.Z` (v1.138.0 as of 2026-12-11) in one `RELEASE_IMAGE` variable. Never use `latest`, an untagged name, or `release-cli`, except `release-cli:v0.24.0` on servers older than 18.0. Let the dependency bot bump it.
- Rationale: conflict 28 is decided. `release-cli` has been deprecated since 18.0 and is removed in 20.0, while the registry publishes `vX.Y.Z` tags; `latest` and `v1.138.0` shared one digest on 2026-12-11 ([test-release §2](ci-gitlab-components/gl-component-test-release.md#2-conflict-28-which-image-the-release-keyword-needs), [registry tags](https://registry.gitlab.com/v2/gitlab-org/cli/tags/list), [release-cli page](https://docs.gitlab.com/user/project/releases/release_cli/)).
- Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE 'gitlab-org/(cli|release-cli)' | grep -vE 'cli:v[0-9]+\.[0-9]+\.[0-9]+'` is empty.

**GL-CAT-06 (MUST).** Gate the release on an anchored SemVer pattern, stored once as `SEMVER_TAG: '/^...$/'` and used as `$CI_COMMIT_TAG =~ $SEMVER_TAG`. Add a `.pre` job with `$CI_COMMIT_TAG !~ $SEMVER_TAG` that fails the pipeline.
- Rationale:
  - Catalog tags "must use semantic versioning".
  - SHOULD: leave out a `v` prefix. The docs' examples use none (`1.0.0`), but no page says the Catalog rejects `v1.0.0`; that stays open (gl-lint-calibration).
  - The exemplar `/\d+/` matches `nightly1`, `v1` and `2026-12-11` (measured with RE2).
  - A right-hand side without slashes is a substring test.
  - Without the failing job, a bad tag silently produces no release and a green pipeline ([test-release §6](ci-gitlab-components/gl-component-test-release.md#6-the-tag-regex), [job rules](https://docs.gitlab.com/ci/jobs/job_rules/#compare-a-variable-to-a-regular-expression)).
- Verify: `git ls-files -z .gitlab-ci.yml | xargs -0 -r grep -nE 'CI_COMMIT_TAG[[:space:]]*[=!]~' | grep -vE '[=!]~[[:space:]]*\$SEMVER_TAG'` is empty. `git ls-files -z .gitlab-ci.yml | xargs -0 -r grep -cE 'CI_COMMIT_TAG[[:space:]]*!~[[:space:]]*\$SEMVER_TAG'` is at least 1.

**GL-CAT-07 (SHOULD).** Put the release job in the last stage with no `needs:`. Give no job in an earlier stage `allow_failure: true`, `when: manual`, or `rules:` that can skip it on a tag pipeline.
- Rationale: stage order is the gate. A `needs` on a job missing from the tag pipeline fails creation, and a skippable or tolerated test lets an untested tag publish ([test-release §5](ci-gitlab-components/gl-component-test-release.md#5-the-decided-self-test-template)).
- Verify: `git ls-files -z .gitlab-ci.yml | xargs -0 -r grep -nE 'allow_failure:[[:space:]]*true|when:[[:space:]]*manual'` is empty. `awk '/^release:/{r=1;next} /^[^[:space:]#]/{r=0} r&&/needs:/{print FILENAME":"FNR}' .gitlab-ci.yml` is empty.

**GL-CAT-08 (SHOULD).** An agent never creates or pushes a release tag on its own initiative. It tags only a commit whose pipeline passed every self-test, and only after the user approves that exact SHA.
- Rationale: the tag pipeline is the Catalog publication. A release that already exists is never updated ("the job with the `release` keyword fails"), and pulling it back means deleting it by hand ([release keyword](https://docs.gitlab.com/ci/yaml/#release)).
- Verify (procedure): record the green SHA (`glab ci status --branch <default>` or the MR pipeline). After tagging, `git rev-parse <tag>^{commit}` equals that SHA.

**GL-CAT-09 (SHOULD).** Never hand-maintain a README input table. Either generate it from `spec:inputs` between `<!-- inputs:NAME -->` markers and fail a CI `--check` job on any diff, or replace it with a link to the Catalog page.
- Rationale: hand-written tables miss 136 of 635 input names (21%). Generated ones drift 0 to 1 ([glx §4](ci-audit/gitlab-exemplars.md)). The two GitLab pages contradict each other, and this rule settles that ([test-release §7](ci-gitlab-components/gl-component-test-release.md#7-readme-generation)).
- Verify: `git ls-files -z README.md | xargs -0 -r grep -cE '<!-- inputs:[a-z0-9_-]+ -->'` equals the component count, and `.gitlab-ci.yml` runs the generator with `--check` (or `git diff --exit-code`). Otherwise the README has no `| Input` table header.

**GL-CAT-10 (MUST).** Pin every component your organisation does not maintain to a full 40-hex commit SHA with a trailing `# x.y.z` comment. An exact `x.y.z` tag is acceptable only for components your own organisation maintains behind protected tags and branches.
- Rationale: GitLab says "commit SHA (preferred)" and "Only use release tags if you trust the component maintainer". A protected tag restricts who creates or deletes it and is not documented as immutable, so only a SHA cannot move ([components docs](https://docs.gitlab.com/ci/components/), [protected tags](https://docs.gitlab.com/user/project/protected_tags/), [consume §2-3](ci-gitlab-components/gl-component-consume.md#2-pin-sha-vs-exact-tag-vs-partial-vs-latest)).
- Verify: `gci | xargs -0 -r grep -nE 'component:' | grep -v 'CI_PROJECT_PATH' | grep -vE '@[0-9a-f]{40}([[:space:]]|$)'` prints only components on the owned-component allowlist (tested: it flags all 4 non-SHA lines in `verify/bad`).

**GL-CAT-11 (MUST).** Never reference a component in a production pipeline by `@~latest`, a partial version (`@1`, `@1.2`), a branch, or with no `@`. Pin a pre-release only by its full string (`@1.0.1-rc.1`).
- Rationale: each of these moves without a change in your repository, and `~latest` "could include breaking changes". Partial versions resolve only for Catalog-published projects and never select pre-releases ([components docs, versions](https://docs.gitlab.com/ci/components/#component-versions)). Official READMEs still show `@~latest` (ruby README:13,29,58; opentofu README:88).
- Verify (allowlist, so any branch name fails): `gci | xargs -0 -r grep -nE 'component:' | tr -d "\"'{}" | grep -vE '@([0-9a-f]{40}|\$CI_COMMIT_SHA|[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?)([[:space:]]|$)'` is empty. Every ref is then a 40-hex SHA, `$CI_COMMIT_SHA`, or a full `x.y.z[-pre]` version. Tested: it lists `@develop`, `@~latest`, `@1`, `@1.2` and a ref with no `@`, and passes a SHA with a `# 1.2.3` comment, a quoted braced `@1.2.3` and `@1.0.1-rc.1`.

**GL-CAT-12 (MUST).** Do not use `include:remote`. Vendor the file under `include:local` through a reviewed merge request. If vendoring is impossible:
- use an immutable URL (a commit SHA in the path);
- add `integrity: 'sha256-<base64>'` (GitLab 17.9+, `remote` only);
- keep any `cache:` at `1 day` or less (GA 19.0).
- Rationale: a remote include is an unauthenticated fetch of mutable content, and GitLab's security page says to download it and include the local copy. `integrity` exists, which settles conflict 26 ([yaml `include:integrity`](https://docs.gitlab.com/ci/yaml/#includeintegrity), [pipeline security](https://docs.gitlab.com/ci/pipeline_security/), [consume §5](ci-gitlab-components/gl-component-consume.md#5-includeremote-includeintegrity-conflict-26-includecache)).
- Verify: ``gci | xargs -0 -r grep -cE "^[[:space:]]*(-[[:space:]]*)?remote:|^[[:space:]]*(-|include:)[[:space:]]+[\"']?https?://" | awk -F: '{s+=$NF} END{print s}'`` counts `remote:` keys plus the shorthand forms (`include: 'https://...'` and URL list items, which can carry no `integrity`). It prints 0, or equals the sum of `gci | xargs -0 -r grep -cE "^[[:space:]]*integrity:[[:space:]]*[\"']?sha256-"`. Recompute a hash with `openssl dgst -sha256 -binary <file> | base64`. Tested: two URL list items, a shorthand `include: 'https://...'` and one `remote:` with `integrity` count 4 against 1 (red); the `remote:` plus `integrity` file alone counts 1 = 1, and a script line `- curl https://...` is not counted.

**GL-CAT-13 (MUST).** Give every `include:project` a `ref:` that is a full 40-hex SHA or a fully qualified `refs/tags/<tag>`. Never omit `ref` and never use a short branch name.
- Rationale: an omitted `ref` is the project's `HEAD`. A short name that matches both a branch and a tag resolves to the tag, "even if you intended to include the file from a protected branch" ([yaml `include:project`](https://docs.gitlab.com/ci/yaml/#includeproject)).
- Verify: ``gci | xargs -0 -r grep -nE '^[[:space:]]*ref:' | grep -vE "ref:[[:space:]]+[\"']?([0-9a-f]{40}|refs/tags/)"`` is empty (tested: it flags `ref: main`). Read each `project:` hit for a `ref:` within its block.

**GL-CAT-14 (SHOULD).** Before bumping any pinned component or include, read `git diff <old-sha>..<new-sha> -- templates/` and render the merged pipeline before and after. Record the old and new SHA in the commit message. Never auto-merge such a bump without that review.
- Rationale: "No pipelines or notifications trigger when the other project's files change" ([yaml `include:remote`](https://docs.gitlab.com/ci/yaml/#includeremote); `include:project` words it "when CI/CD configuration files change"). The components page requires review: "Carefully review all changes ... before changing to use an updated commit SHA" ([components docs](https://docs.gitlab.com/ci/components/), [consume §4](ci-gitlab-components/gl-component-consume.md#4-reviewing-a-diff-before-a-bump)).
- Verify: `git log -1 --format=%B` on the bump commit names both SHAs. In the Renovate config, a `gitlabci` or `gitlabci-include` rule sets no `automerge: true`.

**GL-CAT-15 (SHOULD).** A self-managed instance consumes a gitlab.com component only through a local pull mirror (Premium+) that has a project description, is marked as a Catalog resource, and has a release pipeline run per tag. Before pinning, confirm the mirror's tag SHA equals upstream.
- Rationale: components resolve only on the same instance, mirroring drops the description, and without a release partial versions return "content not found" ([components docs](https://docs.gitlab.com/ci/components/), [pull mirroring](https://docs.gitlab.com/user/project/repository/mirror/pull/)).
- Verify: `git ls-remote <upstream> refs/tags/<tag>` and `git ls-remote <mirror> refs/tags/<tag>` print the same SHA.

**GL-CAT-16 (CONSIDER).** When Renovate manages GitLab includes:
- map `$CI_SERVER_FQDN` in `registryAliases`;
- enable `pinDigests` for `gitlabci-include`;
- bump SHA-pinned components with a reviewed script or a custom manager, because the `gitlabci` manager sets no digest for components.
- Rationale: the extractor builds `https://$CI_SERVER_FQDN` literally, and digest pinning is documented only for `include:project` ([Renovate gitlabci](https://docs.renovatebot.com/modules/manager/gitlabci/), [gitlabci-include](https://docs.renovatebot.com/modules/manager/gitlabci-include/)). Whether Renovate bumps a SHA-pinned component is UNVERIFIED.
- Verify: `git ls-files -z 'renovate.json*' '.renovaterc*' '.gitlab/renovate.json*' | xargs -0 -r grep -nF '"$CI_SERVER_FQDN"'` matches.

### Dated facts

| Fact | Value | URL | Source date |
|---|---|---|---|
| `spec:inputs` GA; pipeline-level inputs; inputs recommended over pipeline variables | 17.0; 17.11; since 17.7 | https://docs.gitlab.com/ci/inputs/ | fetched 2026-12-11 |
| `spec:inputs:rules`; `posix_escape`; component context GA | 18.7; 18.6; 18.7 | https://docs.gitlab.com/ci/yaml/#speccomponent | 2026-12-11 |
| `split()`; `default()`; array index; `options` on arrays | 19.2; flag 19.6, GA 19.7 (issue 578504 closed 2026-11-18); GA 18.11; 19.0 | https://docs.gitlab.com/ci/inputs/#default | 2026-12-11 |
| Regex empty-string fix | 18.1 (issue 477707 closed 2025-06-02; MR 192082 merged 2025-05-29) | https://gitlab.com/gitlab-org/gitlab/-/issues/477707 | 2026-12-11 |
| Input limits | 500 per `spec:inputs` section (enforced at component publish; pipeline side behind `ci_limit_spec_inputs_count`, off); 20 inputs per pipeline run (conflict 23: two different limits) | https://docs.gitlab.com/ci/yaml/#specinputs, https://docs.gitlab.com/ci/inputs/#for-a-pipeline | 2026-12-11 |
| Interpolation limits | at most 3 functions per block; block under 1 KB; string under 1 MB; at most 50 `options` per input | https://docs.gitlab.com/ci/inputs/ (functions, sizes), https://docs.gitlab.com/ci/yaml/#specinputsoptions (50 options) | 2026-12-11 |
| Components per project; `spec` size | 100 (since 18.5, was 30); 256 KiB (since 19.7) | https://docs.gitlab.com/ci/components/ | 2026-12-11 |
| `component.*` in input defaults | not interpolated, by design (work item 601160 closed 2026-06-02 via docs MR 238820) | https://gitlab.com/gitlab-org/gitlab/-/work_items/601160 | 2026-12-11 |
| `null` unsetting / nullable inputs | issue 440468 open, 439524 blocked | https://gitlab.com/gitlab-org/gitlab/-/issues/440468 | 2026-11-12 |
| `include:integrity` | 17.9, `remote` only, `sha256-<base64>` | https://docs.gitlab.com/ci/yaml/#includeintegrity | 2026-12-11 |
| `include:cache` | experiment 18.9, GA 19.0; default 1 h, max 1 day | https://docs.gitlab.com/ci/yaml/ | 2026-12-11 |
| `trigger:strategy: mirror` | 18.2; `depend` "Not recommended" | https://docs.gitlab.com/ci/yaml/#triggerstrategy | 2026-12-11 |
| `release:` keyword tooling | needs glab ≥ v1.58.0 on `$PATH` | https://docs.gitlab.com/user/project/releases/#gitlab-cli-version-requirement | 2026-12-11 |
| release-cli | deprecated 18.0, removal 20.0 (`remove_date: 2027-08-18`); last release v0.24.0 (2025-06-02, bundles glab 1.58.0) | https://docs.gitlab.com/user/project/releases/release_cli/ (18.0/20.0); https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/user/project/releases/release_cli.md line 8 (`remove_date`); https://gitlab.com/gitlab-org/release-cli/-/releases/v0.24.0; https://gitlab.com/gitlab-org/release-cli/-/raw/v0.24.0/Dockerfile line 12 (`ARG GLAB_VERSION=1.58.0`) | 2026-12-11 |
| glab image | `registry.gitlab.com/gitlab-org/cli:v1.138.0` (released 2026-12-09); `latest` had the same digest | https://registry.gitlab.com/v2/gitlab-org/cli/tags/list | 2026-12-11 |
| Changelog API | job-token auth 17.7; `config_file_ref` 18.2; `.txt` 19.1 | https://docs.gitlab.com/api/repositories/#generate-changelog-data | 2026-12-11 |
| Partial versions and `~latest` | Catalog-published only; never select pre-releases | https://docs.gitlab.com/ci/components/#component-versions | 2026-12-11 |
| Pull mirroring | Premium/Ultimate; 30 min interval | https://docs.gitlab.com/user/project/repository/mirror/pull/ | 2026-12-11 |
| Renovate `gitlabci` | components: `gitlab-tags` datasource, no digest (`semver-partial` versioning UNVERIFIED: the page only says to read the versioning docs); `pinDigests` only in `gitlabci-include` | https://docs.renovatebot.com/modules/manager/gitlabci/ | 2026-12-11 |
| Tool versions measured | gitlab-ci-local 4.78.0, check-jsonschema 0.40.0 (`vendor.gitlab-ci`), google-re2 1.1.20261208 | https://github.com/firecow/gitlab-ci-local | 2026-12-11 |

## Applied to the fleet

**The fleet has no GitLab surface.** A `find /home/mherwig/dev -maxdepth 5` for `.gitlab-ci.y*ml`, `func.yml` and `step.yml` (pruning `node_modules`, `target`, `worktrees`, `.git`) returns 0 files. The frame ([frame](ci-frame.md) "adopting codebases") and [cat] line 19 agree. Every GL rule is therefore a **new commitment** for any team that adopts the published set. The fleet's measured position comes from two places: its GitHub twins of these rules, and the catalog that will ship them.

| Rule | Fleet status | Evidence |
|---|---|---|
| GL-CAT-10 (SHA pin plus version comment), GitHub twin | **satisfied** | conventions consumers pin `.../setup@739ab847... # v0.3.6` ([pos] §7, `fleet-github-posture.md:167`) |
| GL-CAT-10 (comment names a real version), GitHub twin | **violated** | `# v0` comment where no `v0` tag exists (`.github/workflows/verify-basic.yml:27`); 47 `ref-version-mismatch` ([pos] :167, :223) |
| GL-CAT-06 (release only from SemVer tags), GitHub twin | **violated** | `ocx-sh/conventions`, `rules_ocx`, `website` pin **untagged** commits (`.copier-answers.yml` `_commit: v0.1.1-11-gbc40a05` and others; [pos] :167) |
| GL-CAT-14 (review the diff, never auto-merge a reuse-unit bump), GitHub twin | **violated** | `renovate/default.json:160-172` and `mirror.json:110-121`: `automerge: true`, `minimumReleaseAge: "0 days"` for the copier manager, from an unprotected `main` ([pos] :170) |
| GL-CAT-01/02 (the reuse unit tests itself), GitHub twin | **satisfied** | conventions `tests/test_setup_action.py`, `tests/test_contract.py`, golden files ([pos] :165) |
| Catalog coverage of this topic | **violated (gap)** | 0 files on components, `spec:inputs`, the Catalog or `include: component`. Only `shell-quality` and `telemetry-quality` load on `.gitlab-ci.yml`, and 0 rules load on `templates/**` ([cat] :19, :34-36, :158) |
| Map glob `**/templates/*.yml` "matches 0 fleet files" | **corrected** | `git ls-files` in this repository matches `skills/telemetry-correlate/templates/otel-close-run.yml`, a GitHub workflow skeleton. `gitlab-ci-quality` would load there spuriously (owner decision below) |

Public adopters measured by the grounding audit are the evidence base for any team. They show the rules are not already common practice:

| Rule | Exemplar status | Evidence ([glx] = `ci-audit/gitlab-exemplars.md`) |
|---|---|---|
| GL-INPUT-01 | violated | 746 of 1,260 inputs untyped ([glx] §2) |
| GL-INPUT-05 | violated | 1 live `regex:`; 20+ commented out on a stale FIXME at `gl-c-opentofu/templates/plan.yml:55-58` |
| GL-INPUT-02/03 | mostly satisfied | 97% defaulted, 93% described; 11 files without descriptions |
| GL-COMP-02 | mostly satisfied, 1 official violation | 0 top-level `default:`/`image:`/`before_script:`; global `variables:` at `gl-c-secret-detection/templates/secret-detection.yml:32-34` |
| GL-COMP-04 | violated in 36 of 82 files | ([glx] §2) |
| GL-COMP-05 | violated | 24 literal `gitlab.com/components/...` README lines ([glx] §3) |
| GL-COMP-06 | violated | 19 `:latest`, `golang:latest` defaults in 4 go templates, 0 digest defaults |
| GL-COMP-08 | violated | 0 `component.*` uses; hand-synced `version` input `gl-c-opentofu/templates/validate.yml:16` |
| GL-CAT-01 | satisfied by 11 official repos; violated by 0 of 7 tbc | ([glx] §5) |
| GL-CAT-02 | violated | `contains("secret_detection")` at `gl-c-secret-detection/.gitlab-ci.yml:27-42`; unauthenticated description check :46-57 |
| GL-CAT-03 | satisfied with the weaker form | `strategy: depend` at `gl-c-ruby/.gitlab-ci.yml:4`, `gl-c-markdownlint/.gitlab-ci.yml:4`; opentofu already `mirror` (corrects [glx] §5) |
| GL-CAT-05 | violated | `cli:latest` `gl-c-secret-detection/.gitlab-ci.yml:13`; untagged `release-cli` `gl-c-ruby/.gitlab-ci.yml:14`, `gl-c-markdownlint/.gitlab-ci.yml:17` |
| GL-CAT-06 | violated by 2, satisfied by opentofu | `$CI_COMMIT_TAG =~ /\d+/` (`gl-c-secret-detection/.gitlab-ci.yml:69-77`); opentofu `check-semantic-version` `.gitlab-ci.yml:157-166` |
| GL-CAT-09 | violated | 21% README drift; generated READMEs (opentofu, tbc) drift 0-1 |
| GL-CAT-10/11 | violated | 0 SHA pins in any README; `@~latest` at `gl-c-ruby/README.md:13,29,58`, `gl-c-opentofu/README.md:88` |

## AI-agent failure modes

The failure modes fall into seven classes, grouped by mechanism and ranked by how often each bites (exemplar counts and the dives' "AI-agent angle" tables).

1. **Copying the docs or README example literally.** Examples: `@~latest`, a literal `gitlab.com/...` host, `cli:latest`, `golang_version: latest`, a `remote:` include of a `/-/raw/main/` URL, `/\d+/`. The docs' and the official READMEs' own examples carry these, so the model reproduces trusted text. Checks: the GL-CAT-11, GL-COMP-05, GL-COMP-06, GL-CAT-05 and GL-CAT-12 greps.
2. **App-pipeline habits inside a component.** Examples: top-level `default:`/`stages:`/`variables:`, jobs named `test`/`build`, a fixed `stage: test`, `.setup` hidden jobs, configuration through variables. The training data is application `.gitlab-ci.yml` files, where globals are normal, so the merge is invisible to the author. Checks: the GL-COMP-02/03/04 greps, plus the two-include merge preview in GL-CAT-02.
3. **Wrong evaluation-time model.**
   - `$[[ component.version ]]` in a default, or `!reference` as an input value.
   - A `$VAR` default expected to expand; `posix_escape` as the injection fix.
   - An array input spliced into `script` (renders `["a","b"]`); `posix_escape | expand_vars` order.
   - An unquoted string in `rules:if`; `image: x:$[[ component.version ]]` with no SHA fallback.

   Checks: `gl-spec-lint.py` (`HEADERCTX`, `VARDEFAULT`), the GL-INPUT-04/07/08 greps, the GL-COMP-08 grep, and preview output containing `["` on a script line.
4. **Stale-era knowledge.** Examples: the `release-cli` image, `strategy: depend` or no strategy, the "regex rejects empty string" workaround, `only:`/`except:`, release by Releases-API `curl`, a hand-mirrored `version` input. Checks: the GL-CAT-03/04/05 and GL-INPUT-05 greps, and `tpl | xargs -0 -r grep -nE '^ *(only|except):'`.
5. **GitHub Actions transfer.**
   - Syntax: `${{ inputs.x }}`, `required: true`, `type: choice`.
   - Version habits: `@v1.0.0` tags, a 7-character SHA pin, "a protected tag is immutable".
   - Over-generalising a real keyword: `integrity:` on `component:`/`project:`.

   Checks: `gl-spec-lint.py` (`UNKNOWNKEY`, `BADTYPE`), `tpl | xargs -0 -r grep -nE '\$\{\{'` (allowed only inside a deliberate `run:` job, routed to `GL-FUNC`), the GL-CAT-10 40-hex grep, and `check-jsonschema --builtin-schema vendor.gitlab-ci` on the pipeline file, which rejects `integrity` next to `component:`.
6. **Trusting local tools as proof.**
   - Treating a green check-jsonschema run as safe, though it passes colliding components.
   - "Fixing" its false positive on `rules: $[[ inputs.rules ]]` by quoting.
   - Trusting gitlab-ci-local, which accepts a wrong `integrity` hash and ignores functions and `release:`.

   Check: route to `GL-GATE`. Validate with the CI Lint API, and list what was not provable locally ([test-release §10](ci-gitlab-components/gl-component-test-release.md#10-local-experiment-gitlab-ci-local)).
7. **Completing the task literally.** Examples: "let me tag v1.0.0", adding `allow_failure`/`rules` to a red test, shipping a new required input as a PATCH. Checks: GL-CAT-08 (refusal), the GL-CAT-07 grep, and the GL-COMP-09 header diff.

## Open questions

### Needs an owner decision

1. **SHA pins as MUST for third-party components (GL-CAT-10).** This is stricter than GitLab's own "SHA (preferred) or release tag". The recommendation is to keep MUST: no GitLab source documents tag or Catalog immutability.
2. **README input-table policy (GL-CAT-09).** The options are a generated table with a check, a Catalog link only, or both allowed (current text). The docs contradict each other.
3. **The tag refusal (GL-CAT-08).** Decide whether `gitlab-component-author` may push a release tag after explicit user approval of the SHA, or must only print the command.
4. **Minimum GitLab version the published rule targets.** gitlab.com current (19.7: `default()`, `mirror`, `split`) versus self-managed 18.x (needs the fallbacks in GL-INPUT-06/08, GL-CAT-03/05). The recommendation is to state version gates inline and target current gitlab.com.
5. **The spurious glob load.** `**/templates/*.yml` loads `gitlab-ci-quality` on this catalog's `skills/telemetry-correlate/templates/otel-close-run.yml`. Accept it (the map's stated cost) or move that skeleton under `templates/workflows/`.

### Deserves another research round

- **gl-lint-calibration** (group ci-testing). Needs a GitLab token, which no worker had. Run the CI Lint API on this group's fixtures to settle:
  - whether a quoted whole-value input (`parallel: "$[[ inputs.n ]]"`) keeps its type (dropped from the ruleset as unverified);
  - `$[[ inputs.flag ]] == true` in a job `rules:if`;
  - RE2 empty-match after 18.1;
  - whether `component.*` in a default now raises a parse error;
  - whether `required:` in the spec header is rejected;
  - whether the Catalog accepts `v1.0.0` and `+build` tags.
- **gl-component-consume follow-up.** Settle four questions: whether Renovate (or a `customManagers` regex) bumps SHA-pinned components; whether Catalog versions become immutable on release; whether `CI_CATALOG_ROOT` ([issue 479287](https://gitlab.com/gitlab-org/gitlab/-/issues/479287)) has shipped; whether `$CI_SERVER_FQDN` expands in `remote:` URLs.
- **gl-downstream** (already "next" in the map). Settle whether `trigger:include:component` with `@$CI_COMMIT_SHA` resolves, and whether `mirror` propagates status with a blocking manual job. Both decide whether GL-CAT-02/03 can drop the file-per-variant form.

## Sub-artifacts

- [gl-inputs-contract.md](ci-gitlab-components/gl-inputs-contract.md): `spec:inputs` keywords, typing, limits (conflict 23), regex (conflict 24), functions, `posix_escape`, 17-case tool matrix.
- [gl-component-design.md](ci-gitlab-components/gl-component-design.md): layout and limits, merge-collision experiment, global keywords, component context (conflict 25), breaking-change table.
- [gl-component-test-release.md](ci-gitlab-components/gl-component-test-release.md): a tested self-test and release project, release image (conflict 28), `mirror` versus `depend` (conflict 29), SemVer regex measured with RE2, README generator.
- [gl-component-consume.md](ci-gitlab-components/gl-component-consume.md): version resolution, SHA versus tag, protected-tag semantics, `include:integrity` (conflict 26), `include:project`/`remote`/`cache`, mirroring, Renovate.
- [scratch/](ci-gitlab-components/scratch/): fixtures, gitlab-ci-local and check-jsonschema outputs, the decided `project/` template, `semver_test.py`.

## Key sources

1. https://docs.gitlab.com/ci/components/: layout, versions, testing, publishing, security practice, mirroring.
2. https://docs.gitlab.com/ci/inputs/: types, defaults, functions, `posix_escape` warning, troubleshooting.
3. https://docs.gitlab.com/ci/yaml/: `spec:inputs*`, `spec:component`, `include:integrity`/`project`/`cache`, `release`, `trigger:strategy`.
4. https://docs.gitlab.com/ci/yaml/includes/: merge order, arrays replace, `default` leakage.
5. https://docs.gitlab.com/development/cicd/components/: official component guide, naming, `rules` default, breaking changes.
6. https://docs.gitlab.com/ci/components/examples/: self-test, hidden-job inputs, component context examples.
7. https://docs.gitlab.com/ci/pipeline_security/: include pinning and the remote-include guidance.
8. https://docs.gitlab.com/ci/jobs/job_rules/: RE2, regex variables, the substring trap.
9. https://docs.gitlab.com/ci/pipelines/downstream_pipelines/: `mirror` semantics.
10. https://docs.gitlab.com/user/project/releases/release_cli/: release-cli deprecation and glab migration.
11. https://docs.gitlab.com/user/project/protected_tags/: no immutability claim.
12. https://gitlab.com/gitlab-org/gitlab/-/work_items/601160: `component.*` in input defaults (conflict 25).
13. https://gitlab.com/gitlab-org/gitlab/-/issues/477707: the regex empty-string bug, fixed in 18.1 (conflict 24).
14. https://registry.gitlab.com/v2/gitlab-org/cli/tags/list: release-image tags and digest.
15. https://docs.renovatebot.com/modules/manager/gitlabci/: what bots can and cannot bump.

## Revision log

2026-12-11. Inputs: [refute-facts.md](ci-gitlab-components/refute-facts.md) and [refute-checks.md](ci-gitlab-components/refute-checks.md). Every new or changed verification was re-run on red and green fixtures (git repos plus the revised `gl-spec-lint.py`, PyYAML 6.0.4), and the linter was diffed against its previous version over 211 dive and exemplar YAML files. No rule ID was renumbered or retired.

Fact lens:
- **GL-CAT-14, quote on the wrong page: accepted.** The "No pipelines or notifications trigger" quote now cites `ci/yaml/#includeremote`, with the `include:project` wording noted. The "Carefully review all changes" quote stays on the components page.
- **Dated facts, "at most 50 options": accepted.** The row adds `ci/yaml/#specinputsoptions` and reads "per input".
- **Dated facts, release-cli: accepted.** The row now cites the raw docs source (line 8, `remove_date: '2027-08-18'`), the v0.24.0 release page and its `Dockerfile` line 12 (`ARG GLAB_VERSION=1.58.0`). All three were fetched (HTTP 200) and the lines confirmed.
- **Could not verify, GL-CAT-06 "no `v` prefix": accepted as a demotion.** The MUST is now the anchored SemVer gate alone. "No `v` prefix" is a SHOULD sub-point, with Catalog acceptance of `v1.0.0` left to gl-lint-calibration.
- **Could not verify, Renovate `semver-partial`: accepted.** The dated-facts row marks it UNVERIFIED.
- **Could not verify, GL-CAT-10 protected-tag immutability by absence: no change.** The rule already rests on absence of an immutability claim, and the claim is owner decision 1.
- **Could not verify, GL-CAT-16 and tool versions: no change.** GL-CAT-16 is already CONSIDER and marked UNVERIFIED. The tool versions are a measurement record, not a rule.

Verification lens:
- **GL-COMP-03, red on a right single-template repo: accepted.** The verify uses `grep -nHE`. Re-run: the single valid template prints nothing (before: `1:spec:`), and a literal `test:` job prints `templates/lint.yml:4:test:`. The other `grep -n | grep -v` chains do not anchor on the file name, except GL-COMP-08, which also gained `-H`.
- **GL-COMP-08 versus GL-INPUT-06: accepted.** The contradiction was in GL-INPUT-06, not in the check. A lone `default(component.version)` is empty for SHA and branch pins. GL-INPUT-06 now prescribes `| default(component.version) | default(component.sha)`, the docs' own example (inputs page, re-fetched). GL-COMP-08 names that form as legal, and its verify skips `- echo` log lines. Re-run: it lists the lone-default image, the bare `component.version` image and a job key, and passes the chained form and an echo line.
- **GL-CAT-12, shorthand remote include missed: accepted.** The count adds `include: 'https://...'` and URL list items. Re-run: 4 remote against 1 integrity (red, before: 1 = 1 green); a right file gives 1 = 1; `- curl https://` is not counted.
- **GL-CAT-01, red on quoted or braced includes: accepted.** The verify pipes through `tr -d "\"'{}"` before counting, and the second grep allows `CI_PROJECT_PATH}`. Re-run: plain, quoted and braced includes give 3 = 3; a `@main` include gives 1 against 3 and is listed.
- **GL-COMP-01, `LICENSE.md` broken by 4 of 5 exemplars: accepted.** The MUST count is `README.md` plus `.gitlab-ci.yml` (2). A license file is a SHOULD, checked with `git ls-files 'LICENSE*'`.
- **GL-INPUT-05, linter checked only the slash: accepted.** The linter adds REGEXANCHOR, REGEXTYPE and REGEXDEFAULT (Python `re` approximates RE2, stated in the rule). Re-run: `regex: abc` with `default: zzz` is red; `^v[0-9]+$` with `default: v1` is green; `type: number` with `regex` is red.
- **GL-COMP-07, red on a block-style default: accepted, with a narrower check than proposed.** The refuter's exact-match test (`default == [{when: on_success}]`) would flag 22 inputs in the opentofu aggregates. Those inputs default to real rules lists or to `[{when: manual}]`, deliberately. The linter flags RULESDEFAULT only for an absent, empty or `null` default on an input used at `rules: $[[ inputs.<id> ]]`. The use-site regex is anchored at line start, because `extends: '.secret-detection-rules:$[[ ... ]]'` was a false match. The rule text allows an aggregate's real rules list. Re-run: the block and flow spellings pass; `default: []` and a missing default are red; the exemplars raise 0 RULESDEFAULT.
- **GL-CAT-11, only `main` and `master` caught: accepted.** The verify is now an allowlist: 40-hex, `$CI_COMMIT_SHA`, or full `x.y.z[-pre]`. Re-run: it lists `@develop`, `@~latest`, `@1`, `@1.2` and a ref with no `@`. It passes a SHA with a comment, a quoted braced `@1.2.3` and `@1.0.1-rc.1`.
- **Note, GL-COMP-02 global `variables:` in to-be-continuous: rejected as a change.** The GitLab docs ban global keywords, and the rule has one named exception (aggregate `stages:`). Exempting namespaced `variables:` would make the MUST rest on one library's habit. The hits on tbc repositories are correct findings.
- **Note, GL-CAT-04 count on a repo that publishes through an included template: accepted.** The rule is scoped to the component project, and the verify says to check the repository that owns the release job.
- **Note, GL-CAT-03 flow-style `trigger: {..., strategy: mirror}`: rejected as a change.** It is untested on a live repo and low risk, and the mismatch is red in the safe direction: it prompts a reading and never hides a missing strategy.
