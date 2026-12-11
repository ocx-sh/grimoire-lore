# Refute (FACT lens): ci-gha-supply-chain.md

Fetched 2026-12-11 via WebFetch (summarised by a small model; quotes are as returned).

## GHA-PIN-03 (and Dated facts row `gh actions-lock`) - "tool rewrites a SHA pin into a tag; do not revert"
- Problem: gh-actions-lock troubleshooting says the extension does NOT rewrite `uses:` lines. Only the owner edits them. Exception: `not-pinned` records tag/branch in the lockfile entry.
- Evidence: https://github.com/github/gh-actions-lock/blob/main/docs/troubleshooting.md : "The extension doesn't rewrite the `uses:` line for you." README: "Action files are never edited."
- Also: same page says moved refs ARE detected (`ref-moved`, `tag-commit-mismatch` warnings), contradicting the rationale "misses a floating ref moved backwards ('isn't detected')".
- Fix: soften to "v0.5.1 was observed rewriting (local run); docs say it does not; do not hand-revert either way, and re-run `--verify`". Drop or requote "isn't detected" (cite exact sentence, or remove).

## GHA-PIN-06 and Dated facts "Org SHA-pin policy" - "./ and $/ exempt ... 'by design'"
- Problem: quote not on the cited page.
- Evidence: disabling-or-limiting-github-actions page: no "by design"; says nothing on how SHA pinning treats local actions. Changelog 2025-08-15 is also silent on local actions.
- Fix: remove the quote. State the exemption as observed/untested, or find a primary source. The rule itself (no runtime-fetched local code) can stay MUST NOT on its own merit.

## Dated facts "Lockfile does not lock" - "images, ./ actions, composites on their own"
- Problem: cited concept page names only reusable workflows (`jobs.<job_id>.uses`) and runner image, inputs, secrets. Images, `./` actions, composites are not mentioned. It says transitive deps of your actions are covered.
- Evidence: "It doesn't pin calls to reusable workflows (`jobs.<job_id>.uses`)." Verdict 2(c) and PIN-01 rationale ("Composites cannot carry their own lockfile") rest on the unsupported part.
- Fix: cite only reusable workflows + runner image from the page; mark images/`./`/composites as locally observed (scratch), not documented.

## GHA-PIN-02 Verify - "online zizmor reports no ... stale-action-refs"
- Problem: `stale-action-refs` is pedantic-only; a default online run never reports it, so the check passes vacuously.
- Evidence: docs.zizmor.sh/audits: "This is a `--pedantic` only audit". (Likewise `ref-version-mismatch` missing-comment case is pedantic only.)
- Fix: write `zizmor --pedantic --gh-token ...` or drop `stale-action-refs`.

## Dated facts "Dependabot default cooldown" - "`github-actions` supports `default-days` only"
- Problem: not on the cited changelog. The page does not say whether Actions is included.
- Evidence: changelog text: default applies to version updates "across all supported ecosystems on github.com"; GHES 3.23; "Security updates still open immediately" (these parts confirmed).
- Fix: cite the dependabot options-reference page for the `default-days`-only limit, or mark unverified.

## Dated facts "pypi-publish advisory" - source date 2026-10-30; GHA-PIN-09 "published 2026-10-30 ... sat six weeks"
- Problem: advisory published 2026-10-21; 2026-10-30 is the date added to the GitHub Advisory Database.
- Evidence: GHSA-5xjx page: "Published: October 21, 2026 (added to the GitHub Advisory Database on October 30, 2026)". Severity critical, <=1.14.2, fixed 1.14.3 confirmed.
- Fix: say "published 2026-10-21, in the Advisory DB 2026-10-30"; "six weeks" holds from DB date only (about 7 weeks from publication).

## GHA-PIN-05 rationale - "Trivy v0.69.4 was a malicious release published through the official pipeline"
- Problem: advisory says compromised credentials published it, not that it came through the official pipeline.
- Evidence: GHSA-69fq: "a threat actor used compromised credentials to publish a malicious Trivy v0.69.4 release." Confirmed: CVE-2026-33634, 2026-03-19, 76 of 77 and 7 of 7 tags, windows ~3 h / ~12 h / ~4 h.
- Fix: reword to "published with stolen credentials, so a checksum beside it matched". Same for Verdict 5.

## Dated facts "Renovate" - "digest updates of retagged tags age from the original date"
- Problem: overgeneralised. Only `github-tags` datasource; Docker Hub restarts the delay on re-push.
- Evidence: minimum-release-age.md as summarised: "For `github-tags`, a force-pushed tag may pass immediately because the check uses the original release date"; on Docker Hub the delay restarts.
- Fix: scope to github-tags.

## Could NOT refute (confirmed on page)
GHA-PIN-01 (org policy covers GitHub-authored and org actions; reusable workflows may use tags), GHA-PIN-02 (fork quote; "supersedes SHA pinning"), GHA-PIN-03 flags `--accept-moved` ("never use it in automation"), `--no-narrow`, `--migrate-local-actions`, `--verify`, `--fail-on-warning`, GHES unsupported (the README says only "GitHub Enterprise Server is not."), no "may change without notice"; GHA-PIN-07 (no contradiction found), GHA-PIN-08 (3-day default, GHES 3.23, zizmor threshold 7 and config key `rules.dependabot-cooldown.config.days`, Renovate `0 days` null since 42.19.5, strict default, `pin` not age-checked), GHA-PIN-09 (`known-vulnerable-actions`, `impostor-commit` online-only), GHA-PIN-10 (`superfluous-actions` 1.23.0, `archived-uses`), GHA-PIN-11 (`forbidden-uses.config.allow`; `!` block syntax; SHA pinning policy), GHA-PIN-12 (code search: default branch, 350 KiB, 100 results, vendored excluded; `!owner/repo@*` form is the `!x/y@*` pattern shown on page), Dated facts: lockfile GA 2026-10-28 plans/path/Dependabot regen, immutable releases GA 2025-10-28 new only, Scorecard immutable-release tag logic and no lockfile mention, checkout guard 2026-07-20 floating majors only (changelog 2026-06-18), Dependabot alerts none for SHA pins, tj-actions CVE-2025-30066 >23,000 repos, Trivy facts above.

## Could NOT verify
- zizmor: `unpinned-uses` blanket hash-pin since 1.20.0, lockfile-aware since 1.33.0, default persona missing `unpinned-images` (page truncated before those sections; not re-fetched).
- ref-version-mismatch: docs say it works offline (the file already notes the 1.33.1 observation as local).
- Locally measured rows (actionlint 1.7.12, `immutable: false` releases, `gh api` output), `gh actions-lock` v0.5.1 behaviour, fleet counts, Renovate issue #40288, GHA-PIN-13 auto-merge doc.
- Catalog-contradiction hunt (catalog-inventory.md rows) not done; no intra-file rule contradiction found.
