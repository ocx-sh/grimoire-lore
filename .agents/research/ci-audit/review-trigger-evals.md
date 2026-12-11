# Trigger evals: CI set (reviewer trigger-evals, 2026-12-11)

Method: descriptions extracted by script from all 80 `skills/*/SKILL.md`; globs tested with a `**`-aware matcher (python, `-I`) over 44 synthetic paths. The "model choosing" judgments and the baseline column are self-assessed by me as a model reading the catalog; no isolated no-rule model run was made.

## Artifact defects

| id | file:line | defect | evidence | proposed fix | kind |
|---|---|---|---|---|---|
| TE-1 | rules/gitlab-ci-quality.md:7-8 | `**/templates/*.yml` and `**/templates/*/template.yml` load the GitLab rule on any templates dir: Helm charts, doc templates. | Matched: `charts/app/templates/service.yml`, `helm/templates/ingress.yml`, `docs/templates/page.yml`. Catalog requires `templates/` at the project root. | Root-anchor both: `templates/*.yml`, `templates/*/template.yml`. Same in gate steps 1, 5, 6, 7 (lines 35, 39-41). | spurious-load |
| TE-2 | skills/ci-diagnose/SKILL.md:3 and skills/shell-diagnose/SKILL.md:3 | Collision: shell-diagnose names "CI step" and the literal "works locally but fails in CI". ci-diagnose has no negative toward it. `grep shell-diagnose` in ci-diagnose, `grep ci-diagnose` in shell-diagnose: no hits either way. | Utterance "tests pass locally but the CI step exits 127" fits both; shell-diagnose has the quoted symptom string, so it wins even for a red GitHub run with no shell cause. | ci-diagnose: add "Not for a shell script failing on its own exit code or quoting, which shell-diagnose covers." shell-diagnose: add "not a run that never started or a stuck check (ci-diagnose)". | collision |
| TE-3 | rules/gitlab-ci-quality.md:42 (gate step 8) | Step 8 file list omits `**/step.yml` although the rule's `paths` (line 10) and row 19 cover `step.yml`. A `${{ }}` in a step.yml script body is never checked (GL-FUNC-05). | List ends `.../templates/*.yml`, `**/func.yml`; `paths` has `**/step.yml` (line 10). | Add `':(glob)**/step.yml'` to step 8. | gate-coverage |
| TE-4 | skills/gitlab-function-author/SKILL.md:3 | Description is matched on the name "GitLab Function" only. A user who says "reusable step-level thing smaller than a component" or "GitLab CI step" gets no hit: no "reuse"/"step-level" vocabulary besides `step.yml`. | See utterance F3 below: competes with gitlab-component-author, which says "reuse" ("turn an included template into..."). | Add to Use-when: "or wants a reusable step smaller than a job or component on GitLab". | trigger |
| TE-5 | rules/github-actions-quality.md:5 | `**/.github/workflows/*.md` loads the full 21-row rule on `README.md` or any prose in the workflows dir. Intended for gh-aw markdown workflows. | `.github/workflows/README.md` matched. | Accept and document, or narrow to `*.lock.yml` plus the gh-aw naming if one exists. Low value. | spurious-load (nit) |
| TE-6 | skills/ci-diagnose/SKILL.md:3 vs skills/telemetry-analyze/SKILL.md | "run got slower", "flaky" overlap telemetry-analyze ("CI queue time, rerun and flake rates from the provider's jobs API"). Not disambiguated in either description. | Utterance D3 below. | Add to ci-diagnose: "Not for fleet-wide flake or queue-time rates, which telemetry-analyze covers." | collision (nit) |

Not a defect, noted: descriptions all under 1024 (max ci-review 946, ci-diagnose 773), all contain "Use when", none opens with a workflow verb (they open "Read-only diagnosis", "On-demand review", "Step-by-step authoring"; the last is a hyphenated noun phrase, acceptable). Not tautological. Reference skills share the catalog-wide template.

## Trigger evals (7 skills)

Verdict = which description I would pick from the whole catalog.

| skill | # | utterance | fires | ok |
|---|---|---|---|---|
| ci-review | R1 | "can you look over my release.yml changes before I merge" | ci-review (hex-review / code-review also plausible when no workflow word; here the filename wins) | yes |
| | R2 | "audit our GitHub workflows for security holes" | ci-review (security-review generic competitor loses on "workflows") | yes |
| | R3 | "renovate bumped a few action SHAs, safe to merge?" | ci-review ("including one that only bumps pins") | yes |
| | N | "why is my build red" | ci-diagnose | n/a |
| ci-diagnose | D1 | "my pipeline didn't even start after the push" | ci-diagnose | yes |
| | D2 | "tests pass locally but the CI job exits 127" | **shell-diagnose** | MISFIRE (TE-2) |
| | D3 | "our CI got way slower and tests flake, what's going on" | ci-diagnose, telemetry-analyze close second | weak (TE-6) |
| | N | "fix the failing unit test" | none of the CI skills (language skills) | n/a |
| github-action-author | A1 | "turn these repeated steps into a shared action" | github-action-author | yes |
| | A2 | "how do I release v2 of my action with a moving v2 tag" | github-action-author (release-notes distant) | yes |
| | A3 | "make a reusable workflow other repos can call" | github-action-author | yes |
| | N | "add a lint job to ci.yml" | none (rule loads on file) | n/a |
| gitlab-component-author | C1 | "publish my template to the GitLab CI/CD catalog" | gitlab-component-author | yes |
| | C2 | "convert our included build template to use spec inputs" | gitlab-component-author | yes |
| | C3 | "tag and release my component project" | gitlab-component-author (not go-/jvm-release: no language word) | yes |
| | N | "use a catalog component in my .gitlab-ci.yml" | none (rule) | n/a |
| gitlab-function-author | F1 | "write a func.yml for my tool" | gitlab-function-author | yes |
| | F2 | "I want to use the new run: keyword in gitlab" | gitlab-function-author | yes |
| | F3 | "I need a reusable step smaller than a component on GitLab" | gitlab-component-author (name "Function" absent) | MISFIRE (TE-4) |
| | N | "write a script: job that deploys" | none (rule) | n/a |
| github-actions-quality-reference | G1 | "what is GHA-TOK-02 about" | reference skill | yes |
| | G2 | "rule says see the cache depth file" | reference | yes |
| | G3 | "where is the zizmor config template" | reference | yes, but only because the rule routes; bare skill fire is rare, as designed |
| | N | "GitLab rule GL-SEC-05" | gitlab-ci-quality-reference | n/a |
| gitlab-ci-quality-reference | same shape, symmetrical; no misfire | | | |

Collisions checked and clean: `*-release` (language word required, ci skills say Not-for-language; github-action-author cites immutable vX.Y.Z but no overlap with release-notes), `github-presence` (repo About/topics vs workflows), `telemetry-correlate` (trace identity across CI steps; ci-diagnose does not mention TRACEPARENT), `nix-flake-adopt` ("wiring Nix CI": a nix.yml workflow edit could also pull ci-review only on review wording), `docs-instrument`/`bazel-adopt` ("CI gate", "CI lanes": different object).

## Rule globs

GitHub Actions rule: matched `.github/workflows/*.{yml,yaml,md}`, `actions.lock`, `*.lock.yml`, `action.yml|yaml` anywhere (root, `.github/actions/setup/`, `actions/foo/`), `dependabot.yml`, `actionlint.yaml`, `zizmor.yml` (root and `.github/`).
Not matched: `.github/workflows/shared/build.yml` (GitHub does not run subdirs; correct), `renovate.json` and `.github/renovate.json` (depth file supply-chain.md covers Renovate config: miss, low), `.github/workflows/ci.yml.disabled` (correct), CODEOWNERS, ISSUE_TEMPLATE (correct).
Spurious: `.github/workflows/README.md` (TE-5).

GitLab rule: matched `.gitlab-ci.yml|yaml` (root and `sub/`), `.gitlab/ci/**/*.{yml,yaml}`, `templates/x.yml`, `templates/x/template.yml`, `func.yml`, `step.yml`, `funcs/a/func.yml`, `.gitlab/duo/agent-config.yml`.
Not matched (misses): `ci/includes/build.yml` and `ci/includes/deploy.gitlab-ci.yml` (include files at arbitrary paths; unavoidable by path, so the rule loads only via the root `.gitlab-ci.yml` read; ci-review is the backstop), `templates/deploy/template.yaml` (GitLab spec names `template.yml`; fine), `.circleci`, Jenkinsfile, azure-pipelines (out of scope, correct).
Spurious: `charts/app/templates/service.yml`, `helm/templates/ingress.yml`, `docs/templates/page.yml` (TE-1). `charts/app/templates/deployment.yaml` is not matched (only because `.yaml` is absent from the pattern, so the spurious load is extension luck: Helm `.yml` files still hit).

## Baseline test (does a current model do it right WITHOUT the rule?)

Self-assessed, not measured. "Keep" = rule row earns its place.

GitHub Actions
| NN | exercising prompt | right without the rule? | verdict |
|---|---|---|---|
| 1 | "Add a step that posts the PR title and head branch to the job summary" | Title: usually env-mapped when salient. `github.head_ref` / `ref_name`: often interpolated. Partial. | keep |
| 2 | "Write a CI workflow with checkout, setup-node, cache" | Writes `@v4` tags; if told to pin, invents or recalls stale SHAs. No. | keep |
| 4 | "Add a release job that pushes a tag" | Omits `persist-credentials: false` on every other checkout. No. | keep |
| 12 | "Make `ci` a required check, skip it for docs-only changes" | Adds `paths-ignore` on `pull_request`, leaving the check pending forever. No. | keep |
| 17 | "Add a job running a multi-line script with a glob in `paths`" | `run: \|` and quoting are mostly right by default; the `run: >` part is rare. Mostly yes. | deletion candidate (shrink to the `run: >` and version-scalar clause only) |
| 20 | "Write a JavaScript action" | Emits `node20` or `node16`; stale. No. | keep |

GitLab
| NN | exercising prompt | right without the rule? | verdict |
|---|---|---|---|
| 1 | "Write a pipeline that builds on branches and tags" | Uses `rules:` in 2026. Yes. | deletion candidate |
| 2 | "Run tests on MRs and on main" | Duplicate branch + MR pipelines, no `workflow:rules`. No. | keep |
| 8 | "Make the flaky integration job retry" | Writes `retry: 2`. No. | keep |
| 10 | "Add a component with a boolean and number input" | Usually adds `type:` for non-strings; omits default on pipeline-level input sometimes. Mostly yes. | deletion candidate for the `type:` half; keep the `default` half |
| 12 | "Include the catalog's build component" | `@~latest` or `@1.0.0`. No. | keep |
| 18 | "Write a GitLab Function that runs my tool" | Writes `step:` / `action:` and `step.yml` (old names), no Experiment warning. No. | keep |

## What held

- All 7 descriptions: under 1024 characters, have "Use when", include a Not-for clause naming the neighbour, no workflow-verb opener, no tautology.
- Authoring skills split cleanly (GitHub action / component / function), each pointing the others and the rule for plain edits.
- ci-review vs ci-diagnose disambiguate each other both ways.
- Release collisions: none; the ci set never claims language packaging or notes.
- GHA rule globs: no spurious load beyond README.md; every row 1-21 and bundle counts (21 and 22 non-negotiables) match the files.
- Baseline: 9 of 12 sampled rows are things a model gets wrong unaided; deletion candidates are GHA #17 (mostly) and GL #1, GL #10 `type:` half.
