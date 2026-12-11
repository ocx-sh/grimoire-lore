---
title: Held-out validation r1, slice gh-lib-publish (Python and JS/TS libraries publishing to PyPI or npm)
round: 1
slice: gh-lib-publish
repos:
  - hynek/structlog @ 41cbe4d57059553215429c03c0b879a4a1c0cdef
  - pydantic/pydantic @ b0510ab776d1d1d63ab0cac4301f159237bb096e
  - axios/axios @ 26fd9fd43a0c8690341a4254abcd60649c27e9c2
  - prettier/prettier @ acd7b3e2aaa6b66a7326d57c57f3f2057ab027b4
  - TanStack/query @ fa0f5a9896ee1c25fa0a8e0f02d10743dea292cb
date: 2026-12-11
---

# Held-out r1: gh-lib-publish

Agent had only the shipped artifacts. Tools: actionlint 1.7.12, zizmor 1.33.1 (online, `GH_TOKEN` from `gh auth token`), shellcheck 0.11.0 (installed into the ci-tools venv; it was absent), check-jsonschema, `gh` read-only. No earlier `heldout-r*` report existed; none of the five repos is in `github-exemplars.md`, `gitlab-exemplars.md` or the fleet.

## Repositories

| Repo | Publishes | Updater | Notes |
|---|---|---|---|
| hynek/structlog | PyPI, trusted publishing, `release: published`, attestations | Dependabot, `cooldown: 7` | Tier L (`actions.lock`), `permissions: {}` root, `required-checks-pass` gate via `re-actors/alls-green` |
| pydantic/pydantic | PyPI, trusted publishing, env `release` with required reviewers | Dependabot, 4 ecosystems | `$/` self-repository refs, 2 local composite actions, zizmor already in CI with inline ignores, 20+ third-party test jobs |
| axios/axios | npm, `push: tags v1.*.*`, env `npm-publish` with branch policy + reviewers | Dependabot, `cooldown: 7` | custom runner label `namespace-profile-axios`, `release-branch.yml` dispatch pipeline |
| prettier/prettier | npm, release by script | Renovate (`helpers:pinGitHubActionDigests`) | 18 workflows, `pull_request_target` x2, SHA pins |
| TanStack/query | npm via `changesets/action`, `id-token: write` | Renovate (`config:recommended`, `helpers:pinGitHubActionDigests`) | the repository family that the rule cites for GHA-TOK-02 |

Clones: `~/.cache/research-lang/exemplars/ci/heldout-r1/gh-lib-publish/` (deleted at the end).

## Runs

### Safety note on the procedure itself

Running "every sh block" of the depth files fires state-changing lines: `releases.md:151` holds `gh release create "$TAG"`, `gh release edit "$TAG" --draft=false` and `git tag -f v0 && git push --force origin v0`. They failed only because `TAG` was empty and the clones have no push rights. See defect A12.

### Gate (rule `rules/github-actions-quality.md`, steps 1 to 8, copied literally)

| Step | structlog | pydantic | axios | prettier | TanStack/query |
|---|---|---|---|---|---|
| 1 shellcheck | absent first, installed 0.11.0 | same | same | same | same |
| 2 actionlint | 7 hits (SC2086 info x3, SC1001 x4 on a Windows `.\.venv\...` line) | 9 hits: `$/` x2 "ref is missing" (expected, GHA-F03/F33), SC2016, SC2129, SC2006/2046/2086, SC2102 | 24 hits: `label "namespace-profile-axios" is unknown` x21 (needs `self-hosted-runner.labels` shim), SC2046/2086 x3 | clean | 2 (SC2086 info) |
| 3 zizmor pedantic online | exit 0, no findings, reads `actions.lock` | exit 14, 82 findings (6 high): `unpinned-images` x3, `excessive-permissions` x4, `template-injection` x9 | exit 14, 26 findings: `dangerous-triggers` moderator.yml, `excessive-permissions` publish.yml:10 (root `id-token: write`) | exit 14, 68 findings (21 high): `cache-poisoning` x9, `excessive-permissions` x10, `dangerous-triggers` x2, `artipacked` x18 | exit 12, 8 findings (7 low): `ref-version-mismatch` x2, `undocumented-permissions` x4 |
| 4 stderr grep | nothing (online) | nothing | nothing | nothing | nothing |
| 5 check-jsonschema | no action.yml | **error**: `FileNotFoundError .github/schemas/github-action.json`, exit 123 | no action.yml | no action.yml | no action.yml |
| 6 `::set-output`, `node12\|16\|20` | nothing | nothing | no action.yml | no action.yml | no action.yml |
| 7 `job_permissions.awk` | 13 jobs | 45 jobs | 19 jobs | 24 jobs | 2 jobs |
| 8 `agent_prompt.awk` | nothing | nothing | nothing | nothing | nothing |

Verdicts:

- structlog step 7, 13 hits: TRUE under rule row 5 as written, but over-strict, root is `permissions: {}` (A4).
- pydantic step 2 `$/`: TRUE and predicted by GHA-F03; the template shim covers it. Held.
- axios step 2 label: TRUE (custom runner), the shim in `templates/actionlint.yaml` has the right `self-hosted-runner.labels` shape. Held.
- pydantic step 5: cannot run as written (A10).
- zizmor exit codes 12 and 14 sit inside the documented 11 to 14 band. Step 4 matched the real offline message ("running in offline mode by default") when I removed the token. Held.
- With an invalid token, zizmor 1.33.1 exits 1 with `fatal: no audit was performed ... 401 Unauthorized`. Step 4's `failed to validate` string does not appear, and the fence never tests step 3's exit code (A14).
- Step 3 as written, `: "${GH_TOKEN:?...}" && zizmor ...`, terminates a non-interactive shell when the token is unset (`bash -c` exit 127, `sh -c` exit 2). The three report lines are then never written (A13).

### Depth-file verification cells (54 sh blocks, about 300 commands, 13 files)

Each block run per repo with `CHECKS`, `REPO=owner/name`, `GH_TOKEN` and `AGENT_ACTIONS` (defined once in `agents-in-workflows.md:40`) set. Hits judged:

| Cell | Hit | Verdict |
|---|---|---|
| GHA-TOK-02 (`tokens-and-oidc.md:65,73`) | axios publish.yml: `npm ci`, `npm run build` in a job with root `id-token: write`; TanStack release.yml: `pnpm run build:all` + setup action in a job with `id-token`, `contents: write` | TRUE (matches the rule's own TanStack 2026-05-11 rationale) |
| GHA-TOK-02 | structlog `build-package` holds `id-token: write` + `attestations: write` while it builds | TRUE by the letter; real practice, see A7 |
| GHA-TOK-05 env cell (`tokens-and-oidc.md:112`) | structlog `release-pypi`, `release-test-pypi`: `policy:null, rules:[]`; TanStack release job names no environment; pydantic `release` has reviewers only | TRUE |
| GHA-FLOW-50 `tag_release.awk` (`releases.md:52`) | axios publish.yml: no ancestry, no full fetch | TRUE |
| GHA-FLOW-50 | structlog build-docset.yml (`permissions: {}`, no secret, builds a docset on tag) and pypi-package.yml (credential jobs `if:`-gated to `push main` or `release.published`, never to a tag push) | FALSE positive (A2) |
| GHA-FLOW-18 (`expressions-and-yaml.md:63`) | TanStack autofix.yml:40 `github.event.inputs.generate-docs == true` | TRUE, a live bug: a string `'true'` never equals boolean `true`, the dispatch leg never runs |
| GHA-FLOW-24 (`expressions-and-yaml.md:91`) | structlog ci.yml 69,84,146,166,183,249 and axios lockfile-lint.yml:41 `run: >` | FALSE positive on severity (A5): each body is one wrapped command, the fold is correct |
| GHA-FLOW-09 (`run-control.md:117`) | structlog pypi-package.yml:15 workflow-level `cancel-in-progress: true` over publish jobs | TRUE |
| GHA-FLOW-40 cell (`expressions-and-yaml.md:107`) | pydantic `uses: $/...` x2; structlog YAML anchor | TRUE, informational |
| GHA-UNIT-03 (`actions.md:49`) | pydantic `required: true` x3 in two composite actions, no first-step check | TRUE |
| GHA-UNIT-14 (`actions.md:102`) | pydantic backport.yml:174 `npm ci --no-audit --no-fund` without `--ignore-scripts` | TRUE |
| GHA-PIN-04 (`supply-chain.md:59`) | pydantic third-party.yml 313/328/338 unpinned images (zizmor `unpinned-images` agrees) | TRUE |
| GHA-PIN-05 | prettier lint.yml:71 `yarn dlx --package renovate@latest ...` | TRUE |
| GHA-PIN-01 | TanStack autofix.yml:45, pr.yml:64 SHA pins with no `# vX.Y.Z` comment; prettier autofix.yml:15 comment `# main` | TRUE |
| GHA-PIN-08 Dependabot counts | pydantic 4 ecosystems vs 3 `default-days` | TRUE; structlog 1/1, axios 3/3 equal |
| GHA-SEC-09 (`tokens-and-oidc.md:47`) | prettier 18 checkouts without `persist-credentials: false` (zizmor `artipacked` x18 agrees); TanStack release.yml `true` with reason comment | TRUE / allowed by row 4 (but the same job restores caches via the setup action, row 4 forbids) |
| GHA-SEC-04 (`untrusted-input.md:82`) | TanStack release.yml:20 `github.actor != 'autofix-ci[bot]'` | FALSE positive (A9) |
| GHA-GATE-08 (`lint-stack.md:106`) | pydantic: 7 files listed (ci.yml, coverage.yml, docs-navigation.yml, enforce-issue-assignment.yml, third-party.yml, upload-previews.yml, dependabot.yml), all only carry `# zizmor: ignore[...]`; structlog: `actions.lock` | FALSE positive, and blind spot for real zizmor workflows (A1) |
| GHA-PIN-07 (`supply-chain.md:84`) | prettier, TanStack: silent although both run Renovate on Actions with `helpers:pinGitHubActionDigests` | misleading, by design the Semver variant (A6) |
| GHA-PIN-08 Renovate (`supply-chain.md:90`) | prettier, TanStack: silent although neither sets `minimumReleaseAge` for Actions | false negative (A6) |
| GHA-PIN-12 (`supply-chain.md:113`) | with `BAD_SHA` unset, `grep -F -e ""` prints the whole workflow history (1,438 to 5,594 lines per repo) | misfire (A11) |
| GHA-SEC-01 (`untrusted-input.md:57`) | 14 to 158 lines per repo, 60% `matrix.*` / `env.*` in `name:`, `runs-on:`, `if:` | precision only, reading grep (A15) |
| GHA-SEC-02 (`untrusted-input.md:58`) | not hit by TanStack release.yml:54 `publish-script: ... ${{ steps.dist-tag.outputs.tag ... }}` or pydantic `args: > ... ${{ inputs.interpreter }}`; they surface only through the SEC-01 grep | false negative (A8) |
| GHA-FLOW-03 (`ci-review/references/github.md:217`) | axios, TanStack: prints nothing; neither repo has a ruleset or classic protection for the default branch (404) | misfire (A13b) |
| API cells (`lint-stack.md:139`, `releases.md:62`, `triggers.md:104`) | 403 / 404 / need `$WF_FILE`, `$RULESET_ID` | cannot run without admin scope on the repo or unset vars; documented as "not run offline", fine |
| `octoscan` cell (`agents-in-workflows.md:123`) | `octoscan: command not found` | cannot run, tool not installed; the SKILL says install nothing, no "did not run" line prescribed |
| `act` cell (`lint-stack.md:245`) | `mkdir: cannot create directory '/empty-gh'` | cannot run as written (A12) |

Checks scripts: `selftest.sh` printed `selftest ok: 11 checks` (SKILL.md table lists 9 scripts plus selftest). `job_permissions.awk`, `tag_release.awk`, `local_actions.sh`, `composite_outputs.awk`, `composite_prepost.awk` ran clean of crashes on all trees. `copilot_setup.awk`, `docker_final_stage.sh`, `agent_prompt.awk`: no input in these trees, nothing to judge.

### ci-review, run literally on axios and TanStack/query

Read `SKILL.md` steps 1 to 7 and `references/github.md`. Export block worked; `git diff --merge-base origin/HEAD` printed nothing on a depth-1 clone (so scope = every CI file, per the "whole setup" branch). Selftests 11 + 13 ok. Step 5 GET calls: 404 (classic protection, tag rulesets empty), 403 on `actions/permissions` (non-admin token), listed under `did not run:`.

```text
# CI review: axios/axios @ 26fd9fd
scope: 8 workflows + dependabot.yml (GitHub 9, GitLab 0), 1 unit
read: D1 clean, D3 findings, D4 findings, D6 findings, D9 findings, D11 findings

## Findings
| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
| 1 | MUST | GHA-TOK-02 | .github/workflows/publish.yml:9-10,31-36 | a compromised dev dependency runs inside `npm ci`/`npm run build` in the job that holds the npm OIDC token | check: `id-token: write` + `run: npm run build` | build in a job without id-token, hand over `npm pack` tarball as artifact |
| 2 | MUST | GHA-TOK-01 | publish.yml:12, release-branch.yml (19 jobs) | job inherits root `id-token: write` (publish.yml) | check: job_permissions.awk | per-job blocks, root `{}` |
| 3 | MUST (PLAUSIBLE) | GHA-FLOW-50 | publish.yml:3-6 | tag `v1.9.9` pushed on an unreviewed branch commit publishes; guard: env `npm-publish` has required reviewers (read in step 5) | check: tag_release.awk "no ancestry", "no full fetch" | ancestry job, `fetch-depth: 0` |
| 4 | MUST | GHA-FLOW-14 | publish.yml (no concurrency) | two tag pushes publish in parallel | grep | `concurrency` with `cancel-in-progress: false` |

ran: actionlint 1.7.12, zizmor 1.33.1 (pedantic, online=yes), shellcheck 0.11.0, 5 awk checks, selftest 11+13
did not run: settings GHA-FLOW-03 (no protection rules, 404), GHA-PIN-11 (403), GHA-GATE-12 (403); L1-L9 (no GitLab files)
green does not cover: GHA-FLOW-06, GHA-FLOW-12, GHA-SEC-05, GHA-SEC-06
Verdict: block
```

The `green does not cover` line takes the residual IDs from `references/github.md`. `package-manager-cache: false` on the publish job (CACHE-01) held.

```text
# CI review: TanStack/query @ fa0f5a9
scope: 4 workflows + renovate.json
read: D3 findings, D4 findings, D7 findings, D9 findings

## Findings
| 1 | MUST | GHA-TOK-02 | release.yml:17-23,35-36 | `pnpm run build:all` + setup action run with `id-token: write`, `contents: write`: the TanStack 2026-05-11 shape | check | split build and publish |
| 2 | MUST | GHA-TOK-05 | release.yml:19-23 | job federates to npm and names no environment | check: id-token file without environment | add environment with tag/branch policy |
| 3 | MUST | GHA-FLOW-18 | autofix.yml:40 | `inputs.generate-docs == true` compares string to bool; dispatch leg never runs | check | `== 'true'` |
| 4 | MUST | GHA-PIN-01 | autofix.yml:45, pr.yml:64 | SHA pin without version comment, cannot be audited | grep | `# vX.Y.Z` comment, `pinGitHubActionDigestsToSemver` |
| 5 | SHOULD | GHA-TOK-04 | release.yml:11-12 | `NX_CLOUD_ACCESS_TOKEN` at workflow root `env:` reaches build code | grep | per-step env |

ran / did not run / green does not cover: as above
Verdict: block
```

Dead-ends hit in ci-review: `$BRANCH` is used by the FLOW-03 call and never defined (A13b). `REPO` is documented as the example value, which a literal reader may keep. Nothing else blocked.

### Author skill, `github-action-author` checklist on `pydantic/.github/actions/core-build-pgo-wheel/action.yml`

Step 1 (kind): composite, correct (Linux/Windows/macOS matrix, no post). Step 2 contract: `required: true` on `interpreter` and `rust-toolchain` with no first-step check: GHA-UNIT-03 fail. Output carries `value:` and the step has `id`: GHA-UNIT-05 pass. Inputs reach `args: >` of `PyO3/maturin-action` through `${{ inputs.interpreter }}`, an action input that evaluates a command line: GHA-SEC-02 shape, not caught by the cell (A8). `working-directory: ${{ inputs.working-directory }}` on `run:` is a `working-directory` key, not a shell expansion: fine. No `pre`/`post`: GHA-UNIT-11 pass. Step 3 pins: `PyO3/maturin-action@SHA # v1.51.0` pass; the `curl ... uv-installer.sh` + `gh attestation verify` pair is a good PIN-05 example the rule should cite (verified installer from an independent signer). Step 4 self-test: none in repo; step 5 Gate on the unit: `actionlint` flags `$/` in the callers (shim needed); step 5 schema layer dead-ends (A10). No dead end in the skill text itself.

## Artifact defects

| id | file:line | defect | evidence | proposed fix | kind |
|---|---|---|---|---|---|
| A1 | skills/github-actions-quality-reference/lint-stack.md:106-113 (GHA-GATE-08 cells) | The file list excludes `**/zizmor.y*ml` to skip the config, which also drops `.github/workflows/zizmor.yml`, the most common zizmor workflow name; `HAS='zizmor'` then matches any comment, lockfile entry or `dependabot.yml` that merely says "zizmor". The check is blind where it matters and noisy elsewhere. zizmor-action users have no `GH_TOKEN` text at all. | axios, structlog, TanStack all have `.github/workflows/zizmor.yml` (listed by the GATE-02 cell at `lint-stack.md:61`, absent from the GATE-08 list); pydantic 7 files and structlog `actions.lock` printed for `# zizmor: ignore[...]` / lock entries | Exclude by exact config path (`:(exclude).github/zizmor.yml`, `:(exclude)zizmor.yml`), set `HAS='(^|[[:space:]])(zizmor[[:space:]]|zizmor --|zizmor-action)'`, and accept `token:` input of `zizmorcore/zizmor-action` as the assertion | false-positive |
| A2 | skills/github-actions-quality-reference/checks/tag_release.awk:7-8,21-24 and releases.md:52; rules/github-actions-quality.md:74 (row 19) | The script keys on the `push: tags` trigger alone. Row 19 says "before any job that holds a publish credential", but a tag-triggered build with `permissions: {}` and no secret, or a workflow whose credential jobs are `if:`-gated off tag events, is reported "no ancestry" / "no full fetch". | structlog build-docset.yml (root `{}`, one job, no credential) and pypi-package.yml (publish jobs `if: ... github.ref == 'refs/heads/main'` or `github.event.action == 'published'`) both printed | Have the awk report only when the file also holds `id-token: write`, a `secrets.` expression, or a write scope; or print the finding as "tag trigger, read credential jobs" at lower weight | false-positive |
| A3 | rules/github-actions-quality.md:64 (row 9) | Row 9 states "Pin every remote `uses:` ... to a 40-hex SHA" with no tier. `GHA-PIN-03` (Tier L) says the opposite for repos with `actions.lock`. A reader of the rule alone rewrites every `@v7.0.1` in a lockfile repo to a SHA, which `gh actions-lock --verify` and the org "Require lockfile" setting do not want. | structlog: `actions/checkout@v7.0.1` everywhere, `actions.lock` present, zizmor 1.33.1 pedantic online reports 0 findings | Row 9: "... to a 40-hex SHA with the `# vX.Y.Z` comment. Where `.github/workflows/actions.lock` exists, write exact `vX.Y.Z` instead (GHA-PIN-03); never switch tiers unasked." | fact |
| A4 | rules/github-actions-quality.md:60 (row 5) and tokens-and-oidc.md:60 (GHA-TOK-01 MUST) | The MUST demands a `permissions:` block on every job even when root is `{}`. The rule's own rationale says "root `{}` makes an omission fail at checkout" and that a root `contents: read` is what hides a forgotten block. With root `{}` an omitted job block grants nothing; a well-run project (structlog, `{}` root, zizmor pedantic clean) is blocked on 13 jobs. | structlog step 7: 13 jobs; pydantic 45, prettier 24, axios 19 (those with non-empty root are legitimately wrong) | Split the row: root non-empty and any job without a block stays MUST; root `{}` with a read-only job without a block is SHOULD. Do not claim "fail at checkout" for public repositories (anonymous clone works) unless measured | severity |
| A5 | rules/github-actions-quality.md:72 (row 17), expressions-and-yaml.md:84,91 (GHA-FLOW-24 MUST, `run: >`) | "Never `run: >`" is MUST. In 2 of 5 good repos `run: >` carries one command wrapped over several lines, which is the correct use; folding is harmful only for multi-command bodies. | structlog ci.yml:69,84,146,166,183,249 (e.g. `uv run --only-group tox tox run --installpkg dist/*.whl -f ${PYTHON}-tests`); axios lockfile-lint.yml:41 | Restrict the cell to a `run: >` body with `;`, `&&`, `\|\|`, `then`, `do` or a second command word at line start, and drop the MUST to SHOULD for a single command | severity |
| A6 | skills/github-actions-quality-reference/supply-chain.md:84-92 (PIN-07 / PIN-08 cells) | PIN-07 prints a line only for Dependabot or `pinGitHubActionDigestsToSemver`; Renovate configs with `config:recommended` + `helpers:pinGitHubActionDigests` (prettier, TanStack) do update Actions, yet "silence is the finding" reads as "no updater". The PIN-08 Renovate cell matches only an explicit `"0"`/`null`, so a config with no `minimumReleaseAge` for Actions (prettier, TanStack: only `security:minimumReleaseAgeNpm`, npm-only) is silent and "compliant". | prettier `.github/renovate.json5`, TanStack `.github/renovate.json`: both silent on both cells; TanStack autofix.yml:45 SHA pin has no version comment because the non-Semver preset omits it | PIN-07: also match `helpers:pinGitHubActionDigests` and print "updater present, preset lacks the version comment (GHA-PIN-01)"; PIN-08: add a second grep `grep -L 'minimumReleaseAge'` per Renovate file, and say `security:minimumReleaseAgeNpm` does not cover the `github-actions` manager | false-positive |
| A7 | skills/github-actions-quality-reference/tokens-and-oidc.md:61 (GHA-TOK-02) and the Non-Negotiable row 6 | MUST with no npm or PyPI worked recipe. The three publish shapes in the sample (axios build + `npm stage publish`, TanStack `changesets/action` building and publishing in one step, structlog build + attest in one job) all break it, and for pnpm/changesets a tarball hand-off needs `pnpm pack` first because publish rewrites `workspace:` ranges. The `attest` row of the default-grants table puts `id-token` on a separate job, but `hynek/build-and-inspect-python-package` with `attest-build-provenance-github` is the build-and-attest pattern the PyPA recommends. | axios publish.yml:9-10,31-36; TanStack release.yml:17-23,35-36; structlog pypi-package.yml:19-30 | Add a "publish an npm/PyPI package from a pre-built artifact" block: `npm pack`/`pnpm pack` in the build job, `actions/upload-artifact`, publish job `npm publish ./pkg.tgz` with `id-token: write`, no install; and state whether build-job attestation with `id-token` + `attestations: write` is allowed (it is an attest-only exception) | procedure |
| A8 | skills/github-actions-quality-reference/untrusted-input.md:58-59 (GHA-SEC-02 cell) | The cell names input keys (`script\|cmd\|inlineScript\|custom_payload\|comment\|body\|*_template`). Inputs that evaluate a command line under other names are missed: `publish-script`, `version-script` (changesets/action), `args`, `before-script-linux`, `docker-options` (maturin-action), `command`, `run`. | TanStack release.yml:54 `publish-script: pnpm run changeset:publish ${{ steps.dist-tag.outputs.tag && format(...) }}` (branch-name derived output into a script input; safe only because the producer constants it); pydantic core-build-pgo-wheel action.yml `args: > ... ${{ inputs.interpreter }}` | Match on `-script\|-command\|args\|before-script` suffixes too and on any `with:` value containing `${{ ... outputs\|inputs\|github.event`, then read | missing-rule |
| A9 | skills/github-actions-quality-reference/untrusted-input.md:82 (GHA-SEC-04 cell "any hit is the finding") | The row forbids gating a privileged step on the actor equalling a bot. The cell also matches a negative skip (`!=`), which grants nothing. | TanStack release.yml:20 `github.actor != 'autofix-ci[bot]'` | Cell: exclude `!=` forms, or say "a `!=` hit is a skip condition: read, not a finding" | false-positive |
| A10 | rules/github-actions-quality.md:42 (Gate step 5) and lint-stack.md GHA-GATE-15 (line 103) | A repo with an `action.yml` and no vendored schema gets a Python traceback and exit 123; the rule gives no route (where to fetch the schema, how to vendor it with its blob hash, what to write under `did not run:`). GATE-15 says "vendor ... record its blob hash" but nowhere how, and forbids URLs. | pydantic: `FileNotFoundError: .../.github/schemas/github-action.json`, `check_jsonschema/checker.py:57` | Add a guard `test -f .github/schemas/github-action.json \|\| echo "did not run: schema layer, no vendored github-action.json"`, and a vendoring one-liner with the GHA-F11 blob hash | procedure |
| A11 | skills/github-actions-quality-reference/supply-chain.md:113-114 (GHA-PIN-12 cell) | `git log --all -p -- .github \| grep -F -e "$BAD_SHA"` with `BAD_SHA` unset becomes `grep -F -e ""`, which matches every line, so "prints nothing" turns into the full history. | 1,438 lines (structlog) to 5,594 (pydantic) printed | `: "${BAD_SHA:?set BAD_SHA}"` before the pipeline | cannot-run |
| A12 | skills/github-actions-quality-reference/releases.md:151-158; lint-stack.md:199, 212, 236, 245 | Fences mix "wrong/right" illustrations with runnable cells and carry no marker. A literal "run every sh block" executes `gh release create "$TAG"`, `gh release edit --draft=false`, `git tag -f v0 && git push --force origin v0`, `actionlint $(find ...) action.yml`, `act pull_request`. Separately the `act` right-hand line uses `$TMPDIR`, unset on most Linux and WSL shells: `mkdir -p "$TMPDIR/empty-gh"` becomes `/empty-gh`, fails, and `&&` skips `act` silently. | releases.151 rc=128 only because `TAG` was empty and the clones have no push rights; lint-stack.245: `mkdir: cannot create directory '/empty-gh': Permission denied` | Move illustrations to a `text` fence or a ` ```sh illustration ` info string with "do not run"; replace `$TMPDIR` with `$(mktemp -d)` | procedure |
| A13 | rules/github-actions-quality.md:40 (Gate step 3) | `: "${GH_TOKEN:?zizmor offline is not a pass}" && zizmor ...` terminates a non-interactive shell (bash exit 127, sh exit 2). The next steps and the mandatory `did not run:` report lines are never produced, and in a persistent agent shell the session ends. | `bash -c ': "${XX:?m}" && echo ok; echo after'` prints no `after` | `[ -n "$GH_TOKEN" ] \|\| { echo "did not run: zizmor, no GH_TOKEN"; false; }` as one conditional, not a parameter-expansion abort | procedure |
| A13b | skills/ci-review/references/github.md:217-221 (FLOW-03 cell) | "Prints nothing when bound" is also what an empty rule list prints. `$BRANCH` is never defined. | axios and TanStack: both calls print nothing, the repositories have no branch ruleset and no classic protection (404) | Print a count of required checks first (`... \| length`) and treat 0 as "no required check", FLOW-01/02 finding; define `BRANCH=$(gh api repos/$REPO --jq .default_branch)` | false-positive |
| A14 | rules/github-actions-quality.md:40-41 (Gate steps 3, 4) | Step 4 greps only `failed to validate` and `offline mode`. With an invalid token zizmor 1.33.1 exits 1 with `fatal: no audit was performed ... 401 Unauthorized` and neither string; the fence never reads step 3's exit code. The string `failed to validate` could not be reproduced. | `GH_TOKEN=ghp_bad zizmor --persona=pedantic ... .` exit 1, stderr lines "fatal: no audit was performed", "HTTP status client error (401 Unauthorized)" | Add `-e 'no audit was performed'`, and `rc=$?; [ $rc -ge 1 ] && [ $rc -le 3 ] && exit 1` after step 3 | fact |
| A15 | skills/github-actions-quality-reference/untrusted-input.md:57 (GHA-SEC-01 reading grep) | The pattern includes `matrix\.` and `env\.`, so 60% of 158 lines (pydantic) are `name:`, `runs-on:`, `if:` expansions of controlled values. The row says read each hit, but a reader cannot separate the 14 `github.event`/`steps...outputs` hits. | pydantic 158 lines, 95 `matrix`; prettier 37 | Split the cell: first the attacker-class patterns, then `matrix`/`env` as a second, opt-in list; drop matches outside `run:` and `with:` | false-positive |
| A16 | agents-in-workflows.md:123 (octoscan cell) and the cell set generally | A cell that needs a tool the gate does not list (`octoscan`) fails with `command not found` and the doc names no `did not run:` wording; the Gate defines no install route for the optional tools. | `octoscan: command not found` rc=127 on all 5 trees | Prefix with `command -v octoscan \|\| { echo "did not run: octoscan not installed"; exit 0; }` | cannot-run |
| A17 | skills/github-actions-quality-reference/SKILL.md (checks table) | Table lists 9 scripts plus `selftest.sh`; `selftest.sh` prints `selftest ok: 11 checks`. A reader comparing N finds a mismatch; minor. | selftest output | Say "11 checks" or list the two uncounted | fact |

## Uncovered mechanisms

| # | Mechanism | Where seen | Class |
|---|---|---|---|
| U1 | `release: types: [published]` as the publish trigger. A release can be created by any write user against any `target_commitish`; the workflow publishes to PyPI with no ancestry or default-branch check and an environment whose policy is null. FLOW-50 covers `push: tags`, FLOW-52 covers dispatch, FLOW-39 covers only the event type. | structlog pypi-package.yml `release-pypi` job, `environment: release-pypi` (`policy: null, rules: []`) | new MUST candidate: extend GHA-FLOW-50/52 to `release: published`, check that `github.event.release.target_commitish` and the tag commit are ancestors of the default branch (cell: `release:` file with a credential job and no `merge-base --is-ancestor`) |
| U2 | Cross-repository checkout at a floating ref, then execute its code (20 jobs), label-gated on a PR. No credential in these jobs (`contents: read`, `persist-credentials: false`), so low severity, but GHA-PIN-05/06 cover only downloads and `uses: ./`. | pydantic third-party.yml: `actions/checkout` with `repository: fastapi/fastapi` and no `ref:` | new class, SHOULD: "a `repository:` checkout without a pinned `ref:` that is then built or run"; becomes MUST when the job holds a credential |
| U3 | Secrets at workflow-root `env:` of a release workflow | TanStack release.yml:11-12 `NX_CLOUD_ACCESS_TOKEN` | instance of GHA-TOK-04 (cell hit, SHOULD) |
| U4 | `npm run preversion` / lifecycle scripts executed with `GITHUB_TOKEN` in env and `contents: write` | axios release-branch.yml:323-345 | instance of GHA-TOK-02 / GHA-TOK-04 |
| U5 | `persist-credentials: true` in a job whose setup action caches (changesets push flow) | TanStack release.yml:31 with `TanStack/config/.github/setup` | instance of GHA-SEC-09 + GHA-CACHE-01 (row 4 forbids uploads/caches in that job; the reason comment alone is not enough) |
| U6 | `pull_request_target` job with a default checkout (no `persist-credentials: false`) calling a third-party action with `githubToken` | prettier prevent-file-change.yml:15-23 | instance of GHA-SEC-09, GHA-SEC-05 (zizmor `dangerous-triggers` + `artipacked`) |
| U7 | `yarn dlx --package renovate@latest ...` in lint | prettier lint.yml:71 | instance of GHA-PIN-05 |
| U8 | Release dispatch whose changelog/tag input is a `choice` and used unquoted (`npm version $TYPE`) | axios release-branch.yml:322-330 | instance of GHA-SEC-01 (held: moved to `env:`; the unquoted expansion is a shell-quality item, SH-*) |
| U9 | `github.event.inputs.x == true` string-vs-boolean compare | TanStack autofix.yml:40 | instance of GHA-FLOW-18 (cell found it) |

## What held

- Gate step 2: the `$/` "ref is missing" message on pydantic exactly as GHA-F03/F33 predicted; the `templates/actionlint.yaml` ignore regexes cover it; axios's unknown runner label matched the `self-hosted-runner.labels` shim shape.
- Gate steps 3/4: exit 12 and 14 in the documented 11-14 band; the offline notice string matched the real zizmor 1.33.1 message; zizmor 1.33.1 read structlog's `actions.lock` (the "reads the lockfile since 1.33.0" fact is right: 0 findings, lockfile warning only).
- `job_permissions.awk`, `local_actions.sh`, `composite_outputs.awk`, `composite_prepost.awk`, `agent_prompt.awk` and `selftest.sh`: no crash, no stray output on five foreign trees, 2-space-indent assumption held on all five.
- `tag_release.awk` correctly flagged axios's tag-push publish with no ancestry and no full fetch.
- GHA-TOK-02 cells found the exact TanStack-incident shape in TanStack/query and axios; GHA-TOK-05 environment cell found null-policy environments (structlog) and an OIDC job with no environment (TanStack, pydantic backport.yml).
- GHA-FLOW-18 found a real bug (TanStack autofix.yml:40). GHA-PIN-04 agreed with zizmor `unpinned-images` on pydantic. GHA-SEC-09 agreed with `artipacked` x18 on prettier. GHA-PIN-08 Dependabot count cell caught pydantic's missing cooldowns.
- GHA-SEC-01 held in practice: axios maps `github.event.inputs.*` through `env:`; no workflow expanded an attacker-class value into `run:`.
- The ci-review skill's steps 1 to 7, the refute pass and the report shape were followable end to end; the settings step degraded cleanly to `did not run:` on 403/404.
- Facts: npm trusted publishing (axios `id-token` + environment) and the pypi-publish version line (structlog `gh-action-pypi-publish@v1.14.3`, the fixed release of GHA-F26) matched the shipped facts.
