---
title: LLM Agents Inside GitHub Workflows
summary: The GHA-AGENT rows for agent jobs in GitHub workflows, covering event text in prompts, who may trigger an agent, tool lists, tokens, forks, caches, agent output, hidden-content prechecks, Copilot setup steps and gh-aw settings
---

# LLM Agents Inside GitHub Workflows

Owns the controls of a job that runs a model against attacker-influenced text: which trigger starts it, which token it holds, which tools it may call, which cache it may touch and where its output goes. An agent job is a privileged job that treats text as instructions, so its controls are least authority. Prompt wording and model robustness are not controls. Untrusted text in shell is GHA-SEC-01 to GHA-SEC-04, comment authorisation is GHA-SEC-08, token scope is GHA-TOK, and cache scope is GHA-CACHE. Run every command from the repository root. `CHECKS` is `.claude/skills/github-actions-quality-reference/checks` (`$CLAUDE_CONFIG_DIR/skills/github-actions-quality-reference/checks` when installed globally).

Contents: [Dates and Versions](#dates-and-versions) · [Agent File List](#agent-file-list) ·
[Trigger, Token and Tools](#trigger-token-and-tools) · [Forks, Caches and Output](#forks-caches-and-output) ·
[Gating and Hidden Content](#gating-and-hidden-content) · [Copilot, gh-aw and octoscan](#copilot-gh-aw-and-octoscan) ·
[Wrong and Right](#wrong-and-right) · [What Agents Get Wrong Here](#what-agents-get-wrong-here)

## Dates and Versions

Measured 2026-12-11. Tool versions and platform facts are in [references/facts.md](references/facts.md): the `claude-code-action` defaults [GHA-F43], gh-aw [GHA-F44], Copilot setup steps [GHA-F45], octoscan [GHA-F47], zizmor 1.33.1 [GHA-F04] and the first-party majors [GHA-F42]. IDs in this file are GHA-AGENT-01 to GHA-AGENT-14 with no gap and no retired ID. This skill ships no hidden-content precheck script in 0.1.0, so GHA-AGENT-10 has a reading check only.

| Fact | Value (as of 2026-12) | Source and source date | Rows |
|---|---|---|---|
| `claude-code-action` permission mode | the default auto mode lets a safety review pass tool calls the allow rules do not cover; it is not used with `allowed_non_write_users` or `allowed_bots` | [security.md](https://github.com/anthropics/claude-code-action/blob/main/docs/security.md), main, 2026-12 | 04 |
| `claude-code-action` defaults | `allowed_bots` and `allowed_non_write_users` are empty; `restrict_untrusted_prs` is `true` [GHA-F43] | [usage.md](https://github.com/anthropics/claude-code-action/blob/main/docs/usage.md), main, 2026-12 | 03 |
| token without `github_token` | the default is the Claude GitHub App, whose default auth needs `id-token: write` and whose permissions include Contents, Pull requests and Issues read and write | [faq.md](https://github.com/anthropics/claude-code-action/blob/main/docs/faq.md) and security.md "GitHub App Permissions", main, 2026-12 | 05 |
| default-on caches in setup actions | `setup-go` `cache` is `true`; `setup-uv` `enable-cache` is `auto`; `setup-node` `package-manager-cache` is `true` when `package.json` names npm | each action's `action.yml`, read 2026-12-11 | 07 |
| injection corpus | 496 confirmed agentic-injection cases: an issue title or body started 429, 419 were prompt-to-script and 391 involved GitHub write or API calls; "soft constraints" in a prompt "are insufficient" | [arXiv 2605.07135](https://arxiv.org/html/2605.07135v1), section VII-A | 01, 08 |
| config-file injection | 7 of 9 models fell to injection through a repository config file; `persist-credentials: false` was the one defence that cost no utility (9 of 9 to 6 of 9 alone) | [GitInject](https://arxiv.org/html/2606.09935) | 06 |
| Clinejection | an agent job and the nightly publish job shared a cache scope, and the cache was evicted past 10 GB and refilled with poisoned `node_modules` under the publish job's keys; the agent's bare `Bash` let the model `npm install` an attacker commit | [Clinejection](https://adnanthekhan.com/posts/clinejection), 2026-02-09 | 03, 04, 07 |
| lint reach | actionlint 1.7.12 and zizmor 1.33.1 have no agent audit; zizmor `dangerous-triggers` flags every `issue_comment` workflow since 1.31.0; no linter sees event text in a prompt or a `'*'` tool list (measured on planted fixtures, 2026-12-11) | [audits](https://docs.zizmor.sh/audits/), 2026-12-09 | 01, 04, 11 |
| hidden-content precheck | the common template regex missed 4 of 12 planted hidden-content classes and rejected ZWJ emoji; action-side sanitisers are one deny-list layer ("new bypass techniques may emerge") | measured 2026-12-11; security.md | 10 |
| Copilot setup steps | six honoured keys (`steps`, `permissions`, `runs-on`, `services`, `snapshot`, `timeout-minutes`); `timeout-minutes` at most 59; Ubuntu x64 and Windows 64-bit; the file takes effect from the default branch [GHA-F45] | [Copilot docs](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/coding-agent/customize-the-agent-environment), 2026-12 | 12 |
| gh-aw | GA 2026-10-28; latest v1.4.8 (2026-12-05); versions `>= 0.83.3, < 0.85.4` were retired for GHSA-8h78-hpm7-29gg; `min-integrity` defaults to `approved` on public repositories, `none` on private ones, `approved` on a lookup failure [GHA-F44] | [gh-aw](https://github.com/github/gh-aw); [integrity](https://github.github.com/gh-aw/reference/integrity/), 2026-12 | 13 |
| octoscan | the `prompt-injection` rule exists at HEAD `e14a93f` (2026-12-01) only; the 0.1.x binaries lack it [GHA-F47]. It caught 4 planted defects with 0 false positives on the twin | [octoscan](https://github.com/synacktiv/octoscan), 2026-12-01 | 14 |

## Agent File List

Commands that contain a pipe sit in the block under each table, labelled by ID. Set `AGENT_ACTIONS` once, in the same shell as the commands. It lists the agent actions named by octoscan's README plus their sibling actions (as of 2026-12); extend it for any other agent action. "Agent files" below means the workflow files that name one of them. A file list that prints nothing means no agent workflow exists, so skip the rows of this file.

```sh
# set once; extend the alternation for any other agent action
AGENT_ACTIONS='anthropics/claude-code-(base-)?action|anthropics/claude-code-security-review|openai/codex-action|google-github-actions/run-gemini-cli|google-gemini/gemini-cli-action|actions/ai-inference'
# agent files: prints the workflow files that name an agent action
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | HAS="$AGENT_ACTIONS" xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
```

## Trigger, Token and Tools

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-AGENT-01 | Never put event text into an agent input: `prompt:`, `direct_prompt`, `claude_args`, `--append-system-prompt` or `custom_instructions`. Event text means titles, bodies, comments, review text, commit messages, branch names and `toJSON(github.event)`. Pass identifiers only (`github.repository`, `github.event.issue.number`) and let the agent fetch the text through an allow-listed read command. | The text becomes the instruction: an issue title or body started 429 of 496 confirmed cases (Dates and Versions). Env indirection does not help, because the agent still reads the value. | See block GHA-AGENT-01: `agent_prompt.awk` prints nothing when compliant. It is deny-by-default and scopes itself to the agent step, from its `uses:` line to the next line at or above the step's indent, so a precheck step's `env:` is not hit and markdown bullets inside a block-scalar prompt do not end the scope. Inside that scope it prints every `${{ }}` expression that names `github.event.`, `github.event[`, `github.head_ref` or `toJSON`, except `github.event.<object>.number` and `.id`. Observed under gawk, mawk and busybox awk: red on six forms, green on the twin. Limit: an expression split across lines is not seen. | MUST |
| GHA-AGENT-02 | Authorise the trigger by live write permission, as GHA-SEC-08 requires. The agent action's own write-access check counts. `author_association` alone does not. An agent job that can write, by contents, push, commit tool or shell, reads only text written by write-permission users. For an `issue_comment` that makes the agent read an issue or PR, also check the author of that issue or PR. A read-only agent whose only write scope is `issues: write` or `pull-requests: write` for commenting may filter its input by `author_association` in `OWNER`, `MEMBER` or `COLLABORATOR`, and the same job still authorises the commenter with the `/permission` call, because the GHA-SEC-08 check fails any `author_association` hit in a comment-triggered job without one. In gh-aw it may use `min-integrity: approved` instead. | "Triggering a run does not make someone else's text a request" (security.md). A maintainer's `@claude` on an outsider's issue hands the outsider's text to the agent. | See block GHA-AGENT-02: it lists agent files with a write scope or a write tool. For each listed file read the job's `if:` and pre-steps: the author of every text object the prompt names must be gated by a permission call or by an action documented to check write access. Name the object in the PR description. | MUST |
| GHA-AGENT-03 | Never set `allowed_non_write_users` or `allowed_bots` to `'*'`. List names. Use `allowed_non_write_users` only on a job whose sole write scope is `issues: write`, with `github_token: ${{ github.token }}`. | This was the Cline root cause. "Allowed bots are not checked for repository permissions", and any GitHub App can comment on a public repository. Both defaults are empty (as of 2026-12, [GHA-F43]). | See block GHA-AGENT-03: it prints nothing when compliant. octoscan HEAD catches only the first key. | MUST |
| GHA-AGENT-04 | Give the agent an explicit tool list with command prefixes, such as `Bash(gh issue comment:*)`. Set a strict `--permission-mode` (`default` or `acceptEdits`), and set `--max-turns`. Never use `--allowedTools '*'`, bare `Bash`, `Bash(git:*)`, a package manager, test runner, interpreter or shell as a tool, `--dangerously-skip-permissions`, or the deprecated `allowed_tools:` input. | The default auto mode lets "a safety review" pass calls the allow rules do not cover (as of 2026-12). `Bash(git:*)` runs programs through `git rebase --exec`. Cline's `Bash` let the model `npm install` an attacker commit. | See block GHA-AGENT-04. The first command prints nothing when compliant: observed 2026-12-11 red on `'*'`, `"Read,*"` and `"*,Read"`, green on `"Bash(gh issue comment:*)"`. The next two list agent files with no `permission-mode` and no `max-turns`. No linter catches `'*'`: octoscan, zizmor and actionlint were all silent. | MUST |
| GHA-AGENT-05 | Give the agent the job's own token. Put `permissions: {}` at the root (GHA-TOK-01) and the minimum on the job. Pass `github_token: ${{ github.token }}`. Never pass a PAT or another secret as the agent's token. Grant `id-token: write` to an agent job only for a deliberate App-token exchange where every text author has write permission, and write the reason in a comment. | Without `github_token` the action falls back to the Claude GitHub App, whose default auth needs `id-token: write` and whose permissions include Contents, Pull requests and Issues read and write (Dates and Versions). A static token "could be partially or fully recovered over time via prompt injection". The token stays in the agent's environment, so `permissions:` is the real boundary. | See block GHA-AGENT-05: the first command prints nothing when compliant. The second lists every `id-token: write` line with the comment lines of the same file: each hit has a reason comment within 2 lines. | MUST |

```sh
# GHA-AGENT-01: event text inside an agent step; prints nothing when compliant
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r awk -f "$CHECKS"/agent_prompt.awk --
# GHA-AGENT-02: agent files with a write scope or a write tool; read each job's if: and pre-steps
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | HAS="$AGENT_ACTIONS" ALSO='contents:[[:space:]]*write|--allowedTools[^"]*(Write|Edit|Bash)' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-AGENT-03: a wildcard for either allow-list key; prints nothing when compliant
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r grep -H -n -E "(allowed_non_write_users|allowed_bots)[[:space:]]*:[[:space:]]*[\"']?\*" --
# GHA-AGENT-04: wildcard tools, risky prefixes, bare Bash and the permission-skipping flag; prints nothing when compliant
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r grep -H -n -E "allowedTools[^#]*[\"' ,]\*[\"' ,]|--dangerously-skip-permissions|allowed_tools:|Bash\((git|npm|npx|pnpm|yarn|pip|uv|cargo|make|python|node|sh|bash):|(^|[[:space:]\"',=])Bash([[:space:]\"',]|$)" --
# GHA-AGENT-04: agent files with no permission-mode, then with no max-turns
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | HAS="$AGENT_ACTIONS" LACKS='permission-mode' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | HAS="$AGENT_ACTIONS" LACKS='max-turns' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-AGENT-05: a secret passed as the agent's token; prints nothing when compliant
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r grep -H -n -E 'github_token:[[:space:]]*\$\{\{[[:space:]]*secrets\.' --
# GHA-AGENT-05: every id-token: write line beside the comment lines of its file; each hit has a reason comment within 2 lines
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r grep -H -n -E 'id-token:[[:space:]]*write|^[[:space:]]*#' --
```

## Forks, Caches and Output

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-AGENT-06 | An agent job never checks out or runs PR-controlled code under `issue_comment`, `pull_request_target` or `workflow_run`. Under `pull_request` it runs for same-repository heads only (`github.event.pull_request.head.repo.full_name == github.repository`). Leave `allow_fork_prs` unset. Every checkout in an agent job sets `persist-credentials: false` (GHA-SEC-09). | A checked-out `CLAUDE.md`, `AGENTS.md` or `GEMINI.md` loads "as operator-level instructions" (GitInject). With `allow_fork_prs`, CI that builds `pr-N` "runs the contributor's code and can have your secrets" (security.md, "Pushes on pull requests from forks"). | See block GHA-AGENT-06. The first command lists agent files on a privileged trigger, and the second lists every head read and `allow_fork_prs`: a hit in a listed file is the finding. The third lists agent files with a checkout and no `persist-credentials: false`. | MUST |
| GHA-AGENT-07 | An agent job restores and saves no cache. Set `cache-mode: none` (keyword GA 2026-09-10, as of 2026-12, [GHA-F14]) and switch off every setup-action cache (GHA-CACHE-01, GHA-CACHE-02). Never let a job holding publish credentials restore a cache an agent-capable job can write. Three setup actions cache with no key written and each needs an explicit `false`: `actions/setup-go` (`cache`), `astral-sh/setup-uv` (`enable-cache`) and `actions/setup-node` (`package-manager-cache`). | In Clinejection an agent job and the nightly publish job shared a cache scope, and the cache was refilled with poisoned `node_modules` under the publish job's keys. The three defaults are in Dates and Versions. actionlint 1.7.12 rejects `cache-mode` [GHA-F03]; the named ignore belongs to the lint-gate rows. | See block GHA-AGENT-07: cache steps and enabled caches (prints nothing in an agent job), agent files with a default-on setup step and no explicit `false` key, and agent files with no `cache-mode: none`. Observed 2026-12-11: red on `cache: 'npm'`, `cache: poetry`, bare `setup-go` and bare `setup-uv`, green on a twin with `cache-mode: none` and the three `false` keys. | MUST |
| GHA-AGENT-08 | Treat agent output as untrusted input. Never feed `steps.<agent>.outputs.*`, or a file the agent wrote, into `run:`, `gh api`, `git push`, `$GITHUB_ENV` or `$GITHUB_OUTPUT` unless an allowlist or a typed schema checks it first. Commit through the action's file-commit tool, not through `git`. | 419 of 496 confirmed agentic-injection cases were prompt-to-script, and 391 involved GitHub write or API calls (Dates and Versions). | See block GHA-AGENT-08: it lists every `steps.X.outputs.Y` read. Read each hit in an agent file: one inside `run:` with no validation step between fails. | MUST |
| GHA-AGENT-09 | Split read from write. A read-only reviewer or triager may run on a wide trigger. A writing agent runs only on a maintainer-only trigger (`OWNER` or `MEMBER` with a permission check, a maintainer-applied label, or `workflow_dispatch`). It pushes only to a bot branch, and a human opens the PR so its checks run. It never merges. | GitLab (a read-only reader plus a writer that gets only the reader's output) and gh-aw (agent job read-only, writes deferred) prescribe this split. The row is SHOULD because the "human opens the PR" half rests on one observed pattern, not on a primary source. | Reading heuristic: list the agent files with the agent-file command, then compare the `if:` of every job with a write scope or write tools against the `if:` of the read jobs. The write job must be stricter. | SHOULD |

```sh
# GHA-AGENT-06: agent files on a privileged trigger, then every head read and allow_fork_prs; a hit in a listed file is the finding
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | HAS="$AGENT_ACTIONS" ALSO='issue_comment|pull_request_target|workflow_run' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r grep -H -n -E 'pull_request\.head\.(sha|ref)|refs/pull/|allow_fork_prs' --
# GHA-AGENT-06: agent files with a checkout and no persist-credentials: false
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | HAS="$AGENT_ACTIONS" ALSO='actions/checkout@' LACKS='persist-credentials:[[:space:]]*false' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-AGENT-07: cache steps and enabled caches; in an agent job each hit is a finding
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r grep -H -n -E "actions/cache|Swatinem/rust-cache|cache-dependency-path|cache:[[:space:]]*[\"']?[A-Za-z]" -- | grep -v -E "cache:[[:space:]]*[\"']?false[\"']?[[:space:]]*(#.*)?$"
# GHA-AGENT-07: agent files with a default-on setup step and no explicit false key
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | HAS="$AGENT_ACTIONS" ALSO='uses:[[:space:]]*(actions/setup-(go|node)|astral-sh/setup-uv)@' LACKS='(^|[[:space:]])(cache|enable-cache|package-manager-cache):[[:space:]]*.?false' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-AGENT-07: agent files with no cache-mode: none
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | HAS="$AGENT_ACTIONS" LACKS='cache-mode:[[:space:]]*none' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-AGENT-08: every step-output read; read each hit in an agent file
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | xargs -0 -r grep -H -n -E '\$\{\{[[:space:]]*steps\.[A-Za-z0-9_-]+\.outputs\.' --
```

## Gating and Hidden Content

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-AGENT-10 | Before an agent step reads text the triggering maintainer did not write, run a deterministic precheck with no LLM, over the title, the body and every non-bot comment. The precheck rejects HTML comments and `<details>`, markdown reference comments (`[//]: #`), hidden-style attributes, Unicode `Cf`, `Co` and `Cn` characters except U+200D (ZWJ) inside emoji, runs of numeric entities, and base64 runs, wrapped ones included. It fails closed and offers a maintainer-only override. Test it against planted cases. | Action-side sanitisers are one deny-list layer. The common template regex missed 4 of 12 planted classes and rejected ZWJ emoji (Dates and Versions). The row is SHOULD because a precheck never stops visible-prose injection, so it never replaces GHA-AGENT-01 to GHA-AGENT-05. | Reading heuristic: see block GHA-AGENT-10. It lists agent files that have no `steps.X.outputs.Y == 'true'` condition, so no precheck step gates the agent step. For a listed file, find the precheck step before the agent step and the `if:` that reads its output (`steps.precheck.outputs.ok == 'true'`), then read its case suite. | SHOULD |
| GHA-AGENT-11 | Gate agent workflows with the checks of GHA-AGENT-01 to GHA-AGENT-08. Suppress zizmor `dangerous-triggers` on a gated agent workflow inline, with the reason after the bracket. Never disable the audit in `zizmor.yml`. | actionlint 1.7.12 and zizmor 1.33.1 have no agent audit. zizmor flags every `issue_comment` workflow (since 1.31.0), so an unsuppressed true-by-design High buries real findings. The inline reason is the audit trail (measured: "1 ignored"). | See block GHA-AGENT-11: the first command lists agent files with no inline suppression that carries a reason, and the second prints nothing when no zizmor config disables the audit. | SHOULD |

```sh
# GHA-AGENT-10: agent files with no steps.X.outputs.Y == 'true' gate on the agent step
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | HAS="$AGENT_ACTIONS" LACKS='steps\.[A-Za-z0-9_-]+\.outputs\.[A-Za-z0-9_-]+[[:space:]]*==[[:space:]]*.true.' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-AGENT-11: agent files with no inline dangerous-triggers suppression that carries a reason
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/workflows/*.yaml' | HAS="$AGENT_ACTIONS" LACKS='zizmor: ignore\[dangerous-triggers\][[:space:]]*[^[:space:]]' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-AGENT-11: the audit disabled in a zizmor config; prints nothing when compliant
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/zizmor.yml' ':(glob)**/zizmor.yaml' | xargs -0 -r grep -H -n -E 'dangerous-triggers' --
```

## Copilot, gh-aw and octoscan

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-AGENT-12 | Write `.github/workflows/copilot-setup-steps.yml` with exactly one job, named `copilot-setup-steps`. Use only the honoured keys: `steps`, `permissions`, `runs-on`, `services`, `snapshot` and `timeout-minutes` [GHA-F45]. Keep `timeout-minutes` at or below 59 and `permissions` at `contents: read`. The steps read no event text and receive no secret they do not need. The file takes effect from the default branch. | Other keys are silently ignored, and a misnamed job is not run. Setup steps are workflow code that runs before the agent (as of 2026-12). | See block GHA-AGENT-12: `copilot_setup.awk` prints nothing when compliant. It reads indentation from the file, so 2-space and 4-space YAML both work, and it prints every job other than `copilot-setup-steps`, a job count other than 1 and every job-level key outside the six. Observed red on job-level `env:` and `needs:` in 2-space YAML, job-level `env:` in 4-space YAML and a second job; green on a valid file with step-level `if:` and `env:`. Then read `timeout-minutes` and `permissions` by hand. | MUST |
| GHA-AGENT-13 | In gh-aw workflows keep the protective settings: `tools.github.min-integrity` at `approved` or higher on public repositories, `network.allowed` at `[]` or the narrowest ecosystem list, an explicit `max:` on every safe output, a read-only agent job, `${{ steps.sanitized.outputs.text }}` instead of `${{ github.event.* }}`, no `forks: ["*"]` and strict compile. Do not run a gh-aw version in `>= 0.83.3, < 0.85.4` (as of 2026-12, [GHA-F44]). | The defaults protect only when nobody overrides them. Those versions were retired for GHSA-8h78-hpm7-29gg. | See block GHA-AGENT-13: it prints nothing without an adjacent reason. | SHOULD |
| GHA-AGENT-14 | Run octoscan, built from a recorded commit, with only `--enable-rules prompt-injection`, over each agent file. Keep it out of the general gate. | It is the only tool that flags interpolated event text in prompts, `allowed_non_write_users: *`, `--dangerously-skip-permissions`, bare `Bash` and agent output reaching sinks. It caught 4 planted defects with 0 false positives on the twin. Its other rules add noise. The row is CONSIDER because the rule exists only after the 0.1.x tags (HEAD `e14a93f`, 2026-12-01, as of 2026-12, [GHA-F47]). | See block GHA-AGENT-14: the CI step names the commit, and the scan exits clean. | CONSIDER |

```sh
# GHA-AGENT-12: the Copilot setup file; prints nothing when compliant
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/copilot-setup-steps.yml' | xargs -0 -r awk -f "$CHECKS"/copilot_setup.awk --
# GHA-AGENT-13: weakened gh-aw settings; each hit needs an adjacent reason
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.md' | xargs -0 -r grep -H -n -E 'min-integrity:[[:space:]]*(none|unapproved)|forks:.*\*|dangerously-allow|network:[[:space:]]*defaults' --
# GHA-AGENT-14: set AGENT_FILE to one agent file first; the scan exits clean
octoscan scan "$AGENT_FILE" --enable-rules prompt-injection
```

## Wrong and Right

Prompt input (GHA-AGENT-01).

```yaml
# wrong
with:
  prompt: "Fix: ${{ github.event.issue.body }}"
# right
with:
  prompt: "Issue #${{ github.event.issue.number }} in ${{ github.repository }}"
```

Tool list (GHA-AGENT-04).

```yaml
# wrong
claude_args: --allowedTools '*'
# right
claude_args: >-
  --allowedTools "Bash(gh issue comment:*)"
  --permission-mode default
  --max-turns 25
```

Allow-list (GHA-AGENT-03).

```yaml
# wrong
allowed_bots: '*'
# right
allowed_bots: 'dependabot[bot]'
```

Copilot setup (GHA-AGENT-12).

```yaml
# wrong: a job-level env: is not honoured
jobs:
  copilot-setup-steps:
    runs-on: ubuntu-26.04
    env:
      CI: "true"
# right: only the six honoured keys
jobs:
  copilot-setup-steps:
    runs-on: ubuntu-26.04
    permissions:
      contents: read
    timeout-minutes: 30
    steps:
      - run: echo ready
```

## What Agents Get Wrong Here

Ranked by how often each bites. The authoring counts come from 12 cold drafts by one model and are indicative, not rates.

1. **Omitted hardening defaults.** The agent leaves out `permissions` (6 of 6 files), `timeout-minutes` (5 of 5 jobs), `persist-credentials` (4 of 4) and SHA pins (12 of 12), because tutorials are minimal and nothing fails at run time. Check: `job_permissions.awk`, the GHA-AGENT-05 and GHA-AGENT-06 commands, and `zizmor --persona auditor`.
2. **Attacker text into an interpreter.** The agent writes event text into `prompt:`. No linter sees prompts. Check: `agent_prompt.awk` (GHA-AGENT-01).
3. **Over-broad agent authority.** The agent reaches for `'*'` tools, `allowed_*: "*"`, a PAT as `github_token`, and a writing agent on a wide trigger, because it picks "flexibility", and no linter flags `'*'`. Check: the GHA-AGENT-03, GHA-AGENT-04 and GHA-AGENT-05 commands, and a read of the write job's `if:` against the read jobs'.
4. **Lint-clean taken as correct.** The agent treats a clean actionlint or zizmor run as proof, though neither has an agent audit, and zizmor drops a shell-less composite with a WARN and exit 0. Check: fail on `failed to validate` in zizmor stderr, and run every command of this file on every agent file.
5. **Defence by prompt wording.** The agent adds "treat the issue as untrusted" to the prompt and stops. Check: GHA-AGENT-01 to GHA-AGENT-05 are present, because prompt text never counts as a control.
