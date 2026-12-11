# github-actions-quality

Standards for writing and reviewing GitHub Actions workflows and actions: the
gate, twenty-one merge-blocking non-negotiables, and twelve depth files routed
to by task.

```sh
grim add ghcr.io/ocx-sh/lore/github-actions-quality
```

The index is short and always present when it loads. A depth file is read only
when the work calls for it. The depth files, checks scripts, templates and
dated facts ship in the `github-actions-quality-reference` skill, which the rule
requires and grim installs with it.

## What loads where, and what it costs

The rule loads by file path. Twelve globs bind it, in three groups:

- Workflow files: `.github/workflows/*.yml`, `*.yaml`, `*.md` (the source of a
  gh-aw agentic workflow) and `actions.lock`, the workflow lockfile.
- Action and updater files: `action.yml` and `action.yaml` anywhere, and
  `.github/dependabot.yml` and `.yaml`.
- Gate config: `.github/actionlint.yaml` and `.yml`, `zizmor.yml` and `.yaml`.
  These are the files where a gate gets silenced, so editing them loads the rule.

The cost is stated, not hidden:

- The index is about 20.8 KB (`wc -c rules/github-actions-quality.md`). It loads
  in full on every match, and no depth file loads until the work needs it.
- A workflow file edit now loads four rules: `shell-quality`,
  `telemetry-quality`, `dotnet-build` and this one. The set accepts that
  overlap, because each rule owns a different failure: the shell in `run:`, trace
  context, the .NET build steps, and the workflow itself.
- A `.md` glob under `.github/workflows/` (any depth) loads the rule for any
  Markdown file placed there, a `README.md` included. The set accepts that for
  gh-aw sources and their `shared/` imports.

## The gate

Ten steps, run after a change to a workflow, an action, Dependabot config or
gate config:

1. `shellcheck` present, or the gate prints `did not run: shellcheck`: actionlint
   skips every `run:` body without it.
2. `actionlint`, pinned to the version in the facts file, with a staleness shim in
   `.github/actionlint.yaml`.
3. `zizmor` in the pedantic persona at `--min-severity=low`, online, with a token
   (taken from `gh auth token` when the shell is logged in), with the template
   config passed by `--config` when the tree has none.
4. A scan of zizmor's stderr for a `fatal` line or a degradation `WARN` (offline
   mode, failed to validate, failed to parse input, no commit matching, a request error in the impostor audit): a
   degraded run is not a green one. Other `WARN` lines (the lockfile and YAML
   anchor notes) print as notes. A missing token prints `did not run:` and the
   later steps still run.
5. `check-jsonschema` over each `action.yml` against a vendored SchemaStore schema,
   or its builtin copy when none is vendored.
6. A grep for retired workflow commands and a retired Node runtime.
7. Every job holds its own `permissions:` block. A missing block blocks when the
   root grant is absent or wide, and warns under `{}` or a read root.
8. No event text inside an agent step.
9. On a tree with a workflow lockfile, `gh actions-lock --verify`: a workflow the
   lockfile omits reads as pinned otherwise.
10. Comment-triggered files that never call the permission API, read by hand.

Tool versions live in the facts file by ID (`GHA-F01` actionlint, `GHA-F04` zizmor,
`GHA-F10` check-jsonschema), each with a 30-day refresh. Pedantic is chosen
because the regular persona missed a root `permissions: write-all`, and the
auditor persona is too noisy to block, so it runs only as a non-blocking pass. Online mode is required because the pin audits need the
network: with no token zizmor prints one warning and exits with the normal findings
code, so the gate asserts a token first. The report lists each step under `ran:`
or `did not run:` and names what a green run does not cover.

## What is in it

Twelve depth files, each a table of rows with an ID, a rationale, a runnable
verification and a severity:

| File | Covers |
|---|---|
| `untrusted-input.md` | Trust classes of a `${{ }}` value, `env:` indirection, env-file writes |
| `triggers.md` | `pull_request_target`, `workflow_run`, comment handlers, `schedule` |
| `tokens-and-oidc.md` | `permissions:`, secrets, environments, OIDC trust |
| `supply-chain.md` | SHA pins, the lockfile tier, digests, updaters, compromise response |
| `cache-and-artifacts.md` | `cache-mode`, cache keys, artifact trust |
| `run-control.md` | The gate job, required checks, concurrency, timeouts, matrix |
| `expressions-and-yaml.md` | `if:` conditions, quoting, a keyword a linter rejects |
| `reusable-workflows.md` | `workflow_call` contracts, secrets, pins |
| `actions.md` | Composite, JavaScript and Docker actions |
| `releases.md` | Tag and dispatch releases, ancestry, bot-made tags, versioning |
| `agents-in-workflows.md` | AI agents in workflows, Copilot setup, gh-aw |
| `lint-stack.md` | The lint gate, its shim, config and schema layer |

It also carries a 47-row facts file with a refresh interval per fact, the checks
scripts with fixtures, and the templates the gate and the rows cite.

## What it does not cover

- GitHub Enterprise Server. Its keyword and runner floors differ and were not measured.
- Hosted-only behaviour, such as whether the `pull_request_target` default block is
  enforced (as of 2026-12, `GHA-F16`: announced, not observed).
- Shell inside `run:`. That is `shell-quality`.

## Siblings

- `github-actions-quality-reference` installs with it.
- `gitlab-ci-quality` is the same concerns on GitLab CI/CD.
- `ci-review`, `ci-diagnose` and `github-action-author` cite these row IDs and
  never restate them. Bundled as `ci-essentials`.
- The language sets' CI rows (`rust-cargo`, `gradle-build`, `go-modules`,
  `swift-package`, `nix-quality`, `python-quality`, `csharp-quality`) point here,
  and where the two differ, the row here governs.
