---
title: A real GitLab Function run locally - syntax, contexts, outputs, injection, failure, testing
topic: GitLab Functions (formerly CI/CD Steps) authored and executed with step-runner, as of 2026-12
agent: gl-functions-run-local
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers func.yml authoring, the `${{ }}` contexts, outputs/exports, `script` injection, failure behavior, relative references,
  Moa type traps, schema lint, results-file leakage and a test recipe, all observed with step-runner 0.46.0 in docker.
  Not covered: gitlab-runner integration (not run), OCI publish/pull, Functions maturity/adoption (see gl-functions-status-adoption).
---

# A real GitLab Function run locally

Experiments ran `step-runner` v0.46.0 (image `registry.gitlab.com/gitlab-org/step-runner:v0`, created 2026-11-27; binary copied to
`~/.cache/research-lang/ci-tools/step-runner/step-runner`) inside throwaway `debian:stable-slim` containers. Clone of the repo is at
commit `5404b74` (2026-12-10, CHANGELOG top = v0.47.0). All fixtures and captured output live in
`.agents/research/ci-gitlab-functions/scratch/gl-functions-run-local/` (call it `$S`): `fn/` (functions), `exp/` (STEPS files), `out/`
(captured output and results), `bad/` (planted wrong schema fixtures), `sr.sh` / `ci.sh` (wrappers), `lint.py`, `test-recipe.sh`.

## Table of contents

1. Summary
2. Findings (1 status, 2 func.yml shape, 3 schema fields, 4 undeclared inputs, 5 contexts, 6 script injection, 7 outputs and exports, 8 env precedence, 9 failure, 10 relative refs, 11 Moa traps, 12 results file and masking, 13 lint, 14 test recipe)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Functions are status **Experiment**, "subject to breaking changes"; OCI loading arrived in Runner 18.9 ([functions docs](https://docs.gitlab.com/ci/functions/)). Pin the function by tag/digest.
- `func.yml` is two YAML documents (`spec:` then definition: `exec:` or `run:`) ([create docs](https://docs.gitlab.com/ci/functions/create/)).
- Input/output fields are exactly `type`, `default`, `sensitive`; `description`, `options`, `regex` are rejected by the schema (observed).
- Undeclared caller inputs are an ERROR in v0.46.0 (`function does not accept input with name "cuont"`), contradicting the spec doc "silently dropped" (conflict 21 settled).
- Job variables exist only in `${{ vars.* }}`; `${{ env.CI_COMMIT_SHA }}` fails with `attribute not found`, and `$CI_COMMIT_SHA` in a shell is empty (observed).
- `${{ }}` is textual substitution into a `script` body BEFORE the shell starts: `$(id)` and `"; touch x; "` in an input execute (observed, proof file created).
- Pass untrusted values via `env:` (and read `"$VAR"`) or via `exec: command:` argv; both stayed inert (observed).
- A failed step stops the run (rc=1); later steps do not run; no `after_script`-like hook exists in the step list.
- Exports (`${{ export_file }}`) accept string/number/boolean and reach later steps' env; step `env:` beats exports inside that step.
- Identifiers (step, input, output, env names) match `^[a-zA-Z_][a-zA-Z0-9_]*$`; hyphens fail lint and runtime.
- Moa never coerces: `1 == "1"` is false, `"n=" + 1` is an error; use `str()`.
- `--write-steps-results` writes secrets (job token echoed in inputs, outputs, env) and `sensitive: true` did not stop it; treat the file as a secret.
- The GitLab CI JSON schema (check-jsonschema 0.40.0 `vendor.gitlab-ci`) knows `run:` with `func:`/`step:`/`script:` steps but does NOT reject `script` + `run` in one job.
- Test a function with `step-runner run ./dir --inputs k=v --step-results-file F` plus an assertion on `subStepResults[0].outputs`.

## Findings

### 1. Name, maturity, requirements (fetched 2026-12-11)

[Functions docs](https://docs.gitlab.com/ci/functions/): status "Experiment"; "experimental feature in active development and is subject to breaking changes"; `run` takes a list of steps run one at a time; each step has a `name`, either `func` or `script`, optional `inputs`/`env`; "You cannot use `before_script`, `after_script`, or `script` in a job when you run functions." Step names: alphanumeric and underscore, not starting with a digit. Loading from OCI: GitLab Runner 18.9. "To use functions, you might have to install a step runner on the runner executor." Latest versions: step-runner `v0` image created 2026-11-27 reports `step-runner version 0.46.0`; CHANGELOG in the clone lists v0.47.0 (OCI auth via `DOCKER_AUTH_CONFIG`) ([CHANGELOG](https://gitlab.com/gitlab-org/step-runner/-/blob/main/CHANGELOG.md)). Exact runner/flag question: gl-functions-status-adoption.

### 2. func.yml shape

[Create docs](https://docs.gitlab.com/ci/functions/create/): two documents split by `---`; `exec.command` "passed directly to the OS without a shell" and must be an array; `work_dir` only valid for `exec`; `run:` fails if any step fails and later steps do not run.

Observed working function (`$S/fn/typed/func.yml`): typed inputs `string`, `number` default 2, `boolean`, `struct` default `{}`, `array` default `[]`, one output, env-mapped inputs. Run:

```
$ ./sr.sh run ./fn/typed --inputs name=bob --inputs count=3 --step-results-file out/r1.json
Running step name=step
# out/r1.json subStepResults[0].outputs.summary = "bob x3 flag=false cfg={} tags=[]"
```

Correct vs incorrect reference to a local function:

```
$ step-runner run fn/typed        -> Error: ... compiling reference: expecting url@rev. got "fn/typed"
$ step-runner run ./fn/typed      -> runs
```

A bare path is parsed as a git `url@rev`; local references need the `./` or `/` prefix ([func_ref spec: short reference order, from clone](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/func_ref/README.md)). `--inputs k=v` values are YAML-parsed (a value containing `"` raised `yaml: ... found unexpected end of stream`); `--inputs count=3` arrives as number 3. CLI `--inputs` cannot express struct/array without YAML flow syntax; use `ci` + `STEPS` or a `run:` caller.

### 3. Which spec fields exist (conflict 21, part 1)

Schema [spec.json](https://gitlab.com/gitlab-org/step-runner/-/blob/main/schema/v1/spec.json): `input` has `additionalProperties: false` with `type` (required; `string|number|boolean|struct|array`), `default`, `sensitive`. Planted fixtures in `$S/bad/`, validated with `python3 -m check_jsonschema --schemafile spec.json`:

```
spec_desc.json   : Additional properties are not allowed ('description' was unexpected)
spec_opts.json   : Additional properties are not allowed ('options', 'regex' were unexpected)
spec_hyphen.json : 'my-input' does not match any of the regexes: '^[a-zA-Z_][a-zA-Z0-9_]*$'
spec_notype.json : 'type' is a required property
spec_ok.json     : ok
```

(`$S/out/lint_bad.txt`). Defaults are not expanded: HOWTO lists expression locations as "Input values (but not defaults)" ([HOWTO](https://gitlab.com/gitlab-org/step-runner/-/blob/main/HOWTO.md), old-syntax doc; defaults-expansion UNVERIFIED by test). Document inputs in a README; the schema has no place for them.

### 4. Misspelt / undeclared inputs (conflict 21, part 2)

[inputs-outputs.md](https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/inputs-outputs.md) says "Caller-provided inputs not in the spec are silently dropped." Code and observation disagree: [`buildInputVars`](https://gitlab.com/gitlab-org/step-runner/-/blob/main/pkg/runner/function/step.go) returns `function does not accept input with name %q`. Observed in all three call paths:

```
step-runner run ./fn/typed --inputs name=bob --inputs cuont=3
  Error: step "step": failed to load: function does not accept input with name "cuont"
ci with STEPS  func: ./fn/typed, inputs {name: bob, cuont: 5}
  Error: failed to run steps: step "t": failed to load: function does not accept input with name "cuont"
function-to-function (fn/caller_typo)   same error
```

Missing required input: `input "name" required, but not defined`. Verdict: error, not silent drop; the spec doc is stale. Caveat: caller VALUE types are not checked: `count: "5"` (string) into a `number` input ran, with the env receiving `5` (`out/e2_type.results.json`). Only defaults are type-checked (compile error). Do not rely on step-runner to reject a wrong-typed caller value.

### 5. Contexts: `env` vs `vars` (experiment 3)

Docs: `env` "does not include CI/CD job variables"; `vars` holds job variables; "CI/CD job variables are not available as environment variables" ([functions docs](https://docs.gitlab.com/ci/functions/)). Observed with `CI_COMMIT_SHA=abc123` and `MYVAR=plain` exported into the container, `ci` mode:

```
script: echo "env-ctx-job-var:  ${{ env.CI_COMMIT_SHA }}"
  Error: ... expand input "script": [31:45] evaluating expression failed at ".CI_COMMIT_SHA": attribute not found
script: vars-ctx: ${{ vars.CI_COMMIT_SHA }} / shell-var: [$CI_COMMIT_SHA] / myvar-shell: [$MYVAR]
  vars-ctx: abc123
  shell-var: []
  myvar-shell: []
```

`step-runner ci` collects only `CI_`, `GITLAB_`, `DOCKER_` prefixes as job variables and passes an OS allowlist (`HOME HTTPS_PROXY HTTP_PROXY LANG LC_ALL LC_CTYPE LOGNAME NO_PROXY PATH SHELL TERM TMPDIR TZ USER` plus lowercase proxy names) ([ci-integration.md](https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/ci-integration.md)). A non-prefixed variable such as `MYVAR` is unreachable in `ci` mode (`vars.MYVAR` also absent). With gitlab-runner the gRPC path supplies all job variables (UNVERIFIED, runner not run). Unknown names are hard errors: `${{ vars.NOPE }}` -> `attribute not found`. `job` is a deprecated alias of `vars`; `step_dir` of `func_dir` ([expression-evaluation.md](https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/expression-evaluation.md)).

### 6. Injection into `script` steps (experiment 4)

The `script` step text is run through `${{ }}` expansion first, then given to `bash -c` ([script builtin](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/script.md); observed). Functions `inj_script`, `inj_exec`, `inj_env` in `$S/fn/` take `msg` and greet with it.

```yaml
# WRONG: input text becomes shell source
run:
  - name: greet
    script: |
      echo "hello ${{ inputs.msg }}"
# RIGHT 1: via env, shell reads a variable
run:
  - name: greet
    env: { MSG: "${{ inputs.msg }}" }
    script: |
      echo "hello $MSG"
# RIGHT 2: argv, no shell
exec:
  command: ["echo", "hello", "${{ inputs.msg }}"]
```

Observed (payload 1 `$(id -un > /w/out/PWNED_cmdsub)`, payload 2 `"; touch /w/out/PWNED_quote; echo "`):

```
inj_script payload1: stderr "id: cannot find name for user ID 1000"; output "hello "; file PWNED_cmdsub created containing "1000"
inj_exec   payload1: hello $(id -un > /w/out/PWNED_cmdsub)      (inert)
inj_env    payload1: hello $(id -un > /w/out/PWNED_cmdsub)      (inert)
inj_script payload2: "hello " and PWNED_quote created
inj_exec / inj_env payload2: payload printed verbatim, no file
```

Same via a job variable: `script: echo "msg: ${{ vars.CI_COMMIT_MESSAGE }}"` with `CI_COMMIT_MESSAGE='x"; touch /w/out/PWNED_vars; echo "'` printed `msg: x` and created `PWNED_vars`. Verdict: `${{ }}` DOES inject into `script`; every attacker-influenced value (`CI_COMMIT_MESSAGE`, `CI_COMMIT_BRANCH`, MR title, any input) must go through `env:` or `exec` argv. One more `exec` trap: `exec: command: [bash, -c, "... ${{ x }} ..."]` is the same hole.

### 7. Outputs, exports, delegate (experiment 5)

Docs: write JSON lines `{"name","value"}` to `${{ output_file }}` / `${{ export_file }}`; exports only string/number/boolean ([create docs](https://docs.gitlab.com/ci/functions/create/)). Spec: undeclared output is an error, missing output without default is an error, `value: null` is an error ([inputs-outputs.md](https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/inputs-outputs.md)). Observed with `fn/prod` (outputs `result`, `count`; exports `EXPORTED`, `NUMEXP`) and `fn/wrap` (`outputs: delegate` + `delegate: inner`), `exp/e5.yml`:

```
shell EXPORTED=[step-env-wins] NUMEXP=[42]          # step env: beats export; number export becomes "42"
ctx env.EXPORTED=from-prod env.NUMEXP=42            # ${{ env.* }} in the script body is expanded BEFORE the step's env: applies
p.result=r3 p.count=3 w.result=r7                   # steps.<name>.outputs.<out>; delegate forwards inner outputs
type-trap: true false                               # count==3 true, count=="3" false (number output stays a number)
no step env: EXPORTED=[from-prod]                   # export visible to later steps as env var
```

A `script` step has no spec, hence no outputs (only exports); to return an output use an `exec` function. Hand-built JSON via `echo` breaks on quotes: passing a struct with `"` into the printf line gave `failed to unmarshal JSON ... invalid character 'x'` (`exp/e2_type2.yml`). Build output JSON with `jq -n --arg`, or only echo values you control.

### 8. Env precedence

[environment-scoping.md](https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/environment-scoping.md): innermost wins: step `env:` > caller `env:` > run env > global env > OS env; exports are mutations on the global node; expansion is "single-pass" (a value `${{ env.C }}` where C is `${{ env.D }}` yields the literal). Observed in section 7 consistent. `step-runner run` (not `ci`) passes the whole container env (`HOSTNAME` appeared in results); only `ci` filters.

### 9. Failing middle step (experiment 6)

`exp/e6.yml` (one, boom `exit 3`, three):

```
Running step name=one / one
Running step name=boom / about to fail
Error: failed to run steps: step "boom": exec: exit status 3     (process rc=1; step "three" never ran)
```

No `always`/`finally`/`after_script` construct exists in the schema's step forms (`name`, `env`, `inputs`, `func|step`, `script`, `exec`, `run`); the docs forbid `after_script` in a `run` job. Caveat: put cleanup in the function itself with a shell `trap`, or in a `after_script`-capable separate job; do not rely on later steps. Temp-file cleanup by step-runner after failure: job-lifecycle spec says resources are released ([job-lifecycle.md](https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/job-lifecycle.md)); not observed by test.

### 10. Relative `./` references (experiment 7)

`exp/e7.yml` from the job: `func: ./fn/rel_inner` works (relative to `CI_PROJECT_DIR`/cwd). From inside function `fn/relcaller`, `func: ../rel_inner` works but `func: ./exp7/sub` resolved to `fn/relcaller/exp7/sub/func.yml` and failed: `loading function: open fn/relcaller/exp7/sub/func.yml: no such file or directory`. Rule: inside a function, `./` and `../` are relative to THAT function's directory, never the project root. In a local run `${{ func_dir }}` is itself relative (`fn/rel_inner`); an `exec` with a different `work_dir` plus a relative `func_dir` path would break (UNVERIFIED; in the runner OCI functions get absolute dirs, UNVERIFIED).

### 11. Moa traps (experiment 8)

[Moa docs](https://docs.gitlab.com/ci/functions/moa/) and observation (`exp/e8*.yml`):

```
${{ 1 == "1" }}            -> false
${{ "a" + "b" }}           -> ab
${{ "n=" + 1 }}            -> evaluating expression failed at "+": invalid kind: string + number unsupported
${{ "n=" + str(1) }}       -> n=1
${{ str(null) }}           -> <null>
${{ true && "x" }}         -> x          (&& and || return an operand)
${{ "" || "dflt" }}        -> dflt
${{ [1,2] == [1,2] }}      -> true
${{ 0.1 + 0.2 }}           -> 0.3
${{ 9007199254740993 }}    -> 9.0072e+15  (float64; big integers lose digits when stringified)
```

Single-quoted strings are raw: `${{ 'abc' }}` inside a script printed `abc`. A whole-string single expression keeps its native type; embedded in text it becomes a string ([expression-evaluation.md](https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/expression-evaluation.md)). Output of one expansion is capped at 8 MiB (`output too large`, CHANGELOG v0.46.0). Caution when writing a step's YAML: `script: echo "mix: ${{ "n=" + 1 }}"` on one line is a YAML parse error (`mapping values are not allowed`); use a block scalar `|`.

### 12. Results file, masking, sensitive (extra check)

`--write-steps-results` / `--step-results-file`: "This file may contain secrets" ([ci-integration.md](https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/ci-integration.md)). Observed with `CI_JOB_TOKEN=SEKRET-TOKEN-123` passed to an input marked `sensitive: true` and an output marked `sensitive: true` (`fn/sens`, `exp/e9.yml`):

```
log shows: SEKRET-TOKEN-123                         # printed unmasked by step-runner itself
grep -c SEKRET-TOKEN-123 out/e9.results.json  -> 1  # single-line JSON; token in inputs.token, outputs.echoed, env.T
```

So `sensitive: true` is not an observed redaction in the local CLI path. Log scrubbing exists in the gRPC path used by gitlab-runner: `WithMaskedPhrases` "values of CI variables marked masked=true" ([jobs.go](https://gitlab.com/gitlab-org/step-runner/-/blob/main/pkg/api/internal/jobs/jobs.go)); whether it also masks function-computed outputs/derived strings UNVERIFIED (gitlab-runner not run). Results file ships secrets only if the job passes `--write-steps-results` and saves it as an artifact: use `artifacts:access: developer` and `expire_in` ([HOWTO](https://gitlab.com/gitlab-org/step-runner/-/blob/main/HOWTO.md)).

### 13. Lint (planted fixtures kept in scratch)

Tool: check-jsonschema 0.40.0 (jsonschema 4.26.0, `~/.cache/research-lang/ci-tools/check-jsonschema`). `lint.py` splits each `fn/*/func.yml` into its two documents and validates against [spec.json](https://gitlab.com/gitlab-org/step-runner/-/blob/main/schema/v1/spec.json) and [step.json](https://gitlab.com/gitlab-org/step-runner/-/blob/main/schema/v1/step.json) (10 functions: all OK, `out/lint.txt`). Wrong definitions (`bad/def_*.json`): hyphenated step name `my-step` fails the pattern; `func` + `step` together fails `oneOf`; `script` + `inputs` fails `additionalProperties`. Runtime agrees: `Error: compiling STEPS: step[0]: field name "my-step": invalid identifier`.

Calling file with `python3 -m check_jsonschema --builtin-schema vendor.gitlab-ci`:

```
gitlab-ci.run.yml     (run: with func: + script:)        -> ok
gitlab-ci.badstep.yml (run step key "fnuc")              -> Additional properties are not allowed ('fnuc' was unexpected)
gitlab-ci.both.yml    (script: AND run: in one job)      -> ok   (NOT caught, though the schema text says "not both")
```

The vendored GitLab CI schema defines `run` as an array of `step` objects with `func`, `step`, `inputs`, `env`, `script` (and `name`); it has no `exec` or nested `run` forms, which step-runner accepts ([schema read from check_jsonschema builtin `gitlab-ci.json`](https://github.com/python-jsonschema/check-jsonschema)). The `script`+`run` exclusivity is enforced only by GitLab at pipeline creation (docs line above), so add a grep check.

### 14. Testing recipe (runnable)

`$S/test-recipe.sh` ran green in `python:3.13-slim` with the binary mounted:

```
step-runner run ./fn/typed --inputs name=bob --inputs count=3 --step-results-file "$RES"
python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); assert r["status"]=="success"; assert r["subStepResults"][0]["outputs"]["summary"]=="bob x3 flag=false cfg={} tags=[]"' "$RES"
! step-runner run ./fn/typed --inputs name=bob --inputs cuont=3          # typo must fail
```

Shape of results JSON: top-level `status`, `subStepResults[i].{inputs,outputs,env,status,execResult}`. Use `ci` + `STEPS` (needs `CI_PROJECT_DIR`, only `CI_/GITLAB_/DOCKER_` variables become `vars`) to test `vars` handling. Delete the results file after the assertion.

## Normative guidance candidates

1. **Rule:** Author `func.yml` as exactly two documents: `spec:` (`inputs`, `outputs`) then one definition (`exec:` or `run:`). Rationale: the format of [create docs](https://docs.gitlab.com/ci/functions/create/). Verify: `git ls-files -z '*func.yml' '*step.yml' | xargs -0 -r grep -c '^---$'` shows 1 per file; use `func.yml`, not `step.yml`.
2. **Rule:** Give every input and output an explicit `type` from `string|number|boolean|struct|array`, and only the keys `type`, `default`, `sensitive`. Rationale: schema `additionalProperties:false` (observed). Verify: validate both documents with `python3 -m check_jsonschema --schemafile <step-runner>/schema/v1/spec.json`; grep `git ls-files -z '*func.yml' | xargs -0 -r grep -nE '^\s+(description|options|regex):'` must be empty; document inputs in README.
3. **Rule:** Name steps, inputs, outputs and env keys with `^[a-zA-Z_][a-zA-Z0-9_]*$` (underscores, no hyphens). Rationale: schema and runtime reject hyphens. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE '^\s*- name: [A-Za-z0-9_]*-[A-Za-z0-9_-]*'` for steps; schema lint for the rest.
4. **Rule:** Reference job variables only as `${{ vars.NAME }}`; never `${{ env.CI_* }}` or `$CI_*` for job variables inside a function. Rationale: `env` omits job variables (`attribute not found`, empty shell var). Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE '\$\{\{\s*env\.(CI|GITLAB)_'` is empty; a local `ci` run with `CI_COMMIT_SHA` set prints the value.
5. **Rule:** Never place `${{ inputs.* }}` or `${{ vars.* }}` inside a `script:` body or a `bash -c` string; pass the value through `env:` and read `"$VAR"`, or use `exec: command:` argv. Rationale: observed command execution (`PWNED_cmdsub`, `PWNED_quote`, `PWNED_vars`). Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -nE '(script:|bash|sh|-c).*\$\{\{\s*(inputs|vars|steps)\.'` and a manual read of multi-line `script: |` blocks for `${{` lines; planted payload test in the recipe.
6. **Rule:** Treat `exec` as no-shell argv; if `command` starts with `bash -c`/`sh -c`, apply rule 5. Rationale: docs say the command "is passed directly to the OS without a shell"; a shell first element reintroduces one. Verify: `grep -nE 'command:\s*\[?\s*"?(ba)?sh"?,?\s*"?-c'`.
7. **Rule:** Pass every call input by its declared name and test each call once; do not depend on the type check. Rationale: undeclared inputs error (v0.46.0, `step.go`), but a string into a `number` input ran unchecked. Verify: the recipe's negative test; plus a `step-runner run` smoke with each caller's inputs.
8. **Rule:** Write outputs and exports as JSON lines with proper quoting (`jq -n --arg`), declare every output in `spec.outputs`, and export only scalars. Rationale: undeclared/missing/null output is an error; `echo` JSON breaks on quotes; array/struct export errors. Verify: `grep -nE 'export_file' ` lines show `jq`/`printf '%s'`; recipe asserts `outputs.<name>`.
9. **Rule:** Do not rely on a later step to clean up after a failing step; put cleanup in the failing step (shell `trap`) or in the function that owns the resource. Rationale: first failure aborts the run (rc=1, `three` never ran); there is no `always`. Verify: read each function that creates a temp resource or logs in for a `trap`; the recipe's failure fixture (`exp/e6.yml`).
10. **Rule:** Inside a function, resolve siblings with `../name` or `${{ func_dir }}`-relative paths, never `./path-from-project-root`. Rationale: `./` is relative to the calling function's directory (`exp7` failure). Verify: `git ls-files -z '*func.yml' | xargs -0 -r grep -nE 'func:\s*\./'` needs a manual look; local run of the top function.
11. **Rule:** Convert with `str()`/`num()` before concatenation or comparison; compare with matching types; use `||` for defaults. Rationale: Moa never coerces (`1 == "1"` false, `"n=" + 1` error). Verify: `grep -nE '\$\{\{[^}]*(\+|==)[^}]*\}\}'` and check each operand type.
12. **Rule:** Never upload `step-results.json` without `artifacts:access: developer` and `expire_in`, and do not enable `--write-steps-results` on jobs that handle tokens. Rationale: the file contained the job token in inputs, outputs and env. Verify: `git ls-files -z '.gitlab-ci.yml' '*.yml' | xargs -0 -r grep -nE 'write-steps-results'` then check the same job for `access:` and `expire_in:`.
13. **Rule:** Do not rely on `sensitive: true` for redaction; keep secrets out of outputs and of echoed log lines. Rationale: unmasked in CLI log and results. Verify: grep for `sensitive: true` outputs; read logs of a local run with a dummy secret.
14. **Rule:** Lint the calling `.gitlab-ci.yml` with `check-jsonschema --builtin-schema vendor.gitlab-ci` and separately forbid `script`/`before_script`/`after_script` in any job with `run:`. Rationale: the schema validates step shape but not the exclusivity. Verify: the lint exit code; read each `run:` job for sibling `script` keys.
15. **Rule:** State "Experiment" status and pin the function reference (tag or digest) in READMEs; do not claim stability. Rationale: docs mark breaking changes possible. Verify: `grep -n 'Experiment' README.md`; consumer reference contains `:` tag, not a floating one.
16. **Rule:** Ship a test: `step-runner run ./<dir> --inputs ... --step-results-file F` plus a JSON assertion and a typo negative test. Rationale: docs give no testing guidance; the recipe above is verified. Verify: a `test` script or CI job calls `step-runner run` and asserts `subStepResults[0].outputs`.

## AI-agent angle

| What the model gets wrong | Mechanical check |
|---|---|
| Writes `step:` / `step.yml` / `${{ step_dir }}` / `${{ job.X }}` (pre-rename), or invents `uses:` (GitHub) | `grep -nE '\bstep:|step\.yml|step_dir|\$\{\{\s*job\.'` ; prefer `func:`, `func.yml`, `func_dir`, `vars` |
| Reads job variables via `${{ env.CI_COMMIT_SHA }}` or `$CI_COMMIT_SHA` | rule 4 grep; local `ci` run |
| Interpolates inputs straight into `script:` (GitHub `${{ }}` habit, but here it is textual) | rule 5 grep, planted-payload run |
| Adds `description:`, `options:`, `regex:` to function inputs (component `spec:inputs` habit) | schema lint; `grep -nE '^\s+(description|options|regex):'` in func.yml |
| Uses hyphenated names (`build-image`) | rule 3 grep |
| Assumes undeclared inputs are dropped or that callers are type-checked | recipe negative test; step-level typed inputs |
| Writes `script:` + `run:` in one job, or `before_script` with `run:` | rule 14 read |
| Concatenates `"n=" + 1`, or compares `1 == "1"` | rule 11 grep |
| Expects a bare `fn/x` path or `./` from inside a function to work from the project root | local run |
| Believes `sensitive: true` and the results file are safe | rule 12/13 |
| Assumes later steps run after a failure | `exp/e6.yml` failure fixture |

## Contested / evolving

- Spec doc vs code on undeclared inputs: doc says "silently dropped", v0.46.0 errors. Trend: code wins; a later release could change either; the recipe's negative test pins today's behavior (as of 2026-12).
- `ci` command is "a temporary workaround... will be removed" once Runner sends steps over gRPC ([ci-integration.md](https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/ci-integration.md)). Do not build durable tooling on `STEPS`; the `run:` keyword in `.gitlab-ci.yml` is the intended path.
- Naming drift continues: the repo still holds `step.yml`, `step_dir`, `job` alias, and `gl-c-script` (last commit 2025-01-30) still uses `step.yml`/`${{step_dir}}` and passes `${{inputs.script}}` to a shell script (so it is not injection-safe by construction, depends on `run_script.sh`).
- Masking and `sensitive` semantics (runner path vs local CLI) are unsettled; GitLab's docs do not state them.
- Moa evolves independently (new `limits` package in 0.46.0); re-run the type-trap fixtures on each upgrade.

## Sources

| URL | What | Date/era | Why |
|---|---|---|---|
| https://docs.gitlab.com/ci/functions/ | Functions overview: status, `run`, contexts | fetched 2026-12-11 | primary: maturity, `vars` vs `env` |
| https://docs.gitlab.com/ci/functions/create/ | Authoring: spec, outputs, exports, delegate | 2026-12-11 | primary: func.yml shape |
| https://docs.gitlab.com/ci/functions/moa/ | Moa expression rules | 2026-12-11 | primary: type traps |
| https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/ci-integration.md | `ci` command, env allowlist, results warning | main, 2026-12 | primary |
| https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/inputs-outputs.md | input/output resolution rules | main, 2026-12 | primary; contradicted by code |
| https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/expression-evaluation.md | contexts table, sensitive propagation | main, 2026-12 | primary |
| https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/environment-scoping.md | env precedence, single-pass expansion | main, 2026-12 | primary |
| https://gitlab.com/gitlab-org/step-runner/-/raw/main/docs/spec/schema-validation.md | identifier pattern | main, 2026-12 | primary |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/schema/v1/spec.json | JSON schema for spec | main, 2026-12 | primary: allowed fields |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/schema/v1/step.json | JSON schema for definitions | main, 2026-12 | primary: step forms |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/pkg/runner/function/step.go | `buildInputVars` source | commit 5404b74, 2026-12-10 | primary: undeclared-input error |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/pkg/api/internal/jobs/jobs.go | `WithMaskedPhrases` | 2026-12-10 | primary: masking exists in gRPC path |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/builtins/script.md | script builtin (`shell -c`) | 2026-12-10 | primary: why injection works |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/CHANGELOG.md | v0.46.0 / v0.47.0 notes | 2026-11-27 / unreleased | primary: version, limits |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/HOWTO.md | `STEPS`, `--write-steps-results`, artifact advice | old-syntax doc | partly stale (uses `steps:`/`step:`) |
| https://gitlab.com/gitlab-org/step-runner/-/blob/main/docs/spec/job-lifecycle.md | cleanup sequence | 2026-12-10 | cleanup claim, not tested |
| registry.gitlab.com/gitlab-org/step-runner:v0 | the binary run in these experiments (0.46.0) | created 2026-11-27 | primary: evidence |
| https://github.com/python-jsonschema/check-jsonschema | check-jsonschema 0.40.0 with `vendor.gitlab-ci` | 2026 | lint tool and GitLab CI schema |
