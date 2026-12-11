# gitlab-ci-quality

Standards for writing and reviewing GitLab CI/CD pipelines, components and
Functions: the gate, twenty-two merge-blocking non-negotiables, and eleven depth
files routed to by task.

```sh
grim add ghcr.io/ocx-sh/lore/gitlab-ci-quality
```

The index is short and always present when it loads. A depth file is read only
when the work calls for it. The depth files, checks scripts, templates and dated
facts ship in the `gitlab-ci-quality-reference` skill, which the rule requires
and grim installs with it.

## What loads where, and what it costs

The rule loads by file path. Ten globs bind it, in three groups:

- Pipeline files: `.gitlab-ci.yml` and `.yaml`, and `.gitlab/ci/**/*.yml` and
  `*.yaml`.
- Component templates: `templates/*.yml` and `templates/*/template.yml` at the repository root, plus this skill's own `templates/*.yml`.
- Functions and agents: `func.yml`, `step.yml` and `.gitlab/duo/agent-config.yml`.

The cost is stated, not hidden:

- The index is about 18 KB (`wc -c rules/gitlab-ci-quality.md`). It loads in full
  on every match.
- A `.gitlab-ci.yml` edit also loads `shell-quality` and `telemetry-quality`.
- `templates/*.yml` binds only at the repository root, where a Catalog component
  must live, so a Helm chart or a docs template deeper in the tree does not load
  the rule.
- A file that a `.gitlab-ci.yml` includes from outside `.gitlab/ci/` does not
  match. Load the rule by hand for it. The gate's file lists do follow
  `include: local:` and read `.gitlab/ci/` in any letter case.

## The gate

Nine steps, run after a change to a pipeline file, an included CI file, a
component template or a `func.yml`:

1. `yamllint` for duplicate keys, YAML 1.1 octal and truthy values.
2. `check-jsonschema` against the vendored GitLab schema, on pipeline files only.
3. `gitlab-ci-local --preview` (through `--file` when the CI config path is not the root file), skipped when any job uses `run:`; a fetch failure or a known tool misfire (`tags: []` from a component, a `key: null` unset, a `number` input with a null default) prints `did not run:`.
4. `gitlab-ci-local --validate-dependency-chain` on its own.
5. `gl_lint.py spec`: `spec:inputs` headers.
6. `gl_lint.py vars`: values YAML 1.1 rewrites, and mapping-shaped script items.
7. `gljobs.awk`: `only`/`except`, trigger, deploy, timeout and retry blocks, on the source files and again on the merged preview (7b), which sees a retry in a hidden job. 7c `workflow_rules.awk` reads the `workflow:rules` block and rule-less jobs of every pipeline file; 7d `include_ref.awk` and `gl_lint.py trig` read `include:project` refs and multi-project triggers.
8. `func_script_inject.awk` and `func_exec_inject.awk`: no `${{ }}` in a script body or a `-c` command, in function files too; then `func_yml.sh` (8b) for the two-document `func.yml` and `step.yml` shape.
9. `server_lint.sh`: the CI Lint API, static and dry run.

Judge a step by its printed lines: `xargs` turns a child's exit 1 into 123. A step
that cannot run prints `did not run:` or `SKIP`, and the server layer exits 3 when
it skipped. Exit 3 is the token decision. Step 9 needs a Developer project access token
with `read_api`. You choose one of two options, and the set imposes neither:

- Provision the token, and the server layer runs. It catches what no offline tool
  does: `only` mixed with `rules`, `trigger` with `script`, an undeclared consumer
  input and `needs` on a rule-removed job.
- Accept the skip. The layer prints `SKIP gitlab-ci-lint: no GL_LINT_TOKEN`, the gate
  prints `NOT RUN (needs a GitLab token):` with those classes, and a job tolerates
  exit 3 only through `allow_failure: exit_codes: 3`, never `allow_failure: true`.

The report lists each step under `ran:` or `did not run:` and names what a green
run does not cover.

## What is in it

Eleven depth files, each a table of rows with an ID, a rationale, a runnable
verification and a severity:

| File | Covers |
|---|---|
| `rules-and-workflow.md` | `rules:`, `workflow:rules`, `changes`, manual jobs, merge gating |
| `includes-and-reuse.md` | `include`, `extends`, `!reference`, anchors, YAML 1.1 values |
| `run-control.md` | `needs`, `trigger:`, deploy jobs, `retry`, `timeout`, tag releases |
| `inputs.md` | `spec:inputs`, types, defaults, `posix_escape`, `regex` |
| `components.md` | Component templates, jobs, images, breaking changes |
| `catalog-release.md` | Self-test, release job and tag of a component project |
| `consuming-components.md` | Pinning, mirroring and updating includes |
| `tokens-and-secrets.md` | `CI_JOB_TOKEN`, `id_tokens`, OIDC, secrets, forks, Duo config |
| `supply-chain.md` | Images, runners, downloads, cache keys |
| `functions.md` | GitLab Functions behind the Experiment gate |
| `lint-and-local.md` | The lint gate, gitlab-ci-local, CI Lint, glab |

It also carries a 52-row facts file with a refresh interval per fact, the checks
scripts with fixtures, and the templates the rows cite.

## What it does not cover

- gitlab.com 19.7. The measured stack is CE 19.6.3 (as of 2026-12, `GL-F48`).
- Premium and Ultimate features, and runners other than docker on Linux.
- Shell inside `script:`. That is `shell-quality`.
- GitLab Functions are an Experiment as of 2026-12 (`GL-F37`). The rows apply
  only where `run:` or `func.yml` exist, or where the user asked for Functions.

## Siblings

- `gitlab-ci-quality-reference` installs with it.
- `github-actions-quality` is the same concerns on GitHub Actions.
- `ci-review`, `ci-diagnose`, `gitlab-component-author` and `gitlab-function-author`
  cite these row IDs and never restate them. Bundled as `ci-essentials`.
