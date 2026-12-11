# Refute (verification lens): ci-gha-supply-chain.md

Scratch: `.agents/research/ci-gha-supply-chain/scratch/refute-checks/` (w/, r/ = wrong/right twins; p6*, p7, p8, p9, d3/d7/d30/dn). zizmor 1.33.1 from `~/.cache/research-lang/ci-tools/zizmor/bin/zizmor`. All greps use only POSIX `-nE/-hoE/-c` (no -r, -P, --include, rg): portability OK.

## GHA-PIN-09: exit-code instruction is wrong, verify misses 5 of 6 evasions
- Problem 1. Rule says "Treat exit codes 1, 2 and 3 ... as failures". Per zizmor docs 1,2,3 are tool errors; findings exit 11-14. Observed on planted fixture: findings run `exit=14`, dependabot medium finding `exit=13`. An agent following the text gates only on errors and lets findings pass. With `--format=sarif` or `--no-exit-codes` findings exit 0.
  Evidence: zizmor-src/docs/usage.md "Exit codes" table (0,1,2,3,11-14).
  Fix: "Fail on any non-zero exit (1-3 tool errors, 11-14 findings); never use `--no-exit-codes`; `--format=sarif` always exits 0 on findings, so gate on the SARIF upload."
- Problem 2. Verify grep `zizmor.*(--offline|--no-online-audits)|zizmor.*\|\|[[:space:]]*true` on planted p9 workflow (6 evasions) printed only line 6 (`zizmor --offline .`). Missed: backslash-continued `--no-online-audits` on next line, `continue-on-error: true` (named in the Rule but not grepped), `; true`, `|| exit 0`, zizmor-action `online-audits: false`.
  Fix: also grep `continue-on-error:[[:space:]]*true`, `online-audits:[[:space:]]*false`, `--no-exit-codes`, `\|\|[[:space:]]*(true|exit 0|:)`; say multi-line `run:` needs human reading (`zizmor` job block).

## GHA-PIN-08: Renovate grep misses quote/unit variants; "= 7" literal
- Problem 1. Verify only matches `"0 days"` with double quotes. Planted `renovate.json5` with `minimumReleaseAge: '0 days'`, `"0d"`, `"0 hours"`: printed nothing; only `b.renovate.json` (double-quoted) hit. JSON5 single quotes are legal, and Renovate accepts `0d`/`0 hours` as zero too.
  Fix: `grep -nE "minimumReleaseAge[\"']?[[:space:]]*:[[:space:]]*[\"']?(0|null)([[:space:]]*(d|day|days|h|hour|hours|m|minute|minutes))?[\"']?([,}[:space:]]|$)"`.
- Problem 2. Rule says `cooldown: default-days: 7`; zizmor accepts >=7 (observed: days=3 -> `dependabot-cooldown` exit 13; 7 and 30 -> "No findings"). Exemplar gh-setup-uv uses `default-days: 30` and is compliant in spirit. Fix: "default-days of at least 7".
- Exemplar note (MUST weakness). Of 9 exemplars with dependabot.yml, 5 have no cooldown (actionlint, gh-checkout, gh-harden-runner, gh-publish-immutable-action, gh-release-please-action); only zizmor-src, gh-setup-uv, gh-install-action, act-src have it. Good projects break it; keep MUST but note it is a 2026-07+ norm, not yet exemplar practice.

## GHA-PIN-01: Verify goes red on legitimately pinned repos; flow style missed
- Problem 1 (false red on right file). Pattern requires `# vX.Y.Z`. Running the command in exemplars with real SHA pins flags: act-src `test-summary/action@<sha> # v2.4` (tag v2.4 is exact), gh-install-action `...@<sha> # 2026.12.9` (calver tag, 5 hits), gh-release-please-action SHA with no comment. So the check cannot go green on projects whose exact tags are two-part or calver, and the Rule text "exact `# vX.Y.Z`" mis-states exact tags.
  Fix: comment pattern `#[[:space:]]*v?[0-9]+(\.[0-9A-Za-z-]+)+`; Rule: "exact tag name as published (`vX.Y.Z`, `vX.Y` or calver)". Keep rejecting `# v4`, `# latest`.
- Problem 2 (missed wrong). Flow-style `steps: [{uses: 'x/y@v1'}]` (z.yml line 3) printed nothing. Rare; fix: add `[{,][[:space:]]*uses:` to the line-start alternative or state "block style only".
- Exemplar note. actionlint (0/37 SHA), gh-checkout (0/43), gh-publish-immutable-action (0/15) use tag refs everywhere; zizmor-src uses lockfile tier L. SHA-for-everyone as MUST is the deliberate Verdict 1, but it is not what these projects do; leave MUST only for workflows with secrets, publish or id-token (SHOULD elsewhere) if the owner wants fewer exemplar contradictions. Judgment, not a command failure.

## GHA-PIN-07: second check passes on a comment
- Planted `.github/dependabot.yml` with only `package-ecosystem: npm` and a comment `# github-actions later`: `grep -nE 'github-actions|pinGitHubActionDigests'` printed the comment line, exit 0 (false green).
  Fix: `grep -nE 'package-ecosystem:[[:space:]]*["'\'']?github-actions|pinGitHubActionDigestsToSemver'`; also say a Renovate shared preset (`local>org/x`) needs manual reading.
- Exemplar: gh-release-please-action has 12 SHA pins, dependabot covers only npm, no Renovate: violates this MUST while being a Google project.

## GHA-PIN-03: grep scope
- Verify scans `.github/*` only; planted `./x/run.sh --accept-moved` in `.github/workflows/z.yml` was caught (good), but `gh actions-lock --accept-moved` in a `Taskfile.yml` or `Makefile` is out of scope. Fix: add `'Taskfile*' 'Makefile' 'taskfiles/*' 'scripts/*'` to pathspec.

## Checked and could NOT refute
- GHA-PIN-04: planted block, flow (`container: {image: node:20}`), `container: node:20`, `services.image`, `docker://alpine:3.20` all flagged; right twin with `@sha256:<64hex>` prints nothing. (Not checked: `matrix.image: [..]` lists are invisible.)
- GHA-PIN-05: runs, flags `releases/latest/download ... | sh`; right twin silent. It is a hit-list, not a pass/fail, as stated. Misses `bash <(curl ..)` and `npx pkg` without flag (heuristic).
- GHA-PIN-06: planted `uses: ./.tmp/act` and `./.tmp/act2/` printed `not committed:`; committed `./loc` and `./loc/` printed nothing.
- GHA-PIN-02: `gh api repos/O/R/commits/<tag> --jq .sha` is valid syntax; annotated tags resolve to the tag commit via this endpoint (not run, no network scope).
- GHA-PIN-11: `gh api .../actions/permissions --jq .sha_pinning_required` field not verifiable offline ("could not verify"); `rules.forbidden-uses.config.allow` confirmed in zizmor docs (audits.md `forbidden-uses.config.<allow|deny>`).
- GHA-PIN-10, 12, 13: reading heuristics, no runnable verify. PIN-12 not runnable; PIN-13 CONSIDER.

Checked count: 13 rules (9 with commands run, 4 reading-heuristic).
