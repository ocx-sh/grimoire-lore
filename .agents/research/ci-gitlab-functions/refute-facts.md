# Refute (FACT lens): ci-gitlab-functions.md, fetched 2026-12-11

No hard refutation. Two weak refutations (citation/attribution), listed below.

## GL-FUNC-02 (weak): "builtin://step/... deprecated" not supported by cited source
- Problem: the rule cites the rename table for the `builtin://step/` ban. The table (https://docs.gitlab.com/ci/functions/) has no `builtin://` row. step-runner CHANGELOG says `step/oci/build` and `step/oci/promote` are "still supported" (lines 165-166), and v0.47.0 text still names `step/oci/promote`. Not deprecated, only non-canonical.
- Evidence: CHANGELOG: "Add `function/oci/build` as the canonical name for the OCI build builtin, with `step/oci/build` still supported."
- Fix: say "non-canonical alias; use `builtin://function/oci/...`" and cite CHANGELOG !410, not the rename table. The MUST (emit canonical names) stands.

## Dated facts, "Beta target" row (weak): caveat misattributed
- Problem: row says "FY27 Q3, timeline ... not final". Epic 11535 puts Beta on the FY27 Q3 row "Support additional executors"; the "timeline for implementation is not final" text is attached to a customer-requirement note under FY27 Q2.
- Fix: "Beta shown under FY27 Q3 (support additional executors); a separate customer-requirement note says timeline not final".

## Minor citation notes (no rule changes)
- Dated fact "/ci/steps 301": true (`curl -sI https://docs.gitlab.com/ci/steps/` -> 301, location /ci/functions/), but the cited functions page does not state it. Cite the curl.
- GL-FUNC-07 `sensitive` key: allowed by schema/v1/spec.json (`type`,`default`,`sensitive`, additionalProperties false); the create page documents only type/default. Fine.

## Checked, could NOT refute
GL-FUNC-01 (Experiment, "subject to breaking changes", 18.9 introduced), -02 (func:/func.yml/func_dir/vars rename rows verified), -03 (action.md: deprecated, always `main`, no pin), -04 (page: "You cannot use before_script, after_script, or script ... when you run functions"), -06 (page quote verified), -07 (schema pattern, keys, two documents verified), -08 (oci.md: registry required else Git fall-through; resource-resolution: only digest/major.minor.patch cached; partial tags re-read), -09 (oci-publish.md: refuses overwrite; -rc suffix pushes exact tag only; builtins names verified; MANIFEST_UNKNOWN text in oci.md), -10 (CHANGELOG v0.47.0: fallback, File-type ignored; docker/auth exists), -13 (relative-path quote; ci mode "temporary workaround"), -14 ("may contain secrets" quote), -16 (FF_USE_NATIVE_STEPS absent from feature-flags page; flags seen: FF_SCRIPT_TO_STEP_MIGRATION etc.).
Dated facts verified: feature name, maturity, 18.9, run history (17.3 flag pipeline_run_keyword, removed 17.5, "Requires GitLab Runner 17.1"), releases API top = v0.46.0 2026-11-27, 0.47.0 only in CHANGELOG, 8 MiB cap in v0.46.0 entry, action:, git loading ("plans to remove ... in a future release"; the quoted "supported but deprecated" not seen verbatim in fetch summary), manual install executor list (Shell, SSH, Kubernetes, VirtualBox, Parallels, Custom, Instance; Windows for Docker family), epic phase 3 "Not started".

## Could not verify (no cheap re-fetch or local-measurement claims)
GL-FUNC-05, -11, -12, -15 (rest on local run; -15 on sibling rule); -09 "build rejects v1.0" and tag-gate regex; -13/-14 flag `--step-results-file` (run) vs `--write-steps-results` (ci) not checked against CLI help; check-jsonschema lint-gap row; Undeclared-input error (step.go not fetched; CHANGELOG has no entry); gitlab-runner 19.6.2 image row; "Git loading supported but deprecated" exact quote; Function catalog row.
No internal contradictions found; catalog-inventory rows not re-opened.
