# Refute (FACT lens): ci-gitlab-pipelines.md

Sources re-fetched 2026-12-11 (raw master docs under scratch/refute-facts/ plus docs.gitlab.com and the GitLab issues API).

## Refuted

### Dated facts row "`rules:changes` limits" (also feeds GL-FLOW-08)
- Problem: "50,000 checks (raised from 10,000 in 17.7)" is attributed to `rules:changes`. The 10,000 to 50,000 history note exists only on `rules:exists`.
- Evidence: yaml/_index.md line 5633 sits under `#### rules:exists` ("Maximum number of checks against `exists` patterns or file paths increased from 10,000 to 50,000 in GitLab 17.7"). The `rules:changes` section (lines 5393-5475) has no history block; it states only "maximum of 50,000 checks" and "A maximum of 50 patterns".
- Fix: drop the "raised from 10,000 in 17.7" clause for `changes`, or say it is documented for `exists` only.

### GL-FLOW-08 (Why line)
- Problem: "Past the documented limits, rules 'always match'". Only the 50,000-check limit is documented to behave that way. The 50-pattern cap has no stated overflow behaviour on the page.
- Evidence: yaml/_index.md 5464-5469: "After the 50,000th check, rules with patterned globs always match ... A maximum of 50 patterns or file paths can be defined per `rules:changes` section." The second sentence says nothing about "always match". The quoted phrase is also not a verbatim quote of the page.
- Fix: "After 50,000 checks, patterned globs always match; at most 50 patterns per section."

### GL-FLOW-15 (Verify, CI Lint dry run call)
- Problem: `POST /projects/:id/ci/lint?dry_run=true&ref=<branch>` has the wrong shape. `dry_run` and `ref` are body attributes of the POST, and `content` is required. A project-config lint is the GET form, where `ref` is deprecated.
- Evidence: https://docs.gitlab.com/api/lint/ : POST `/projects/:id/ci/lint` has `content` (required), `dry_run`, `ref` as body attributes. GET `/projects/:id/ci/lint` takes `dry_run`, `dry_run_ref`, `content_ref`; "`ref` (deprecated): use `dry_run_ref`".
- Fix: write `GET /projects/:id/ci/lint?dry_run=true&dry_run_ref=<branch>` to lint the committed file, or `POST` with a JSON body `{"content": ..., "dry_run": true, "ref": ...}`.

## Could not verify (no refutation either way)
- GL-FLOW-19 / Dated facts: "include limits ... nested and duplicates counted". The pages show the 150 limit and the "30 s" limit (yaml/_index.md:190), but I found no page text saying duplicates count toward the 150.
- Claims that rest on the dives' own fixtures and tools (gitlab-ci-local 4.78.0, check-jsonschema 0.40.0, Checkov counts, PyYAML octal output, `preview.out` experiment, fixtures 03/08, `.gitlab-ci4.yml`): not re-run.
- GL-FLOW-03 tag-pipeline loss: stated as inferred. Docs confirm the canonical block has no `CI_COMMIT_TAG` and `CI_COMMIT_BRANCH` is unset in tag pipelines; no server run.
- `needs` limit 50: confirmed as the self-managed admin default (limits.md "Defaults to 50"); GitLab.com value not checked.
- Fleet/exemplar line and commit-SHA claims (`gl-c-*` files, 229 rules, 150/149 counts): not checked.

## Checked and NOT refuted
GL-FLOW-01 (deprecated, "could be scheduled for removal in a future major milestone"), -02 (job_rules: "Jobs with no rules default to except: merge_requests"), -03 (canonical block has no tag clause; CI_OPEN_MERGE_REQUESTS example; two-pipelines wording on bare final `when`), -04 (exact quote on merge_request_pipelines page), -05, -06, -07 (always-true list in `rules:changes` and job_troubleshooting; issue 424584 open, `backlog::prospective`, created 2025-10-08), -09 (allow_failure defaults in yaml index 1593-1596 and job_control), -10 (source list matches the 15 documented values exactly; `"23" =~ "1234"` quote verbatim), -11 (CONSIDER, no factual claim), -12 ("you cannot add or modify individual items in an array" at includes.md:260), -13 (anchors quote), -14 ("must assign it to null"; `{}` keeps inherited values; issue 440468 open, `workflow::planning breakdown`), -16 ("You should not combine `dependencies` with `needs`"), -17 (include-time variable list and "Includes are evaluated before jobs"), -18 (vars page: `012345` becomes 5349; script colon wrapping), GL-FLOW-15 (other parts: `optional: true` fix, error text, `needs:optional` cannot combine with `needs:parallel:matrix` at yaml/_index.md:4325/4414).

Dated-facts rows not refuted: only/except; `regexp` 19.2, 255 chars, 50 ms / 2 s; `compare_to` variables 17.2; issues 424584 and 440468 (API: state opened, updated_at 2025-10-08 and 2026-11-12, matching the table); `manual_confirmation` 17.1 / 18.3; `CI_OPEN_MERGE_REQUESTS` up to four, branch and MR pipelines only; `include:cache` (remote, 18.9 experiment, 19.0 GA, 1 h default, 1 min to 1 day); `include:integrity` 17.9; `needs` 50; `extends` 11/3; `!reference` 10; `parallel:matrix` 200 permutations, 255-char job names (job_control.md:296), `value`/`alias` 19.7 default off; `$[[ matrix.X ]]` 18.6; YAML 2 MB / depth 100.

Cross-rule/catalog contradictions: none found. SH-CI-28/29/33 exist in skills/shell-quality-reference/ci.md as cited, and the catalog has 0 GitLab authoring rows (catalog-inventory lines 158-161).

Checked: 19 rules + 17 dated-fact rows.
