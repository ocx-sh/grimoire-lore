---
title: "Generated workflow files: render tests, drift guards and lint of the output"
topic: ci-structure / gha-generated-workflows
agent: gha-generated-workflows (wave 2 deep dive)
model: sonnet
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers GitHub Actions workflow files written by a generator (copier, projen, cargo-dist, gh-aw, CUE, in-house CLIs) and GitLab dynamic child pipelines: what the generator repo and each consumer repo must do so output is linted, cannot drift by hand edit, and is fixed once at the source. Decides GHA-GATE-09.
  Not covered: hosted-run behaviour (NOT MEASURED where noted), reusable workflows and composite actions as the alternative reuse unit (other dives), GitLab components and Functions.
---

# Generated workflow files

## Table of contents
1. Summary
2. Findings (1 Fleet evidence; 2 Exemplars; 3 Experiment; 4 Linter exclusion surfaces; 5 GitLab dynamic child pipelines; 6 Generate vs reuse)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Generated workflow files get the same lint gate as hand-written ones, run on the committed rendered file: a header marker, filename list or file-level ignore must never exclude them (confirms GHA-GATE-09, MUST).
- A drift guard proves "file equals render of its source", never "file is safe": an injection placed in a consumer config or template renders identically and passes the guard (experiment 3.5).
- Therefore two independent checks are required: drift guard (render, then `git diff --exit-code`) and lint of the committed output. Neither replaces the other.
- A header-marker skip hides a hand-planted injection from lint; only the drift guard then catches it, and the guard disappears when the repo uses a manual-edit opt-out (experiment 3.3, 3.4).
- A drift guard emitted by the generator vanishes with the opt-out. The opt-out must live in a CODEOWNERS-protected file, be refused by the generator's own lint, or the guard must be hosted outside the file it protects (fleet: `allowManualEdits: true` at `ocx-sh/grimoire-lore/.github/workflows/publish.yml:2` removed its own guard).
- Run the drift guard on a clean committed checkout. Re-rendering over an uncommitted hand edit overwrites it and exits 0 (experiment 3.6).
- Put the guard's re-render in a workflow with `permissions: contents: read` and no secrets; the guard must be a required check, and a path-filtered required workflow stays Pending when skipped, so do not path-filter the required guard (GitHub docs).
- The generator repo tests every template variant: render each consumer config (or a fixture per variant) to a temp dir and run actionlint and zizmor over the output; the render test must go red on a planted bad variant (experiment 3.1).
- Opt-out escape hatches (`allow-dirty` in cargo-dist, `allowManualEdits`, `stale-check: false` in gh-aw, `allow_manual_edits` in ocx-mirror) are all documented as discouraged; treat any use as an owner-approval item and still lint the file.
- Fix at the source: a finding in a generated file is fixed in the template or config, then every consumer re-renders; review rejects a PR that edits a generated file without touching its source.
- cargo-dist runs its drift check inside the generated `release.yml` (`dist plan` calls `check_integrity`, equal to `dist generate --check`), so the check dies with a hand edit that removes it; keep a second, external check.
- gh-aw compiles `.md` to `.lock.yml` and can run actionlint, zizmor and poutine on the output in the same command (`gh aw compile --actionlint --zizmor --poutine`); the lock file also self-checks staleness at run time via a frontmatter hash.
- projen's self-mutation pattern (build fails and pushes a patch) trades a drift failure for a write-capable token in a `workflow_run` workflow; prefer fail-red for security-relevant repos.
- A GitLab dynamic child pipeline is a generator only when the job set depends on data known at run time; if `rules`, `parallel:matrix` or `spec:inputs` express the variation, use static includes.
- Dynamic child pipelines commit nothing, so there is no drift guard; the generator script needs a golden-render test in its own repo and the artifact must be linted before the `trigger` job (lint call NOT MEASURED).
- Copier template repos: consumers run `copier update`, so drift between consumer and template is detected with `copier check-update` (exit 2 under `--quiet` when an update exists), which is a staleness check and not an edit check; pair it with a re-render diff.

## Findings

### 1. Fleet evidence (read-only)

- 1,390 core workflow files; 904 from `ocx-mirror`, 359 from the `ocx-baseline` copier template, 65 percent generated overall; `verify-generated.yml` in 110 of 111 contrib repos ([`ci-audit/fleet-github-shape.md:148-152`](../ci-audit/fleet-github-shape.md)).
- The guard is itself generated and says how to turn it off: "To opt out (discouraged), set `allow_manual_edits: true` in mirror.yml — the repository then owns its workflows by hand and this guard is not emitted" (`ocx-contrib/mirror-age/.github/workflows/verify-generated.yml:7-9`, read 2026-12-11). Its triggers are path-filtered (`:11-19`), so it must not be a required check (finding 4.3).
- `ocx-sh/grimoire-lore/.github/workflows/publish.yml:1-13`: "`allowManualEdits: true`, so the `verify-ci` drift guard is no longer emitted"; the file is hand-edited and lint-skipped by marker.
- `ocx-sh/conventions/fleet.toml:217`: `zizmor_ignore = [".github/workflows/release.yml"]  # cargo-dist generates and drift-checks it`. A drift check is offered as the reason to skip lint, which experiment 3.5 shows is a non sequitur.
- 450 jobs (3 per `mirror-*.yml`) without `permissions:` fixed by one template line ([`fleet-github-posture.md:106,210`](../ci-audit/fleet-github-posture.md)): the fix-once benefit is real, and so is the inverse: one bad template line is 450 bad jobs.

### 2. Exemplars (cloned shallow under `~/.cache/research-lang/exemplars/ci/`)

| Exemplar (commit, date) | What renders | Where drift is checked | Output linted? | Hand-edit escape hatch |
|---|---|---|---|---|
| cargo-dist `96b686d`, 2026-12-06 | `.github/workflows/release.yml` from `dist-workspace.toml` / `Cargo.toml` | `dist generate --check` ("Check if the generated output differs from on-disk config without writing it", `cargo-dist/src/cli.rs:312-317`); also run implicitly by `dist plan`/`build`/`host`: `check_integrity` "is currently equivalent to `dist generate --check`" (`cargo-dist/src/lib.rs:925-928`), and `release.yml:80` runs `dist plan` in the generated `plan` job | No workflow linter in cargo-dist; its own repo CI runs fmt/clippy only (`.github/workflows/ci.yml`) | `allow-dirty = ["ci"]` ("We recommend avoiding setting this", book `reference/config.md:141-160`); mismatch error text points to it (`errors.rs:241`) |
| gh-aw `99dfcb3`, 2026-12-10 | `.md` frontmatter + prompt to `.github/workflows/*.lock.yml` with header "automatically generated by gh-aw. DO NOT EDIT" and a `gh-aw-metadata` line carrying `frontmatter_hash` and `body_hash` | Run time: activation job stale-lock check, `stale-check: true` default hashes frontmatter, `"full"` hashes body too (`docs/.../frontmatter-full.md:2100-2112`). CI: `ci.yml:191` verifies container pins of every `*.lock.yml` against the manifest | Yes, at compile: `gh aw compile --actionlint --zizmor --poutine --yamllint`, plus built-in in-process lint rules (`compilation-process.md:133-161,341-342`); Docker scanners are opt-in and "Docker unavailability does not block the gate" (`:388`), so a missing scanner is unverified, not green | `stale-check: false` (documented for "workflow source files managed outside the default GitHub repo context") |
| CUE (`cue-lang/cue`) | In cue 0.12.0 `internal/ci/` CUE generated `.github/workflows/*.yml` through `command: gen` ("delete" then "generate", header from `doNotEditMessage`) ([ci_tool.cue](https://sources.debian.org/src/golang-github-cue-lang-cue/0.12.0.-1/internal/ci/ci_tool.cue)) | `go generate ./...` as "the very end" step of the `test` job with a `checkGitClean` step after it ([trybot.cue](https://sources.debian.org/src/golang-github-cue-lang-cue/0.12.0.-1/internal/ci/github/trybot.cue)) | Not in that file: only staticcheck/vet on Go; no actionlint step found | None documented; deletion of stale files is part of generation |
| projen `eb46b10`, 2026-12-11 | Whole `.github/workflows/*.yml` from `.projenrc.ts`; marker line "~~ Generated by projen. To modify, edit .projenrc.ts and run ..." | `build.yml:228-247`: after build, `git diff --staged --patch --exit-code > repo.patch`; on diff the job fails with "Files were changed during build"; `self-mutation.yml` applies the patch on `workflow_run` | Not by projen; none of its workflows run actionlint/zizmor (not grepped exhaustively: UNVERIFIED) | Eject (`marker` and `readonly` file options, `src/file.ts:35-53`) |
| copier (`492e02e`, 2026-11-26) | Whole repo trees; answers in `.copier-answers.yml` | `copier check-update` (JSON `update_available`; with `--quiet` exit 0 or 2) | n/a (template-specific) | `_skip_if_exists`, `_exclude`; `copier update` keeps local edits via diff re-apply with inline or `.rej` conflicts |

Notes that change decisions:
- The CUE exemplar named in the brief is historical: at `ab1ead4` (2026-12-08) the GitHub clone holds no `internal/ci/` and no `.github/workflows/`; the generator moved or was dropped (where to: UNVERIFIED). Use the 0.12 source as an era-dated pattern only. Cite as "go generate then checkGitClean".
- cargo-dist's check lives inside the generated file's `plan` job. Hand-delete that job and the check disappears; cargo-dist only checks on a machine that runs it, so a pure hand-edit PR is caught only if the edited file still contains a `dist plan` step. Add an external check (workflow outside the generated set, or `dist generate --check` in the generator-consumer's own CI).
- projen self-mutation: `self-mutation.yml` checks out the PR head with `token: ${{ secrets.PROJEN_GITHUB_TOKEN }}` and `allow-unsafe-pr-checkout: true`, applies an artifact patch from a PR run, and pushes. That is the `workflow_run` plus untrusted-artifact shape zizmor flags (artipacked/dangerous-triggers family); safe only because it is gated by environment `automation`. Not measured against zizmor; claim limited to the file text.
- gh-aw states its own limit: `gh aw validate` "uses `--no-emit` and skips scanners, so its success does not establish scanner coverage" (`compilation-process.md:388`).

### 3. Experiment (scratch: `scratch/gha-generated-workflows/gen/`)

Tools: actionlint 1.7.12, zizmor 1.33.1 (`~/.cache/research-lang/ci-tools/zz/bin/zizmor --offline --no-progress`), Python 3 `string.Template`, git (a throwaway repo under the session scratchpad, not this worktree). Files: `gen/minigen.py` (generator), `gen/template/ci.yml.tmpl`, `gen/consumers/{alpha,beta,gamma-planted}.json`, `gen/drift.sh` (`python3 minigen.py <consumer> . && git diff --exit-code -- .github/workflows`), `gen/gate-markerskip.sh` (skips files whose first 3 lines match `generated by`, the fleet pattern), `gen/gate-full.sh`, `gen/run-experiment.sh`; captured output `drift-experiment.txt`, `render-lint.txt`.

3.1 Render test over every variant (`render-lint.txt`):
```
== alpha          actionlint rc=0   zizmor: No findings to report. Good job! (2 suppressed)
== beta           actionlint rc=0   zizmor: No findings to report. Good job! (2 suppressed)
== gamma-planted  actionlint rc=1   expression ... "github.event.pull_request.title" is potentially untrusted
                                    zizmor: error[template-injection]  3 findings (2 suppressed, ...): 1 high
```
Both tools reject the planted variant; a render test that loops all consumer configs goes red on exactly the bad one. ("2 suppressed" is the default non-pedantic persona; `zizmor --help` documents `--pedantic` as the opt-in, I did not enumerate the two suppressed audits.)

3.2 Drift guard red on a committed hand edit (`drift-experiment.txt` section 2): `timeout-minutes: 10` hand-edited to 360, committed; guard prints the diff and exits 1. Section 1: clean checkout exits 0.

3.3 Marker skip hides a planted injection (section 3): hand-committed `run: echo ${{ github.event.pull_request.title }}` in a file whose first line is `# Generated by minigen v1 ... do not edit`.
```
marker-skip gate rc=0   (green: injection hidden)
full gate        rc=1   (red)
drift guard      rc=1   (red; the only thing that catches it)
```
3.4 (section 4): with the guard not emitted (opt-out), the same commit passes the marker-skip gate (`rc=0`): nothing red remains. This is the fleet state of `grimoire-lore/publish.yml`.

3.5 (section 5): injection in the consumer config (`gamma-planted.json`), rendered: drift guard `rc=0` (file matches source), marker-skip gate `rc=0`, full gate `rc=1`. A drift guard cannot see a bad source.

3.6 (section 6): an UNCOMMITTED hand edit is silently rewritten by the guard's own render and the guard exits 0. Lesson learned while building the experiment: my first run had `drift.sh` before the lint gate, so the render restored the file and the full gate went green too. In CI order lint first or use separate checkouts; run on a clean `actions/checkout`, where edits are by definition committed.

NOT MEASURED: hosted behaviour of a required `verify-generated` check when path-filtered; experiment: protect a scratch repo's branch with the check required, open a PR touching only `README.md`, observe Pending (GitHub documents this behaviour, below).

### 4. Linter exclusion surfaces (what "no silent opt-out" must ban)

4.1 actionlint 1.7.12 config has no file-level exclusion: `paths.<glob>.ignore` is a list of regexes "to ignore (filter) the errors by the error messages" ([config.md](https://raw.githubusercontent.com/rhysd/actionlint/v1.7.12/docs/config.md)). An exclusion therefore is a script-level `find ... | grep -v` or a `-ignore` regex wide enough to match everything.
4.2 zizmor config accepts `rules.<id>.ignore: [file.yml[:line[:col]]]`: bare `file.yml` ignores the entire file for that audit; `disable` stops an audit for everything ([configuration](https://docs.zizmor.sh/configuration/)). Fleet's `zizmor_ignore = [release.yml]` is the whole-file form. Composite-action findings cannot be ignored via `zizmor.yml` (same page).
4.3 GitHub: "Workflow skipped by path filtering ... Associated checks stay in a 'Pending' state and block merging"; a job skipped by a conditional reports Success ([troubleshooting required status checks](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks)). So a path-filtered guard like `verify-generated.yml` (`paths:` list) cannot be a required check as-is; either drop the path filter or add a single always-running gate job (`if: always()` aggregation) that is the required one.

### 5. GitLab: when a dynamic child pipeline is a generator

Syntax read 2026-12-11 ([downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)): a job writes `generated-config.yml` and saves it as `artifacts:paths`; a later job uses `trigger: include: - artifact: generated-config.yml, job: generate-config`. Limits stated there: artifact within instance limits; artifact path parsed by GitLab, not the runner; "You cannot use CI/CD variables in an `include` section in a dynamic child pipeline's configuration"; max two levels of child nesting; up to 1000 downstream pipelines per hierarchy; up to three config files per child. `strategy: depend`/`mirror` needed for child reports to reach MRs; child pipeline reports in MRs since 18.6, security reports from children since 18.9.

Decision:
- It is a generator when the job set cannot be written down before the pipeline runs (monorepo with changed-path discovery, discovered matrix of N packages, config computed from an external registry).
- It is not needed when the variation is a fixed enumeration: use `parallel:matrix`, `rules:`, `spec:inputs` with `include:` (static, linted by the standard CI Lint). A dynamic child hides the real jobs from parent-level static lint and from the pipeline editor.
- Because nothing is committed, drift guard is replaced by: (a) the generator script lives in a repo, with a golden-render test over every input shape; (b) the generating job lints its own output before `trigger` runs (the CI Lint API accepts content; run from the generating job: NOT MEASURED; experiment: `glab ci lint generated-config.yml` against a scratch self-managed CE container, or `gitlab-ci-local --file generated-config.yml --preview`); (c) pin the generator version (image digest or tag) so the same commit renders the same child.
- Fleet is GitHub-only; no GitLab fleet evidence exists for this.

### 6. Generate vs reuse (where each fixes N repos once)

A reusable workflow or composite action changes behaviour in N consumers by a version bump of one ref; a generator changes N committed files and needs a re-render PR in each. Choose generation when the consumer needs variation reusable workflows cannot express (matrix shape, job count, per-repo job names for branch protection, `on:` triggers: `workflow_call` cannot set the caller's triggers) or the repo must run without cross-repo access. Otherwise reuse, which has no drift problem at all. Dependence stated; the reusable-workflow tradeoffs themselves are covered by the reuse dives.

## Normative guidance candidates

1. **Lint the rendered, committed file; no exclusion by marker.** Rationale: experiments 3.3/3.5. Verify: `git ls-files -z -- '.github/workflows/*' | xargs -0 -r grep -il -E 'generated|do not edit'` lists the marked files; then reading heuristic: no lint script, CI step, `fleet.toml`-style list or `zizmor.yml` `rules.*.ignore` entry may mention those paths or the marker text (`git ls-files -z | xargs -0 -r grep -n -i -E 'generated by|do not edit|zizmor_ignore|head -[0-9]+.*(generated|edit)'`). Routes to GHA-GATE-09 (confirmed, edited below).
2. **Generator repo has a render test over every variant.** One fixture or consumer config per template branch; render to a temp dir; run actionlint and zizmor; require rc 0 on all variants and rc non-zero on a planted bad fixture kept in the repo. Rationale: 450 jobs share one template line. Verify: the test script loops a variant list (`ls consumers/ | wc -l` equals variants rendered) and a negative fixture exists. GHA-FLOW row (generator repos).
3. **Consumer repo has a drift guard that re-renders and fails on diff, run on a clean committed checkout.** `render && git diff --exit-code -- .github/workflows`. Rationale: 3.2, 3.6. Verify: grep the guard for `git diff --exit-code` (or `--check`) after the render command and for `actions/checkout` before it. GHA-FLOW row (consumers).
4. **The drift guard cannot be disabled by the file it guards.** The opt-out (`allow-dirty`, `allowManualEdits`, `allow_manual_edits`, `stale-check: false`) must be a reviewed change, listed in CODEOWNERS, and when set the file stays under rule 1 lint. Rationale: 3.4; fleet `publish.yml:2`. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'allowManualEdits|allow_manual_edits|allow-dirty|stale-check: *false'` returns zero hits, or each hit has an adjacent dated reason and a CODEOWNERS entry. GHA-FLOW row.
5. **Drift green is not safety.** Never cite a drift guard as the reason to skip lint or zizmor for a file. Verify: reading heuristic against `zizmor_ignore`-style comments ("generates and drift-checks it"). Folded into rule 1.
6. **The guard is a required check that always reports.** No `paths:` filter on a required workflow (or one always-run aggregate job). Rationale: GitHub leaves path-skipped required checks Pending. Verify: `git ls-files -z -- '.github/workflows/verify*' | xargs -0 -r grep -n -A3 -E '^ *paths:'` empty for the required one. GHA-FLOW row.
7. **The guard job is read-only and secret-free:** `permissions: contents: read`, `persist-credentials: false`, no `secrets.*`. Rationale: it runs generator code (a downloaded generator binary or script). Verify: grep the guard for `permissions:` and absence of `secrets.`. GHA-FLOW row.
8. **Fix at source.** A PR that changes a file whose first lines carry a generator marker must change the template, config or generator, or be a pure re-render; review rejects hand edits. Verify (procedure): `git diff --name-only <base>...HEAD`: for each changed generated file, a source file (`mirror.yml`, `dist-workspace.toml`, `.copier-answers.yml`, template path) is also changed, and the diff of the generated file equals the guard's re-render. Procedure content for `ci-review` and authoring skills; not a lint rule.
9. **Pin and record the generator version in the consumer.** `.copier-answers.yml` `_commit`, `Generated by ocx-mirror v0.6.5 (rev ...)`, gh-aw `gh-aw-metadata`. Rationale: reproducible re-render, otherwise guard flaps when the generator updates. Verify: header or answers file names a version; guard installs that exact version (pin by digest or checksum). GHA-FLOW row.
10. **Generator updates arrive as one re-render PR per consumer, with a fleet drift report** (`copier check-update --quiet` exit 2, or a scan like `conventions` `drift/check.py`). Rationale: staleness differs from hand edit. Verify: a scheduled workflow or renovate-style job exists; procedure content.
11. **Prefer fail-red over self-mutation for security-relevant repos.** If a bot pushes the re-render (projen style), the pushing workflow must use environment protection and never run PR-controlled code with the write token. Verify: `git ls-files -z -- '.github/workflows/*' | xargs -0 -r grep -n -E 'allow-unsafe-pr-checkout|workflow_run'` hits are justified. GHA-FLOW row, zizmor-adjacent.
12. **A scanner that was unavailable is reported as unverified, never green** (gh-aw: Docker scanners do not block the gate). Verify: the lint step fails when the tool is missing (`command -v actionlint zizmor`). Reading heuristic.
13. **GitLab: a dynamic child is allowed only when the job set is run-time data.** Rationale: hides jobs from static lint, two-level nest limit, no variables in `include`. Verify: reviewer asks "could `rules`, `parallel:matrix` or `spec:inputs` express this?"; grep `trigger:` blocks containing `artifact:`. GL-FLOW row.
14. **GitLab: the generator script has a golden-render test and the generating job lints its output before `trigger`.** Verify: generator repo has a test over every input shape; generating job contains a lint call before the trigger job (heuristic until the lint call is measured). GL-FLOW row (lint call NOT MEASURED).

Routing decision: rules 2, 3, 4, 6, 7, 9, 11 become GHA-FLOW rows; 13, 14 GL-FLOW rows; rule 1 and 5 amend GHA-GATE-09; 8, 10, 12 are procedure content for `ci-review` and the authoring skills (they are reviewer actions over diffs and schedules, not file-state invariants a grep can prove).

GHA-GATE-09 decision: CONFIRM, MUST, with two edits. (a) Add the sentence "A passing drift guard is not evidence that a generated file is safe; the file is linted as committed." (b) Replace "A generator's own test renders every template" with "renders every template variant (one fixture per branch of the template) and fails on a planted bad fixture". Planted-skip detection stays a reading heuristic seeded by the marker grep.

## AI-agent angle

| Typical mistake | Mechanical check |
|---|---|
| Agent "fixes" a generated workflow in place (it sees the YAML, not the generator) and the guard later reverts or fails it | Before editing, `head -5 <file> \| grep -i -E 'generated|do not edit'`; if hit, find the source named in the header and edit that |
| Adds `allowManualEdits: true` / `allow-dirty` / `stale-check: false` to make a red guard green | grep for those keys in the diff (rule 4) |
| Excludes generated files from lint with `grep -v generated`, a `zizmor.yml` file ignore or `actionlint -ignore '.*'` to quiet the 300 mirror false positives | Rule 1 grep; require line-scoped ignores |
| Writes the drift guard as `git diff --exit-code` before the render, or checks only uncommitted state | Guard must contain the render command before `git diff --exit-code` and run after checkout (experiment 3.6) |
| Treats `copier check-update` as an edit detector | It reports template version only; re-render diff is needed |
| Invents `dist generate --verify`, `gh aw lint`, `copier verify` | Run `<tool> --help` and cite the exact flag (`dist generate --check` is real; `gh aw compile --actionlint --zizmor --poutine` is real) |
| Uses a dynamic child pipeline where `parallel:matrix` suffices, or `$VAR` inside the child's `include:` | Rule 13; the doc forbids variables there |
| Regenerates all consumers by hand "to be consistent" | Rule 10: one source PR, N re-render PRs |

## Contested / evolving

- Self-mutating bots (projen) versus fail-red guards: projen ships self-mutation as the default; security guidance (zizmor `dangerous-triggers`, `artipacked`) pushes toward fail-red. Trend as of 2026-12: fail-red for repos that publish; self-mutation tolerated for internal repos.
- Generated-versus-reusable: GitHub keeps adding reuse surface (`$/` same-repo action refs, noted in [`fleet-github-shape.md`](../ci-audit/fleet-github-shape.md)), reducing the cases that need generation. No source measured this trend; stated as direction only.
- The runtime stale check (gh-aw) moves drift detection from PR time to run time; whether that is an acceptable replacement for a PR gate is unmeasured (NOT MEASURED; experiment: hand-edit a lock file in a scratch repo and observe whether the activation job fails before the agent job runs).
- cue-lang/cue no longer carries its generator in the public tree (2026-12-08 clone); there is no current CUE exemplar.
- GitLab CI Lint of a generated artifact: NOT MEASURED.

## Sources

| URL | What | Date/era | Why |
|---|---|---|---|
| https://docs.gitlab.com/ci/pipelines/downstream_pipelines/ | GitLab dynamic child pipelines (fetched) | 2026-12-11 | Primary: syntax, limits, 18.6/18.9 notes |
| https://docs.gitlab.com/ci/yaml/ | `include` keyword reference (partial: first 100k chars; trigger section unread) | 2026-12-11 | Primary: 150-include limit, include subkeys |
| https://github.com/axodotdev/cargo-dist (clone `96b686d`: `cargo-dist/src/cli.rs`, `lib.rs`, `errors.rs`, `book/src/reference/config.md`, `.github/workflows/release.yml`) | cargo-dist generator source and docs | 2026-12-06 | Primary: `generate --check`, `check_integrity`, `allow-dirty` |
| https://github.com/github/gh-aw (clone `99dfcb3`: `docs/src/content/docs/reference/compilation-process.md`, `frontmatter-full.md`, `glossary.md`, `.github/workflows/ci.yml`, a `.lock.yml` header) | gh-aw compiler docs and lock files | 2026-12-10 | Primary: compile-time scanners, hash staleness check |
| https://github.com/projen/projen (clone `eb46b10`: `.github/workflows/build.yml`, `self-mutation.yml`, `src/file.ts`) | projen generated workflows and self-mutation | 2026-12-11 | Primary: patch-and-fail drift pattern |
| https://github.com/copier-org/copier (clone `492e02e`) | copier source tree | 2026-11-26 | Primary: template project exemplar |
| https://copier.readthedocs.io/en/stable/updating/ | `copier update`, `check-update`, exit codes | 2026-12-11 | Primary: staleness detection |
| https://copier.readthedocs.io/en/stable/configuring/ | `_skip_if_exists`, `_exclude`, `_tasks`, `conflict` | 2026-12-11 | Primary: hand-edit escape hatches |
| https://raw.githubusercontent.com/rhysd/actionlint/v1.7.12/docs/config.md | actionlint config: no file-level exclusion | v1.7.12 (2026-03-30) | Primary: what an exclusion must look like |
| https://docs.zizmor.sh/configuration/ | zizmor `rules.<id>.ignore`, `disable` | zizmor 1.33.1 era | Primary: whole-file ignore form |
| https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks | Path-skipped required checks stay Pending | 2026-12-11 | Primary: guard must always report |
| https://sources.debian.org/src/golang-github-cue-lang-cue/0.12.0.-1/internal/ci/ci_tool.cue | CUE workflow generator command (historical) | cue 0.12.0 | Era-dated exemplar of generate-then-git-clean |
| https://sources.debian.org/src/golang-github-cue-lang-cue/0.12.0.-1/internal/ci/github/trybot.cue | CUE trybot: `go generate` last step, `checkGitClean` | cue 0.12.0 | Same |
| https://github.com/cue-lang/cue (clone `ab1ead4`) | No `internal/ci` at HEAD | 2026-12-08 | Measured absence |
| `.agents/research/ci-audit/fleet-github-shape.md:148-152` | Fleet generator and guard inventory | 2026-12 | Fleet evidence |
| `.agents/research/ci-audit/fleet-github-posture.md:106,210` | 450 jobs without permissions | 2026-12 | Fleet evidence |
| `/home/mherwig/dev/ocx-contrib/mirror-age/.github/workflows/verify-generated.yml`, `ocx-sh/grimoire-lore/.github/workflows/publish.yml:1-13`, `ocx-sh/conventions/fleet.toml:217` | Fleet guard, opt-out, whole-file zizmor ignore | read 2026-12-11 | Fleet evidence |
