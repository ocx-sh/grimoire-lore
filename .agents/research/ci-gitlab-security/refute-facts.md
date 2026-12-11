# Refute (FACT lens): ci-gitlab-security.md

Checked 2026-12-11. Pages re-fetched with WebFetch; issues via `curl https://gitlab.com/api/v4/projects/gitlab-org%2Fgitlab/issues/<n>`; Runner CHANGELOG saved to scratch/refute-facts/cl.md.

## Refuted

### Dated facts: cache poisoning issue 494478 (also GL-SEC-05 rationale)
- Problem: row says "closed 2026-04-30"; the issue closed 2026-01-05. 2026-04-30 is `updated_at`.
- Evidence: API returned `state closed, closed_at 2026-01-05T18:35:17Z, updated_at 2026-04-30T09:55:34Z, milestone 18.7`, label `workflow::awaiting security release`.
- Fix: "closed 2026-01-05, milestone 18.7; last updated 2026-04-30; fix detail unread".

### GL-SEC-08 (SHOULD): "up to about 1,000 characters"
- Problem: the number is not on the cited page. The page gives about 800 (JWT) and about 30 (legacy). The 1000 comes from the dive's own candidate rule 7; the dive's own summary line says 800.
- Evidence: ci_job_token page: "About 800 characters." / "About 30 characters."; no 1000. Dive gl-tokens-oidc.md:45 says "up to about 800", :327 says "1000".
- Fix: write "about 800 characters today; allow headroom (for example 1,000) in length-limited columns" and mark the headroom as the rule's own margin.

### Dated facts row `CI_JOB_JWT*` removed in 17.0 (also GL-SEC-01 rationale)
- Problem: the cited URL does not support the claim for `CI_JOB_JWT` and `CI_JOB_JWT_V1`.
- Evidence: AWS page names only `CI_JOB_JWT_V2` ("was removed in GitLab 17.0"); it does not mention `CI_JOB_JWT` or `_V1`.
- Fix: cite the 17.0 removals/deprecations page for all three names, or reword to "`CI_JOB_JWT_V2` removed in 17.0 (AWS page); V1 and the unsuffixed name: cite the 17.0 removals page".

### GL-SEC-18 rationale and Dated facts row "Trivy tag repoint"
- Problem: "`0.69.4` was repointed on 2026-03-19" is not what the source says. The blog says the force-push hit 76 of 77 GitHub Action version tags and that a trojanized Trivy binary v0.69.4 was published to distribution channels; the blocked image tags `aquasec/trivy:0.69.4`-`0.69.6` are "separate from the GitHub Action tags".
- Evidence: blog (published 2026-04-07): "On March 19 ... force-push malicious code into 76 of 77 version tags ... published a trojanized Trivy binary (v0.69.4)".
- Fix: "Action tags were force-pushed on 2026-03-19 and a trojanized `0.69.4` was published; the shipped block list covers `aquasec/trivy:0.69.4`-`0.69.6`". Keep "tags are mutable" as supported by the force-push, not by an image repoint.

### Dated facts row "Cache limits": "hosted cache entries expire after 14 days unused"
- Problem: the page says not-updated, not unused; it does not say a read refreshes the entry.
- Evidence: hosted_runners page: "Cache contents not updated in the last 14 days are automatically removed".
- Fix: "removed when not updated for 14 days". Also the same row cites caching docs for `key:files` up to 10; that is on the YAML reference, not the caching page (cache page: "Not stated"). Add the YAML URL.

### GL-SEC-03 (MUST): `ref_type` and exact `ref` listed as policy conditions
- Problem: on AWS GitLab.com these are not condition keys. Only `sub`, `aud`, `project_id`, `namespace_id`, `ref_protected`, `pipeline_source` are. The rule's template cannot be written as stated for AWS; `ref_type` and `ref` exist only inside the `sub` string.
- Evidence: AWS page claims table: "`ref_type` and `ref` are not listed ... catch-all row 'All other claims | No | No'" (fetch result); the page lists only the four keys above beyond sub/aud.
- Fix: add "where the cloud exposes the claim as a condition key; otherwise match them inside an exact `sub` (see GL-SEC-04)". The AWS facts row should state the same.

### Dated facts row "ID token claims added": "18.7 `ref_protected`"
- Problem: `ref_protected` as a claim has no version note ("Always"); 18.7 is when `sub` could carry additional fields such as `ref_protected`. The row reads as if the claim arrived in 18.7.
- Evidence: id_token_authentication page: `ref_protected` "Always included. No version"; `sub` additional fields "Introduced in GitLab 18.7"; environment fields `environment_protected`, `deployment_tier` same.
- Fix: "18.7 `sub` can include `ref_protected` and environment fields".

## Checked and could NOT refute
GL-SEC-02 (quote "Job configuration and default configuration does not merge together" on yaml page, id_tokens and cache), GL-SEC-04 (path-reuse quote, AWS self-managed sub/aud only, Entra flexible credentials unsupported for GitLab issuer), GL-SEC-05 (-protected suffix for Maintainer/Owner on unprotected branch, caching page), GL-SEC-06 (quote exact), GL-SEC-07 (security-risk quote, 200+200, group at any depth, pull-mirror warning, setting names), GL-SEC-09 (quote "best-effort safety net, not a security boundary"), GL-SEC-10 (default text, 17.7, quote on pipeline_security), GL-SEC-11 (hidden only at creation, UI expansion off since 18.6, file type not in YAML), GL-SEC-12 (secrets file default true; credit pricing from blog), GL-SEC-13 (quote exact; trigger:forward pipeline_variables default false), GL-SEC-14 (quote exact; API and /rebase skip warning; default not stated, as the rule says), GL-SEC-15 (quote on yaml page, default false), GL-SEC-16 (key cannot contain `/` or `%2F`), GL-SEC-17 (4 caches, 10 files, 5 fallback keys), GL-SEC-19 (both quotes), GL-SEC-20 (small-amd64, ruby:3.1, caveat quote), GL-SEC-21 (if-not-present text, credential-helper allowlist, 19.4.6/19.5.5/19.6.2 on 2026-12-02 for cache archive paths), GL-SEC-22 ("IMPORTANT: Always verify checksums"), GL-SEC-01 (aud "semantically misleading"; sts.amazonaws.com), GL-SEC-18 (rule text; image-pin quotes).
Facts rows confirmed: job token Git push 18.4/19.1, allowlist limits, 18.11.0-18.11.1 regression (fixed 18.11.2), claims 18.4/18.9/19.5/19.7, token exchange 19.6 flag (`token_exchange_ci_id_token`) and GA 19.7, ID token lifetime, issue 548165 (closed 2025-08-13, milestone 18.3), pipeline-variable role default, UI expansion 18.6, 19.6 variable size (10 MiB), Secrets Manager (GA 19.5, 19.5 credits, runner 19.0, limits 100/500/10 KB, Dedicated "coming soon" in blog), hosted untagged default, Runner platform mismatch 19.5.0 (2026-10-14), bare platform 19.3.0, credential-helper allowlist 19.4.0 (2026-09-11) with backports 19.1-19.3, symlinks 18.1.0 (2025-06-19), issue 509578 open, updated 2026-12-07, no milestone (API).
Internal/catalog contradictions: none found. SH-CI-29 (ci.md:257) states "a fork MR's pipeline runs in the source project", consistent with the "Applied" claim; GL-SEC-05/13/18/19 do not conflict.

## Could not verify (separate list)
- Deprecations banner "removed from its original milestone and is being reassessed" and the breaking-changes XML feed text (deprecations page fetch returned no entries; issue 509578 page text was not usable).
- "Composite-identity service accounts" in the JWT default row.
- GL-SEC-07 "cross-project push needs Repositories Read and write on the allowlist entry".
- EC2 Fargate driver 0.5.1 (not on 19_changes page).
- Measured claims (masking traces, 0644 file mode, `gitlab-runner lint` typo, trust simulation, exemplar counts).
- yaml-page exact text for `cache:unprotect` warning ("no warning of its own": fetch said no separate warning section; consistent).
