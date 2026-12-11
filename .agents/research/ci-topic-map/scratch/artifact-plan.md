---
title: CI artifact plan (research-lang phase 7)
topic: ci
date: 2026-12-11
inputs:
  - .claude/skills/research-lang/references/rule-distillation.md
  - .claude/skills/research-lang/references/validation.md
  - .agents/research/ci-audit/catalog-inventory.md
  - .agents/research/ci-topic-map.md
  - .agents/research/ci-gha-security.md
  - .agents/research/ci-gha-supply-chain.md
  - .agents/research/ci-gha-workflow.md
  - .agents/research/ci-gha-reuse.md
  - .agents/research/ci-gitlab-components.md
  - .agents/research/ci-gitlab-pipelines.md
  - .agents/research/ci-gitlab-security.md
  - .agents/research/ci-gitlab-functions.md
  - .agents/research/ci-testing.md
  - .agents/research/ci-cross-platform.md
  - .agents/research/ci-structure.md
  - .agents/research/ci-diagnose.md
precedent: .agents/research/telemetry-topic-map/scratch/artifact-plan.md
---

# CI artifact plan

One author agent per package (section 8) builds from this plan and the
consolidations its package lists. An author sees nothing else, so every name,
path, ID allocation, gate command and check contract below is binding. Where
this plan and a consolidation disagree, this plan wins; where the plan is
silent, the consolidation wins. Rule text, rationale and verification come
from the consolidation row with the same ID; this plan only places, trims and
amends rows.

Contents: [0 Decisions](#0-decisions-this-plan-takes) ·
[1 Artifacts](#1-artifacts-and-frontmatter) · [2 Rule indexes](#2-rule-indexes) ·
[3 Depth files](#3-depth-files) · [4 checks](#4-checks) ·
[5 Workflow skills](#5-workflow-skills) · [6 Sibling edits](#6-sibling-edits) ·
[7 Wiring](#7-wiring) · [8 Packages](#8-author-packages) ·
[9 Validation](#9-validation) · [10 Conventions](#10-conventions-every-author-follows)

## 0 Decisions this plan takes

1. **Artifact set as in the map, with four stated revisions.**
   - The GitHub depth file `releasing-units.md` becomes `releases.md`. Reason: ci-structure added GHA-FLOW-50..53, the release-trigger rows (tag push, bot-made tags, dispatch release, tag ruleset). They answer the same task, "cutting a release", as GHA-UNIT-16..22.
   - The GitLab reference adds `run-control.md`. Reason: wave 2 added 15 downstream and deploy-safety rows (GL-FLOW-21..33), and ci-diagnose added GL-FLOW-60. The map has no file for them, and `rules-and-workflow.md` would pass 30 rows.
   - The GitHub rule adds seven globs:
     - `**/.github/workflows/*.md`, because gh-aw sources live there (GHA-AGENT-13);
     - `**/.github/actionlint.yaml`, `**/.github/actionlint.yml`, `**/zizmor.yml` and `**/zizmor.yaml`, because those files are where the gate gets silenced (failure class 2 in ci-testing; GHA-GATE-03, -06, -07).

     The workflow and action globs from the map stay unchanged.
   - The GitLab rule adds two globs:
     - `**/.gitlab/ci/**/*.yaml`, the `.yaml` twin of the mapped `.yml` glob;
     - `**/.gitlab/duo/agent-config.yml`, which GL-SEC-50 governs and no other glob loads.
2. **Three IDs are not shipped.** All three are duplicates merged into a stronger row; see 3.3. That leaves 277 of 280 IDs shipped.
3. **Amendments applied in place, inside this set.** The consolidations proposed each of these "for the owner group". Every owner group is part of this set, so the authors apply them:
   - GHA-GATE-09 gets ci-structure (a) and (b).
   - GL-GATE-11 adds `GITLAB_CI`.
   - GHA-TOK-05 gets the tag-policy sentence.
   - GHA-FLOW-07 adds "Tags: see GHA-FLOW-51".
   - GHA-FLOW-01: the verification also requires the `contains(needs.*.result, …)` form to test `cancelled`.
   - GHA-FLOW-32: the shipped alert condition is `if: always() && github.event_name == 'schedule' && (contains(needs.*.result, 'failure') || contains(needs.*.result, 'cancelled'))`, which matches GHA-FLOW-60.
   - GL-GATE-09: the rationale says "measured on CE 19.6.3".
   - GL-FLOW-09 splits by severity: MUST for a blocking manual gate that a later release or deploy job depends on, SHOULD otherwise.
   - GL-FLOW-60 ships only its first sentence and its verification. The timeout clauses repeat or loosen GL-FLOW-32, which governs `retry:when` values.
4. **Severity calls the consolidations left open, decided here.** Each is listed again in the owner decisions (section 9.3):
   - GHA-PIN-01 is MUST for every job and every owner. There is no first-party exemption.
   - The SHA pin is the default; the lockfile tier is the GHA-PIN-03 alternative.
   - GL-SEC-19 stays SHOULD.
   - GL-CAT-10 ships as MUST.
   - GL-FUNC-08 keeps exact semver for same-org functions.
   - `gitlab-function-author` refuses rather than warns.
   - `ci-diagnose` proposes a retry and runs it only under a grant.
   - The GHA-AGENT-10 hidden-content precheck is not shipped as a script in 0.1.0.
   - GHA-FLOW-57 / GL-FLOW-52 ship as CONSIDER rows.
5. **Server-settings rows ship in depth files only.** GL-SEC-07, -10, -11, -14, -21, -23, -25, the settings half of GL-SEC-15, GHA-FLOW-03, GHA-FLOW-53 and the settings half of GL-FLOW-20 cannot be checked from files. Each index carries one pointer line to them. `ci-review` reads them with GET calls when a token is present, and otherwise lists them under `did not run:`.
6. **Python checks are stdlib only.** The consolidations' PyYAML helpers become one stdlib script, `gl_lint.py`. These helpers are `gl-spec-lint.py`, `glyaml`, `trig.py`, `tags.py`, the GL-CAT-06 `python3 -c` test and `varcheck.py`. The script carries a YAML-subset reader modelled on `skills/telemetry-dashboards-reference/checks/burn_lint.py`. When that reader meets a construct it does not support (an anchor, an alias or a merge key), it reports that file under `did not run` and exits 2. It never passes a file it did not read.
7. **The logo disc is `#2563EB`.** It is a neutral blue that names neither platform. It is distinct from nix `#5277C3`, python `#6366f1`, go `#00ADD8` and typescript `#06b6d4`. The glyph is lucide `workflow` (ISC licence), drawn white.
8. **IDs are never renumbered.** The GHA-FLOW-50..60 and GL-FLOW-50..54 and 60..61 blocks keep their numbers. The gaps are stated in each depth file's "Dates and Versions" section.

## 1 Artifacts and frontmatter

Ten published artifacts, ten docs pages, one glyph and one logo. All entries are version `0.1.0`.

| # | Artifact | Kind | Path |
|---|---|---|---|
| 1 | `github-actions-quality` | rule | `rules/github-actions-quality.md` |
| 2 | `github-actions-quality-reference` | support skill | `skills/github-actions-quality-reference/` |
| 3 | `gitlab-ci-quality` | rule | `rules/gitlab-ci-quality.md` |
| 4 | `gitlab-ci-quality-reference` | support skill | `skills/gitlab-ci-quality-reference/` |
| 5 | `ci-review` | workflow skill | `skills/ci-review/` |
| 6 | `ci-diagnose` | workflow skill | `skills/ci-diagnose/` |
| 7 | `github-action-author` | workflow skill | `skills/github-action-author/` |
| 8 | `gitlab-component-author` | workflow skill | `skills/gitlab-component-author/` |
| 9 | `gitlab-function-author` | workflow skill | `skills/gitlab-function-author/` |
| 10 | `ci-essentials` | bundle | `bundles/ci-essentials.toml` |

### 1.1 `rules/github-actions-quality.md`

```yaml
---
paths:
  - "**/.github/workflows/*.yml"
  - "**/.github/workflows/*.yaml"
  - "**/.github/workflows/*.md"
  - "**/.github/workflows/actions.lock"
  - "**/action.yml"
  - "**/action.yaml"
  - "**/.github/dependabot.yml"
  - "**/.github/dependabot.yaml"
  - "**/.github/actionlint.yaml"
  - "**/.github/actionlint.yml"
  - "**/zizmor.yml"
  - "**/zizmor.yaml"
summary: GitHub Actions workflows and actions written to hold against untrusted input, token over-grant, unpinned dependencies, silent run-control failures and a stale lint gate
keywords: github-actions,workflow,action.yml,actionlint,zizmor,permissions,pull_request_target,workflow_run,oidc,sha-pin,dependabot,cache-mode,concurrency,timeout-minutes,reusable-workflow,composite-action,required-checks,ci
license: Apache-2.0
repository: https://github.com/ocx-sh/grimoire-lore
metadata:
  grim.requires.skills.github-actions-quality-reference: "./github-actions-quality-reference:0"
---
```

### 1.2 `rules/gitlab-ci-quality.md`

```yaml
---
paths:
  - "**/.gitlab-ci.yml"
  - "**/.gitlab-ci.yaml"
  - "**/.gitlab/ci/**/*.yml"
  - "**/.gitlab/ci/**/*.yaml"
  - "**/templates/*.yml"
  - "**/templates/*/template.yml"
  - "**/func.yml"
  - "**/step.yml"
  - "**/.gitlab/duo/agent-config.yml"
summary: GitLab CI/CD pipelines, components and Functions written to hold against wrong job selection, silent merges of YAML, untyped inputs, unpinned includes, credential exposure and unsafe deploys
keywords: gitlab-ci,gitlab-ci.yml,rules,workflow-rules,needs,spec-inputs,ci-cd-components,catalog,include,id_tokens,ci_job_token,resource_group,interruptible,retry,gitlab-functions,func.yml,gitlab-ci-local,ci-lint,ci
license: Apache-2.0
repository: https://github.com/ocx-sh/grimoire-lore
metadata:
  grim.requires.skills.gitlab-ci-quality-reference: "./gitlab-ci-quality-reference:0"
---
```

### 1.3 Support skills

```yaml
---
name: github-actions-quality-reference
description: Depth files, checks scripts, fixtures, templates and dated facts behind the github-actions-quality rule, loaded on demand. Use when the github-actions-quality rule routes you to a depth file, a check or a template, or when a task cites a GHA-SEC, GHA-TOK, GHA-CACHE, GHA-PIN, GHA-FLOW, GHA-UNIT, GHA-AGENT or GHA-GATE row or a GHA-F fact. Not for GitLab files, which gitlab-ci-quality-reference covers.
license: Apache-2.0
metadata:
  summary: Depth files, checks scripts, templates and dated facts behind the github-actions-quality rule
  keywords: github-actions,workflow,action.yml,actionlint,zizmor,permissions,oidc,sha-pin,dependabot,cache-mode,concurrency,reusable-workflow,composite-action,agents,reference
  claude.user-invocable: "false"
---
```

```yaml
---
name: gitlab-ci-quality-reference
description: Depth files, checks scripts, fixtures, templates and dated facts behind the gitlab-ci-quality rule, loaded on demand. Use when the gitlab-ci-quality rule routes you to a depth file, a check or a template, or when a task cites a GL-INPUT, GL-COMP, GL-CAT, GL-FLOW, GL-SEC, GL-FUNC or GL-GATE row or a GL-F fact. Not for GitHub Actions files, which github-actions-quality-reference covers.
license: Apache-2.0
metadata:
  summary: Depth files, checks scripts, templates and dated facts behind the gitlab-ci-quality rule
  keywords: gitlab-ci,rules,workflow-rules,spec-inputs,ci-cd-components,catalog,include,id_tokens,ci_job_token,resource_group,gitlab-functions,gitlab-ci-local,ci-lint,reference
  claude.user-invocable: "false"
---
```

Description lengths were measured on 2026-12-11: 402 and 387 characters. Neither contains `: `.

### 1.4 Workflow skills

Each description is one line, written in the third person, with a "Use when" clause and no `: `. Measured lengths: ci-review 946, ci-diagnose 773, github-action-author 688, gitlab-component-author 661, gitlab-function-author 720. Each is under the 1,024 cap, and none opens with a `WORKFLOW_VERBS` word.

```yaml
---
name: ci-review
description: On-demand review of CI changes on GitHub Actions and GitLab CI/CD against the github-actions-quality and gitlab-ci-quality rules, for workflow and pipeline diffs, a whole CI setup, a new action, reusable workflow, component or function, a release pipeline, or an agent job inside CI. Covers untrusted input and privileged triggers, token and permission scope, OIDC trust, SHA and digest pins, cache and artifact trust, required checks and gates, concurrency, timeouts and retries, rules and workflow selection, inputs, reuse contracts, deploy safety and the lint gate, and reports each finding with rule ID, failure scenario and evidence class. Use when asked to review, audit or harden a workflow, pipeline, action, component or CI configuration, or before merging a CI change, including one that only bumps pins. Not for a red or stuck run, which ci-diagnose covers, and not for shell inside run or script blocks beyond what shell-quality owns.
license: Apache-2.0
metadata:
  summary: Reviews a CI diff or setup on GitHub Actions or GitLab against both CI rules with the gate, the checks scripts and a dimension read, and reports findings with rule ID, failure scenario and evidence class
  keywords: ci,review,audit,github-actions,gitlab-ci,workflow,pipeline,actionlint,zizmor,permissions,pull_request_target,oidc,pins,required-checks,rules,components,ci-review
  grim.requires.skills.github-actions-quality-reference: "./github-actions-quality-reference:0"
  grim.requires.skills.gitlab-ci-quality-reference: "./gitlab-ci-quality-reference:0"
---
```

```yaml
---
name: ci-diagnose
description: Read-only diagnosis of a failed, cancelled, skipped, stuck, slow, flaky or never-started CI run on GitHub Actions or GitLab CI/CD. Classifies the run by status pair and job count before reading any log, quotes the first real failing line, separates timeouts from cancels and infrastructure from deterministic failures, reads every attempt, and decides whether one retry is justified, which it proposes and only executes under a grant from the user or the project. Use when CI is red, a check never reports, a pipeline was not created, a job waits or hangs, a run got slower, a failure looks flaky, or someone asks why a workflow or pipeline did not run. Not for reviewing a CI diff before merge, which ci-review covers, and not for fixing the code a test reports as broken.
license: Apache-2.0
metadata:
  summary: Classifies a red, stuck, skipped or never-started CI run on GitHub or GitLab from its status pair, quotes the cause, and proposes at most one justified retry
  keywords: ci,diagnose,debug,failed-run,flaky,timeout,cancelled,startup_failure,config_error,failure_reason,gh-run,glab-ci,retry,logs,ci-diagnose
  grim.requires.skills.github-actions-quality-reference: "./github-actions-quality-reference:0"
  grim.requires.skills.gitlab-ci-quality-reference: "./gitlab-ci-quality-reference:0"
---
```

```yaml
---
name: github-action-author
description: Step-by-step authoring of a reusable GitHub Actions unit, from choosing between a composite, JavaScript or Docker action and a reusable workflow, writing action.yml or the workflow_call contract with typed inputs, outputs and named secrets, pinning what it calls, testing it with a self-test workflow on hosted runners, and versioning and releasing it with immutable vX.Y.Z releases and a moving major tag. Use when someone asks to create, port, test, version or release a GitHub Action or a reusable workflow, or to turn repeated workflow steps into one. Not for an ordinary workflow edit, which the github-actions-quality rule covers on load, and not for GitLab components or functions.
license: Apache-2.0
metadata:
  summary: Authors, tests and releases a composite, JavaScript or Docker action or a reusable workflow against the GHA-UNIT, GHA-PIN and GHA-GATE rows
  keywords: github-actions,action.yml,composite-action,javascript-action,docker-action,reusable-workflow,workflow_call,self-test,immutable-releases,semver,major-tag,github-action-author
  grim.requires.skills.github-actions-quality-reference: "./github-actions-quality-reference:0"
---
```

```yaml
---
name: gitlab-component-author
description: Step-by-step authoring of a GitLab CI/CD Catalog component, covering project layout under templates, a typed spec:inputs header, a collision-safe job body, a self-test pipeline that includes the component at the commit under test, the release job gated on an anchored SemVer tag, and the README contract consumers pin against. Use when someone asks to create, split, test, version, release or publish a CI/CD component or catalog project, or to turn an included template into a component. Not for consuming components in an application pipeline, which the gitlab-ci-quality rule covers on load, and not for GitLab Functions, which gitlab-function-author covers.
license: Apache-2.0
metadata:
  summary: Authors, self-tests and releases a GitLab CI/CD Catalog component against the GL-INPUT, GL-COMP, GL-CAT and GL-GATE rows
  keywords: gitlab-ci,ci-cd-components,catalog,spec-inputs,templates,component,self-test,release,semver,gitlab-ci-local,gitlab-component-author
  grim.requires.skills.gitlab-ci-quality-reference: "./gitlab-ci-quality-reference:0"
---
```

```yaml
---
name: gitlab-function-author
description: Step-by-step authoring of a GitLab Function (formerly a CI/CD Step) behind an Experiment gate, from confirming the user wants an Experiment feature before any run or func keyword, writing func.yml as a typed spec plus one exec or run definition, passing inputs through env instead of textual expansion, testing with step-runner run, and publishing through the OCI build and publish builtins with exact pins. Use when someone asks to write, test, publish or call a GitLab Function, a func.yml or step.yml, or a run job, or to migrate CI/CD Steps names. Refuses to make Functions a production default without the user's consent. Not for script jobs or components, which gitlab-ci-quality and gitlab-component-author cover.
license: Apache-2.0
metadata:
  summary: Authors, tests and publishes a GitLab Function behind the Experiment gate against the GL-FUNC rows
  keywords: gitlab-functions,func.yml,step-runner,run,ci-cd-steps,oci,experiment,gitlab-ci,gitlab-function-author
  grim.requires.skills.gitlab-ci-quality-reference: "./gitlab-ci-quality-reference:0"
---
```

### 1.5 `bundles/ci-essentials.toml`

```toml
summary = "The CI set: a GitHub Actions rule, a GitLab CI/CD rule, and skills to review CI, diagnose runs and author actions, reusable workflows, components and functions"
keywords = "ci,github-actions,gitlab-ci,workflow,pipeline,actionlint,zizmor,permissions,oidc,pins,components,catalog,gitlab-functions,review,diagnose"
description = "Everything a repository that runs CI on GitHub Actions or GitLab CI/CD needs to write, gate, review and debug it: the github-actions-quality rule (a gate of pinned actionlint, zizmor and a schema check, twenty-one non-negotiables and twelve depth files on untrusted input, triggers, tokens and OIDC, pins, cache, run control, expressions, reusable workflows, actions, releases, agents in workflows and the lint stack), the gitlab-ci-quality rule (an offline and CI Lint gate, twenty-two non-negotiables and eleven depth files on rules and workflow, includes, run control and deploy safety, inputs, components, catalog release and consumption, tokens and secrets, images and caches, GitLab Functions and the lint stack), the ci-review skill that grades a CI diff or setup on either platform, the ci-diagnose skill that classifies a red, stuck or never-started run, and three authoring skills for GitHub actions and reusable workflows, GitLab CI/CD components and GitLab Functions."
license = "Apache-2.0"
repository = "https://github.com/ocx-sh/grimoire-lore"

# (comment block: copy the telemetry bundle's MEMBERS CARRY NO TAG and
# "Do not pass --pin" paragraphs verbatim, then:)
# Two rules and five skills, split by what triggers them. github-actions-quality
# loads on workflow, action, Dependabot and gate-config files; gitlab-ci-quality
# loads on pipeline files, component templates and func.yml. ci-review and
# ci-diagnose are on-demand and cover both platforms with one procedure each;
# the three authoring skills are per reuse unit because their procedures share
# nothing. The two -reference skills carry depth files, checks and templates;
# the rules and skills require them, so they are not members. No umbrella
# bundle and no nesting.

[rules]
github-actions-quality = "./github-actions-quality"
gitlab-ci-quality = "./gitlab-ci-quality"

[skills]
ci-review = "./ci-review"
ci-diagnose = "./ci-diagnose"
github-action-author = "./github-action-author"
gitlab-component-author = "./gitlab-component-author"
gitlab-function-author = "./gitlab-function-author"
```

The bundle description holds one `: ` inside a TOML string. That is legal, and the telemetry bundle does the same. A TOML string is not YAML frontmatter.

## 2 Rule indexes

Both indexes follow `rules/telemetry-quality.md` exactly. The order is:

1. H1.
2. A traps intro, two lines.
3. A terms paragraph.
4. Contents.
5. `## The Gate`.
6. `## Non-Negotiables`, a `# | Rule | ID` table.
7. `## Where the Depth Is`, a `Doing… | Read` table that states the literal `.claude/skills/<stem>-reference/<file>` path once.
8. `## Severity`.
9. `## Siblings`.

The body must stay under 200 lines; the target is 150. Every ID cited in a non-negotiable row must be MUST in its depth file. A row that would cite a SHOULD ID drops that ID. Row wording below is paste-ready. An author may tighten it, but may not widen it.

### 2.1 `github-actions-quality` index

**H1:** `# GitHub Actions Quality`.

**Intro, traps.** An agent writing GitHub Actions makes these mistakes by default:
- expands `${{ github.event.* }}` into `run:`;
- checks out a PR head under `pull_request_target`;
- leaves `permissions:` to the repository default;
- writes `@v4` from memory;
- requires a matrix leg;
- deletes `cache-mode` because actionlint 1.7.12 rejects it.

**Terms, used identically everywhere:**
- An **attacker-class** value is one a fork author controls.
- A **collaborator-class** value is one a write user controls.
- A **privileged trigger** is `pull_request_target`, `workflow_run`, `issue_comment` or another comment or review event.
- A **credential job** holds `id-token: write`, a write scope or a publish or deploy secret.
- A **gate job** is the aggregate job that branch protection requires.
- A **unit** is a reusable workflow or an action.

**Contents:** `[The Gate](#the-gate) · [Non-Negotiables](#non-negotiables) · [Where the Depth Is](#where-the-depth-is) · [Severity](#severity) · [Siblings](#siblings)`.

**The Gate.** One sentence comes first: run the gate after every change to a workflow, an action, Dependabot config or gate config. Then come the paths: `CHECKS=.claude/skills/github-actions-quality-reference/checks`, or `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/github-actions-quality-reference/checks` when installed globally, or `skills/github-actions-quality-reference/checks` in a checkout of the catalog. Then this fence, verbatim except for the step comments:

```sh
command -v shellcheck && shellcheck --version   # 1 fail when absent: actionlint skips every run: body without it (GHA-GATE-04)
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r actionlint   # 2 actionlint [GHA-F01] from the repository root, workflows only, staleness shim in .github/actionlint.yaml (GHA-GATE-02, 03, 05)
zizmor --persona=pedantic --min-severity=low --format=plain . 2>zizmor.err   # 3 zizmor [GHA-F04] with GH_TOKEN set (online); exit 11 to 14 is findings, 1 to 3 is an error (GHA-GATE-06, GHA-PIN-09)
grep -n -F -e 'failed to validate' -e 'offline mode' zizmor.err   # 4 any line fails the gate: a degraded zizmor is not a green one (GHA-GATE-08)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/action.yml' ':(glob)**/action.yaml' | xargs -0 -r check-jsonschema --schemafile .github/schemas/github-action.json   # 5 vendored SchemaStore schema, check-jsonschema [GHA-F10] (GHA-GATE-15)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/action.yml' ':(glob)**/action.yaml' | xargs -0 -r grep -n -E -e '::(set-output|save-state)' -e 'using:[[:space:]]*.?node(12|16|20)'   # 6 prints nothing (GHA-GATE-10)
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r awk -f "$CHECKS"/job_permissions.awk   # 7 prints nothing: every job has its own permissions block (GHA-TOK-01)
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r awk -f "$CHECKS"/agent_prompt.awk   # 8 prints nothing: no event text inside an agent step (GHA-AGENT-01)
```

**After the fence, prose of four sentences at most:**
- Steps 5 and 6 apply when the repository has an `action.yml`.
- Step 8 applies when a workflow calls an agent action.
- The gate report has three lines: `ran:` with tool versions, file counts, persona and `online=yes|no`; `did not run:` with each absent layer and the reason; and `green does not cover:` with the GHA-GATE-11 residual classes, by ID.
- Not measured: GHES, and hosted enforcement of the `pull_request_target` default block (2026-12-11).
- `lint-stack.md` holds the shim, the zizmor config and the lint-workflow template.

**Non-Negotiables.** The intro sentence is "Every line below blocks a merge within the scope it names. IDs resolve through [Where the Depth Is](#where-the-depth-is)." Then:

| # | Rule | ID |
|---|---|---|
| 1 | Never expand an attacker- or collaborator-class value (event titles, bodies, comments, branch names, `github.head_ref`, `github.ref_name`) into `run:`, or into an action input that runs it as a script, command or template. Map it to `env:` and read `"$VAR"`. | GHA-SEC-01, GHA-SEC-02 |
| 2 | Build, test or run PR code only under `pull_request`. Under `pull_request_target`, or a PR-triggered `workflow_run`, a checkout of the PR head is data. Nothing from it runs, and its opt-in line carries `# zizmor: ignore[unsafe-checkout]` with the reason. | GHA-SEC-05, GHA-SEC-06 |
| 3 | Authorise a comment-triggered handler through the live `collaborators/<login>/permission` API (`admin` or `write`). Never authorise by `author_association`, and never gate a privileged step on the actor being a bot. | GHA-SEC-08, GHA-SEC-04 |
| 4 | Every `actions/checkout` sets `persist-credentials: false`. Only a job that runs `git push` sets `true`, with a comment. | GHA-SEC-09 |
| 5 | Put `permissions: {}` at the root and a `permissions:` block on every job. Never write `write-all` or `read-all`. Spell scope keys with hyphens. | GHA-TOK-01, GHA-TOK-07 |
| 6 | A credential job runs no build, test or install code, restores no cache, and sets `cache-mode: none`. | GHA-TOK-02, GHA-CACHE-01 |
| 7 | Pass secrets to a reusable workflow by name. Never use `secrets: inherit`, `toJSON(secrets)` or a structured secret. | GHA-TOK-03 |
| 8 | A job that publishes, deploys or federates to a cloud names an `environment:` with a branch or tag policy. Its OIDC trust pins the exact `aud` and an exact `sub`, never a wildcard. | GHA-TOK-05, GHA-TOK-06 |
| 9 | Pin every remote `uses:`, first-party included, to a 40-hex SHA resolved from the action's own repository at write time, with the exact `# vX.Y.Z` comment. | GHA-PIN-01, GHA-PIN-02 |
| 10 | Pin container images by digest. Download tools from a versioned URL and check a digest from an independent source. | GHA-PIN-04, GHA-PIN-05 |
| 11 | Give every workflow that feeds branch protection one gate job: `if: always()`, `needs:` every other job, failing unless every result is `success` or `skipped`. Require only gate checks. | GHA-FLOW-01, GHA-FLOW-02 |
| 12 | A workflow that produces a required check has no `paths`, `paths-ignore` or `branches` filter on `pull_request` or `merge_group`. With a merge queue it lists `merge_group:`. | GHA-FLOW-04, GHA-FLOW-05 |
| 13 | An `if:` that must run after a failed or skipped dependency names a status function: `!cancelled()` on work jobs, and `always()` only on a job that then tests the results. | GHA-FLOW-06 |
| 14 | Deploy, publish, release, pages and registry-push jobs run in a concurrency group with `cancel-in-progress: false`. Never give a reusable workflow and its caller the same group value. | GHA-FLOW-09, GHA-FLOW-11 |
| 15 | Release, publish, deploy and self-hosted jobs set `timeout-minutes`. Anything that reacts to a broken run treats `cancelled` as broken and never waits for `timed_out`. | GHA-FLOW-12, GHA-FLOW-60 |
| 16 | Never use a string output as a bare condition. Never put `${{ }}` inside an `if: \|` block or around extra text. | GHA-FLOW-18, GHA-FLOW-19 |
| 17 | Single-quote `paths`, `branches` and `tags` patterns. Quote version-like scalars. Write scripts as `run: \|`, never `run: >`. | GHA-FLOW-23, GHA-FLOW-24 |
| 18 | Never delete, rename or downgrade a documented keyword, label or function to silence a stale linter. Shim it in `.github/actionlint.yaml` with a dated comment. | GHA-FLOW-27, GHA-GATE-03 |
| 19 | A `push: tags` release runs an ancestry job (`fetch-depth: 0`, `if ! git merge-base --is-ancestor …`) before any job that holds a publish credential. A tag that another workflow must start on is created with an App token, never `GITHUB_TOKEN`. | GHA-FLOW-50, GHA-FLOW-51 |
| 20 | A JavaScript action declares `runs.using: node24`. No action emits `::set-output` or `::save-state`. | GHA-UNIT-10, GHA-GATE-10 |
| 21 | An agent job gets identifiers in its prompt, never event text. It is authorised by live write permission. It runs with an explicit tool list, a strict permission mode and `--max-turns`. It holds only the job's own token, under root `permissions: {}`. | GHA-AGENT-01, GHA-AGENT-02, GHA-AGENT-04, GHA-AGENT-05 |

Row 16 and row 17 contain `|` inside code spans. Escape it as `\|` in the table, as shown.

**Where the Depth Is.** The intro sentence matches telemetry's: "Read the file for the work you are about to do… `.claude/skills/github-actions-quality-reference/<file>`".

| Doing… | Read |
|---|---|
| Putting an event value, an input or a step output into `run:`, a script input, `$GITHUB_ENV`, `$GITHUB_PATH` or `$GITHUB_OUTPUT`, or gating on a bot actor (GHA-SEC-01..04) | `untrusted-input.md` |
| Choosing a trigger; writing `pull_request_target`, `workflow_run`, `issue_comment` or `schedule`; reading `github.event.*` for the commit, branch or PR (GHA-SEC-05..08, GHA-FLOW-29..39) | `triggers.md` |
| Writing `permissions:`, passing secrets, adding an environment, writing an OIDC trust policy, deciding checkout credentials (GHA-TOK, GHA-SEC-09) | `tokens-and-oidc.md` |
| Adding a `uses:`, a container image or a downloaded tool; writing Dependabot or Renovate config; responding to a compromised action (GHA-PIN) | `supply-chain.md` |
| Caching, setting `cache-mode`, building a cache key, uploading or downloading artifacts (GHA-CACHE) | `cache-and-artifacts.md` |
| Wiring `needs`, the gate job and required checks, merge queue, concurrency, timeouts, matrix and runner labels; alerting on broken runs; moving commands into a task runner (GHA-FLOW-01..16, 28, 57..60) | `run-control.md` |
| Writing `if:` and expressions, `fromJSON`, path filters, YAML quoting, or a keyword a linter rejects (GHA-FLOW-18..27, 40, 41) | `expressions-and-yaml.md` |
| Writing or calling a reusable workflow (GHA-UNIT-01, 02, 04, 06, 07) | `reusable-workflows.md` |
| Writing `action.yml` for a composite, JavaScript or Docker action; `$/` references; the Node runtime (GHA-UNIT-03, 05, 09..15, GHA-FLOW-17) | `actions.md` |
| Cutting a release on a tag push or by dispatch; bot-made tags; testing, versioning and releasing an action or reusable workflow (GHA-FLOW-50..53, GHA-UNIT-16, 18..22) | `releases.md` |
| Running an AI agent in a workflow; Copilot setup steps; gh-aw (GHA-AGENT) | `agents-in-workflows.md` |
| Setting up or changing the lint gate, running `act`, editing a generated workflow file (GHA-GATE, GHA-FLOW-54..56) | `lint-stack.md` |
| Needing a version, date, limit or retirement | `references/facts.md` |

One more line points at the `checks/` and `templates/` tables in the reference `SKILL.md`. Another line says that server settings are read through the API: rulesets, required-check app binding and tag rulesets (GHA-FLOW-03, GHA-FLOW-53). `run-control.md` and `releases.md` carry them.

**Severity:**
- MUST blocks, SHOULD warns, CONSIDER suggests.
- **settings** marks a row checked through the API, not in files.
- **UNVERIFIED (date)** never carries a MUST.
- Facts are cited as `[GHA-Fnn]` and carry "as of 2026-12".

**Siblings, one line each:**
- `shell-quality`: shell inside `run:`; SH-CI-07, -08, -23 and -24, which GHA-SEC-01 cites.
- `telemetry-quality`: trace context in CI; TEL-CI-10 and TEL-BUILD-01, which GHA-CACHE-04 reconciles.
- `dotnet-build`, which also loads on workflow files.
- The language sets' CI and release rows. The pin, token and checkout rows point here.
- `gitlab-ci-quality`.
- The skills `ci-review`, `ci-diagnose` and `github-action-author`, and the bundle `ci-essentials`.

### 2.2 `gitlab-ci-quality` index

**H1:** `# GitLab CI/CD Quality`.

**Intro, traps.** An agent writing GitLab CI makes these mistakes by default:
- `only:`;
- rules that start two pipelines per push;
- a job `script` or `id_tokens` that it expects to merge with `default:`;
- an untyped input that silently becomes a string;
- a component pinned to `@~latest`;
- `aud: https://gitlab.com` for AWS;
- `retry: 2` on a test;
- `step:` instead of `func:`.

**Terms:**
- A **project pipeline** is defined in a project's own files.
- A **component** is a Catalog `templates/` file.
- A **deploy-class job** holds `resource_group:` or `environment:`, or changes something outside the pipeline.
- A **credential job** holds a protected variable, `secrets:`, `id_tokens:`, `release:` or a production `environment:`.
- **CI Lint** is the server lint API.

**The Gate.** Same lead-in as 2.1, with `CHECKS=.claude/skills/gitlab-ci-quality-reference/checks`. Then:

```sh
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' | xargs -0 -r yamllint -s -d '{rules: {key-duplicates: enable, octal-values: {forbid-implicit-octal: true, forbid-explicit-octal: true}, truthy: {check-keys: false}}}'   # 1 yamllint [GL-F42]: duplicate keys, YAML 1.1 octal and truthy (GL-GATE-01)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r check-jsonschema --builtin-schema vendor.gitlab-ci --data-transform gitlab-ci --regex-variant nonunicode   # 2 check-jsonschema [GL-F51] on pipeline files only, never on component templates (GL-GATE-01, 03)
gitlab-ci-local --preview >/dev/null   # 3 gitlab-ci-local [GL-F43]; print SKIP instead when any job uses run: (GL-GATE-06)
timeout -s KILL 30 gitlab-ci-local --validate-dependency-chain </dev/null   # 4 its own invocation, never with --list (GL-GATE-04)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' | xargs -0 -r python3 -I "$CHECKS"/gl_lint.py spec   # 5 spec:inputs headers (GL-INPUT-01, 02, 05, 06)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' | xargs -0 -r python3 -I "$CHECKS"/gl_lint.py vars   # 6 values YAML 1.1 rewrites, mapping-shaped script items (GL-FLOW-18)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' ':(glob)**/templates/*.yml' ':(glob)**/templates/*/template.yml' | xargs -0 -r awk -f "$CHECKS"/gljobs.awk   # 7 trigger, deploy and retry blocks (GL-FLOW-21, 26, 28, 29, 31, 32)
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' ':(glob)**/templates/*.yml' ':(glob)**/func.yml' | xargs -0 -r awk -f "$CHECKS"/func_script_inject.awk   # 8 a run: job or func.yml: no ${{ }} in a script body (GL-FUNC-05)
sh "$CHECKS"/server_lint.sh   # 9 CI Lint static and dry run with GL_LINT_TOKEN, else SKIP and exit 3 (GL-GATE-05, 09, 13, 16)
```

**After the fence:**
- The exit codes are 0 clean, 1 failure, and 3 clean with a skipped layer. A job tolerates 3 only through `allow_failure: exit_codes: 3`.
- Each skipped layer prints `SKIP <tool>: <reason>`.
- With no token, the gate prints `NOT RUN (needs a GitLab token):` followed by the server-only classes.
- The report carries `ran:`, `did not run:` and `green does not cover:` lines.
- Not measured: gitlab.com 19.7, Premium and Ultimate features, and runners other than docker on Linux (2026-12-11).

**Non-Negotiables.** The intro is the same as 2.1. Rows 18 to 22 sit under a one-line banner inside the section. The banner reads: "GitLab Functions is an Experiment as of 2026-12 [GL-F37]. Rows 18–22 apply only where `run:` or `func.yml` already exist, or where the user asked for Functions."

| # | Rule | ID |
|---|---|---|
| 1 | Write `rules:`. Never write `only:` or `except:`. | GL-FLOW-01 |
| 2 | When any rule can match `merge_request_event`, give every job `rules:`. Make the root `workflow:rules` yield exactly one pipeline per push, in this order: MR-event accept, open-MR guard, branch, then tag when tag jobs exist. | GL-FLOW-02, GL-FLOW-03 |
| 3 | Never override an included or extended job's array key (`script`, `rules`, `needs`, `tags`) and expect a merge. A job's `id_tokens:` or `cache:` replaces `default:` completely, so list everything the job needs. | GL-FLOW-12, GL-SEC-02 |
| 4 | Mark every `needs:` entry whose target job `rules` can remove with `optional: true`, or give both jobs identical rules. | GL-FLOW-15 |
| 5 | Quote every `variables:` value that YAML 1.1 rewrites (`0755`, `1.10`, `yes`, `1:30`, `1_000`, `~`, dates), and every `script` item that contains `: `. | GL-FLOW-18 |
| 6 | Set `strategy: mirror` on every `trigger:` job. Write every child file as a pipeline of its own, with explicit `rules:` and no `merge_request_event`. | GL-FLOW-21, GL-FLOW-22 |
| 7 | A deploy-class job sets `interruptible: false` explicitly. It takes one `resource_group:` key per shared target, never per ref. Its rules name the default branch or tags. | GL-FLOW-26, GL-FLOW-28, GL-FLOW-29 |
| 8 | Write `retry` only as `{max: 1 or 2, when: [...]}`, with infrastructure reasons only. Never a bare `retry: N`, `always`, or a timeout reason. | GL-FLOW-32 |
| 9 | A tag release pipeline runs an `ancestry` job before `release:`. The job sets `GIT_DEPTH: "0"`, fetches the default branch explicitly, and runs `git merge-base --is-ancestor`. | GL-FLOW-50 |
| 10 | Declare `type:` on every input that is not a string. Give every pipeline-level input a `default`. | GL-INPUT-01, GL-INPUT-02 |
| 11 | Never treat `posix_escape` as an injection control. Constrain every input that reaches a script with `options` or an anchored `regex`. | GL-INPUT-04 |
| 12 | Pin every component you do not maintain to a full 40-hex SHA with a `# x.y.z` comment. Never use `@~latest`, a partial version, a branch, or no `@`. | GL-CAT-10, GL-CAT-11 |
| 13 | Never use `include:remote`. Every `include:project` carries a `ref:` that is a 40-hex SHA or `refs/tags/<tag>`. | GL-CAT-12, GL-CAT-13 |
| 14 | Get cloud and Vault credentials from `id_tokens:` with the `aud` the relying party accepts. Never use `CI_JOB_JWT*`. A trust policy pins `project_id` and `ref_protected`, never a path-only `sub`. | GL-SEC-01, GL-SEC-03 |
| 15 | In a project pipeline, a credential job has rules that exclude MR pipelines and require a protected ref, plus `cache: []`. | GL-SEC-05 |
| 16 | Never send a secret to the log, raw or transformed (base64, `rev`, `set -x`). Never pass a masked value to a multi-project pipeline. | GL-SEC-09, GL-SEC-13 |
| 17 | Never use a `:latest`, untagged or bare-name image. Never pipe or substitute a download into a shell. | GL-SEC-18, GL-SEC-22 |
| 18 | Write `run:` and `func:` only when the user asked for GitLab Functions, or consented after hearing "Experiment". Otherwise write `script:`. | GL-FUNC-01 |
| 19 | Use only the current names: `func:`, `func.yml`, `${{ func_dir }}`, `${{ vars.X }}`, `builtin://function/...`. Never write the `action:` step. | GL-FUNC-02, GL-FUNC-03 |
| 20 | Keep job-level `script`, `before_script` and `after_script` out of a `run:` job. Never expect a `default:` or top-level script to run in one. | GL-FUNC-04 |
| 21 | Never put a `${{ }}` that carries inputs, vars or step outputs into a script body or a `sh -c` command. Map it through `env:`. | GL-FUNC-05 |
| 22 | Reference a function by OCI, with an explicit registry host, pinned to a digest (third party) or an exact `MAJOR.MINOR.PATCH` (same org). Never use `:latest`, a partial tag or Git. | GL-FUNC-08 |

**Where the Depth Is:**

| Doing… | Read |
|---|---|
| Writing `rules:`, `workflow:rules`, `changes`, manual jobs or MR versus branch pipelines; proving which jobs run; making a pipeline gate merges (GL-FLOW-01..11, 19, 20) | `rules-and-workflow.md` |
| Using `include`, `extends`, `!reference`, anchors, `default:` or `variables:`; a dynamic child pipeline; moving commands into a task runner (GL-FLOW-12..14, 17, 18, 51..54) | `includes-and-reuse.md` |
| Writing `needs`, `trigger:` jobs, deploy jobs, `interruptible`, `resource_group`, `timeout`, `retry`; a tag release pipeline (GL-FLOW-15, 16, 21..33, 50, 60) | `run-control.md` |
| Writing a `spec:inputs` header or interpolating `$[[ inputs.* ]]` (GL-INPUT) | `inputs.md` |
| Writing a component's `templates/` file, its jobs, image and rules inputs, or deciding a breaking change (GL-COMP) | `components.md` |
| Self-testing, releasing or tagging a component project (GL-CAT-01..09, 17) | `catalog-release.md` |
| Including a component or another project's file; pinning, mirroring or updating includes (GL-CAT-10..16) | `consuming-components.md` |
| Using `CI_JOB_TOKEN`, `id_tokens`, OIDC trust, secrets, variables, forks, environments; Duo agent config; project settings (GL-SEC-01..14, 23..26, 50..53) | `tokens-and-secrets.md` |
| Choosing images, runners and tags; downloading tools; writing cache keys (GL-SEC-15..22) | `supply-chain.md` |
| Writing or calling a GitLab Function, a `run:` job or `func.yml` (GL-FUNC) | `functions.md` |
| Setting up the lint gate, running gitlab-ci-local or CI Lint, using glab in scripts (GL-GATE, GL-FLOW-61) | `lint-and-local.md` |
| Needing a version, date, limit or tier | `references/facts.md` |

Add the settings pointer line: GL-SEC-07, -10, -11, -14, -21, -23 and -25 and GL-FLOW-20 are project, group or runner settings. They live in their depth files, and `ci-review` reads them through the API. Add the include pointer line: "Editing a file that a `.gitlab-ci.yml` includes from outside `.gitlab/ci/`? This rule applies; load it by hand."

**Severity:** the same as 2.1, plus one line: **Experiment** marks GL-FUNC rows.

**Siblings, one line each:**
- `shell-quality`: SH-CI-28, -29 and -33 for GitLab script blocks. Inside a `run:` step, GL-FUNC-05 and -06 apply instead (stated as a fact; no edit to shell-quality).
- `telemetry-quality`.
- `github-actions-quality`.
- The skills `ci-review`, `ci-diagnose`, `gitlab-component-author` and `gitlab-function-author`, and the bundle `ci-essentials`.

## 3 Depth files

### 3.1 Shape, shared by every depth file

The shape follows `skills/telemetry-quality-reference/runtime.md`:
- Frontmatter has `title:` and `summary:` (one line, no `: `), and no `paths`.
- Then come the H1 and a two-sentence intro, "Owns …".
- Then the Contents line (every file here exceeds 100 lines).
- Then `## Dates and Versions`. It holds the measurement dates and servers, the cited `[GHA-Fnn]` or `[GL-Fnn]` facts, and any numbering gaps or retired IDs.
- Then one `##` section per sub-topic, each with a table `| ID | Rule | Rationale | Verification | Severity |`.
- Then `## Wrong and Right`, with the snippet pairs listed below.
- Last comes `## What Agents Get Wrong Here`, the consolidation's failure classes that touch this file, ranked, each with its check.

A depth file never links to another depth file. It may name another file's IDs, but not its path. It may link `references/facts.md` and `checks/` or `templates/` paths in the same skill.

Translate verifications into the dialect of section 10. The following consolidation forms are not allowed:
- a helper function (`glf`, `tpl`, `gci`, `wf`, `glp`, `AGENTS`, `WF`, `gljobs`, `glyaml`);
- `$(...)`, backticks, `while read`, `<<<`;
- `head`, `tr`;
- grep `-A`, `-h`, `-I`, `-r`, `--null`, `-Z`;
- an unquoted pathspec, or a pathspec without `:(glob)`.

Each is translated to one of these forms:
- (a) `git ls-files -z --cached --others --exclude-standard -- ':(glob)…'` piped to `xargs -0 -r grep …`;
- (b) a two-stage file filter, `… | HAS='…' LACKS='…' xargs -0 -r awk -f "$CHECKS"/file_gate.awk`;
- (c) a `checks/` script from section 4;
- (d) "Reading heuristic:" followed by a grep that seeds the read, when no observed script exists.

Never invent a check that the consolidation did not observe red and green. A command containing `|` goes in a fenced `sh` block labelled with the ID, and its cell says `see block GHA-XXX-NN`.

### 3.2 GitHub reference: `skills/github-actions-quality-reference/`

Every one of the 137 shipped GHA IDs sits in exactly one file.

| File | IDs | Count | Fed by |
|---|---|---|---|
| `untrusted-input.md` | GHA-SEC-01, 02, 03, 04 | 4 | ci-gha-security |
| `triggers.md` | GHA-SEC-05, 06, 07, 08; GHA-FLOW-29, 30, 31, 32, 33, 34 (schedule); GHA-FLOW-35, 36, 37, 38, 39 (event payloads) | 15 | ci-gha-security, ci-gha-workflow (schedule, payloads), ci-diagnose (FLOW-32 amendment) |
| `tokens-and-oidc.md` | GHA-SEC-09; GHA-TOK-01, 02, 03, 04, 05, 06, 07 | 8 | ci-gha-security, ci-structure (TOK-05 amendment) |
| `supply-chain.md` | GHA-PIN-01 to 13 | 13 | ci-gha-supply-chain |
| `cache-and-artifacts.md` | GHA-CACHE-01 to 06 | 6 | ci-gha-security |
| `run-control.md` | GHA-FLOW-01 to 16, 28, 57, 58, 59, 60 | 21 | ci-gha-workflow, ci-structure (57–59, FLOW-07 amendment), ci-diagnose (60, FLOW-01 amendment) |
| `expressions-and-yaml.md` | GHA-FLOW-18 to 27, 40, 41 | 12 | ci-gha-workflow, ci-testing (FLOW-27 config side) |
| `reusable-workflows.md` | GHA-UNIT-01, 02, 04, 06, 07 | 5 | ci-gha-reuse |
| `actions.md` | GHA-UNIT-03, 05, 09, 10, 11, 12, 13, 14, 15; GHA-FLOW-17 | 10 | ci-gha-reuse, ci-gha-workflow (FLOW-17) |
| `releases.md` | GHA-FLOW-50, 51, 52, 53; GHA-UNIT-16, 18, 19, 20, 21, 22 | 10 | ci-structure, ci-gha-reuse |
| `agents-in-workflows.md` | GHA-AGENT-01 to 14 | 14 | ci-cross-platform |
| `lint-stack.md` | GHA-GATE-01 to 16; GHA-FLOW-54, 55, 56 | 19 | ci-testing, ci-structure (GATE-09 amendment, 54–56) |
| `references/facts.md` | GHA-F01 to GHA-F47 | — | all GHA consolidations, ci-testing, ci-cross-platform, ci-diagnose |

Sum: 4 + 15 + 8 + 13 + 6 + 21 + 12 + 5 + 10 + 10 + 14 + 19 = 137. Add the 2 retired IDs to get 139, which equals SEC 9, TOK 7, CACHE 6, PIN 13, FLOW 52, UNIT 22, GATE 16 and AGENT 14.

**Wrong and right snippets.** Each is a minimal YAML or shell pair, wrong first, taken from the consolidation's fixtures where one exists:

- **`untrusted-input.md`**
  - `run: echo "${{ github.event.issue.title }}"` → `env: TITLE: ${{ github.event.issue.title }}` with `run: printf '%s\n' "$TITLE"` (SEC-01).
  - github-script `script:` with `${{ github.event.comment.body }}` → `env:` plus `process.env.BODY` (SEC-02).
  - `echo "REF=${{ github.head_ref }}" >> "$GITHUB_ENV"` → validate against `^[A-Za-z0-9._/-]+$`, then write (SEC-03).
  - `if: github.actor == 'dependabot[bot]'` → `if: github.event.pull_request.user.login == 'dependabot[bot]'` together with the permission model of SEC-04, as the consolidation gives it.
- **`triggers.md`**
  - `pull_request_target` with `actions/checkout` `ref: ${{ github.event.pull_request.head.sha }}` followed by `npm test` → split into an unprivileged `pull_request` build, plus a privileged job that reads only an artifact (SEC-05, 06, 07).
  - An `issue_comment` handler gated on `author_association` → a `/permission` API step (SEC-08).
  - `cron: '0 * * * *'` with no `workflow_dispatch` → `cron: '17 3 * * *'` plus `workflow_dispatch:` (FLOW-29, 30).
  - The alert job condition `if: failure()` → the amended `always()` condition (FLOW-32).
  - `github.event.pull_request.head.sha` read under `issue_comment` → the field from the FLOW-35 event table.
- **`tokens-and-oidc.md`**
  - No root `permissions:` → root `{}` plus a per-job `contents: read` (TOK-01).
  - `secrets: inherit` → named secrets (TOK-03).
  - A workflow-level `env: TOKEN: ${{ secrets.X }}` → step-level `env:` (TOK-04).
  - A trust policy with `repo:ORG/*` under `StringLike` → an exact `sub` bound to an environment (TOK-06).
  - `artifact_metadata: write` → `artifact-metadata: write` (TOK-07).
- **`supply-chain.md`**
  - `uses: actions/checkout@v7` → `uses: actions/checkout@<40-hex> # v7.0.1`, with the SHA read from `gh api` at write time and never invented (PIN-01, 02).
  - `image: alpine:3.20` → `alpine:3.20@sha256:<64-hex>` (PIN-04).
  - `curl … | sh` → a versioned URL plus `sha256sum -c` (PIN-05).
  - A Dependabot block without `cooldown` → `cooldown: default-days: 7` (PIN-08).
- **`cache-and-artifacts.md`**
  - A release job with `setup-node` `cache: npm` → `cache-mode: none` and the setup cache off (CACHE-01).
  - `key: deps-${{ github.run_id }}` → the CACHE-04 key shape.
  - A matrix `upload-artifact` with a fixed `name:` → `name: dist-${{ matrix.os }}` and `merge-multiple: true` (CACHE-05).
  - `path: .` → a named directory plus `retention-days` (CACHE-06).
- **`run-control.md`**
  - Branch protection requiring `test (ubuntu-26.04)` → requiring `gate`; the gate snippet uses `printf '%s' "$NEEDS" | jq -e 'all(.[]; .result == "success" or .result == "skipped")'`, not `<<<` (FLOW-01, 02).
  - `paths:` on a required workflow → no filter, with a skip job inside (FLOW-04).
  - A deploy with `cancel-in-progress: true` → `false` (FLOW-09).
  - A release job without `timeout-minutes` → `timeout-minutes: 15` (FLOW-12).
  - `conclusion == 'failure' || conclusion == 'timed_out'` → `!= 'success' && != 'skipped'` (FLOW-60).
  - A Taskfile that echoes `::warning::` → Task `output: group` (FLOW-58).
- **`expressions-and-yaml.md`**
  - `if: steps.x.outputs.ok` → `if: steps.x.outputs.ok == 'true'` (FLOW-18).
  - `if: | ${{ a }} && b` → a bare expression (FLOW-19).
  - `contains('a,b', x)` → `contains(fromJSON('["a","b"]'), x)` (FLOW-21).
  - `python-version: 3.10` → `'3.10'` (FLOW-24).
  - A deleted `cache-mode:` line → the restored key plus a shim entry (FLOW-27).
  - `fromJSON(needs.a.outputs.m)` with a possibly empty output → a `'[]'` default (FLOW-41).
- **`reusable-workflows.md`**
  - An untyped `workflow_call` input → `type: boolean` (UNIT-02).
  - Data returned through an artifact the caller guesses → `on.workflow_call.outputs` (UNIT-04).
  - An undeclared secret → `secrets: X: required: true` (UNIT-06).
  - A callee `permissions:` wider than the caller's ceiling → the caller's job grants the maximum (UNIT-07).
- **`actions.md`**
  - A composite output without `value:` → `value: ${{ steps.s.outputs.v }}` (UNIT-05).
  - `uses: ./.github/actions/x` in a GitHub-only repository that meets the UNIT-09 floors → `$/.github/actions/x` (UNIT-09).
  - `using: node20` → `node24` (UNIT-10).
  - Composite `post:` → a JavaScript action, or a cleanup step (UNIT-11).
  - `${{ github.workspace }}/scripts/x.sh` → `${{ github.action_path }}/scripts/x.sh` (UNIT-12).
  - `deprecation-message` → `deprecationMessage` (UNIT-13).
  - A Dockerfile whose final stage sets `USER app` → no `USER` or `WORKDIR` in the final stage (UNIT-15).
- **`releases.md`**
  - `on: push: tags: ['v*']` straight into publish → a verify job with `fetch-depth: 0` and `if ! git merge-base --is-ancestor "$GITHUB_SHA" origin/main; then exit 1; fi` (FLOW-50).
  - release-please with the default token plus a separate tag workflow → an App token, or publishing in the same run (FLOW-51).
  - A floating `v0` tag → none below 1.0 (UNIT-22).
  - A release published straight away → a draft plus immutability (UNIT-19).
- **`agents-in-workflows.md`**
  - `prompt: "Fix: ${{ github.event.issue.body }}"` → `prompt: "Issue #${{ github.event.issue.number }} in ${{ github.repository }}"` (AGENT-01).
  - `--allowedTools '*'` → `Bash(gh issue comment:*)` with `--permission-mode default` and `--max-turns 25` (AGENT-04).
  - `allowed_bots: '*'` → named bots (AGENT-03).
  - Copilot setup with job-level `env:` → only the six honoured keys (AGENT-12).
- **`lint-stack.md`**
  - `zizmor .` (regular, offline) → the gate's step 3 plus step 4 (GATE-06, 08).
  - `actionlint .github/workflows/*/*.yml` or a recursive `find` → the `git ls-files` form (GATE-05).
  - `ignore: ['.*']` in `actionlint.yaml` → named, dated entries (GATE-03).
  - A marker skip `grep -L 'DO NOT EDIT'` → lint every rendered file (GATE-09).
  - `act` with no `-P` and no `-e` → the four controls of GATE-14.

**Rows that need the in-place amendments of 0.3:** GHA-FLOW-01, -07 and -32, GHA-TOK-05 and GHA-GATE-09.

**Retired-ID sentences:**
- `reusable-workflows.md`: "GHA-UNIT-08 is retired: merged into GHA-FLOW-11."
- `releases.md`: "GHA-UNIT-17 is retired: merged into GHA-GATE-13."

### 3.3 Not shipped

| ID | Fate | Reason |
|---|---|---|
| GHA-UNIT-08 | merged into GHA-FLOW-11 | The same control: a caller and callee must not share a concurrency group. GHA-FLOW-11 is the MUST with the measurement. |
| GHA-UNIT-17 | merged into GHA-GATE-13 | ci-testing calls UNIT-17 "the reusable-unit case" of GATE-13. GATE-13 is MUST on a primary source plus a measurement, so the merge also settles the owner question on UNIT-17's severity. |
| GL-CAT-03 | merged into GL-FLOW-21 | ci-gitlab-pipelines calls GL-CAT-03 "the self-test instance of this rule". `gitlab-component-author` cites GL-FLOW-21 at the self-test step. |

Trimmed, not dropped: GL-FLOW-60 ships its `runner_system_failure` completeness clause and its verification. Its timeout-name clauses are dropped, because GL-FLOW-32 (MUST) forbids every timeout reason in `retry:when`.

### 3.4 GitLab reference: `skills/gitlab-ci-quality-reference/`

| File | IDs | Count | Fed by |
|---|---|---|---|
| `rules-and-workflow.md` | GL-FLOW-01 to 11, 19, 20 | 13 | ci-gitlab-pipelines, ci-diagnose (FLOW-09 split) |
| `includes-and-reuse.md` | GL-FLOW-12, 13, 14, 17, 18, 51, 52, 53, 54 | 9 | ci-gitlab-pipelines, ci-structure (51–54) |
| `run-control.md` | GL-FLOW-15, 16, 21 to 33, 50, 60 | 17 | ci-gitlab-pipelines, ci-structure (50), ci-diagnose (60) |
| `inputs.md` | GL-INPUT-01 to 10 | 10 | ci-gitlab-components |
| `components.md` | GL-COMP-01 to 10 | 10 | ci-gitlab-components |
| `catalog-release.md` | GL-CAT-01, 02, 04, 05, 06, 07, 08, 09, 17 | 9 | ci-gitlab-components |
| `consuming-components.md` | GL-CAT-10 to 16 | 7 | ci-gitlab-components |
| `tokens-and-secrets.md` | GL-SEC-01 to 14, 23 to 26, 50 to 53 | 22 | ci-gitlab-security, ci-cross-platform (50–53) |
| `supply-chain.md` | GL-SEC-15 to 22 | 8 | ci-gitlab-security |
| `functions.md` | GL-FUNC-01 to 17 | 17 | ci-gitlab-functions |
| `lint-and-local.md` | GL-GATE-01 to 17; GL-FLOW-61 | 18 | ci-testing, ci-diagnose (61), ci-structure (GATE-11 amendment) |
| `references/facts.md` | GL-F01 to GL-F51 | — | all GitLab consolidations, ci-testing |

Sum: 13 + 9 + 17 + 10 + 10 + 9 + 7 + 22 + 8 + 17 + 18 = 140. Add the 1 retired ID to get 141, which equals INPUT 10, COMP 10, CAT 17, FLOW 40, SEC 30, FUNC 17 and GATE 17.

The dual-ID rows GHA-FLOW-57/GL-FLOW-52, -58/-53 and -59/-54 appear once in each reference skill, each under its own ID. The row text is the same, and each copy names its twin ID.

**Wrong and right snippets:**

- **`rules-and-workflow.md`**
  - `only: [main]` → `rules: - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH` (FLOW-01).
  - Push and MR rules with no `workflow:` → the four-rule MR-mode block (FLOW-03).
  - `if: $CI_PIPELINE_SOURCE == "merge_request"` → `"merge_request_event"` (FLOW-10).
  - A merge-gating test with `changes:` only → an always-present job (FLOW-11, 20).
  - A blocking manual gate without `allow_failure: false` → explicit (FLOW-09).
  - The GL-FLOW-19 context-matrix table template, five rows.
- **`includes-and-reuse.md`**
  - An override of an included `script:` that expects an append → `!reference [.base, script]` plus the new lines (FLOW-12).
  - `<<: *anchor` across files → `extends:` (FLOW-13).
  - `variables: {}` → a hidden job without the key (FLOW-14).
  - `project: $MYVAR` in `include:` → an include-time variable (FLOW-17).
  - `MODE: 0755` → `MODE: "0755"`, and `- echo Result: ok` → `- 'echo Result: ok'` (FLOW-18).
- **`run-control.md`**
  - `needs: [build]` on a removable job → `needs: [{job: build, optional: true}]` (FLOW-15).
  - `trigger: include: child.yml` → plus `strategy: mirror` (FLOW-21).
  - A child with `merge_request_event` rules → `if: $CI_PIPELINE_SOURCE == "parent_pipeline"` (FLOW-22).
  - `resource_group: $CI_COMMIT_REF_SLUG` on prod → `resource_group: production` (FLOW-28).
  - `retry: 2` → `retry: {max: 1, when: [runner_system_failure, runner_external_dependency_failure, runner_interrupted]}` (FLOW-32, 60).
  - The ancestry job with the explicit refspec fetch (FLOW-50).
- **`inputs.md`**
  - `flag: {default: false}` → `type: boolean` (INPUT-01).
  - `regex: /^v\d+$/` → `regex: ^v[0-9]+$` (INPUT-05).
  - `default: $[[ component.version ]]` in `spec:` → resolve it in the body (INPUT-06).
  - `if: $[[ inputs.flag ]] == true` → `if: '"$[[ inputs.flag ]]" == "true"'` (INPUT-07).
- **`components.md`**
  - A top-level `stages:` in a template → none (COMP-02).
  - A fixed job name `build:` → `'$[[ inputs.job_prefix ]]-build':` (COMP-03).
  - `gitlab.example.com/...` → `$CI_SERVER_FQDN/...` (COMP-05).
  - `image: alpine:latest` → `image: $[[ inputs.image ]]` with a concrete default (COMP-06).
- **`catalog-release.md`**
  - A self-test that includes `@main` → `@$CI_COMMIT_SHA` (CAT-01).
  - The release job with `registry.gitlab.com/gitlab-org/release-cli:latest` → `registry.gitlab.com/gitlab-org/cli:v1.138.0` (CAT-05).
  - An unanchored tag rule → `SEMVER_TAG` (CAT-06).
  - A hand-kept README input table → generated between markers (CAT-09).
- **`consuming-components.md`**
  - `component: …/x@~latest` → `@<40-hex> # 1.4.2` (CAT-10, 11).
  - `include: remote: https://…` → vendored `include:local` (CAT-12).
  - `include: project: x file: y.yml` with no `ref` → `ref: refs/tags/v1.2.3` or a SHA (CAT-13).
  - The Renovate `customManagers` JSON from GL-CAT-16.
- **`tokens-and-secrets.md`**
  - `CI_JOB_JWT_V2` → `id_tokens: AWS_TOKEN: {aud: sts.amazonaws.com}` (SEC-01).
  - A `sub`-only trust policy → `project_id` plus `ref_protected` conditions (SEC-03, 04).
  - A deploy job without rules → the two-line MR exclusion plus `cache: []` (SEC-05).
  - `echo $TOKEN | base64` → nothing printed (SEC-09).
  - `TOKEN: $PROD_TOKEN` on a multi-project trigger → `inherit: variables: false` (SEC-13).
  - `.gitlab/duo/agent-config.yml` whose `setup_script` reads `$CI_MERGE_REQUEST_TITLE` → no derived input (SEC-50).
- **`supply-chain.md`**
  - `cache: key: $CI_COMMIT_REF_NAME` → `$CI_COMMIT_REF_SLUG` (SEC-16).
  - `image: python` → `python:3.13.1@sha256:…` (SEC-18, 19).
  - `curl -sSL … | sh` → a download plus `sha256sum -c` (SEC-22).
  - An untagged job → `tags:` (SEC-20).
- **`functions.md`**
  - `step: gitlab.com/x/steps/greet@v1` → `func: registry.example.com/x/greet:1.2.3` (FUNC-02, 08).
  - `script: echo ${{ inputs.name }}` → `env: NAME: ${{ inputs.name }}` plus `"$NAME"` (FUNC-05).
  - `${{ env.CI_COMMIT_SHA }}` → `${{ vars.CI_COMMIT_SHA }}` (FUNC-06).
  - `func.yml` with `description:` under an input → `type`, `default` and `sensitive` only (FUNC-07).
  - `docker push` of a function → the `oci/build` plus `oci/publish` builtins (FUNC-09).
  - Each file opens with the Experiment banner [GL-F37].
- **`lint-and-local.md`**
  - `check-jsonschema` on `templates/x.yml` → a consumer pipeline under gitlab-ci-local (GATE-03).
  - `gitlab-ci-local --list --validate-dependency-chain` → its own invocation (GATE-04).
  - `allow_failure: true` on the lint job → `allow_failure: exit_codes: 3` (GATE-05).
  - A `CI_JOB_TOKEN` lint call → `PRIVATE-TOKEN` with `read_api` (GATE-13).
  - `glab ci lint` in a gate job → desk only, with `--dry-run --ref` (GATE-14).
  - `glab ci status` → `--fail-on-manual blocking` (FLOW-61).

**Retired-ID sentence**, in `catalog-release.md`: "GL-CAT-03 is retired: merged into GL-FLOW-21."

### 3.5 `references/facts.md`, both skills

The shape follows `skills/telemetry-quality-reference/references/facts.md`:
- Frontmatter has `title` and `summary`.
- Then the H1, an intro, and the Contents line.
- Then `## Dates and Versions`, `## Refresh` and `## Registry`, the last under the column sentence.
- Then `## Notes`.

The columns are exactly `id, platform, fact, value, url, source_date, verified, refresh_days, provenance, expect`:
- `verified` is `2026-12-11` on every row.
- `refresh_days` is 30 for tool versions, Experiment or Beta features and near dates; 90 for documented defaults and limits; 180 for stable paths, CVEs and past dates.
- `provenance` is one of `platform`, `authority`, `independent` or `vendor`.
- `expect` is a short literal that the author confirms is on the fetched page. When the page cannot be fetched during authoring, the author picks the literal from the consolidation's quote and adds a Notes line saying so.
- A cell that needs `|` writes `\|`.
- `facts_check.py --today 2000-01-01` must pass.

**GHA facts** (`platform` column: `github`, `actionlint`, `zizmor`, `shellcheck`, `check-jsonschema`, `schemastore`, `act`, `codeql`, `scorecard`, `octoscan`, `claude-code-action` or `gh-aw`):

| id | fact | value | url | source_date | refresh | prov | expect |
|---|---|---|---|---|---|---|---|
| GHA-F01 | actionlint latest release | 1.7.12; no release since | https://github.com/rhysd/actionlint/releases | 2026-03-30 | 30 | independent | `1.7.12` |
| GHA-F02 | actionlint 1.7.12 linux_amd64 sha256 | `8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8` | https://github.com/rhysd/actionlint/releases/tag/v1.7.12 | 2026-03-30 | 180 | independent | `linux_amd64` |
| GHA-F03 | actionlint 1.7.12 rejects valid syntax | `cache-mode`, `concurrency.queue`, background-step family, `$/` (two messages), `ubuntu-26.04(-arm)`, scopes `code-quality`, `copilot-requests`, `vulnerability-alerts`; accepts `node20` | https://github.com/rhysd/actionlint/pull/732 | 2026-12-11 | 30 | independent | `self` |
| GHA-F04 | zizmor latest release | 1.33.1 | https://github.com/zizmorcore/zizmor/releases | 2026-11-22 | 30 | independent | `1.33.1` |
| GHA-F05 | zizmor exit codes | 0 clean; 11 to 14 by highest severity; 1 error; 2 usage; 3 no inputs; SARIF forces 0 | https://docs.zizmor.sh/usage/ | 2026-12-11 | 90 | independent | `exit` |
| GHA-F06 | zizmor online-only audits | `impostor-commit`, `known-vulnerable-actions`, `ref-confusion`, `stale-action-refs`; no token means offline with one WARN | https://docs.zizmor.sh/audits/ | 2026-12-09 | 90 | independent | `impostor-commit` |
| GHA-F07 | zizmor checkout audit ident | `unsafe-checkout` in code; `ignore[dangerous-checkout]` is a no-op | https://raw.githubusercontent.com/zizmorcore/zizmor/v1.33.1/crates/zizmor/src/audit/dangerous_checkout.rs | 2026-11-22 | 180 | independent | `unsafe-checkout` |
| GHA-F08 | zizmor `dependabot-cooldown` threshold; `secrets-outside-env` persona | 7 days; auditor only since 1.24.0 | https://docs.zizmor.sh/audits/ | 2026-12-09 | 90 | independent | `dependabot-cooldown` |
| GHA-F09 | shellcheck latest | 0.12.0 | https://github.com/koalaman/shellcheck/releases | 2026-12-11 | 90 | independent | `0.12.0` |
| GHA-F10 | check-jsonschema | 0.40.0 | https://github.com/python-jsonschema/check-jsonschema/blob/main/CHANGELOG.rst | 2026-11-27 | 30 | independent | `0.40.0` |
| GHA-F11 | SchemaStore `github-action.json` | blob `659b89cf`, 31027 bytes; `runs.using` enum lists node12, node16, node20, node24 | https://github.com/SchemaStore/schemastore/blob/master/src/schemas/json/github-action.json | 2026-12-11 | 90 | independent | `node24` |
| GHA-F12 | act | 0.2.99; with no `-P` a run used `node:16-buster-slim` | https://api.github.com/repos/nektos/act/releases/latest | 2026-11-28 | 30 | independent | `v0.2.99` |
| GHA-F13 | CodeQL for Actions | CLI 2.27.6, `codeql/actions-queries` 0.6.41 | https://github.com/github/codeql-cli-binaries/releases | 2026-11-24 | 30 | platform | `2.27.6` |
| GHA-F14 | `cache-mode` | GA 2026-09-10; `read`, `write`, `write-only`, `none`; github.com only | https://blog.github.com/changelog/2026-09-10-control-github-actions-cache-access-with-cache-mode/ | 2026-09-10 | 180 | platform | `cache-mode` |
| GHA-F15 | cache default by trigger | `write` on the default branch only for push, workflow_dispatch, repository_dispatch, delete, registry_package, page_build, schedule; other default-branch events `read` | https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching | 2026-12-11 | 90 | platform | `cache` |
| GHA-F16 | `pull_request_target` default block | public repos, enforced from 2026-12-02; enforcement not observed | https://blog.github.com/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/ | 2026-11-02 | 30 | platform | `pull_request_target` |
| GHA-F17 | PRT runs from the default branch | effective 2025-12-08 | https://blog.github.com/changelog/2025-11-07-actions-pull_request_target-and-environment-branch-protections-changes/ | 2025-11-07 | 180 | platform | `pull_request_target` |
| GHA-F18 | checkout fork guard | v7.0.0 2026-06-18; backports 2026-07-20 in v2.8.0, v3.7.0, v4.4.0, v5.1.0, v6.1.0; opt-out `allow-unsafe-pr-checkout` | https://blog.github.com/changelog/2026-06-18-safer-pull_request_target-defaults-for-github-actions-checkout/ | 2026-06-18 | 180 | platform | `allow-unsafe-pr-checkout` |
| GHA-F19 | immutable OIDC `sub` | `repo:OWNER@ID/REPO@ID:…` default for repos created, renamed or transferred after 2026-07-15 | https://blog.github.com/changelog/2026-04-23-immutable-subject-claims-for-github-actions-oidc-tokens/ | 2026-04-23 | 180 | platform | `immutable` |
| GHA-F20 | `artifact-metadata` permission | GA 2026-01-13; hyphenated key | https://blog.github.com/changelog/2026-01-13-new-fine-grained-permission-for-artifact-metadata-is-now-generally-available/ | 2026-01-13 | 180 | platform | `artifact` |
| GHA-F21 | workflow lockfile | GA 2026-10-28; `.github/workflows/actions.lock` | https://blog.github.com/changelog/2026-10-28-github-actions-workflow-lockfiles-are-generally-available/ | 2026-10-28 | 90 | platform | `lockfile` |
| GHA-F22 | Dependabot default cooldown | 3 days for version updates since 2026-07-14 | https://blog.github.com/changelog/2026-07-14-dependabot-version-updates-introduce-default-package-cooldown/ | 2026-07-14 | 90 | platform | `cooldown` |
| GHA-F23 | immutable releases | GA 2025-10-28, new releases only | https://blog.github.com/changelog/2025-10-28-immutable-releases-are-now-generally-available/ | 2025-10-28 | 180 | platform | `immutable` |
| GHA-F24 | Trivy compromise | 2026-03-19, CVE-2026-33634, 76 of 77 `trivy-action` tags force-pushed | https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23 | 2026-03-19 | 180 | authority | `CVE-2026-33634` |
| GHA-F25 | tj-actions compromise | 2025-03-14, CVE-2025-30066 | https://github.com/advisories/GHSA-mrrh-fwg8-r2c3 | 2025-03-15 | 180 | authority | `CVE-2025-30066` |
| GHA-F26 | pypi-publish advisory | GHSA-5xjx-3w67-w9x9, `<= 1.14.2`, fixed 1.14.3 | https://github.com/advisories/GHSA-5xjx-3w67-w9x9 | 2026-10-30 | 180 | authority | `1.14.3` |
| GHA-F27 | job timeout default | 360 minutes | https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | 2026-12-11 | 90 | platform | `360` |
| GHA-F28 | timeout conclusion | job `cancelled` with annotation "exceeded the maximum execution time"; `timed_out` not observed (15 of 15) | https://github.com/python/cpython/actions/runs/48710342400/job/149732329276 | 2026-12-11 | 90 | platform | `maximum execution time` |
| GHA-F29 | `ubuntu-latest` and 26.04 labels | Ubuntu 26.04; `ubuntu-26.04`, `ubuntu-26.04-arm` GA 2026-09-17 | https://blog.github.com/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration/ | 2026-09-17 | 30 | platform | `26.04` |
| GHA-F30 | `ubuntu-22.04` retirement | 2027-04-17, brownouts from 2027-03-23 | https://github.com/actions/runner-images/issues/14254 | 2026-09-17 | 30 | platform | `22.04` |
| GHA-F31 | `concurrency.queue` | `single` or `max` (100 pending); `max` with `cancel-in-progress: true` invalid; github.com since 2026-05-07 | https://github.blog/changelog/2026-05-07-github-actions-concurrency-groups-now-allow-larger-queues | 2026-05-07 | 90 | platform | `queue` |
| GHA-F32 | background steps | since 2026-06-25; not in a composite; runner v2.335.0 | https://github.blog/changelog/2026-06-25-actions-steps-can-now-be-run-in-parallel | 2026-06-25 | 90 | platform | `parallel` |
| GHA-F33 | `$/` self-repository syntax | 2026-07-30; runner 2.336.0 workflows, 2.338.0 action manifests; not GHES | https://blog.github.com/changelog/2026-07-30-reference-same-repository-actions-with-self-repository-syntax/ | 2026-07-30 | 90 | platform | `self-repository` |
| GHA-F34 | Node 20 runtime | retired 2026-09-23; JavaScript actions run on Node 24 | https://blog.github.com/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/ | 2026-09-23 | 180 | platform | `Node 20` |
| GHA-F35 | reusable-workflow limits | 10 levels, 50 unique per top-level file | https://blog.github.com/changelog/2025-11-06-new-releases-for-github-actions-november-2025/ | 2025-11-06 | 180 | platform | `50` |
| GHA-F36 | Actions runner latest | v2.339.0 | https://github.com/actions/runner/releases | 2026-12-10 | 30 | platform | `v2.339.0` |
| GHA-F37 | YAML anchors | since 2025-09-18; merge keys unsupported | https://blog.github.com/changelog/2025-09-18-actions-yaml-anchors-and-non-public-workflow-templates/ | 2025-09-18 | 180 | platform | `anchors` |
| GHA-F38 | `schedule` platform rules | default branch only; 5-minute minimum; delays at load; 60-day inactivity disable on public repos | https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | 2026-12-11 | 90 | platform | `schedule` |
| GHA-F39 | path-filter diff caps | over 1,000 commits always runs; matches past 3,000 files do not run | https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#git-diff-comparisons | 2026-12-11 | 90 | platform | `3,000` |
| GHA-F40 | artifact majors and retention | upload v7, download v8; default retention 90; v3 dead 2025-01-30 | https://github.com/actions/upload-artifact | 2026-12-11 | 30 | platform | `retention` |
| GHA-F41 | `actions/cache` | v6 current; v1 and v2 dead since 2025-02-01 | https://github.com/actions/cache | 2026-12-11 | 30 | platform | `cache` |
| GHA-F42 | current first-party majors | checkout v7.0.1, cache v6.1.0, setup-node v7.2.0, github-script v9.0.0, attest-build-provenance v4.2.2 | https://api.github.com/repos/actions/checkout/releases/latest | 2026-12-11 | 30 | platform | `v7.0.1` |
| GHA-F43 | claude-code-action defaults | `allowed_bots` and `allowed_non_write_users` empty; `restrict_untrusted_prs: true` | https://github.com/anthropics/claude-code-action/blob/main/docs/usage.md | 2026-12-11 | 30 | vendor | `allowed_non_write_users` |
| GHA-F44 | gh-aw | GA 2026-10-28; latest v1.4.8 | https://github.com/github/gh-aw | 2026-12-05 | 30 | platform | `gh-aw` |
| GHA-F45 | Copilot setup steps | six honoured keys; `timeout-minutes` at most 59 | https://docs.github.com/en/copilot/how-tos/use-copilot-agents/coding-agent/customize-the-agent-environment | 2026-12-11 | 90 | platform | `copilot-setup-steps` |
| GHA-F46 | Scorecard | 5.7.0; an immutable-release tag counts as pinned | https://github.com/ossf/scorecard/blob/main/docs/checks.md | 2026-11-19 | 90 | independent | `Pinned-Dependencies` |
| GHA-F47 | octoscan `prompt-injection` rule | HEAD `e14a93f` only; 0.1.x binaries lack it | https://github.com/synacktiv/octoscan | 2026-12-01 | 30 | independent | `prompt-injection` |

**GL facts** (`platform` column: `gitlab`, `gitlab-runner`, `step-runner`, `glab`, `gitlab-ci-local`, `yamllint`, `check-jsonschema`, `checkov`, `kics` or `renovate`):

| id | fact | value | url | source_date | refresh | prov | expect |
|---|---|---|---|---|---|---|---|
| GL-F01 | `spec:inputs`; pipeline-level inputs | GA 17.0; 17.11 | https://docs.gitlab.com/ci/inputs/ | 2026-12-11 | 180 | platform | `spec:inputs` |
| GL-F02 | `spec:inputs:rules`; `posix_escape`; component context | 18.7; 18.6; GA 18.7 | https://docs.gitlab.com/ci/yaml/#speccomponent | 2026-12-11 | 180 | platform | `component` |
| GL-F03 | interpolation functions | `default()` GA 19.7 (flag 19.6); `split()` 19.2; array index GA 18.11; `options` on arrays 19.0 | https://docs.gitlab.com/ci/inputs/#default | 2026-12-11 | 90 | platform | `default` |
| GL-F04 | interpolation limits | 3 functions per block; block under 1 KB; 50 `options` per input | https://docs.gitlab.com/ci/inputs/ | 2026-12-11 | 180 | platform | `functions` |
| GL-F05 | input limits | 500 per `spec:inputs` section; 20 inputs per pipeline run | https://docs.gitlab.com/ci/yaml/#specinputs | 2026-12-11 | 90 | platform | `inputs` |
| GL-F06 | component limits | 100 per project (since 18.5); `spec` up to 256 KiB (19.7) | https://docs.gitlab.com/ci/components/ | 2026-12-11 | 90 | platform | `100` |
| GL-F07 | `component.*` in input defaults | not interpolated, by design | https://gitlab.com/gitlab-org/gitlab/-/work_items/601160 | 2026-06-02 | 180 | platform | `component` |
| GL-F08 | partial versions and `~latest` | Catalog-published only; never pre-releases | https://docs.gitlab.com/ci/components/#component-versions | 2026-12-11 | 180 | platform | `~latest` |
| GL-F09 | Catalog tag acceptance (CE 19.6.3, measured) | accepts `1.0.0`, `v1.0.0`, `1.0.1-rc.1`, `1.0.0+build.1`; rejects `1.0` (422) | https://docs.gitlab.com/ci/components/ | 2026-12-11 | 90 | platform | `semantic` |
| GL-F10 | tag and version mutability (measured) | delete plus re-push moves `@x.y.z`; tag delete deletes the release | https://docs.gitlab.com/user/project/releases/ | 2026-12-11 | 90 | platform | `release` |
| GL-F11 | release-cli | deprecated 18.0; removal 20.0 (2027-08-18) | https://docs.gitlab.com/user/project/releases/release_cli/ | 2026-12-11 | 90 | platform | `deprecated` |
| GL-F12 | glab image | `registry.gitlab.com/gitlab-org/cli:v1.138.0` | https://registry.gitlab.com/v2/gitlab-org/cli/tags/list | 2026-12-09 | 30 | platform | `v1.138.0` |
| GL-F13 | `release:` keyword tooling | needs glab v1.58.0 or later on `$PATH` | https://docs.gitlab.com/user/project/releases/#gitlab-cli-version-requirement | 2026-12-11 | 180 | platform | `1.58.0` |
| GL-F14 | `include:integrity` | 17.9, `remote` only | https://docs.gitlab.com/ci/yaml/#includeintegrity | 2026-12-11 | 180 | platform | `integrity` |
| GL-F15 | `include:cache` | experiment 18.9, GA 19.0; 1 hour default, 1 day max | https://docs.gitlab.com/ci/yaml/ | 2026-12-11 | 180 | platform | `cache` |
| GL-F16 | include limits | 150 per pipeline, duplicates counted; 30 s to resolve | https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md | 2026-12-11 | 90 | platform | `150` |
| GL-F17 | `only`/`except` | deprecated, no removal milestone | https://docs.gitlab.com/ci/yaml/deprecated_keywords/ | 2026-12-11 | 90 | platform | `only` |
| GL-F18 | `rules:changes` | 50 patterns per section; `changes:regexp` 19.2, 255 characters | https://docs.gitlab.com/ci/yaml/ | 2026-12-11 | 90 | platform | `changes` |
| GL-F19 | `trigger:strategy` | `mirror` 18.2; `depend` "not recommended"; default success once the child exists | https://docs.gitlab.com/ci/yaml/#triggerstrategy | 2026-12-11 | 180 | platform | `mirror` |
| GL-F20 | downstream limits | 2 child levels; 1000 downstream per hierarchy | https://docs.gitlab.com/ci/pipelines/downstream_pipelines/ | 2026-12-11 | 180 | platform | `child` |
| GL-F21 | `trigger:forward` defaults | `yaml_variables: true`, `pipeline_variables: false` | https://docs.gitlab.com/ci/yaml/#trigger | 2026-12-11 | 180 | platform | `forward` |
| GL-F22 | cancel defaults | `interruptible: false`; `on_new_commit: conservative`; `on_job_failure: none` | https://docs.gitlab.com/ci/yaml/#interruptible | 2026-12-11 | 180 | platform | `interruptible` |
| GL-F23 | project timeout | default 60 min; runner `maximum_timeout` caps every job | https://docs.gitlab.com/ci/pipelines/settings/ | 2026-12-11 | 180 | platform | `timeout` |
| GL-F24 | `retry` | `max` 0 to 2; legacy `when` values deprecated 19.1, removal 20.0 | https://docs.gitlab.com/update/deprecations/ | 2026-12-11 | 90 | platform | `retry` |
| GL-F25 | 19.1 failure-reason split | registry and DNS failures move to `runner_external_dependency_failure` | https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md | 2026-12-11 | 90 | platform | `runner_external_dependency_failure` |
| GL-F26 | `resource_group` process modes | API only; default `unordered` | https://docs.gitlab.com/api/resource_groups/ | 2026-12-11 | 180 | platform | `process_mode` |
| GL-F27 | merge settings defaults | `only_allow_merge_if_pipeline_succeeds` and `allow_merge_on_skipped_pipeline` both `false` on a new CE 19.6.3 project | https://docs.gitlab.com/user/project/merge_requests/auto_merge/ | 2026-12-11 | 90 | platform | `pipeline` |
| GL-F28 | `CI_JOB_JWT*` | removed in 17.0 | https://docs.gitlab.com/update/deprecations/ | 2026-12-11 | 180 | platform | `CI_JOB_JWT` |
| GL-F29 | job token JWT default | no milestone for an all-project default | https://docs.gitlab.com/ci/jobs/ci_job_token/ | 2026-12-11 | 30 | platform | `JWT` |
| GL-F30 | job-token Git push | same-project GA 18.4, cross-project 19.1; a job-token push starts no pipeline | https://docs.gitlab.com/ci/jobs/ci_job_token/ | 2026-12-11 | 90 | platform | `push` |
| GL-F31 | `sub` components | fresh default `["project_path","ref_type","ref"]`; array order is segment order (measured) | https://docs.gitlab.com/ci/secrets/id_token_authentication/ | 2026-12-11 | 90 | platform | `sub` |
| GL-F32 | AWS condition keys | GitLab.com: `sub`, `aud`, `project_id`, `namespace_id`, `ref_protected`, `pipeline_source`; self-managed: `sub` and `aud` only | https://docs.gitlab.com/ci/cloud_services/aws/ | 2026-12-11 | 90 | platform | `project_id` |
| GL-F33 | pipeline-variable role default | docs say `maintainer` on self-managed; fresh CE 19.6.3 measured `developer` | https://docs.gitlab.com/ci/variables/ | 2026-12-11 | 30 | platform | `pipeline variables` |
| GL-F34 | Secrets Manager | GA 19.5, Premium and Ultimate | https://docs.gitlab.com/ci/secrets/secrets_manager/ | 2026-12-11 | 30 | platform | `Secrets Manager` |
| GL-F35 | cache `-protected` suffix | set when the ref is protected, or when a Maintainer or Owner starts the pipeline | https://docs.gitlab.com/ci/caching/ | 2026-12-11 | 90 | platform | `protected` |
| GL-F36 | hosted untagged default | `saas-linux-small-amd64`, image `ruby:3.1` | https://docs.gitlab.com/ci/runners/hosted_runners/linux/ | 2026-12-11 | 90 | platform | `small` |
| GL-F37 | GitLab Functions status | Experiment; OCI loading floor Runner 18.9 | https://docs.gitlab.com/ci/functions/ | 2026-12-11 | 30 | platform | `Experiment` |
| GL-F38 | step-runner releases | v0.46.0 latest (2026-11-27); v0.47.0 in CHANGELOG only | https://gitlab.com/api/v4/projects/52469398/releases | 2026-12-11 | 30 | platform | `v0.46.0` |
| GL-F39 | Runner bundle | Runner 19.6.2 helper embeds step-runner 0.46.0; `exec` subcommand absent | https://gitlab.com/gitlab-org/gitlab-runner/-/releases | 2026-12-02 | 30 | platform | `19.6` |
| GL-F40 | Duo prompt-injection detection default | "Log only" | https://docs.gitlab.com/user/duo_agent_platform/security_threats/ | 2026-12-11 | 30 | platform | `Log only` |
| GL-F41 | Duo custom flows | GA 19.2; pipeline-event triggers introduced 18.9 | https://docs.gitlab.com/user/duo_agent_platform/flows/custom/ | 2026-12-11 | 90 | platform | `flows` |
| GL-F42 | yamllint | 1.38.0 | https://pypi.org/project/yamllint/ | 2026-12-11 | 30 | independent | `1.38.0` |
| GL-F43 | gitlab-ci-local | 4.78.0; no `run:`, `workflow:rules` suppression, `resource_group` or `timeout` | https://github.com/firecow/gitlab-ci-local/releases | 2026-12-08 | 30 | independent | `4.78.0` |
| GL-F44 | `glab ci lint` | glab 1.138.0 always POSTs (needs `api`); exit 0 valid, 1 everything else | https://gitlab.com/gitlab-org/cli/-/raw/v1.138.0/internal/commands/ci/lint/lint.go | 2026-12-09 | 90 | platform | `lint` |
| GL-F45 | lint API authentication | `ci_lint_api_require_authentication` introduced 19.6; `false` on a fresh CE 19.6.3 | https://docs.gitlab.com/api/lint/ | 2026-12-11 | 90 | platform | `lint` |
| GL-F46 | Checkov GitLab checks | 3.4.14; CKV_GITLABCI_3 always passes | https://www.checkov.io/5.Policy%20Index/gitlab_ci.html | 2026-12-11 | 90 | independent | `CKV_GITLABCI` |
| GL-F47 | KICS incidents | GitHub Action compromised 2026-03-23; Docker tags overwritten 2026-04-22 | https://wiz.io/blog/teampcp-attack-kics-github-action | 2026-03-23 | 180 | independent | `KICS` |
| GL-F48 | measured stack | CE 19.6.3, runner 19.6.2 (docker, Linux amd64); gitlab.com 19.7 not measured | https://hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?page_size=50&name=19. | 2026-12-11 | 30 | platform | `19.6.3` |
| GL-F49 | Renovate on components | 45.28.5: tag pins bumped; `@<sha> # x.y.z` skipped without a custom manager | https://docs.renovatebot.com/modules/manager/gitlabci/ | 2026-12-11 | 30 | independent | `gitlabci` |
| GL-F50 | pipeline limits | `needs` 50 per job; `extends` depth 11; YAML 2 MB, depth 100 | https://docs.gitlab.com/administration/cicd/limits/ | 2026-12-11 | 180 | platform | `needs` |
| GL-F51 | check-jsonschema | 0.40.0; vendored GitLab schema refreshed 2026-11-27 | https://github.com/python-jsonschema/check-jsonschema/blob/main/CHANGELOG.rst | 2026-11-27 | 30 | independent | `0.40.0` |

A facts author may add rows that a depth author cites, but must not renumber. A row's `expect` must match the fetched text. If it does not, the author corrects the value and records the correction in Notes.

## 4 checks

### 4.1 Contract, shared by both reference skills

**awk scripts:**
- POSIX awk, run under gawk, mawk and busybox awk.
- Read the files named on the command line.
- Print `FILE:LINE: message` per finding, or `FILE: message` for a file-level finding.
- Print nothing when clean.
- Configurable patterns arrive through `ENVIRON`.
- Line one is a comment naming the rule IDs, the scope limit (for example "2-space job indent") and the observation date from the consolidation.

**`selftest.sh`, one per reference skill:**
- POSIX sh. It `cd`s to its own directory and uses `AWK="${AWK:-awk}"`.
- For every `fixtures/<stem>/` that belongs to an awk check, it runs `"$AWK" -f <stem>.awk bad.*` and compares stdout byte for byte with `bad.expected`. It then runs the check on `good.*`, which must print nothing.
- For every `.sh` check, it runs `sh <name>.sh --self-test`.
- It prints `selftest ok: N checks` and exits 0. Otherwise it prints the first mismatch and exits 1.
- The author runs it under `dash`, `busybox sh`, and with `AWK=mawk` and `AWK='busybox awk'` before finishing.

**`.sh` checks:**
- POSIX sh, with no bashisms.
- Normal mode reads file arguments. With no arguments, they list files with `git ls-files -z --cached --others --exclude-standard -- ':(glob)…'`.
- Exit 0 clean, 1 findings, 2 usage or did not run. A did-not-run prints `did not run: <reason>`.
- `--self-test` runs the check on its fixtures and exits 0 or 1. It never needs the network, git history or Docker.
- `$(...)` is allowed inside scripts. The no-`$(...)` dialect binds rule cells, not scripts.

**`.py` checks:**
- stdlib only, Python 3.11, run as `python3 -I`.
- `--help` works.
- Exit 0 clean, 1 findings, 2 usage or a file it could not read (reported as `did not run: FILE: reason`).
- `--self-test` runs over `checks/fixtures/<stem>/`.
- ruff-clean under the repository's `ruff.toml` (py311, line 100), with no `subprocess`.

**Fixtures:**
- Each check has `checks/fixtures/<stem>/` holding `bad.*`, `good.*` and `bad.expected`.
- The bad file plants exactly the defects the consolidation observed red. The good file is the observed green twin.
- No fleet names appear in fixtures; use `example-org/example-repo`. The leak scan in 7.4 covers fixtures.
- Line endings are LF.

**Only observed checks ship.** Each script below cites the consolidation verification that was watched red and green. A verification that has no such record stays a cell (form (a) or (b)) or a reading heuristic (form (d)).

### 4.2 `skills/github-actions-quality-reference/checks/`

| Script | Verifies | Source and observation | Fixtures (`fixtures/<stem>/`) |
|---|---|---|---|
| `file_gate.awk` | the generic two-stage filter (HAS, ALSO, LACKS, FOLD) | copied byte for byte from `skills/code-docs-reference/checks/file_gate.awk`, with header kept | `bad.txt` (HAS without LACKS, printed), `good.txt` (LACKS present, silent), `bad.expected` |
| `job_permissions.awk` | GHA-TOK-01 every job; also used by GHA-AGENT-05 | ci-gha-security GHA-TOK-01 awk; observed: printed `root-only.yml: noblock:` and `wr.yml: a:`, silent on twin | `bad.yml` (two jobs, one without `permissions:`), `good.yml` |
| `tag_release.awk` | GHA-FLOW-50 | ci-structure GHA-FLOW-50: tag-trigger awk plus the two `grep -q` checks and the fail-open grep, folded into one awk that prints `FILE: no ancestry`, `FILE: no full fetch`, `FILE:LINE: fail-open ancestry test`; observed: 10 tag files vs 25 loose, quiet on `workflow_dispatch: inputs: tags:`, red on `[ $? -eq 1 ]` | `bad.yml` (tag trigger, shallow, `[ $? -eq 1 ]`), `good.yml`, plus `dispatch.yml` silent (add it to `good.*` run) |
| `composite_outputs.awk` | GHA-UNIT-05 | ci-gha-reuse UNIT-05 awk (revision C-05) | `bad.yml` (composite output without `value:`), `good.yml` |
| `composite_prepost.awk` | GHA-UNIT-11 | ci-gha-reuse UNIT-11 awk (revision C-11) | `bad.yml` (composite `post:`), `good.yml` |
| `agent_prompt.awk` | GHA-AGENT-01 | ci-cross-platform AGENT-01 awk, verbatim logic; observed under gawk 5.2.1, mawk, busybox awk: six red forms, green twin with a precheck `env:` | `bad.yml` (the six red forms), `good.yml` |
| `copilot_setup.awk` | GHA-AGENT-12 | ci-cross-platform AGENT-12 awk; observed red on job-level `env:`/`needs:` (2- and 4-space) and a second job | `bad.yml`, `good.yml` |
| `docker_final_stage.sh` | GHA-UNIT-15 | ci-gha-reuse UNIT-15 (the `toupper($1)` awk plus the Dockerfile lookup from `runs.image`); rewrite its `while read` as POSIX sh | `fixtures/docker_final_stage/bad/{action.yml,Dockerfile}`, `good/…` |
| `local_actions.sh` | GHA-PIN-06 | ci-gha-supply-chain PIN-06 verification (line 112 block): every `uses: ./x` names a directory git tracks with an `action.y(a)ml` | `bad/` (a `uses: ./missing` workflow), `good/` (with the committed action) — the self-test builds a temporary git repository from the fixture tree with `git init -q`, which is allowed because it is local and offline |
| `selftest.sh` | runs all of the above | — | — |

GHA-AGENT-10's precheck is not shipped. See decision 0.4.

### 4.3 `skills/github-actions-quality-reference/templates/`

Names avoid `templates/*.yml`, which would load the GitLab rule. Use `.yaml`, or a subdirectory.

| Template | Holds | Rows |
|---|---|---|
| `actionlint.yaml` | the staleness shim. `self-hosted-runner.labels` holds `ubuntu-26.04` and `ubuntu-26.04-arm`. There is one `paths` ignore each for `cache-mode`, `concurrency.queue`, the three scopes, and the two anchored `$/` messages. Each entry has a comment naming its keyword and deletion trigger ("delete at the actionlint release that accepts X") | GHA-GATE-03, GHA-FLOW-27 |
| `zizmor.yaml` | `rules:` with `disable: true` only for `anonymous-definition`, `undocumented-permissions` and `concurrency-limits`; a commented `self-repository` exception stanza | GHA-GATE-06, 07 |
| `lint-workflow.yaml` | a complete `pull_request` lint workflow. It has root `permissions: {}`, `contents: read`, SHA-pinned checkout (`# v7.0.1` with a `<40-hex>` comment telling the adopter to resolve it), `persist-credentials: false` and `timeout-minutes: 10`. It downloads actionlint with the sha256 check [GHA-F02], checks for shellcheck, and runs zizmor online with `GH_TOKEN` fail-closed, the schema layer, the GATE-10 greps and the three report lines | GHA-GATE-01..11, 15 |
| `gate-job.yaml` | the aggregate gate job using `printf '%s' "$NEEDS" \| jq -e …` | GHA-FLOW-01 |
| `release-verify.yaml` | the tag-push verify job | GHA-FLOW-50 |
| `dependabot.yaml` | a `github-actions` ecosystem block with `cooldown: default-days: 7` and grouped updates | GHA-PIN-07, 08 |

SHA placeholders in templates are written as YAML comments plus a literal `0000000000000000000000000000000000000000`. The comment tells the reader to resolve the SHA with `gh api`. Never fill in a real-looking invented SHA.

### 4.4 `skills/gitlab-ci-quality-reference/checks/`

| Script | Verifies | Source and observation | Fixtures |
|---|---|---|---|
| `file_gate.awk` | generic filter | copied byte for byte from code-docs-reference | as 4.2 |
| `gljobs.awk` | GL-FLOW-21, 23, 26, 27, 29, 31, 32, 33 | ci-gitlab-pipelines `gljobs` awk body, verbatim; observed 8 findings on the cancel-timeout-retry wrong fixture and 0 on the twin, 7 on the trigger fixture and 0 on the twin | `bad.yml` (union of both wrong fixtures), `good.yml` |
| `workflow_rules.awk` | GL-FLOW-03 aid | the `wf` extraction plus the four counts, printed as `FILE: guard without MR accept` etc.; observed on guard-only (red), guard after MR `when: never` (red), recommended (green) | `bad.yml`, `good.yml` |
| `changes_paths.awk` | GL-FLOW-08 | the GL-FLOW-08 awk with the trailing grep folded in; observed 5 of 5 planted wrong items, silent on twin | `bad.yml`, `good.yml` |
| `include_vars.awk` | GL-FLOW-17 | the GL-FLOW-17 awk with both greps folded in; observed on planted `project: $MYVAR` | `bad.yml`, `good.yml` |
| `func_job_scripts.awk` | GL-FUNC-04 (job level) | ci-gitlab-functions GL-FUNC-04 first awk | `bad.yml`, `good.yml` |
| `func_default_scripts.awk` | GL-FUNC-04 (top level and `default:`) | second awk; observed: exactly the five files the server accepts and the runner skips, gawk and mawk | `bad.yml`, `good.yml` |
| `func_script_inject.awk` | GL-FUNC-05 (script bodies) | first GL-FUNC-05 awk; observed red on planted wrong repository, silent on right including GitHub workflows | `bad.yml`, `good.yml` (include a GitHub workflow with `${{ }}` in `run:` to prove scope) |
| `func_exec_inject.awk` | GL-FUNC-05 (`exec` commands with `-c`) | second GL-FUNC-05 awk | `bad.yml`, `good.yml` |
| `gl_lint.py` | subcommands, below | stdlib rewrite of the PyYAML helpers | `fixtures/gl_lint/<sub>/bad.yml`, `good.yml`, `bad.expected` per subcommand |
| `func_yml.sh` | GL-FUNC-07 | the GL-FUNC-07 loop, rewritten in POSIX sh. It splits at `---` and checks for exactly two documents. It validates document 1 against `spec.json` and document 2 against `step.json` with `check-jsonschema` when that tool is on `PATH`. Otherwise it prints `did not run: check-jsonschema absent` and exits 2. The schema files are never fetched at check time: the author vendors them under `checks/schemas/` with their blob hash in a sidecar `.sha` file. `--self-test` covers the split only (offline) | `bad/func.yml` (three documents), `good/func.yml` |
| `server_lint.sh` | GL-GATE-05, 09, 13, 15, 16, 17 | gl-lint-live server-layer script. Env: `GL_API` (default `$CI_API_V4_URL`), `GL_PROJECT_ID` (`$CI_PROJECT_ID`), `GL_LINT_TOKEN`, `GL_REF` (`$CI_COMMIT_REF_NAME`), `GL_SHA` (`$CI_COMMIT_SHA`), `GL_TAG_REF` (optional second dry run). It makes two GETs with `include_merged_yaml=true`, `curl --fail-with-body`, and a `PRIVATE-TOKEN` header. It fails on `valid:false`, on `$[[` in `merged_yaml`, and on `gl_lint.py vars --merged` findings (SHOULD rows print `WARN`). Without a token it prints the SKIP and NOT RUN lines and exits 3. `--self-test` runs the no-token path, and runs the `$[[` and vars checks on `fixtures/server_lint/static-bad.json` and `static-good.json` | as listed |
| `selftest.sh` | runs all of the above, plus `python3 -I gl_lint.py --self-test` | — | — |

**`gl_lint.py` subcommands.** The usage is `python3 -I gl_lint.py SUB FILE...`, plus `--self-test` and `--help`.

| Sub | Rows | Behaviour |
|---|---|---|
| `spec` | GL-INPUT-01, 02, 03, 05, 06; GL-COMP-07 (rules default) | Ports `gl-spec-lint.py`'s codes exactly: UNTYPED, NODEFAULT, NODESC, UNKNOWNKEY, BADTYPE, REGEXSLASH, REGEXANCHOR, REGEXTYPE, REGEXDEFAULT, OPTDEFAULT, RULESDEFAULT, HEADERCTX, EMPTYINPUTS, PARSE, and VARDEFAULT (info, never exit 1). It reads the first document only when the file has a `spec:` header and `---`. A pipeline-level header in `.gitlab-ci.yml` applies the NODEFAULT rule of GL-INPUT-02. |
| `vars` | GL-FLOW-18; GL-GATE-17 with `--merged` | Without `--merged`, it prints each unquoted `variables:` value whose YAML 1.1 reading differs from its text, and each mapping-shaped `script`, `before_script` or `after_script` item. The reader keeps raw scalar text and quote style, so the YAML 1.1 test is a regex table (octal `0[0-7]+`, sexagesimal, `0x`, underscore numbers, `yes`, `no`, `on`, `off`, `~`, dates, dotted numbers that lose digits). With `--merged FILE.json`, it reads `.merged_yaml` from CI Lint JSON and flags unquoted top-level `variables:` values matching `^(\|true\|false\|null\|~\|[-+]?[0-9][0-9_.:xXa-fA-FeE+-]*)$`. |
| `trig` | GL-SEC-13 | Prints each multi-project trigger job whose `inherit:variables` is not `false`. |
| `tags` | GL-SEC-20 | Prints each job with no `tags:` in a file whose `default:` has none. It skips hidden jobs and global keys, using the consolidation's `K` set. |
| `semver` | GL-CAT-06 | Reads `SEMVER_TAG` from each file's `variables:`. It tests the pattern against the consolidation's accept list and reject list (the GL-CAT-06 `python3 -c` block), translating Ruby or RE2 syntax only where the consolidation does. |

**The YAML-subset reader.** Copy the structure of `burn_lint.py` (`Reader`, `scalar`, `split_top`, `strip_comment`) and keep its comments. Extend it as follows:
- A `!reference [a, b]` value becomes an opaque marker object.
- A `---` line splits documents.
- Quoted scalars keep a `quoted=True` flag.
- An anchor (`&x`), alias (`*x`) or `<<:` raises `Unsupported`. The caller prints `did not run: FILE: anchor or alias` and exits 2 for that file. Other files are still checked, and the overall exit is the max of the per-file exits.

The self-test includes one anchor fixture, `fixtures/gl_lint/unsupported/anchor.yml`, which expects exit 2.

### 4.5 `skills/gitlab-ci-quality-reference/templates/`

| Template | Holds | Rows |
|---|---|---|
| `workflow-rules.yml` | the GL-FLOW-03 MR-mode block plus the branch-mode alternative, commented | GL-FLOW-03 |
| `lint-job.gitlab-ci.yml` | a gate job: pinned tool installs [GL-F42, F43, F51], the offline layer, `server_lint.sh`, `allow_failure: exit_codes: 3`, rules for MR pipelines, `timeout: 10 minutes` | GL-GATE-01..09, 13 |
| `deploy-job.yml` | a deploy-class job: `interruptible: false`, `resource_group: production`, default-branch and tag rules, `timeout`, an `environment:` mapping with `deployment_tier`, `id_tokens` with `aud`, `cache: []` | GL-FLOW-26..31, GL-SEC-01, 05, 24 |
| `ancestry-job.yml` | the GL-FLOW-50 job | GL-FLOW-50 |
| `renovate.json` | the GL-CAT-16 `customManagers` block, verbatim from the consolidation | GL-CAT-16 |

These `.yml` files sit in `templates/` and so load the GitLab rule when edited. That is intended.

## 5 Workflow skills

Shared skeleton, from the telemetry skills:
- `# name`, a two-line intro, Contents.
- `## Stop condition`.
- `## Before you start`.
- Numbered `## 1. …` steps.
- `## Refuse` (authoring skills only).
- `## What agents get wrong here`, which cites the consolidation failure classes.
- `## Dates and versions`, which cites only `[GHA-Fnn]` and `[GL-Fnn]` facts.
- `## Siblings`.

The body stays under 500 lines; the target is about 300. A skill cites rule IDs and never restates a depth row. The exception is `ci-review`'s bounded repeat of the two index tables.

**Before you start**, the same in every skill. Discover the reference skills in this order:
1. `.claude/skills/<ref>/`
2. `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/<ref>/`
3. `skills/<ref>/` in a catalog checkout

Then export:

```sh
export GHA_REF=.claude/skills/github-actions-quality-reference   # the first directory that exists
export GL_REF=.claude/skills/gitlab-ci-quality-reference
export GHA_CHECKS="$GHA_REF/checks" GL_CHECKS="$GL_REF/checks"
```

Print `did not run: <ref> not installed` and stop if a required reference is missing.

### 5.1 `ci-review`

**Files:**
- `SKILL.md`, about 380 lines.
- `references/github.md`, about 220 lines.
- `references/gitlab.md`, about 240 lines.
- No `checks/` and no `templates/`; it uses the reference skills' own.

**Steps:**
1. **Scope.**
   - Take a diff (default `git diff "$BASE"...HEAD`), named paths, or "the whole setup".
   - List the CI files with the two rules' globs, and split them by platform.
   - For every workflow file, read its first five lines. A generator marker routes the finding to the source, never to the output (GHA-FLOW-56).
   - Read local includes outside `.gitlab/ci/`.
   - Over 2,000 changed lines, split the review by platform, then by file.
2. **Run the gates.**
   - Run each platform's Gate fence from its rule index, as written.
   - Record `ran:`, `did not run:` and `green does not cover:`.
   - A tool finding is evidence class **tool**.
3. **Run the checks** that the dimension table names for the files in scope (evidence class **check**).
4. **Read by dimension.**
   - The dimension tables live in `references/github.md` and `references/gitlab.md`. Each row is a dimension, the depth file path (`$GHA_REF/untrusted-input.md` etc.), its index row numbers, and its reading prompts.
   - GitHub dimensions: D1 untrusted input; D2 triggers and payloads; D3 tokens, permissions, OIDC and environments; D4 supply chain; D5 cache and artifacts; D6 run control and required checks; D7 expressions and YAML; D8 reuse contracts; D9 releases; D10 agents; D11 gate config.
   - GitLab dimensions: L1 selection (fill the GL-FLOW-19 context matrix); L2 includes and YAML merge; L3 downstream and deploy safety; L4 inputs and component bodies; L5 includes trust and pins; L6 tokens, secrets and OIDC; L7 images, runners and caches; L8 Functions; L9 gate config.
   - Load a depth file only when its dimension has files in scope.
5. **Settings**, read-only.
   - With `gh` or `GL_TOKEN` available, run the GET calls in the references:
     - GitHub: rulesets, required-check `integration_id`, tag rulesets, environments, code-scanning default setup.
     - GitLab: merge settings, `job_token_scope`, pipeline-variable role, fork-in-parent, `ci_separated_caches`, protected environments, resource groups, and `ci_id_token_sub_claim_components`.
   - Otherwise list each settings row under `did not run:`.
   - Never PUT, POST or DELETE.
6. **Refute.**
   - For each candidate, state the concrete failure scenario: the trigger, the actor, and the wrong result.
   - Look for the guard that would stop it: an `if:`, a rule, an environment, or a setting.
   - Drop the finding if the guard holds. Mark it PLAUSIBLE if the guard cannot be read.
7. **Report.**

**Decision points:**
- Platform detection.
- Diff versus whole setup. A whole-setup review also runs the settings step and fills the GL-FLOW-19 matrix.
- Generated file: route the finding to the source.
- A component or action repository versus a consumer: GL-SEC-05 and GL-FLOW-29 are SHOULD in a component.
- No token: report settings as not run.
- Functions present: apply the Experiment banner; GL-FUNC-01 consent is a finding only for new `run:` jobs.

**Bounded duplication.** The skill carries the two index tables as a checklist, row number plus ID plus a 12-word paraphrase at most. It repeats no depth rows.

**Output format:**

```text
## Findings
| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
...
ran: <tool versions and steps>
did not run: <layers and settings, each with reason>
green does not cover: <GHA-GATE-11 / GL-GATE-05 residual classes by ID>
Verdict: block | warn | clean
```

Evidence classes are `tool`, `check`, `grep`, `read` and `platform`.

**`references/github.md`:**
- the D1 to D11 table;
- review-only commands, all GET: `gh api repos/O/R/rulesets`, `…/rules/branches/main`, `…/environments`, `…/code-scanning/default-setup`;
- the GHA-FLOW-35 event-field table pointer;
- the agent-file selector;
- the "what a green gate does not prove" list, by ID.

**`references/gitlab.md`:**
- the L1 to L9 table;
- the GL-FLOW-19 context-matrix template;
- GET commands: `curl -s -H "PRIVATE-TOKEN: $GL_TOKEN" "$GL_API/projects/$ID"` with the `jq` fields per settings row, plus `job_token_scope`, `resource_groups` and `protected_environments`;
- the settings-row list.

**Literal paths read:**
- `$GHA_REF/{untrusted-input,triggers,tokens-and-oidc,supply-chain,cache-and-artifacts,run-control,expressions-and-yaml,reusable-workflows,actions,releases,agents-in-workflows,lint-stack}.md`
- `$GL_REF/{rules-and-workflow,includes-and-reuse,run-control,inputs,components,catalog-release,consuming-components,tokens-and-secrets,supply-chain,functions,lint-and-local}.md`
- `$GHA_REF/references/facts.md` and `$GL_REF/references/facts.md`

Write these out as separate literal lines in the skill. The braces above are plan shorthand only; never put a brace glob in the skill.

**What agents get wrong here:**
- treating a green gate as proof (ci-testing class 3);
- reviewing generated output instead of the source;
- treating `author_association` as authorisation;
- treating a CI Lint pass as proof of MR selection;
- citing a pin bump without the PIN-02 resolution;
- reading a `-protected` cache suffix as trusted code.

### 5.2 `ci-diagnose`

**Files:**
- `SKILL.md`, about 400 lines.
- `references/github.md`, about 200 lines.
- `references/gitlab.md`, about 220 lines.
- No checks.

**Steps.** The procedure is P1 to P17 from ci-diagnose.md, folded into numbered steps:
1. **Identify the object** (run or pipeline id, SHA, event) and the platform. For GitLab, also record the server version from `GET /version` (P16).
2. **Status pair and job count before any log** (P1). If the run has zero jobs or no pipeline, go to step 3. Otherwise go to step 4.
3. **Log-less classes** (P2): `startup_failure`, `action_required`, `config_error`, or no pipeline. The cause comes from actionlint at the run SHA, the GraphQL `errorMessages`, or a lint dry run.
4. **Cheapest evidence first; logs go to a file** (P3, P15).
5. **Quote the cause, not its echo** (P4): skip the gate job, descend into the child pipeline, quote the inner exit status.
6. **Classify** with the classification table, carried verbatim from ci-diagnose.md, one row per class with both platforms.
7. **Timeouts and cancels** (P5, P6).
8. **Attempts and flakes** (P7, P8).
9. **Stuck and skipped** (P11, P12).
10. **Slow** (P13).
11. **Reproduce** on the cheapest faithful layer (P14), with the GHA-GATE-13 and GL-GATE-11 limits.
12. **Retry decision**, from the retry table carried verbatim (P9, P10). A retry is proposed. It is executed only when the user or project configuration grants it, and the skill states which grant it found. Never more than one per job per SHA.
13. **Evidence block and report** (P16, P17).

**Decision points:**
- zero jobs or not;
- platform;
- whether the class is infrastructure or deterministic;
- grant present or not;
- whether the failure is a rule violation. If so, cite the owner rule ID from the classification table's last column and hand off to ci-review.

**Output:**
- the P16 evidence block, as fields;
- `Class:`;
- `Cause:`, a verbatim quote;
- `Owner rule:`;
- `Next:`, which is one of: fix pointer, proposed retry (with class and count), or hosted reproduction needed.

The output never includes variable values.

**`references/github.md`:**
- a command column per class: `gh run view`, `gh api …/check-runs/<id>/annotations`, the jobs API with `filter=all`, attempts, and `gh run list --status startup_failure`;
- the measured flag notes: `--job` takes `databaseId`, and the 1-minute archive link expiry.

**`references/gitlab.md`:**
- a command column per class: `glab ci get -d`, `glab ci trace`, the GraphQL `errorMessages` query, `jobs?include_retried=true`, bridges and downstream, `resource_groups/<key>/upcoming_jobs`, and `glab ci status --fail-on-manual blocking`;
- `glab api` has no `--jq`;
- never run `glab ci view` headless.

**Literal paths read:**
- `$GHA_REF/run-control.md` (FLOW-12, 60)
- `$GHA_REF/lint-stack.md` (GATE-13, 14)
- `$GL_REF/run-control.md` (FLOW-32, 60)
- `$GL_REF/lint-and-local.md` (GATE-09, 11, 14; FLOW-61)
- `$GL_REF/tokens-and-secrets.md` (SEC-09, debug-trace ban)
- both `references/facts.md`

**What agents get wrong here:** the ten classes in ci-diagnose.md, ranked.

### 5.3 `github-action-author`

**Files:**
- `SKILL.md`, about 330 lines.
- `references/unit-kinds.md`, about 120 lines: the GHA-UNIT-01 decision table expanded with costs, and the JavaScript `dist/` build notes. It cites IDs and restates no rows.
- `templates/`, below.

**Steps:**
1. Restate the unit's job in one sentence, and pick the kind with GHA-UNIT-01 (`$GHA_REF/reusable-workflows.md`, `$GHA_REF/actions.md`).
2. Copy the starter template:
   - Write the contract: typed inputs (UNIT-02 and UNIT-03); outputs with `value` (UNIT-05); named secrets (UNIT-06); a permissions ceiling (UNIT-07).
   - Reach bundled files through `action_path` (UNIT-12).
   - Use `$/` only where the UNIT-09 floors hold.
3. Pin everything the unit calls (PIN-01, 02, 04, 05; `$GHA_REF/supply-chain.md`). Resolve each SHA with `gh api repos/O/R/commits/<tag> --jq .sha`, never from memory.
4. Self-test:
   - Use `templates/self-test.yaml`, on hosted runners for every OS the unit claims (UNIT-16).
   - `act` is allowed only for logic, under GATE-13 and GATE-14 (`$GHA_REF/lint-stack.md`).
5. Run the gate from the rule index, including steps 5 and 6.
6. Release (`$GHA_REF/releases.md`):
   - Cut a draft release with immutability turned on (UNIT-19).
   - Use full `vX.Y.Z` tags only (UNIT-18).
   - Bump MAJOR for an interface change (UNIT-21).
   - Publish no floating major below 1.0 (UNIT-22).
   - The tag job runs the FLOW-50 verify job when the release is tag-driven.
   - Never use `publish-immutable-action` (UNIT-20).
7. Hand off with a summary: unit kind, contract table, pins, test-run URL, release plan.

**Decision points:**
- the unit kind;
- JavaScript build tooling (commit `dist/` and check it in CI, UNIT-14);
- Docker final stage (UNIT-15);
- GHES consumers, which rule out `$/`;
- a pre-1.0 unit;
- tag-driven versus dispatch release (FLOW-50, 52).

**Refuse:**
- inventing a SHA;
- a floating major below 1.0;
- `publish-immutable-action`;
- a composite `pre:` or `post:`;
- `node20`.

**`templates/`.** Subdirectories keep the files out of `**/templates/*.yml`.

| Template | Holds |
|---|---|
| `composite/action.yml` | composite with typed `inputs`, an output with `value`, `shell: bash` on every step, `action_path` reference, `deprecationMessage` example comment |
| `javascript/action.yml` | `runs.using: node24`, `main: dist/index.js` |
| `docker/action.yml`, `docker/Dockerfile` | digest-pinned base, final stage without `USER` or `WORKDIR` |
| `reusable/workflow.yaml` | `on.workflow_call` with typed inputs, named secrets, outputs; no `concurrency` shared with callers; root `permissions: {}` |
| `self-test.yaml` | `pull_request` workflow calling the unit by `./` and asserting outputs on a matrix of hosted OS labels with `timeout-minutes` |
| `release.yaml` | `workflow_dispatch` release: ref refusal, version regex, existing-tag refusal, draft, then publish; tag created last |

### 5.4 `gitlab-component-author`

**Files:**
- `SKILL.md`, about 330 lines.
- `references/component-contract.md`, about 100 lines: the README contract checklist and the breaking-change table, with GL-COMP-09 cited, not restated.
- `templates/`.

**Steps:**
0. **Scope.** Decide whether this is one component or several, and one project or several (COMP-10).
1. **Layout** (COMP-01, `$GL_REF/components.md`).
2. **Spec header** (`$GL_REF/inputs.md`):
   - Make the inputs typed, with defaults and descriptions, and an anchored `regex` or `options` for anything that reaches a script.
   - Run `python3 -I "$GL_CHECKS"/gl_lint.py spec`.
3. **Body** (COMP-02 to 08):
   - Credential jobs take `rules` as an input, with the GL-SEC-05 default (`$GL_REF/tokens-and-secrets.md`).
   - Deploy jobs set `interruptible: false` (GL-FLOW-26, `$GL_REF/run-control.md`).
   - Images follow GL-SEC-18 and 19.
4. **Self-test pipeline** (CAT-01, 02, `$GL_REF/catalog-release.md`):
   - The pipeline includes `$CI_SERVER_FQDN/$CI_PROJECT_PATH/<name>@$CI_COMMIT_SHA`.
   - Triggers set `strategy: mirror` (GL-FLOW-21).
   - Run gitlab-ci-local with the GL-GATE-12 preparation (the origin set to the component path) from `$GL_REF/lint-and-local.md`.
   - Run the rule's Gate.
5. **Release job** (CAT-04 to 07):
   - Use the glab image pin [GL-F12].
   - Gate it on `SEMVER_TAG`, and run `gl_lint.py semver`.
   - Add the ancestry job (GL-FLOW-50).
6. **README** (CAT-09): a generated input table between markers.
7. **Tag** (CAT-08). Show the user the commit and its green pipeline, and ask. Never push a tag on the skill's own initiative.

**Decision points:**
- the minimum GitLab version the component targets, which decides `default()`, array index and `spec:inputs:rules`;
- single-file versus directory layout;
- the self-managed mirror path (CAT-15);
- whether a change is breaking.

**Refuse:**
- `@~latest` in examples;
- a literal instance host;
- top-level `default`, `stages` or `workflow`;
- `release-cli`;
- pushing a tag without approval.

**`templates/`:**

| Template | Holds |
|---|---|
| `component.yml` | `spec:` with typed inputs (`stage`, `job_prefix`, `image`, `rules` array default `[{when: on_success}]`) then `---` then one collision-safe job |
| `self-test.gitlab-ci.yml` | root pipeline: `workflow:rules` (GL-FLOW-03 with tag clause), include at `@$CI_COMMIT_SHA`, an assertion job (CAT-02), ancestry job, release job gated on `SEMVER_TAG` with the pinned glab image |
| `README.md` | usage block with `$CI_SERVER_FQDN`, `<!-- inputs:NAME -->` markers, Experiment note slot (GL-FUNC-15) |

The `.yml` templates load the GitLab rule on edit, which is intended.

### 5.5 `gitlab-function-author`

**Files:**
- `SKILL.md`, about 300 lines.
- `references/step-runner.md`, about 80 lines: the local test recipe and the measured runner notes, citing [GL-F37 to F39].
- `templates/`.

**Steps:**
0. **Experiment gate** (GL-FUNC-01). State the status [GL-F37] and the Runner 18.9 floor, then ask for consent. Without consent, write a `script:` job instead and stop. This is a refusal, not a warning.
1. **Names** (FUNC-02, 03, 16; `$GL_REF/functions.md`).
2. **`func.yml`** (FUNC-07):
   - Two documents.
   - Typed inputs and outputs, with `type`, `default` and `sensitive` only.
   - Run `sh "$GL_CHECKS"/func_yml.sh`.
3. **Inputs and variables:**
   - Inputs go through `env:` (FUNC-05) and job variables through `vars` (FUNC-06).
   - Outputs are written with `jq` (FUNC-11).
   - Cleanup uses a `trap` (FUNC-12).
   - Run the two inject awks and the two script awks.
4. **Test** with `step-runner run` (FUNC-13), including a misspelt-input negative test.
5. **Publish** (FUNC-09, 10, 17):
   - Two jobs: build, then publish.
   - Authenticate with `docker/auth` from a masked variable.
   - Choose platforms: `generic/generic` for scripts.
   - The tag gate is strict semver.
6. **Consume** (FUNC-08): pin by digest or exact semver, with an explicit registry.
7. **Secrets** (FUNC-14).
8. **Components** (FUNC-15): a `run:` path only behind an opt-in input.

**Decision points:**
- consent;
- `exec` versus `run` definition;
- script-only versus native binary (platforms);
- a private registry (auth);
- same-org versus third-party pin.

**Refuse:**
- a Functions production default without consent;
- `step:` and `step.yml`;
- the `action:` step;
- `docker push` of a function;
- `FF_USE_NATIVE_STEPS`;
- naming step-runner 0.47.0 as available.

**`templates/`:**

| Template | Holds |
|---|---|
| `func.yml` | spec document with typed inputs and outputs, then an `exec` definition using `env:` indirection |
| `publish.gitlab-ci.yml` | build and publish jobs with `function-image.tar` artifact, `docker/auth` step, tag gate, `platforms: generic/generic` |
| `test.sh` | POSIX sh running `step-runner run . --inputs … --step-results-file "$F"`, asserting status and outputs with `jq`, the negative test, then `rm -f "$F"` |

## 6 Sibling edits

These are pointers only:
- Append one sentence to the existing row cell named below. It adds no line, so no index body grows.
- Delete nothing, and rewrite no existing words.
- Change no globs in any other set.
- Use the sentence text as given, with only the ID varying. The pattern is "Owned by `<ID>` in the `github-actions-quality` rule; where the two differ, `<ID>` governs."
- Put the sentence at the end of the Rule cell, before the Rationale cell.

| File:line (2026-12-11) | Row | Pointer to |
|---|---|---|
| `rules/rust-cargo.md:135` | CI-01 | GHA-TOK-01 |
| `rules/rust-cargo.md:136` | CI-02 | GHA-PIN-01 (lockfile tier: GHA-PIN-03) |
| `rules/rust-cargo.md:137` | CI-03 | GHA-SEC-09 |
| `rules/rust-cargo.md:140` | CI-06 | GHA-FLOW-20 |
| `rules/rust-cargo.md:145` | CI-11 | GHA-FLOW-05 |
| `rules/rust-cargo.md:148` | CI-14 | GHA-SEC-05, GHA-SEC-06 |
| `skills/gradle-build-reference/ci.md:169` | GRADLE-CI-09 | GHA-PIN-01 |
| `skills/gradle-build-reference/ci.md:170` | GRADLE-CI-10 | GHA-TOK-01 |
| `skills/go-modules-reference/release.md:184` | GO-REL-12 | GHA-PIN-01 |
| `skills/swift-package-reference/gates.md:285` | SW-GATE-23 | GHA-PIN-01 (lockfile tier: GHA-PIN-03) |
| `skills/nix-quality-reference/gates.md:180` | NIX-GATE-12 | GHA-PIN-01 |
| `skills/python-quality-reference/ci-gate.md:143` | PY-GATE-05 | GHA-SEC-01 |
| `skills/python-quality-reference/ci-gate.md:144` | PY-GATE-06 | GHA-PIN-01 |
| `skills/csharp-quality-reference/testing.md:344` | CS-CI-08 | GHA-TOK-01 for R6, GHA-PIN-01 for R7 (one sentence naming both) |
| `skills/shell-quality-reference/ci.md:115` | SH-CI-21 | GHA-GATE-02, GHA-GATE-06, GHA-GATE-08 ("the gate's versions, persona and online mode"; the row keeps its shell-injection scope) |

Re-locate each row by its ID before editing, because line numbers drift. `rules/rust-cargo.md` has 193 body lines, and an in-cell edit keeps it there. Run `check-artifacts.py` on each touched set afterwards.

**The two existing conflicts, and which new row settles each:**
1. **First-party pin exemption.** CS-CI-08 R7 lets first-party `actions/*` and `github/*` use a tag. GRADLE-CI-09 says "including first-party", and PY-GATE-06 is SHOULD and third-party only. **GHA-PIN-01 settles it:** MUST, for every owner, with no first-party exemption. Pointers go on CS-CI-08, GRADLE-CI-09 and PY-GATE-06. `check-ci-matrix.sh` R7 still enforces the exemption, so changing the script is an owner decision.
2. **`permissions: {}` versus `contents: read` at the root.** Rust CI-01 writes `{}`. GRADLE-CI-10 writes a root block starting from `contents: read`. CS-CI-08 R6 allows "top or every job". **GHA-TOK-01 settles it:** root `{}` plus a block on every job. Scorecard scores `{}` as `PermissionLevelNone`, so nothing is lost. Pointers go on GRADLE-CI-10 and CS-CI-08. `rules/gradle-build.md:103`, non-negotiable 17, still reads "starting from `contents: read`". Rewriting that index line is an owner decision; it is not part of this plan.

## 7 Wiring

All wiring is owned by P12.

### 7.1 `publish.toml`

Append after the telemetry block a comment block, then ten tables:
- The comment block states the split by trigger, mirroring the telemetry comment: two rules by platform glob, two reference skills, two on-demand skills for both platforms, three authoring skills per unit, one bundle.
- Every table has `version = "0.1.0"` and `description = { readme = "docs/<name>.md", logo = "assets/lore-ci.svg" }`.

The table order is:
1. `[rules.github-actions-quality]`
2. `[skills.github-actions-quality-reference]`
3. `[rules.gitlab-ci-quality]`
4. `[skills.gitlab-ci-quality-reference]`
5. `[skills.ci-review]`
6. `[skills.ci-diagnose]`
7. `[skills.github-action-author]`
8. `[skills.gitlab-component-author]`
9. `[skills.gitlab-function-author]`
10. `[bundles.ci-essentials]`

### 7.2 `docs/` pages (10)

The shapes are in catalog-inventory, "docs/ pages":

| Page | Notes |
|---|---|
| `docs/github-actions-quality.md` | Sections: `# name`, blurb, `grim add ghcr.io/ocx-sh/lore/github-actions-quality`, `## What loads where, and what it costs` (the twelve globs in three groups; the co-load on a workflow file is now four rules: shell-quality, telemetry-quality, dotnet-build and this one; byte cost from `wc -c rules/github-actions-quality.md` measured after P01 lands), `## The gate` (versions by fact id, the staleness shim, why pedantic, online), `## What is in it` (twelve depth files, one line each), `## What it does not cover` (GHES, hosted-only claims, shell inside `run:`), `## Siblings`. |
| `docs/gitlab-ci-quality.md` | Same sections. The cost section names the `templates/*.yml` spurious-load trade-off. The gate section covers exit 3 and the token decision. "Does not cover" names gitlab.com 19.7, Premium and Ultimate, and non-docker executors. |
| `docs/github-actions-quality-reference.md`, `docs/gitlab-ci-quality-reference.md` | The 11-line shape exactly. |
| `docs/ci-review.md`, `docs/ci-diagnose.md`, `docs/github-action-author.md`, `docs/gitlab-component-author.md`, `docs/gitlab-function-author.md` | The workflow-skill shape, about 2 KB each. The function page leads with the Experiment status. |
| `docs/ci-essentials.md` | Member table (`Member \| Kind \| Covers`); the reference skills are not members; "Why two rules and five skills"; "Relation to the language sets", which names the pointer rows of section 6 and the two settled conflicts; "What is not in it"; Siblings. |

### 7.3 Glyph and logo

- `assets/glyphs/ci.svg` is the lucide `workflow` icon: 24x24, `stroke="currentColor"`, `fill="none"`, a `<title>CI</title>` element, and the comment `<!-- lucide "workflow", ISC licensed. https://lucide.dev -->`, in the same form as `assets/glyphs/shell.svg`. Copy the path data from lucide's published `workflow.svg`, not from memory. It is two rounded squares joined by an elbow connector.
- Generate the logo with `python3 scripts/make-mark.py ci assets/glyphs/ci.svg --disc '#2563EB' --ink '#FFFFFF' --glyph-stroke '#FFFFFF'`, which writes `assets/lore-ci.svg`.
- Verify with `grep -o 'fill="#[0-9A-Fa-f]*" stroke="[^"]*" stroke-width="2.5"' assets/lore-ci.svg`, which prints `fill="#2563EB" stroke="#FFFFFF" stroke-width="2.5"`.
- Then run `python3 scripts/make-mark.py --selftest`.

### 7.4 `taskfile.yml`, `artifacts` task

Insert a CI block after the telemetry block, with comments in the telemetry style:

```yaml
      # The CI set is checked WITHOUT a root: github-actions-quality globs
      # GitHub paths this tree carries, but gitlab-ci-quality globs GitLab
      # pipelines, components and func.yml, and no single tree carries both
      # platforms. --forbid keeps workstation paths, the research corpus and
      # fleet names out.
      - "{{.PY}} .claude/skills/research-lang/scripts/check-artifacts.py --forbid '/home/mherwig' --forbid '.agents/research' --forbid 'research-lang/exemplars' --forbid 'ocx.sh' --forbid 'grimoire.rs' --forbid 'grimoire-rs/' --forbid 'ocx-sh/ocx' --forbid 'ocx-sh/website' --forbid '@ocx-sh/' --forbid 'grim-gui' --forbid 'sh.ocx' --forbid 'OCX_' --forbid 'GRIM_' --forbid 'ocx_' --forbid 'grim_' --forbid 'bep_to_otlp' --forbid 'ocx-mirror' --forbid 'indexbot' rules/github-actions-quality.md rules/gitlab-ci-quality.md skills/ci-review skills/ci-diagnose skills/github-action-author skills/gitlab-component-author skills/gitlab-function-author"
      - |
        for s in skills/gitlab-ci-quality-reference/checks/*.py; do
          {{.PY}} -I "$s" --self-test || exit 1
        done
      - "sh skills/github-actions-quality-reference/checks/selftest.sh"
      - "sh skills/gitlab-ci-quality-reference/checks/selftest.sh"
      - |
        hits=$(git ls-files -z --cached --others --exclude-standard -- 'rules/github-actions-*' 'rules/gitlab-ci-*' 'skills/github-action*' 'skills/gitlab-*' 'skills/ci-*' 'bundles/ci-*' 'docs/github-action*' 'docs/gitlab-*' 'docs/ci-*' \
          | xargs -0 -r grep -n -H -F -e ocx.sh -e grimoire.rs -e grimoire-rs -e ocx-sh/ocx -e sh.ocx -e OCX_ -e GRIM_ -e ocx_ -e grim_ -e grim.command -e .agents/research -e /home/ -e mherwig -e bep_to_otlp -e ocx-mirror -e indexbot --) || true
        [ -z "$hits" ] || { echo "$hits"; echo "fleet name in a shipped CI file"; exit 1; }
      - |
        hits=$(git ls-files -z --cached --others --exclude-standard -- 'rules/github-actions-*' 'rules/gitlab-ci-*' 'skills/github-action*' 'skills/gitlab-*' 'skills/ci-*' 'bundles/ci-*' 'docs/github-action*' 'docs/gitlab-*' 'docs/ci-*' \
          | xargs -0 -r grep -n -H -E -e 'sh\\+\.ocx' -e '(ocx|grim)\\?\|' -e '(^|[^-/a-z])ocx([^-a-z]|$)' --) || true
        [ -z "$hits" ] || { echo "$hits"; echo "escaped or bare fleet name in a shipped CI file"; exit 1; }
```

The rootless check matches the telemetry precedent. A rule `.md` path covers its sibling `-reference` skill, so the reference skills are not listed. The existing `facts_check.py --today 2000-01-01 skills/*/references/facts.md` line already covers the two new facts files. Do not add a second facts line.

### 7.5 `.github/workflows/python.yml`

Add the same comment and globs to both `pull_request.paths` and `push.paths`, after the telemetry globs:

```yaml
      # The CI set: an edit that touches no .py still has to run the checks'
      # self-tests, the leak scan and check-artifacts, all of which `task ci` runs.
      - "rules/github-actions-*.md"
      - "rules/gitlab-ci-*.md"
      - "skills/github-action*/**"
      - "skills/gitlab-*/**"
      - "skills/ci-*/**"
      - "bundles/ci-*.toml"
      - "docs/github-action*.md"
      - "docs/gitlab-*.md"
      - "docs/ci-*.md"
```

Make no other edit to that workflow. Its own GHA-rule violations, a missing actionlint shim among them, are a fleet finding and outside the plan's scope.

### 7.6 `ruff.toml`

- Add two `exclude` entries, `"skills/github-actions-quality-reference/checks/fixtures"` and `"skills/gitlab-ci-quality-reference/checks/fixtures"`.
- Add one comment line above them: "The CI reference skills carry planted violations under `checks/fixtures/` too."

### 7.7 Tests

There are no new `tests/` files. `tests/test_scripts.py` covers `check-artifacts.py` only. Set checks prove themselves through `--self-test` and `selftest.sh`, which the `artifacts` task runs. `task ci` therefore covers them: lint, format, unittest, the validator self-test, and artifacts. `task lint` and `task format:check` cover `gl_lint.py`.

## 8 Author packages

There are twelve packages with disjoint file sets. All run in parallel, with one ordering note: P12 measures rule byte counts for the docs cost sentence after P01's rule files exist, so P12 finishes last. Every package reads this plan. `packages.json` lists the same data in machine form.

| ID | Title | Files | Reads |
|---|---|---|---|
| P01 | CI rule indexes and reference SKILL.md | `rules/github-actions-quality.md`, `rules/gitlab-ci-quality.md`, `skills/github-actions-quality-reference/SKILL.md`, `skills/gitlab-ci-quality-reference/SKILL.md` | ci-testing, ci-topic-map, ci-gha-security, ci-gitlab-security (index row wording) |
| P02 | GHA depth: trust | `untrusted-input.md`, `triggers.md`, `tokens-and-oidc.md`, `cache-and-artifacts.md`, `agents-in-workflows.md` | ci-gha-security, ci-gha-workflow, ci-cross-platform, ci-structure, ci-diagnose |
| P03 | GHA depth: run control and expressions | `run-control.md`, `expressions-and-yaml.md` (GHA) | ci-gha-workflow, ci-structure, ci-diagnose, ci-testing |
| P04 | GHA depth: supply chain and units | `supply-chain.md`, `reusable-workflows.md`, `actions.md`, `releases.md` (GHA) | ci-gha-supply-chain, ci-gha-reuse, ci-structure, ci-gha-workflow |
| P05 | Gate depth and facts, both platforms | GHA `lint-stack.md`, GL `lint-and-local.md`, both `references/facts.md` | ci-testing, ci-structure, ci-diagnose, plus every consolidation's Dated facts table |
| P06 | GL depth: inputs, components, catalog, Functions | `inputs.md`, `components.md`, `catalog-release.md`, `consuming-components.md`, `functions.md` | ci-gitlab-components, ci-gitlab-functions, ci-testing |
| P07 | GL depth: pipelines and security | `rules-and-workflow.md`, `includes-and-reuse.md`, `run-control.md`, `tokens-and-secrets.md`, `supply-chain.md` (GL) | ci-gitlab-pipelines, ci-gitlab-security, ci-structure, ci-diagnose, ci-cross-platform |
| P08 | GHA checks and templates | `skills/github-actions-quality-reference/checks/**`, `…/templates/**` | ci-gha-security, ci-gha-reuse, ci-gha-supply-chain, ci-cross-platform, ci-structure, ci-testing |
| P09 | GL checks and templates | `skills/gitlab-ci-quality-reference/checks/**`, `…/templates/**` | ci-gitlab-pipelines, ci-gitlab-components, ci-gitlab-security, ci-gitlab-functions, ci-testing, ci-structure |
| P10 | Procedure skills | `skills/ci-review/**`, `skills/ci-diagnose/**` | ci-diagnose, ci-testing, ci-cross-platform, ci-topic-map, ci-gha-security, ci-gitlab-security |
| P11 | Authoring skills | `skills/github-action-author/**`, `skills/gitlab-component-author/**`, `skills/gitlab-function-author/**` | ci-gha-reuse, ci-gha-supply-chain, ci-gitlab-components, ci-gitlab-functions, ci-testing, ci-structure |
| P12 | Wiring, docs, bundle, mark, sibling pointers | `publish.toml`, `bundles/ci-essentials.toml`, the ten `docs/` pages, `assets/glyphs/ci.svg`, `assets/lore-ci.svg`, `taskfile.yml`, `.github/workflows/python.yml`, `ruff.toml`, the eight sibling files of section 6 | catalog-inventory, ci-topic-map, ci-gha-supply-chain, ci-gha-security, ci-testing |

Hand-offs between packages are only names fixed by this plan:
- P01's `SKILL.md` tables name the depth files of 3.2 and 3.4, the checks of 4.2 and 4.4, and the templates of 4.3 and 4.5. P02 to P09 create exactly those names.
- If an author must add a file, the author reports it. The orchestrator adds the row to P01's table.

## 9 Validation

Validation runs after all packages have landed, under the orchestrator.

### 9.1 Machine checks

1. Run `task ci` green. It runs `check-artifacts.py` on the new block and every touched sibling set, both `selftest.sh` scripts, the `gl_lint.py` self-test, `facts_check.py`, the leak scans, ruff, and unittest.
2. Run `task verify`, which is `grim publish --dry-run`.
3. Run a clean-clone simulation before merge: `git clone` into a temporary directory, then `task ci`. This catches unignored fixtures and CRLF.
4. Run the awk checks under `AWK=mawk` and `AWK='busybox awk'`, and `selftest.sh` under `busybox sh`.
5. Run the description and frontmatter re-measure: every description is at most 1,024 characters and contains no `: `; summaries contain no `: `.
6. Watch each rule cell red and green. A cell may be marked runnable only after the author has run it on a planted file and its twin. Record the date in the depth file's "Dates and Versions".

### 9.2 Coverage

- Every one of the 277 shipped IDs appears in exactly one depth-file table. Check with `grep -o -E '^\| (GHA|GL)-[A-Z]+-[0-9]+' skills/*-quality-reference/*.md | sort | uniq -d`, which must print nothing. The count must be 137 GHA plus 140 GL.
- Every ID cited in an index or a skill resolves to a depth row.
- The three "is retired" sentences are present.

### 9.3 Owner decisions this plan defaults (listed for confirmation, not blocking)

1. Rewrites beyond pointer sentences. These cover:
   - deleting or rewriting the superseded sibling rows;
   - `rules/gradle-build.md` non-negotiable 17;
   - `check-ci-matrix.sh` R7;
   - an SH-CI-29 scope line, and `ci-gl-extract.py` extracting `run:` bodies;
   - TEL-CI-10 and TEL-BUILD-01 pointer lines;
   - narrowing the `dotnet-build` glob;
   - the remaining map rows: rust REL-06, PY-PKG-10, TS-PKG-16, CS-CI-02/03, PY-TEST-07/08, SH-CI-15.
2. GHA-PIN-01 is MUST for every job and owner. The SHA pin is the default, and the lockfile is a GHA-PIN-03 tier.
3. GL-SEC-19 stays SHOULD. GL-CAT-10 is MUST. GL-FUNC-08 allows exact semver for same-org functions.
4. `gitlab-function-author` refuses. `ci-diagnose` only proposes retries without a grant. `gitlab-component-author` never tags without approval.
5. The GHA-AGENT-10 precheck script is not shipped. GHA-AGENT-14 stays CONSIDER until octoscan tags a release.
6. Settings rows live in depth files only, with an index pointer.
7. The spurious `templates/*.yml` load is accepted, for example on `skills/telemetry-correlate/templates/otel-close-run.yml`.
8. The CI disc is `#2563EB`, and the glyph is lucide `workflow`.
9. Thin-pipeline rows ship as CONSIDER. GHA-FLOW-50..60 and GL-FLOW-50..61 keep their numbers.
10. GL lint token: the docs present both options, a `read_api` Developer token or an accepted `SKIP` with exit 3. No default is imposed.
11. The actionlint exit plan has no trigger in 0.1.0. The facts row GHA-F01 has a 30-day refresh, and that is the watch.

## 10 Conventions every author follows

- **Verification dialect:**
  - File lists come from `git ls-files -z --cached --others --exclude-standard -- ':(glob)…'`, with every pathspec quoted.
  - grep takes only `-E -F -e -H -n -l -L -c -o -q -s -v -w -x -i --`.
  - Use `xargs -0 -r`.
  - No `rg`, `$(...)`, backticks, or `<placeholder>` inside a command.
  - Never combine `-o` with `-w`.
  - An empty list gets a canary line.
  - A command containing `|` goes in a fenced `sh` block labelled with the ID.
  - Multi-line logic goes in a `checks/` awk.
  - Environment variable names (`$GH_TOKEN`, `$CHECKS`) are allowed. Angle-bracket placeholders are not.
- **Severity:**
  - MUST needs a measurement or a primary source.
  - **UNVERIFIED (2026-12-11)** never carries a MUST.
  - "as of 2026-12" goes on every dated claim, which cites a fact ID.
- **Citing rows and facts:**
  - Cite a fact as `[GHA-F04]`. Never copy a version into a rule cell without its fact ID.
  - Rows from other sets are cited by ID, never restated: SH-CI-07/08/23/24/28/29, TEL-CI-10, TEL-BUILD-01.
- **Privacy:** no fleet names, workstation paths or research paths in shipped files. The fleet examples in consolidations ("Applied to the fleet" tables) do not ship. Depth files may say "measured on a fleet of 21 repositories" without naming one.
- **Wording:**
  - Keep the consolidation's measured numbers and dates.
  - Drop "wave 2", "dive", "refuter" and scratch paths.
  - A link to a consolidation sub-artifact never ships. Cite the primary URL instead.
- **Style:**
  - Plain English, ASD-STE100 sentence length, the second person imperative in rules, and the third person in skill descriptions.
  - No emojis.
- **Before finishing:** run `python3 .claude/skills/research-lang/scripts/check-artifacts.py <your files>` on your rule or skill directory, and `task lint` if you wrote Python. Report every file added or renamed beyond this plan.
