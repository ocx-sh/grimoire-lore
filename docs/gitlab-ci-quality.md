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

The rule loads by file path. Nine globs bind it, in three groups:

- Pipeline files: `.gitlab-ci.yml` and `.yaml`, and `.gitlab/ci/**/*.yml` and
  `*.yaml`.
- Component templates: `templates/*.yml` and `templates/*/template.yml`.
- Functions and agents: `func.yml`, `step.yml` and `.gitlab/duo/agent-config.yml`.

The cost is stated, not hidden:

- The index is about 15 KB (`wc -c rules/gitlab-ci-quality.md`). It loads in full
  on every match.
- A `.gitlab-ci.yml` edit also loads `shell-quality` and `telemetry-quality`.
- `templates/*.yml` matches any file of that name in any repository, so a
  non-GitLab file such as a workflow template loads the rule by accident. The set
  accepts that trade, because a Catalog component has no other stable path.
- A file that a `.gitlab-ci.yml` includes from outside `.gitlab/ci/` does not
  match. Load the rule by hand for it.

## The gate

Nine steps, run after a change to a pipeline file, an included CI file, a
component template or a `func.yml`:

1. `yamllint` for duplicate keys, YAML 1.1 octal and truthy values.
2. `check-jsonschema` against the vendored GitLab schema, on pipeline files only.
3. `gitlab-ci-local --preview`, skipped when any job uses `run:`.
4. `gitlab-ci-local --validate-dependency-chain` on its own.
5. `gl_lint.py spec`: `spec:inputs` headers.
6. `gl_lint.py vars`: values YAML 1.1 rewrites, and mapping-shaped script items.
7. `gljobs.awk`: trigger, deploy, timeout and retry blocks.
8. `func_script_inject.awk`: no `${{ }}` in a script body.
9. `server_lint.sh`: the CI Lint API, static and dry run.

The gate exits 0 when clean, 1 on a failure, and 3 when clean with a skipped
layer. Exit 3 is the token decision. Step 9 needs a Developer project access token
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

It also carries a 51-row facts file with a refresh interval per fact, the checks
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
