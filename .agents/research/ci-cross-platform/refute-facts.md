# Refute (FACT lens): ci-cross-platform.md

Date 2026-12-11. Method: WebFetch of cited pages, `gh api` for releases, grep of ci-gha-security.md.

## Refuted

### GHA-AGENT-08 and Verdict 5: wrong denominator
- Problem: "419 of 519 confirmed injection cases were prompt-to-script". 519 is reported alerts (23 false positives), not confirmed cases.
- Evidence: arXiv 2605.07135v1 reports P2S in 419 of the 496 confirmed cases (84.5%). 419/519 would be 80.7%. 429/496 and 391/496 in the same rule are correct.
- Fix: "419 of 496 confirmed cases" in both places.

### GHA-AGENT-06: quote attributed to the wrong page
- Problem: the quote "runs the contributor's code and can have your secrets" is cited to usage.md. It is not on usage.md.
- Evidence: usage.md fetch: phrase absent. security.md ("Pushes on pull requests from forks"): "A workflow or other CI that builds it runs the contributor's code and can have your secrets."
- Fix: cite security.md.

### Verdict 1: quote not on the page
- Problem: arXiv 2605.07135 is quoted as "not sufficient". The paper says "insufficient".
- Evidence: Sec VII-A: "Such soft constraints are insufficient because they are interpreted by the same model that receives the adversarial content."
- Fix: use "insufficient" or drop the quote marks.

### GHA-AGENT-09: quote not on the cited page
- Problem: GitLab "split work into a reader agent ... and a writer agent" is quoted from security_threats.
- Evidence: the page says "breaking a single generalist agent into multiple specialized agents" and describes a read-only reader agent and a write-only writer agent. The quoted words were not found.
- Fix: quote the real sentence or paraphrase without quote marks.

### GL-SEC-50: altered quote
- Problem: `setup_script` "runs before the sandbox is applied" is quoted.
- Evidence: flows/execution says "`setup_script` commands run before SRT is applied and execute outside it." The "OAuth token" and "grants access to any service that trusts its `aud` claim" quotes are correct.
- Fix: quote the real sentence.

### GL-SEC-52: altered quote
- Problem: "the more restrictive of the user's role and the service account's Developer role" is quoted.
- Evidence: composite_identity says the combination is "whichever is more restrictive". Scheduled flows: "the role of that account is the only limit" is correct. The advice "do not reuse the account across top-level groups" is on neither page I fetched.
- Fix: paraphrase without quote marks, and drop or source the cross-group advice.

### GHA-AGENT-02 vs GHA-SEC-08: rule contradicts catalog row
- Problem: GHA-AGENT-02 allows `author_association` in OWNER/MEMBER/COLLABORATOR as an input filter on a read-only comment agent. GHA-SEC-08 says never use `author_association` alone, and its verification fails any hit in a comment-triggered file without a `/permission` call in the same job.
- Evidence: ci-gha-security.md:120-122. Verdict 3 claims GHA-SEC-08 wins, but the carve-out would fail the GHA-SEC-08 grep on exactly those jobs.
- Fix: state that the carve-out also needs the `/permission` call, or add the exception to GHA-SEC-08's verification.

### Dated fact "token without github_token": overstated source
- Problem: the row says "OIDC exchange for a write-capable App token", cited to faq.md.
- Evidence: faq.md only says the default GitHub App auth needs `id-token: write` and "The OIDC token is required in order for the Claude GitHub app to function", plus the option to provide `github_token`. It does not describe an exchange. security.md lists App permissions Contents/PR/Issues Read & Write.
- Fix: cite faq.md plus security.md "GitHub App Permissions" and soften "exchange" to "default App auth, which needs OIDC".

## Could not verify
- `cache-mode` GA date 2026-09-10 (the docs page confirms the keyword and `none`, but not the date). actionlint 1.7.12 rejecting `cache-mode` (1.7.12 is latest, 2026-03-30, but not run).
- Octoscan covered action list (run-gemini-cli, gemini-cli-action, claude-code-security-review, base-action): the README names only Claude Code, Codex, Gemini CLI and AI Inference. The `e14a93f` commit is confirmed via `gh api` (2026-12-01T09:36:09Z), with latest tag v0.1.7.
- GitLab pipeline-event triggers "Experiment since 18.9": the page confirms introduction in 18.9 as an experiment, but also says the flag was removed in 19.1. The current maturity is not stated.
- gh-aw `forks: ["*"]`, `network.allowed`, and `steps.sanitized.outputs.text` details.
- GL-SEC-53 AppSec reviewer "Proof of Concept".
- arXiv GitInject claim "7 of 9", "operator-level" and "9/9 to 6/9" were all confirmed. SSCGuard and GHA-SmellFix numbers were not fetched.

## Checked, not refuted
GHA-AGENT-01 (octoscan env note, arXiv 429/496), -03 (defaults empty; "Allowed bots are not checked for repository permissions"), -04 (auto mode quote, `allowed_tools` deprecated, permission-mode values, auto mode not used with allowed_*), -05 (static token quote), -06 (allow_fork_prs default false, GitInject), -07 (Clinejection shared cache, 10 GB, 2025-11-20, post 2026-02-09), -10 (security.md "new bypass techniques may emerge"), -11 (zizmor `issue_comment` since 1.31.0, 1.33.1 latest, no agent audits), -12 (six keys, 59, job name, default branch, runners), -13 (min-integrity defaults and values, retired range GHSA-8h78-hpm7-29gg), -14 (HEAD e14a93f), GL-SEC-51 (Log only default, Interrupt), GL-SEC-50 (id_tokens, default branch, sandbox warning text, executors, tag).
Dated-facts rows checked, not refuted: claude-code-action default mode; allowed_* defaults; restrict_untrusted_prs `true`; Clinejection eviction; gh-aw GA 2026-10-28 and Copilot licence; gh-aw v1.4.8 (2026-12-05); min-integrity defaults; octoscan HEAD; zizmor; Copilot setup steps; GitLab custom flows GA 19.2; prompt-injection default; Duo runners; current majors (checkout v7.0.1, cache v6.1.0, setup-node v7.2.0, github-script v9.0.0, attest-build-provenance v4.2.2); GitLab Functions `func:` Experiment.
