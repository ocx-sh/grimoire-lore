---
title: "CI structure: release trigger shape, generated workflow files and thin pipelines (consolidated)"
topic: ci-structure
model: claude-opus-5-5
date: 2026-12-11
rule_prefix: none of its own; rows are GHA-FLOW-50..59 and GL-FLOW-50..54 (see "Numbering")
consolidates:
  - .agents/research/ci-structure/ci-release-trigger-shape.md
  - .agents/research/ci-structure/gha-generated-workflows.md
  - .agents/research/ci-structure/ci-thin-pipeline.md
grounding:
  - .agents/research/ci-audit/fleet-github-posture.md (section 6, smells 1 and 4)
  - .agents/research/ci-audit/fleet-github-shape.md (generated workflows and drift guards)
  - .agents/research/ci-topic-map.md (Wave 2, "New groups"; ID prefixes)
  - .agents/research/ci-frame.md
consolidator_checks: |
  Settled during consolidation (2026-12-11), read-only:
  - `git fetch origin main --depth=0` -> "fatal: depth 0 is not a positive number" (rc 128);
    `git fetch --unshallow origin` on a complete clone -> "fatal: --unshallow on a complete repository does
    not make sense" (rc 128); `git fetch origin "+refs/heads/main:refs/remotes/origin/main"` -> rc 0.
    git 2.43.0, scratch repo. Refutes the GitLab snippet in ci-release-trigger-shape section 8 (see Conflicts).
  - docs.gitlab.com/ci/pipelines/settings/ fetched: "Newly created projects have a default `git depth` value
    of `20`"; "keep the value empty or set to `0`" to "fetch all branches and tags". Neither that page nor
    configure_runners documents the refspecs of a tag pipeline, so whether `origin/<default>` exists without an
    explicit fetch is UNVERIFIED; the rule fetches it explicitly.
  - actions/checkout README (main, v7 in usage): `fetch-depth` "0 indicates all history for all branches and tags".
  - gh run list -R ocx-sh/website --workflow release.yml: 4 hosted tag-push runs (v0.4.1..v0.7.0,
    2026-11-10..17) green with `fetch-depth: 0` + `if ! git merge-base --is-ancestor "$GITHUB_SHA" origin/main`.
    Hosted evidence that the GHA-FLOW-50 form passes on a legitimate tag.
  - Fleet tag-trigger census with the GHA-FLOW-50 awk over 21 ocx-sh and grimoire-rs repos: 10 workflows
    trigger on `push: tags` (9 releases plus www-setup site.yml); 1 has the ancestry check (website).
    A loose `tags:` grep gave 25 hits (docker metadata and dispatch inputs), so the awk scoping is required.
  - Fleet Taskfiles: 9 repos declare `sources:`/`generates:`; 0 workflows cache `.task`.
    Platform-variable reads in Taskfiles are all `${RUNNER_TEMP:-<default>}` with a local fallback
    (ocx-mirror/taskfiles/bazel.taskfile.yml:58, rules_ocx/taskfile.yml:138-140).
  - Fleet `release-please-action|changesets/action|release-plz/action`: 0 workflows.
  - Every new verification grep was run on a planted wrong/right pair in the session scratchpad.
---

# CI structure (consolidated)

## Verdict

1. **A tag is a name, not a review.** Every release that starts on a tag push runs an ancestry verify job (full fetch, `if ! git merge-base --is-ancestor`) before any job that holds a publish credential. Tag filters, GitLab `$CI_COMMIT_TAG =~ $SEMVER_TAG`, environment tag policies and immutable releases all check the ref NAME or freeze the result; none checks provenance. Measured: the naive workflow released `v9.9.9-evil` at an unmerged commit under `act`, and the guard stopped it ([release §3](ci-structure/ci-release-trigger-shape.md)).
2. **Default release shape: a reviewed version bump on `main`, then dispatch or a bot-made tag; the workflow creates the tag last.** A bare human tag push is acceptable only with all three guards: tag ruleset, ancestry job, environment tag policy. Dispatch is the strongest shape because the workflow itself refuses a non-`main` ref.
3. **A tag created with `GITHUB_TOKEN` starts nothing.** A release tool that tags with the default token never fires a `push: tags` workflow. Publish in the same run, or tag with a GitHub App installation token. This is the tag-side twin of GHA-FLOW-07 (PRs) and GL-SEC-06 (GitLab job-token pushes).
4. **Generated workflow files get two independent checks: lint of the committed output (GHA-GATE-09, MUST) and a drift guard (SHOULD).** Neither replaces the other. A drift guard proves "file equals render of its source", never "file is safe": an injection planted in a consumer config renders identically and passes the guard ([gen §3.5](ci-structure/gha-generated-workflows.md)). GHA-GATE-09 is amended to say so.
5. **Fix generated files at the source, and never self-serve an opt-out.** `allowManualEdits`, `allow_manual_edits`, `allow-dirty` and `stale-check: false` delete the guard with the edit; the fleet's `grimoire-lore` `publish.yml` did exactly that.
6. **Thin CI is a design default, not a hard rule (CONSIDER).** Put commands a developer runs locally in a task runner; keep everything only the platform provides (triggers, permissions, `id_tokens`, secret mapping, cache, artifacts, services, matrix, concurrency, environments, timeouts) in the CI file. The evidence for the boundary is argued, not measured. The measured parts ship as SHOULD: credentials degrade, `.task/` fingerprints are empty on fresh runners, and `::` workflow commands print literally on GitLab.
7. **One Taskfile may serve both platforms; one CI file never does.** A dual-platform repo writes two thin CI files over one task layer. Dagger is an opt-in architecture: it needs a container engine (dind on GitLab) and is not a drop-in task runner (1.0-beta docs as of 2026-12).
8. **GitLab dynamic child pipelines are generators only when the job set is run-time data.** Otherwise use `parallel:matrix`, `rules` or `spec:inputs`. Nothing is committed, so there is no drift guard; the generator gets a golden-render test instead.
9. **Numbering.** The map assigned `GHA-FLOW-29+` and `GL-FLOW-20+`. While this file was written, the ci-gha-workflow wave-2 revision assigned `GHA-FLOW-29..42` (and is still growing), and the ci-gitlab-pipelines wave-2 revision has three dives pending on `GL-FLOW-20+`. To prevent a collision, this group takes the blocks `GHA-FLOW-50..59` and `GL-FLOW-50..54`. The rule author renumbers densely at landing.

## The ruleset

Rows that apply to both platforms carry two IDs, one per rule file. Rows the dives proposed that an existing row already owns are not restated; see "Not restated" below the list.

### Release trigger shape

**GHA-FLOW-50 (MUST).** In a workflow that runs on `push: tags`, run a verify job before any job that holds a publish secret, `id-token: write` or an `environment:`. The verify job checks out with `fetch-depth: 0` and `persist-credentials: false`, and fails unless `git merge-base --is-ancestor "$GITHUB_SHA" origin/main` succeeds. Write the test as `if ! git merge-base --is-ancestor …; then exit 1; fi`. Never compare `$?` with 1 and never append `|| true`. The publish jobs `needs:` the verify job.
- Rationale: the tag filter selects by name only, so anyone who may push a tag can release an unmerged commit (measured: `RELEASING refs/tags/v9.9.9-evil at 4f0350c…`, `Job succeeded`). With a shallow clone, the check is red for any legitimate tag below the tip of `main` (measured: `v0.9.0` red at depth 1, green at full depth). Exit code 128 (object missing) passes a `[ $? -eq 1 ]` guard ([release §3, §4](ci-structure/ci-release-trigger-shape.md)). An environment deployment policy matches the ref name, so it admits a `v*` tag on any commit (docs wording; hosted run NOT MEASURED). The ancestry job must therefore run before the environment job, not instead of it.
- Verify (all three print nothing):
  - `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' | xargs -0 -r awk 'FNR==1{j=0;p=0;h=0} /^jobs:/{j=1} j{next} /^  push:/{p=1;next} /^  [^ #]/{p=0} p && !h && /^    tags(-ignore)?:/{print FILENAME; h=1}' | while read -r f; do grep -q 'merge-base --is-ancestor' "$f" || echo "no ancestry: $f"; grep -q 'fetch-depth: 0' "$f" || echo "no full fetch: $f"; done`
  - `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -nE 'is-ancestor[^|]*(;|&&)[[:space:]]*\[+[[:space:]]*\$\?|is-ancestor.*\|\|[[:space:]]*true'`
  - Reading: the publish job's `needs:` names the verify job.
  - The awk handles block-style `on:` with 2-space indentation. Observed 2026-12-11 on the fleet: it lists 10 tag-triggered files where a loose `tags:` grep lists 25. It is quiet on `workflow_dispatch: inputs: tags:`, and it is red on the planted `[ $? -eq 1 ]` form.
- Severity: MUST. The mechanism was measured under `act` and on 4 hosted runs of `ocx-sh/website`.

**GHA-FLOW-51 (MUST).** When a bot or release tool (release-please, release-plz, changesets, `git push` of a tag in a workflow) creates a tag and another workflow must start on that tag, create the tag with a GitHub App installation token scoped to the repository. Otherwise, publish in the same run, gated on the tool's output (for example `release_created`). Never use `GITHUB_TOKEN` for that tag. Never use a long-lived PAT with access to all repositories.
- Rationale: "events triggered by the `GITHUB_TOKEN` will not create a new workflow run", except `workflow_dispatch` and `repository_dispatch` ([GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token)). All three release tools default to that token ([release §5](ci-structure/ci-release-trigger-shape.md)), so the tag-triggered publish silently never runs. Separately, pushing more than three tags at once creates no events at all ([events: push](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#push), as of 2026-12).
- Verify: if the GHA-FLOW-50 awk lists any file, run `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -nE 'release-please-action|changesets/action|release-plz/action|git push[^#]*(--tags|refs/tags|[[:space:]]v[0-9$])|gh release create'`. For each hit, read the `token:`, `github-token:` or `GH_TOKEN:` value. `secrets.GITHUB_TOKEN`, `github.token`, or no value at all is a violation unless the same job or run also publishes. Reading heuristic.

**GHA-FLOW-52 (MUST).** A `workflow_dispatch` release refuses to publish unless all three hold: `GITHUB_REF` equals `refs/heads/main`, the version input matches an anchored regex, and no tag for that version exists yet. The tag is created last, by the workflow, after build, sign and verify.
- Rationale: the dispatch ref and inputs are chosen by the caller. Fleet exemplar: `ocx-sh/ocx/.github/workflows/release.yml:149-158` (regex, ref refusal, existing-tag refusal), with the tag created by `gh release create --target` at `:428-444` ([posture §6](ci-audit/fleet-github-posture.md)).
- Verify: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -lE '^  workflow_dispatch:' | xargs -r grep -lE 'release|publish' | while read -r f; do grep -q 'refs/heads/main' "$f" || echo "no ref check: $f"; done` prints nothing. Then read each listed file for the regex and existing-tag refusals. The second `grep -l` is a name heuristic.

**GHA-FLOW-53 (MUST, settings, for tag-push releases; SHOULD otherwise).** A repository whose release starts on a tag push carries a tag ruleset on the release pattern (`v*`) with restrict creations, restrict updates and restrict deletions. Its bypass list holds only the release GitHub App or a named release role.
- Rationale: the ruleset closes who may tag, and GHA-FLOW-50 closes which commit is tagged. Both are needed: neither platform's tag protection checks ancestry ([rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets); a rule binding a tag to a protected branch is not in the page: UNVERIFIED that none exists).
- Verify: `gh api "repos/$R/rulesets" --jq '.[] | select(.target=="tag") | .name'` is non-empty, and `gh api "repos/$R/rulesets/<id>"` shows `creation`, `update` and `deletion` rules plus a minimal `bypass_actors`.

**GL-FLOW-50 (MUST).** A GitLab tag release pipeline runs an `ancestry` job in a stage before the `release:` job. The job sets `GIT_DEPTH: "0"`, fetches the default branch explicitly with `git fetch origin "+refs/heads/$CI_DEFAULT_BRANCH:refs/remotes/origin/$CI_DEFAULT_BRANCH"`, and then runs `git merge-base --is-ancestor "$CI_COMMIT_SHA" "origin/$CI_DEFAULT_BRANCH" || exit 1`. A job that runs on a tag never reads `$CI_COMMIT_BRANCH`.
- Rationale: `CI_COMMIT_BRANCH` is "Not available in … tag pipelines" ([predefined variables](https://docs.gitlab.com/ci/variables/predefined_variables/)). New projects clone at depth 20 ([pipeline settings](https://docs.gitlab.com/ci/pipelines/settings/), as of 2026-12). The ancestry logic was measured under gitlab-ci-local 4.78.0: `v9.9.9` on a feature commit failed, and the release job never ran ([release §8](ci-structure/ci-release-trigger-shape.md)). The dive's `--depth=0 || --unshallow` form fails on a complete clone (measured in consolidation), so the explicit refspec fetch is the shipped form. The real-runner run is NOT MEASURED.
- Verify: `git ls-files -z '.gitlab-ci.yml' '.gitlab-ci.yaml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r grep -lE '^[[:space:]]+release:' | while read -r f; do grep -q 'is-ancestor' "$f" || echo "no ancestry: $f"; grep -qE 'GIT_DEPTH:[[:space:]]*"?0"?' "$f" || echo "no full depth: $f"; done` prints nothing. Reading: the `ancestry` job is in an earlier stage or is listed in `needs:`. `CI_COMMIT_BRANCH` does not appear in any job whose rules test `CI_COMMIT_TAG`.

### Generated workflow files

**GHA-FLOW-54 (SHOULD).** A repository whose workflow files are rendered by a generator runs a drift guard. The guard renders from the committed source on a clean `actions/checkout` with `persist-credentials: false`, then runs `git diff --exit-code -- .github/workflows`. Its job has `permissions: contents: read`, references no `secrets.*`, and installs the generator version that the file header or answers file records. When the guard feeds a required check, GHA-FLOW-04 applies: no `paths` filter on its trigger.
- Rationale: on a clean checkout, the guard goes red on a committed hand edit (measured). Over an uncommitted edit, the guard's own render overwrites the edit and exits 0 (measured, [gen §3.2, §3.6](ci-structure/gha-generated-workflows.md)). The guard runs generator code, so it must hold no write token. An unpinned generator makes the guard flap on every generator release. A path-filtered required check stays Pending ([troubleshooting required checks](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks)). A guard that the generator emits into the generated set (cargo-dist's `dist plan` inside `release.yml`, `cargo-dist/src/lib.rs:925-928`) disappears together with a hand edit, so add one external check as well.
- Verify: when `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -il -E 'generated by|do not edit'` lists any file, `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -lE 'git diff --exit-code|generate --check|check_integrity'` must also be non-empty. Read the guard: the render runs after checkout and before the `git diff`, and `permissions:` plus the absence of `secrets.` hold.

**GHA-FLOW-55 (SHOULD).** Never set a generator's manual-edit opt-out (`allowManualEdits`, `allow_manual_edits`, `allow-dirty`, `stale-check: false`) to turn a red guard green. When an owner sets one, the setting carries a dated reason and a CODEOWNERS entry, and the file stays under GHA-GATE-09 lint.
- Rationale: the opt-out removes the guard together with the edit. With a marker-skip lint gate, a planted injection then passes with nothing red (measured, [gen §3.4](ci-structure/gha-generated-workflows.md)). Every exemplar documents its opt-out as discouraged (cargo-dist "We recommend avoiding setting this"; mirror "To opt out (discouraged)").
- Verify: `git ls-files -z | xargs -0 -r grep -n -E 'allowManualEdits|allow_manual_edits|allow-dirty|stale-check:[[:space:]]*false'` prints nothing, or each hit has an adjacent dated reason and its file matches a `CODEOWNERS` pattern.

**GHA-FLOW-56 (SHOULD).** Before editing a workflow file, read its first five lines. If they carry a generator marker, edit the source the header names (template, `mirror.yml`, `dist-workspace.toml`, `.copier-answers.yml`, `.md` for gh-aw) and re-render. Never hand-edit the output. A pull request that changes a generated file without changing its source, or whose generated diff differs from a re-render, is rejected.
- Rationale: one template line fixes or breaks every consumer. The fleet's 450 mirror jobs without `permissions:` come from one template ([posture smell 1](ci-audit/fleet-github-posture.md)). A hand fix is reverted at the next render.
- Verify: `git diff --name-only "$BASE"...HEAD -- .github/workflows | while read -r f; do head -5 "$f" | grep -qiE 'generated|do not edit' && echo "generated file changed: $f"; done`. For each listed file, the same diff also changes its source, and the guard's re-render is clean. Procedure check for `ci-review`.

**GL-FLOW-51 (SHOULD).** Use a dynamic child pipeline (`trigger: include: - artifact:`) only when the job set cannot be written down before the pipeline runs (discovered packages, changed-path discovery, configuration from an external registry). Otherwise use `parallel:matrix`, `rules` or `spec:inputs` with a static `include`. When you do generate, the generator script has a golden-render test over every input shape in its own repository, its version is pinned, and the child config has no CI/CD variables in its `include:` section.
- Rationale: a dynamic child hides its jobs from static lint and from the pipeline editor. "You cannot use CI/CD variables in an `include` section in a dynamic child pipeline's configuration". Nesting stops at two child levels ([downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/), as of 2026-12). Linting the generated artifact before `trigger` is CONSIDER until measured (CI Lint of an artifact: NOT MEASURED).
- Verify: `git ls-files -z '*.gitlab-ci.yml' ':(glob).gitlab/ci/**/*.yml' | xargs -0 -r grep -n -A3 -E '^[[:space:]]+trigger:' | grep -E 'artifact:'` lists dynamic children. For each, the reviewer asks whether `rules`, `parallel:matrix` or `spec:inputs` could express it.

### Thin pipeline (task runner seam)

**GHA-FLOW-57 / GL-FLOW-52 (CONSIDER).** Put every command a developer must be able to run locally (lint, test, build, package, generate, report production) in the task runner. A CI step calls it as `task <target>` with at most one `env:` block, and a shell body longer than 5 lines moves into a task. Keep in the CI file what only the platform provides: triggers and `rules:`, `permissions`/`id_tokens`, secret mapping, cache keys and restore, artifact upload and `artifacts:reports`, `services`, matrix fan-out, `concurrency`/`resource_group`, environments, timeouts and runner selection.
- Rationale: one task layer serves both platforms and the developer shell. The seam is already the fleet's shape: 214 of 224 task-calling steps are 2 lines or fewer. 183 of 706 non-generated inline steps still have 5 or more lines ([thin §2, §6](ci-structure/ci-thin-pipeline.md)). The boundary itself rests on runner documentation claims and the dive's argument, not on a measured failure, so it ships as CONSIDER.
- Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r awk 'FNR==1{n=0} /run: *[|>]/{n=1; c=0; next} n&&/^ *[a-z-]+:/{n=0} n{c++; if(c==6) print FILENAME": "FNR}'` lists the long bodies (reading heuristic).

**GHA-FLOW-58 / GL-FLOW-53 (SHOULD).** A task runs with no CI variables and no credentials. Secrets enter as environment variables that the CI step maps, and the task skips or degrades when they are absent. A task reads a platform variable only with a local default (`${RUNNER_TEMP:-/tmp}`), never branches its logic on `GITHUB_ACTIONS` or `GITLAB_CI`, and never mints a token, uploads an artifact or calls a platform API. Service endpoints come from env, not from hard-coded service names. A task shared with GitLab never echoes `::` workflow commands by hand. It uses Task's own `output: group` markers or writes `$GITHUB_STEP_SUMMARY` only when the variable is set.
- Rationale: fork-triggered GitHub runs receive no secrets except `GITHUB_TOKEN`, and GitLab protected variables reach only protected refs ([using secrets](https://docs.github.com/en/actions/how-tos/security-for-github-actions/security-guides/using-secrets-in-github-actions), [GitLab variables](https://docs.gitlab.com/ci/variables/)). The `::warning` lines printed literally on GitLab, which has no step summary (measured under gitlab-ci-local). Task 3.53.1 adds `::error` itself only when `GITHUB_ACTIONS=true` (measured, [thin §3](ci-structure/ci-thin-pipeline.md)). Exemplar: `ocx-sh/ocx/taskfile.yml:6-16` derives its cache credential from a file existing, because forks and developer shells have none.
- Verify: `git ls-files -z '[Tt]askfile*.y*ml' '*.taskfile.y*ml' 'taskfiles/*' '[Jj]ustfile' '.mise.toml' 'mise.toml' | xargs -0 -r grep -nE 'secrets\.|ACTIONS_ID_TOKEN|id_tokens|upload-artifact|gh api|glab |echo[^#]*::(error|warning|notice|group)|(GITHUB_ACTIONS|GITLAB_CI)[^:-]|\$(GITHUB|RUNNER|CI_PROJECT)_[A-Z_]+([^:A-Z_-]|$)|\$\{(GITHUB|RUNNER|CI_PROJECT)_[A-Z_]+\}'` prints nothing. Read any hit: a `${VAR:-default}` read is allowed and is not matched. Observed 2026-12-11 on a planted Taskfile: red on a hand-echoed `::warning::`, a `$GITLAB_CI` branch, `$GITHUB_WORKSPACE` and `${GITHUB_WORKSPACE}`; quiet on `${RUNNER_TEMP:-/tmp}`.

**GHA-FLOW-59 / GL-FLOW-54 (SHOULD).** Never count on Task's `sources`/`generates` up-to-date skip in CI unless the CI file restores `.task/` and the `generates` paths through `actions/cache` or GitLab `cache:`.
- Rationale: the fingerprint lives in `.task/` inside the workspace. A fresh runner has none, so the task always runs (measured: `Task "package" is up to date` on the second local run, then a rebuild after `rm -rf .task`, [thin §3](ci-structure/ci-thin-pipeline.md)). The cache key belongs to the CI file (GHA-CACHE, GL-SEC-16/17).
- Verify: if `git ls-files -z '[Tt]askfile*.y*ml' '*.taskfile.y*ml' 'taskfiles/*' | xargs -0 -r grep -lE '^[[:space:]]+(sources|generates):'` is non-empty, then `git ls-files -z '.github/workflows/*' '.gitlab-ci.yml' | xargs -0 -r grep -nE '(^|[[:space:]/-])\.task(/|[[:space:]]|$)'` is non-empty, or no CI step or review claim relies on the skip.

### Changed rules (proposed edits to other groups' rows)

- **GHA-GATE-09 (MUST, confirmed; two edits).** (a) Add: "A passing drift guard is not evidence that a generated file is safe; lint the file as committed, and never cite a drift check as the reason for a lint or zizmor exclusion." (b) Replace "A generator's own test renders every template" with "A generator's own test renders every template variant (one fixture per template branch), runs the gate on each output, and goes red on a planted bad fixture kept in the repository." Evidence: render test red on exactly the planted variant (actionlint rc 1, zizmor `template-injection` High). Drift guard rc 0 on a config-level injection ([gen §3.1, §3.5](ci-structure/gha-generated-workflows.md)).
- **GL-GATE-11 (MUST; one addition).** Add `GITLAB_CI` to the list: gitlab-ci-local 4.78.0 sets `GITLAB_CI=false` where a real runner sets `true`, and it mints no `id_tokens` value (measured, [thin §3](ci-structure/ci-thin-pipeline.md)).
- **GHA-TOK-05 (MUST; one sentence).** Add: "A job triggered by a tag needs a tag-pattern deployment policy, and a branch-only policy blocks it. The policy matches the ref name, not the commit's history, so GHA-FLOW-50's ancestry job runs before the environment job."
- **GHA-FLOW-07 (MUST; cross-reference).** Add "Tags: see GHA-FLOW-51" so the bot-token rule covers both events that `GITHUB_TOKEN` cannot trigger.

### Not restated (owned elsewhere)

| Dive candidate | Owner | Why not a new row |
|---|---|---|
| release: immutable releases, draft then publish (GHA-FLOW-g) | GHA-UNIT-19 | Same control. Note there: it freezes a release and does not check provenance |
| release: GitLab `$CI_COMMIT_REF_PROTECTED == "true"` in release rules (GL-FLOW-b) | GL-SEC-05 | Already requires a protected ref for jobs holding `release:` |
| release: environment on every publish job | GHA-TOK-05 | Amended above |
| release: GitLab `release:` job, image, SemVer gate | GL-CAT-04/05/06/07 | Component release owns them |
| generated: guard must not be path-filtered (rule 6) | GHA-FLOW-04 | Same rule; cited in GHA-FLOW-54 |
| generated: self-mutating bot on `workflow_run` (rule 11) | GHA-SEC-06/07 | `workflow_run` plus PR head checkout plus artifact |
| generated: unavailable scanner reported as unverified (rule 12) | GHA-GATE-08/11 | Gate fail-closed rows |
| thin: pin the task runner version (rule 8) | GHA-PIN (installer and setup pins) | Same pin policy |
| thin: emulator not trusted for detection or OIDC (rule 11) | GL-GATE-11, GHA-GATE-13 | Amended above |
| thin: Dagger only with a container engine (rule 14) | none: procedure note in `github-action-author`/`ci-review` | 1.0-beta GitLab path UNVERIFIED; low yield |
| release: version committed in the bump, tag only confirms it | procedure content (`ci-review`, `*-release` skills) | Argued; low yield once GHA-FLOW-50/53 hold |

### Dated facts

| Fact | Value | URL | Source date |
|---|---|---|---|
| Events from `GITHUB_TOKEN` create no workflow runs | except `workflow_dispatch`, `repository_dispatch` | https://docs.github.com/en/actions/concepts/security/github_token | read 2026-12-11 |
| Bulk tag push | no events when more than 3 tags are pushed at once | https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#push | read 2026-12-11 |
| `actions/checkout` current major; `fetch-depth: 0` | v7; "all history for all branches and tags" | https://github.com/actions/checkout | read 2026-12-11 |
| Environment reviewers and wait timers on Free/Pro/Team | public repositories only | https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments | read 2026-12-11 |
| Tag rulesets | restrict creations, updates, deletions; bypass by role, team or App; no ancestry rule documented | https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets | read 2026-12-11 |
| GitLab default clone depth for new projects | 20; `0` or empty fetches all branches and tags | https://docs.gitlab.com/ci/pipelines/settings/ | read 2026-12-11 |
| GitLab `CI_COMMIT_BRANCH` in tag pipelines | not available | https://docs.gitlab.com/ci/variables/predefined_variables/ | read 2026-12-11 |
| GitLab dynamic child limits | 2 nesting levels; 1000 downstream per hierarchy; no variables in child `include`; child reports in MRs 18.6, security reports 18.9 | https://docs.gitlab.com/ci/pipelines/downstream_pipelines/ | read 2026-12-11 |
| actionlint file-level exclusion | none in 1.7.12 (`paths.<glob>.ignore` filters messages) | https://raw.githubusercontent.com/rhysd/actionlint/v1.7.12/docs/config.md | v1.7.12, 2026-03-30 |
| zizmor whole-file ignore form | `rules.<id>.ignore: [file.yml]`, zizmor 1.33.1 | https://docs.zizmor.sh/configuration/ | read 2026-12-11 |
| cargo-dist drift check | `dist generate --check`; also run by `dist plan`; opt-out `allow-dirty` | https://github.com/axodotdev/cargo-dist | clone 96b686d, 2026-12-06 |
| gh-aw compile-time scanners | `gh aw compile --actionlint --zizmor --poutine`; Docker scanners do not block when Docker is missing | https://github.com/github/gh-aw | clone 99dfcb3, 2026-12-10 |
| copier staleness check | `copier check-update --quiet` exits 2 when an update exists | https://copier.readthedocs.io/en/stable/updating/ | read 2026-12-11 |
| Task CI behaviour | automatic `::error title=Task '<t>' failed::` when `GITHUB_ACTIONS=true`; Task 3.53.1 | https://taskfile.dev/docs/guide/output | read 2026-12-11 |
| gitlab-ci-local fidelity | 4.78.0: `GITLAB_CI=false`, no `id_tokens` value | https://github.com/firecow/gitlab-ci-local | measured 2026-12-11 |
| act host mode | 0.2.99 runs steps in an empty `hostexecutor` directory | https://github.com/nektos/act | measured 2026-12-11 |
| Dagger | 1.0-beta docs; Cloud Checks "You do not need a CI workflow file"; GitLab via dind (0.16 page) | https://docs.dagger.io/next/adopting/triggers/github-actions | read 2026-12-11 |
| GitHub step summary cap | 1 MiB per step | https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands | read 2026-12-11 |

## Applied to the fleet

Read-only. Violations are findings for the owner.

| Rule | Status | Evidence |
|---|---|---|
| GHA-FLOW-50 | **violated** (9 of 10) | Tag-triggered without ancestry: `ocx-sh/catalog/.github/workflows/release.yml`, `ocx-sh/conventions/.github/workflows/publish.yml`, `ocx-sh/indexbot/.../release.yml`, `ocx-sh/ocx-mirror-sdk/.../release.yml`, `ocx-sh/rules_ocx/.../release.yml`, `ocx-sh/www-setup/.../{release,site}.yml`, `grimoire-rs/indexer/.../release.yml`, `grimoire-rs/vscode/.../release.yml` (consolidation awk run; [posture §6](ci-audit/fleet-github-posture.md)) |
| GHA-FLOW-50 | satisfied | `ocx-sh/website/.github/workflows/release.yml:32-33` (`fetch-depth: 0`, `persist-credentials: false`), `:45` (`if ! git merge-base --is-ancestor`). The posture audit cites `:25-41`; the check sits at `:45` |
| GHA-FLOW-51 | satisfied (pattern) | `ocx-sh/devcontainer-features/.github/workflows/release.yml:5`: tags with `GITHUB_TOKEN` and publishes in the same run. 0 fleet uses of release-please, changesets or release-plz |
| GHA-FLOW-52 | satisfied | `ocx-sh/ocx/.github/workflows/release.yml:149-158`, tag created last at `:428-444` |
| GHA-FLOW-53 | **violated** | 0 tag rulesets in the 9 tag-release repos; `ocx-sh/conventions` and `ocx-sh/indexbot` have no ruleset at all ([posture §6](ci-audit/fleet-github-posture.md)) |
| GHA-GATE-09 (amended) | **violated** | `ocx-sh/conventions/fleet.toml:217` `zizmor_ignore = [".github/workflows/release.yml"]  # cargo-dist generates and drift-checks it`: the exact non sequitur the amendment bans. 904 of 1,390 files skipped by marker ([posture smell 4](ci-audit/fleet-github-posture.md)) |
| GHA-FLOW-54 | partly satisfied | `verify-generated.yml` in 110 of 111 contrib repos ([shape](ci-audit/fleet-github-shape.md)), but path-filtered (`ocx-contrib/mirror-age/.github/workflows/verify-generated.yml:11-19`), so it cannot be a required check as-is (GHA-FLOW-04) |
| GHA-FLOW-55 | **violated** | `ocx-sh/grimoire-lore/.github/workflows/publish.yml:1-3`: "`allowManualEdits`: true, so the `verify-ci` drift guard is no longer emitted"; also lint-skipped by marker |
| GHA-FLOW-56 | new commitment | 450 mirror jobs without `permissions:` need one template fix, not 450 hand edits ([posture smell 1](ci-audit/fleet-github-posture.md)) |
| GHA-FLOW-57 | partly satisfied | `ocx-sh/indexbot` 16 of 17 steps call task; `ocx-sh/catalog` 18 of 32; 183 of 706 non-generated inline steps have 5+ lines ([thin §2](ci-structure/ci-thin-pipeline.md)) |
| GHA-FLOW-58 | satisfied | Platform reads in Taskfiles all carry a local default: `ocx-sh/ocx-mirror/taskfiles/bazel.taskfile.yml:58`, `ocx-sh/rules_ocx/taskfile.yml:138-140`; credential derived from file existence at `ocx-sh/ocx/taskfile.yml:6-16`; 0 `run:` bodies touch `ACTIONS_ID_TOKEN` |
| GHA-FLOW-59 | not satisfied (cost only) | 9 repos declare `sources`/`generates`; 0 workflows cache `.task`, so CI rebuilds every time (consolidation grep) |
| GL-FLOW-50..54 | no evidence | Fleet is GitHub-only |

## AI-agent failure modes

Ranked by how often each bites (fleet prevalence plus dive tables), grouped by mechanism.

1. **Edit the output, not the source.** The agent sees YAML, not the generator. It hand-fixes a generated workflow, then makes the red guard green with `allowManualEdits`/`allow-dirty`/`stale-check: false`, or quiets lint with a marker skip, `grep -v generated`, or a whole-file `zizmor.yml` ignore. Fleet: 65 % of files generated; one opt-out live. **Check:** `head -5 <file> | grep -iE 'generated|do not edit'` before any edit (GHA-FLOW-56); the opt-out grep (GHA-FLOW-55); the GHA-GATE-09 marker grep.
2. **A name stands in for provenance.** The agent writes `on: push: tags: ['v*']` and treats the tag as reviewed, or treats an environment tag policy, the `$SEMVER_TAG` rule, or immutable releases as a provenance check. It trusts a `workflow_dispatch` ref. Fleet: 9 of 10 tag workflows. **Check:** GHA-FLOW-50 awk plus `is-ancestor` grep; GHA-FLOW-52 `refs/heads/main` grep; GL-FLOW-50 grep.
3. **A default that looks complete.** The agent leaves checkout at default depth next to an ancestry check, keeps GitLab depth 20, tags with `GITHUB_TOKEN` and waits for a workflow that never starts, or declares `sources`/`generates` and expects CI to skip. **Check:** `fetch-depth: 0` and `GIT_DEPTH: "0"` greps; GHA-FLOW-51 token read; the `.task` cache grep (GHA-FLOW-59). For the token: watch that the bot-created tag actually shows a run.
4. **A fail-open exit test.** The agent writes `is-ancestor …; [ $? -eq 1 ] && exit 1` or appends `|| true`, so exit 128 (missing object) passes. Or it copies a fallback chain (`--depth=0 || --unshallow`) that fails on a full clone. **Check:** the GHA-FLOW-50 second grep; run the guard once on a known-good older tag and once on a planted branch tag.
5. **Portability by detection.** The agent branches tasks on `GITHUB_ACTIONS`/`GITLAB_CI`, reads `GITHUB_WORKSPACE`/`CI_PROJECT_DIR`, puts `${{ secrets.X }}` in a Taskfile, echoes `::error::` in a task that GitLab also runs, or wraps `upload-artifact` in a task through `gh`. **Check:** the GHA-FLOW-58 grep; run the task once with no CI variables set.
6. **Green means safe.** The agent cites a green drift guard as the reason to skip lint, a gitlab-ci-local run as proof of `GITLAB_CI`/OIDC behaviour, or a dynamic child as "linted" because its parent passed. **Check:** reading heuristic against the GHA-GATE-09 amendment, GL-GATE-11 and GHA-GATE-13; any token or detection claim cites a hosted run id.
7. **Invented flags.** The agent writes `dist generate --verify`, `gh aw lint` or `copier verify`. **Check:** run `<tool> --help` and cite the exact flag (`dist generate --check`, `gh aw compile --actionlint --zizmor --poutine` and `copier check-update` are real).

## Conflicts resolved

1. **ID numbering versus the concurrent ci-gha-workflow revision.** The map gave `GHA-FLOW-29+`/`GL-FLOW-20+`. The ci-gha-workflow revision took 29..42 while this file was written, and GitLab wave-2 dives are pending on 20+. Resolved: this group uses `GHA-FLOW-50..59` and `GL-FLOW-50..54`, and the author renumbers at landing.
2. **GitLab ancestry fetch.** The release dive's `git fetch … --depth=0 || git fetch --unshallow` together with its own `GIT_DEPTH: 0` advice always fails: `--depth=0` is rejected (rc 128), and `--unshallow` on a complete clone is rejected (rc 128). Measured in consolidation. Resolved: `GIT_DEPTH: "0"` plus an explicit refspec fetch of the default branch. The explicit fetch also avoids depending on the tag pipeline's refspecs, which are undocumented.
3. **"Tasks never read platform context" versus the fleet exemplar.** The thin dive's rule 3 would flag `${RUNNER_TEMP:-…}`, the very pattern it cites as good (`ocx/taskfile.yml:6-16`). Resolved: a read with a local default is allowed; requiring a platform variable or branching on the platform is not.
4. **Tag ruleset severity.** The release dive lists it as MUST in its candidates but as SHOULD for shapes B and C in its own guard table. Resolved: MUST (settings) for tag-push releases, SHOULD otherwise.
5. **Thin-pipeline severity.** The dive states its candidates normatively. Their basis is runner documentation and the dive's argument, so the boundary row is CONSIDER. Only the measured mechanisms (credential degradation, literal `::` on GitLab, `.task/` fingerprint) ship as SHOULD.
6. **Drift guard as lint justification.** `fleet.toml:217` exempts a file from zizmor because "cargo-dist generates and drift-checks it". Experiment 3.5 shows a drift guard is blind to a bad source. Resolved by the GHA-GATE-09 amendment.
7. **Drift guard severity.** The generated dive proposes guard rows as GHA-FLOW rows of equal weight to lint. Safety is already MUST under GHA-GATE-09, and the guard protects fix-once maintainability. Resolved: the guard is SHOULD; lint stays MUST.
8. **Duplicates with existing rows.** Path-filtered guard → GHA-FLOW-04. Immutable releases → GHA-UNIT-19. Protected-ref release rules → GL-SEC-05. Emulator limits → GL-GATE-11/GHA-GATE-13. No new rows for these; see "Not restated".

## Open questions

### Needs an owner decision

- The 8 tag-push release workflows without ancestry (fleet table): add the GHA-FLOW-50 verify job, or move them to dispatch (GHA-FLOW-52, the `ocx` shape)?
- Add `v*` tag rulesets (GHA-FLOW-53) on the 9 tag-release repos, and protect `main` on `ocx-sh/conventions` and `ocx-sh/indexbot`?
- `grimoire-lore` `publish.yml`: keep `allowManualEdits: true` with a CODEOWNERS entry and a dated reason, or fix the indexer config and drop the opt-out?
- `fleet.toml:217` `zizmor_ignore` for cargo-dist `release.yml`, and the marker skip of 904 mirror files: lift them (GHA-GATE-09)?
- `verify-generated.yml`: drop the `paths:` filter so it can become a required check, or keep it advisory?
- Accept the `GHA-FLOW-50..59`/`GL-FLOW-50..54` blocks, or renumber now against the final ci-gha-workflow and ci-gitlab-pipelines numbering?
- Ship GHA-FLOW-57/GL-FLOW-52 (thin boundary, CONSIDER) as a rule row, or only as procedure content in the three authoring skills?

### Deserves another research round

- **ci-release-trigger-shape (hosted):** does an environment tag policy on `v*` admit a job from a tag on an unmerged commit? Expected yes from the docs wording; needs a scratch repo. Does real `actions/checkout` at the default depth on a tag push lack `origin/main`, so the check errors closed?
- **ci-release-trigger-shape (GitLab runner):** which refspecs a tag pipeline fetches. Does `origin/<default>` exist at `GIT_DEPTH: 0` without an explicit fetch? Run the GL-FLOW-50 job on the local CE runner.
- **ci-release-trigger-shape (docs):** whether release-please and release-plz document the GitHub App token path (one page 404'd), and whether GitHub tag rulesets can bind a tag to a protected branch.
- **gha-generated-workflows:** does gh-aw's runtime stale-lock check fail the activation job before the agent job on a hand-edited `.lock.yml`? Can CI Lint (API or `glab ci lint`) lint a dynamic child artifact from the generating job on local CE?
- **ci-thin-pipeline:** the Dagger 1.0-beta GitLab self-hosted path (the page 404'd), and cache persistence on ephemeral runners. Whether `just` or `mise` document a CI setup and Windows-shell behaviour.

## Sub-artifacts

- [ci-structure/ci-release-trigger-shape.md](ci-structure/ci-release-trigger-shape.md): four release trigger shapes, `act` and gitlab-ci-local ancestry experiments, the tag-token trap, decision and guard tables.
- [ci-structure/gha-generated-workflows.md](ci-structure/gha-generated-workflows.md): generator exemplars (cargo-dist, gh-aw, projen, copier, CUE), the drift-guard versus lint experiment, linter exclusion surfaces, GitLab dynamic children.
- [ci-structure/ci-thin-pipeline.md](ci-structure/ci-thin-pipeline.md): the task-runner seam, fleet census of `run:` steps, one Taskfile under `act` and gitlab-ci-local, what only the platform provides, Dagger.

## Key sources

- https://docs.github.com/en/actions/concepts/security/github_token
- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#push
- https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets
- https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments
- https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks
- https://github.com/actions/checkout
- https://github.com/googleapis/release-please-action
- https://github.com/changesets/action
- https://docs.gitlab.com/ci/variables/predefined_variables/
- https://docs.gitlab.com/ci/pipelines/settings/
- https://docs.gitlab.com/ci/pipelines/downstream_pipelines/
- https://docs.zizmor.sh/configuration/
- https://github.com/axodotdev/cargo-dist
- https://github.com/github/gh-aw
- https://taskfile.dev/docs/guide/output

## Revision log

2026-12-11, validation round 1, `skills/ci-review/` (inputs: the held-out gh and gl reports, `ci-audit/review-trigger-evals.md`). No rule ID is added, renumbered or retired. Only the review procedure changed, and the severity of a finding still comes from the depth row.
- **Gate reading (step 2).** The fence is read by output, never by exit status (`xargs` maps 1 to 123). A step with an absent input or a crashed tool is `did not run`. Tool calls are bounded and batched, because `actionlint` hung on large trees (cause not established). Known tool misfires on valid GitLab (`!reference` as a value, `spec:` plus `---`, `job: [value]` for a matrix job) are dropped at step 6 as tool limits.
- **Scope (step 1).** The glob takes `.github/workflows/**/*.md` (gh-aw `imports:`) and names the unit scripts, `func:` files under any name and Terraform or README trust policies as hand reads. The generator scan covers GitLab files and cites GHA-FLOW-56 by analogy, because no GitLab row exists (one repository, so no MUST). The GitLab include closure comes from `gl_files.sh` and feeds the checks.
- **Reference and rule lookup.** A preset `GHA_REF` or `GL_REF`, or any absolute catalog path, is a valid place. Only the reference of each platform in scope is required.
- **Pins and permissions.** The comment must be an exact tag, not a moving major, and the tier (`actions.lock`) is read first. `job_permissions.awk` severity follows the root block (GHA-TOK-01), so the review cannot reach `block` on a tree whose roots are `{}` from hits alone. Row 9 of the Non-Negotiables copy gains the Tier L clause and GHA-PIN-03.
- **Settings reads.** `REPO` and `BRANCH` are defined, the default branch is read and never assumed (`axios` required a check on `v1.x` and nothing on `main`), a count of required-check rules precedes the unbound-check filter, and an unset ruleset id is not queried.
- **Agent selector.** The copy of the agent-action list is replaced by a pointer to the one list in `agents-in-workflows.md`, plus a shape search; D10 reads `not graded` only after a hand check.
- **Partly taken:** A24 asked the skill to name the depth blocks per dimension. It states how to run them (one dimension at a time, output capped, placeholders set, example fences never run) and does not list them, because the depth files own their blocks and a list here would drift. Flow-style and `$VAR` includes stay a documented hand read.

Validation round 1 (2026-12-11), reference skill. GHA-FLOW-50 `tag_release.awk` gains a credential gate (a tag trigger alone prints nothing), a multi-line fail-open detection and a `release:` detection; the default branch replaces `main` in the prose. GHA-FLOW-52 widens its trigger words to `git tag`, force-pushes and `gh release` and accepts any default-branch name. GHA-FLOW-53 resolves the ruleset id through `jq` and `xargs -I`. New GHA-FLOW-62 (SHOULD: a `release: published` publish runs the ancestry verify; one repository measured). GHA-FLOW-54 and 56 use the first-five-lines marker test, and GHA-FLOW-55 limits its pathspec to `.github/` and generator configs.

Validation round 2 (2026-12-11), ci-review and ci-diagnose (no rule row added or renumbered). Step 1 lists workflows from the root `.github/workflows/` only (GitHub runs no nested copy; the Gate already did) and excludes vendored trees from the `action.yml` and GitLab lists; the generator scan reads comment lines with a generator wording and drops a vendor "DO NOT EDIT EXCEPT" header; a component project takes `gl_files.sh all`, not `pipeline`. Step 2 exports a `gh auth token` for the online zizmor layer, runs `check-jsonschema --builtin-schema vendor.github-actions` when no schema is vendored, reads zizmor WARN lines by the rule's degradation texts, summarises a long log by audit ID, treats the three template-disabled audits as noise on a tree with no zizmor config, and turns a missing tool version line or an empty workflow list into `did not run`; the actionlint batching is demoted to "when it hangs" (162 files finished in one call). Step 3 reads `gl_lint.py spec` as skipping `func.yml` and `step.yml` by name (not as reporting NODESC there) and feeds `func_yml.sh` the `gl_files.sh func` list. The GitHub settings block derives `REPO` from the clone, wraps each call in `get` (a 403 or 404 prints `did not run`), adds the public classic-protection read, and grades only environments a job names (the auto-created `copilot` environment fails nothing); the GitLab merged read removes `.gitlab-ci-local/` when it did not exist. `ci-diagnose` derives `REPO` the same way and says an unreplaced variable is `did not run`. **Rejected:** none of the ci-review or ci-diagnose rows.

Validation round 3 (2026-12-11), ci-review (no rule row added, changed or renumbered; inputs: `ci-audit/heldout-r3-*.md`). Step 1: a clean clone on the trunk (empty branch diff) is `scope: whole setup`; the lists include untracked files, so no template is copied into the tree; the generator scan reads `templates/*.yml` (a 27-template generated library was invisible); a shorthand include (`- .x.yml`) and a slash-less `local:` need the by-hand awk of `references/gitlab.md` (one tree: 16 files, 7 listed). Step 2: tool versions come from `actionlint -version`, `zizmor --version`, `check-jsonschema --version` because the fence prints `shellcheck` only; the known `gitlab-ci-local` rejections gain `tags: []`, `after_script: null` (both reproduced), a root file at `.gitlab/.gitlab-ci.yml` (`--file`) and the schema's `environment: {action: stop}` via `extends`. Step 3: self-test per platform in scope; depth-table checks run beyond the Gate subset; an empty or failed merged preview is `did not run`; GL-FUNC-07 text follows the row (hyphenated names MUST, `description`/`options`/`regex` SHOULD, runtime ignores them); `func_yml.sh` is Gate step 8b. Step 4: broad greps are read by `wc -l` and per-file count, not `head -50` (llvm 204 and 279 lines); SHOULD lines under a read root are one counted finding; the no-agent-file guard lines are `not graded`. `references/github.md`: zizmor `github_env ... shell not supported` is a note, `impostor_commit ... request error` and `contains parallel steps` are not (partial or did-not-run), the `--config` form drops the three templated audits without touching the tree, SEC-08 reading covers Octokit, org membership, `triage` and in-script checks, D6 reads a label- or needs-skippable required job. `references/gitlab.md`: GL-COMP-11 and GL-FUNC-18 reading prompts. **Rejected:** FLOW-62 in the copied row 19 (the copy never listed it; the rule owner splits the severity), `job_permissions.awk` one-job and `workflow_call`-only severity (check and TOK-01 owner), label-skippable gate and force-push as new rows (rule owners; ci-review carries a reading prompt only).
