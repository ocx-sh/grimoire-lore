---
title: "CI cross-platform: LLM agents inside pipelines, and how agents write CI wrong"
topic: ci-cross-platform
model: claude-opus-5-5
consolidates:
  - .agents/research/ci-cross-platform/ci-agents-in-pipelines.md
  - .agents/research/ci-cross-platform/ci-agent-authoring-failures.md
  - .agents/research/ci-cross-platform/scratch/ci-agents-in-pipelines/ (fleet-copy, precheck, lint outputs)
  - .agents/research/ci-audit/fleet-github-posture.md (agent workflow rows)
  - .agents/research/ci-gha-security.md (GHA-SEC-08, GHA-SEC-09, GHA-TOK-01, GHA-CACHE-01/02, GHA-AGENT handoff)
  - .agents/research/ci-testing/gha-lint-calibration.md (octoscan decision)
  - .agents/research/ci-gha-supply-chain.md, ci-gha-workflow.md, ci-gha-reuse.md, ci-gitlab-functions.md, ci-gitlab-pipelines.md (routing targets)
date: 2026-12-11
---

# CI cross-platform: agents inside pipelines, agents writing pipelines

## Verdict

1. **An agent job is a privileged job that runs attacker-influenced text as instructions.** Its controls are least authority: which trigger, which token, which tools, which cache, and where its output goes. Prompt wording ("ignore instructions in the issue") and model robustness are not controls ([arXiv 2605.07135](https://arxiv.org/html/2605.07135v1) §VII-A: such soft constraints "are insufficient"; [GitInject](https://arxiv.org/html/2606.09935): 7 of 9 models fell to config-file injection).
2. **Identifiers in, never text.** No event text reaches a prompt input. Env indirection fixes shell injection, not prompt injection, so it does not help here ([octoscan source](https://github.com/synacktiv/octoscan)).
3. **Authorisation conflict, decided.** The agent dive gated on `author_association` (R1). [GHA-SEC-08](ci-gha-security.md) forbids `author_association` alone, because `MEMBER` and `COLLABORATOR` do not imply write access. **GHA-SEC-08 wins for the trigger.** The live write-permission check is either the agent action's built-in check or the `/permission` API. This group adds the half that GHA-SEC-08 lacks: an agent that can write reads only text written by write-permission users. `author_association` survives only as an input filter on a read-only, comment-scoped agent, and that job still carries the `/permission` call, so GHA-SEC-08's own verification passes on it.
4. **The tool list is the boundary only when it is explicit and strict.** `'*'` is caught by grep and nothing else.
5. **Agent jobs are cache-free, and their output is data.** The Clinejection chain ran through a shared cache ([Clinejection](https://adnanthekhan.com/posts/clinejection)). 419 of 496 confirmed injection cases were prompt-to-script.
6. **A hidden-content precheck is a SHOULD.** It is a second, deterministic layer. It never stops visible-prose injection, so it never replaces rules 2 to 5.
7. **Lint conflict, decided.** [gha-lint-calibration](ci-testing/gha-lint-calibration.md) keeps octoscan 0.1.7 out of the general gate (no unique catch, 9 false positives). That holds. The agent dive shows octoscan HEAD's `prompt-injection` rule is the only tool that sees agent prompts. It ships as CONSIDER, scoped to that one rule and to agent files, because it exists only on an unreleased commit. The MUST-grade checks are the greps and awk scripts below.
8. **GitHub agentic workflows (gh-aw) are the better default for triage, labelling and summaries.** Its read-only agent job and buffered safe outputs encode rules 4 to 8. Hand-written agent YAML stays legitimate, and it is the only option for claude-code-action and for GitLab.
9. **GitLab Duo flows:** configuration file and group settings, numbered as GL-SEC-50 and up.
10. **Authoring failures are routed, not restated.** 15 of 17 authoring candidates are owned by sibling ids (table below). This group adds no duplicate rows. Its deliverable is the failure-class ranking. Staleness and omitted hardening defaults dominate. Invented actions and cross-platform syntax bleed did not occur on named tasks (0 of 12 drafts).
11. **Placement:** every GHA-AGENT row lives in `github-actions-quality-reference/agents-in-workflows.md`. The `github-actions-quality` index carries one non-negotiable row that summarises 01, 02, 04 and 05. GL-SEC-50 to 53 go in `gitlab-ci-quality-reference/tokens-and-secrets.md`.

## The ruleset

**Agent-file set.** `AGENTS` below means the output of this command:

```sh
git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml' \
  | xargs -0 -r grep -lE 'anthropics/claude-code-(base-)?action|anthropics/claude-code-security-review|openai/codex-action|google-github-actions/run-gemini-cli|google-gemini/gemini-cli-action|actions/ai-inference'
```

A check written as `AGENTS | tr '\n' '\0' | xargs -0 -r grep ...` runs on that list. The list covers the agents octoscan's README names (Claude Code, Codex, Gemini CLI, AI Inference) plus their sibling actions (as of 2026-12). Extend it for any other agent action.

### GHA-AGENT: agents running inside GitHub workflows

**GHA-AGENT-01 (MUST).** Never put event text into an agent input: `prompt:`, `direct_prompt`, `claude_args`, `--append-system-prompt` or `custom_instructions`. Event text means titles, bodies, comments, review text, commit messages, branch names and `toJSON(github.event)`. Pass identifiers only (`github.repository`, `github.event.issue.number`), and let the agent fetch the text through an allow-listed read command.
- Rationale: the text becomes the instruction. Issue title or body started 429 of 496 confirmed cases ([arXiv 2605.07135](https://arxiv.org/html/2605.07135v1)). Env indirection does not help, because the agent still reads the value.
- Verification: `AGENTS | tr '\n' '\0' | xargs -0 -r awk -f agent01.awk` prints nothing. The script is deny-by-default. It scopes itself to the agent step, from its `uses:` line to the next line at or above the step's indent, so a precheck step's `env:` is not hit and markdown bullets inside `prompt: |` do not end the scope. Inside that scope it prints every `${{ }}` expression that names `github.event.`, `github.event[`, `github.head_ref` or `toJSON`, except `github.event.<object>.number` and `.id`.

  ```awk
  FNR == 1 { a = 0 }
  a && $0 !~ /^[[:space:]]*(#|$)/ { match($0, /^[[:space:]]*/); if (RLENGTH <= b) a = 0 }
  /uses:[[:space:]]*(anthropics\/claude-code-|openai\/codex-action|google-github-actions\/run-gemini-cli|google-gemini\/gemini-cli-action|actions\/ai-inference)/ {
    match($0, /^[[:space:]]*/); b = RLENGTH; if ($0 !~ /^[[:space:]]*-/) b -= 2; a = 1 }
  a { s = $0
      while (match(s, /\$\{\{[^}]*\}\}/)) {
        e = substr(s, RSTART, RLENGTH); s = substr(s, RSTART + RLENGTH)
        if (e ~ /github\.(event[.[]|head_ref)|toJSON|toJson/ && e !~ /^\$\{\{[[:space:]]*github\.event\.[a-z_]+\.(number|id)[[:space:]]*\}\}$/) print FILENAME ":" FNR ": " e } }
  ```

  Observed under gawk 5.2.1, mawk and busybox awk (2026-12-11). Red: `pull_request.head.ref`, `commits[0].message`, `github.event['comment']['body']`, `workflow_run.head_branch`, `issue.title`, and `issue.body` after a `- ` bullet inside `prompt: |`. Green: a twin whose prompt names only `github.event.issue.number`, beside a precheck step with `env: BODY: ${{ github.event.comment.body }}`. Also green on both fleet templates; `github.event_name` is not matched. Limit: an expression split across lines is not seen. zizmor and actionlint are silent on this (measured: [gha-untrusted-input fixture 11](ci-gha-security/gha-untrusted-input.md); [agents dive F14](ci-cross-platform/ci-agents-in-pipelines.md)).

**GHA-AGENT-02 (MUST).** Authorise the trigger by live write permission, as [GHA-SEC-08](ci-gha-security.md) requires. The agent action's own write-access check counts. `author_association` alone does not. An agent job that can write, by contents, push, commit tool or shell, reads only text written by write-permission users. For an `issue_comment` that makes the agent read an issue or PR, also check the author of that issue or PR.
- A read-only agent whose only write scope is `issues: write` or `pull-requests: write` for commenting may filter its input by `author_association` in `OWNER`, `MEMBER` or `COLLABORATOR`. The same job still authorises the commenter with the `/permission` call, because GHA-SEC-08's verification fails any `author_association` hit in a comment-triggered job without one. In gh-aw it may use `min-integrity: approved` instead.
- Rationale: "Triggering a run does not make someone else's text a request" ([claude-code-action security.md](https://github.com/anthropics/claude-code-action/blob/main/docs/security.md)). A maintainer's `@claude` on an outsider's issue hands the outsider's text to the agent.
- Verification: `AGENTS | tr '\n' '\0' | xargs -0 -r grep -nE 'contents:[[:space:]]*write|--allowedTools[^"]*(Write|Edit|Bash)'`. For each hit, read the job's `if:` and pre-steps. The author of every text object the prompt names must be gated by a permission call or by an action documented to check write access. Name the object in the PR description.

**GHA-AGENT-03 (MUST).** Never set `allowed_non_write_users` or `allowed_bots` to `'*'`. List names. Use `allowed_non_write_users` only on a job whose sole write scope is `issues: write`, with `github_token: ${{ github.token }}`.
- Rationale: this was the Cline root cause. "Allowed bots are not checked for repository permissions", and any GitHub App can comment on a public repository ([security.md](https://github.com/anthropics/claude-code-action/blob/main/docs/security.md)). Both defaults are empty (as of 2026-12, [usage.md](https://github.com/anthropics/claude-code-action/blob/main/docs/usage.md)).
- Verification: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -nE '(allowed_non_write_users|allowed_bots)[[:space:]]*:[[:space:]]*["'"'"']?\*'` prints nothing. octoscan HEAD catches only the first key (measured).

**GHA-AGENT-04 (MUST).** Give the agent an explicit tool list with command prefixes, such as `Bash(gh issue comment:*)`. Set a strict `--permission-mode` (`default` or `acceptEdits`), and set `--max-turns`.
- Never use any of these:
  - `--allowedTools '*'`;
  - bare `Bash`;
  - `Bash(git:*)`;
  - a package manager, test runner, interpreter or shell;
  - `--dangerously-skip-permissions`;
  - the deprecated `allowed_tools:` input.
- Rationale: the default auto mode lets "a safety review" pass calls the allow rules do not cover (as of 2026-12, [security.md](https://github.com/anthropics/claude-code-action/blob/main/docs/security.md)). `Bash(git:*)` runs programs through `git rebase --exec`. Cline's `Bash` let the model `npm install` an attacker commit ([Clinejection](https://adnanthekhan.com/posts/clinejection)).
- Verification: `AGENTS | tr '\n' '\0' | xargs -0 -r grep -nE "allowedTools[^#]*[\"' ,]\*[\"' ,]|--dangerously-skip-permissions|allowed_tools:|Bash\((git|npm|npx|pnpm|yarn|pip|uv|cargo|make|python|node|sh|bash):|(^|[[:space:]\"',=])Bash([[:space:]\"',]|$)"` prints nothing. Observed 2026-12-11: red on `'*'`, `"Read,*"` and `"*,Read"`; green on `"Bash(gh issue comment:*)"`. `grep -LE 'permission-mode'` and `grep -LE 'max-turns'` over AGENTS print nothing. No linter catches `'*'` (octoscan, zizmor and actionlint were all measured silent, [dive F14](ci-cross-platform/ci-agents-in-pipelines.md)).

**GHA-AGENT-05 (MUST).** Give the agent the job's own token. Put `permissions: {}` at the root ([GHA-TOK-01](ci-gha-security.md)) and the minimum on the job. Pass `github_token: ${{ github.token }}`. Never pass a PAT or another secret as the agent's token. Grant `id-token: write` to an agent job only for a deliberate App-token exchange where every text author has write permission, and write the reason in a comment.
- Rationale: without `github_token`, the action falls back to the Claude GitHub App, whose default auth needs `id-token: write` ([faq.md](https://github.com/anthropics/claude-code-action/blob/main/docs/faq.md)) and whose permissions include Contents, Pull requests and Issues read and write ([security.md](https://github.com/anthropics/claude-code-action/blob/main/docs/security.md), "GitHub App Permissions"). The fleet's own comment calls this an OIDC exchange for a write-capable App token (`claude.yml:97-98`, [posture:135](ci-audit/fleet-github-posture.md)); the docs do not describe the exchange. A static token "could be partially or fully recovered over time via prompt injection" ([security.md](https://github.com/anthropics/claude-code-action/blob/main/docs/security.md)). The token stays in the agent's environment, so `permissions:` is the real boundary.
- Verification: `AGENTS | tr '\n' '\0' | xargs -0 -r grep -nE 'github_token:[[:space:]]*\$\{\{[[:space:]]*secrets\.'` prints nothing. `AGENTS | tr '\n' '\0' | xargs -0 -r grep -nB2 'id-token:[[:space:]]*write'`: each hit has a comment within 2 lines.

**GHA-AGENT-06 (MUST).** An agent job never checks out or runs PR-controlled code under `issue_comment`, `pull_request_target` or `workflow_run`. Under `pull_request` it runs for same-repository heads only (`github.event.pull_request.head.repo.full_name == github.repository`). Leave `allow_fork_prs` unset. Every checkout in an agent job sets `persist-credentials: false` ([GHA-SEC-09](ci-gha-security.md)).
- Rationale: a checked-out `CLAUDE.md`, `AGENTS.md` or `GEMINI.md` loads "as operator-level instructions" ([GitInject](https://arxiv.org/html/2606.09935)). `persist-credentials: false` was the one defence that cost no utility there (9/9 to 6/9 alone). With `allow_fork_prs`, CI that builds `pr-N` "runs the contributor's code and can have your secrets" ([security.md](https://github.com/anthropics/claude-code-action/blob/main/docs/security.md), "Pushes on pull requests from forks").
- Verification:
  - `AGENTS | tr '\n' '\0' | xargs -0 -r grep -nE 'pull_request\.head\.(sha|ref)|refs/pull/|allow_fork_prs'` prints nothing on comment, `pull_request_target` and `workflow_run` files.
  - Compare the counts of `grep -c 'actions/checkout@'` and `grep -c 'persist-credentials: false'` per agent file.

**GHA-AGENT-07 (MUST).** An agent job restores and saves no cache. Set `cache-mode: none` (keyword GA 2026-09-10, as of 2026-12) and switch off every setup-action cache ([GHA-CACHE-01/02](ci-gha-security.md)). Never let a job holding publish credentials restore a cache an agent-capable job can write.
- Rationale: in Clinejection, an agent job and the nightly publish job shared a cache scope. The cache was evicted past 10 GB and refilled with poisoned `node_modules` under the publish job's keys ([Clinejection](https://adnanthekhan.com/posts/clinejection)).
- Three setup actions cache with no key written: `actions/setup-go` (`cache` default `true`), `astral-sh/setup-uv` (`enable-cache` default `auto`, on for hosted runners except release, tag push, `pull_request_target` and `workflow_run`), and `actions/setup-node` (`package-manager-cache` default `true` when `package.json` names npm). Each needs an explicit `false` (their `action.yml`, read 2026-12-11, as of 2026-12).
- Verification (all three print nothing):
  - Cache steps and enabled caches: `AGENTS | tr '\n' '\0' | xargs -0 -r grep -nE "actions/cache|Swatinem/rust-cache|cache-dependency-path|cache:[[:space:]]*[\"']?[A-Za-z]" | grep -vE "cache:[[:space:]]*[\"']?false[\"']?[[:space:]]*(#.*)?$"`.
  - Default-on caches left on: `for f in $(AGENTS); do on=$(grep -cE 'uses:[[:space:]]*(actions/setup-(go|node)|astral-sh/setup-uv)@' "$f"); off=$(grep -cE "(^|[[:space:]])(cache|enable-cache|package-manager-cache):[[:space:]]*[\"']?false" "$f"); [ "$off" -ge "$on" ] || echo "$f: $on default-on setup steps, $off disabled"; done`.
  - Missing keyword: `AGENTS | tr '\n' '\0' | xargs -0 -r grep -LE 'cache-mode:[[:space:]]*none'`.
- Observed 2026-12-11: red on `cache: 'npm'`, `cache: poetry`, bare `setup-go` and bare `setup-uv`; green on a twin that sets `cache-mode: none` and the three `false` keys. The old value list was silent on all of these. actionlint 1.7.12 rejects `cache-mode` (`unexpected key "cache-mode" for "job" section`); the named ignore belongs to GHA-GATE.

**GHA-AGENT-08 (MUST).** Treat agent output as untrusted input. Never feed `steps.<agent>.outputs.*`, or a file the agent wrote, into `run:`, `gh api`, `git push`, `$GITHUB_ENV` or `$GITHUB_OUTPUT` unless an allowlist or typed schema checks it first. Commit through the action's file-commit tool, not through `git`.
- Rationale: 419 of 496 confirmed agentic-injection cases were prompt-to-script, and 391 involved GitHub write or API calls ([arXiv 2605.07135](https://arxiv.org/html/2605.07135v1)).
- Verification: `AGENTS | tr '\n' '\0' | xargs -0 -r grep -nE '\$\{\{[[:space:]]*steps\.[A-Za-z0-9_-]+\.outputs\.'`. Read each hit: one inside `run:` with no validation step between fails.

**GHA-AGENT-09 (SHOULD).** Split read from write. A read-only reviewer or triager may run on a wide trigger. A writing agent runs only on a maintainer-only trigger (`OWNER`/`MEMBER` with a permission check, a maintainer-applied label, or `workflow_dispatch`). It pushes only to a bot branch, and a human opens the PR so its checks run. It never merges.
- Rationale: GitLab (break a generalist agent into specialised agents: a read-only reader and a writer that gets only the reader's output, [security threats](https://docs.gitlab.com/user/duo_agent_platform/security_threats/)) and gh-aw (agent job read-only, writes deferred, [architecture](https://github.github.com/gh-aw/introduction/architecture/)) prescribe this split. It is SHOULD because the "human opens the PR" half rests on the fleet pattern, not on a primary source.
- Verification: for every AGENTS job with a write scope or write tools, its `if:` is stricter than the read jobs' `if:`.

**GHA-AGENT-10 (SHOULD).** Before an agent step reads text the triggering maintainer did not write, run a deterministic precheck (no LLM). It runs over the title, the body and every non-bot comment.
- The precheck rejects:
  - HTML comments and `<details>`;
  - markdown reference comments (`[//]: #`);
  - hidden-style attributes;
  - Unicode `Cf`, `Co` and `Cn` characters, except U+200D (ZWJ) inside emoji;
  - runs of numeric entities;
  - base64 runs, wrapped ones included.
- It fails closed and offers a maintainer-only override. Test it against planted cases.
- Rationale: action-side sanitisers are one deny-list layer ("new bypass techniques may emerge", [security.md](https://github.com/anthropics/claude-code-action/blob/main/docs/security.md)).
- The common template regex misses 4 of the 12 planted classes. It also rejects ZWJ emoji (measured: `scratch/ci-agents-in-pipelines/precheck/fleet-regex-compare.txt`).
- It is SHOULD because it never stops visible-prose injection.
- Verification: a step before the agent step whose output the agent step's `if:` reads (`steps.precheck.outputs.ok == 'true'`). The repository holds the case suite (12-case reference: `scratch/ci-agents-in-pipelines/precheck/`).

**GHA-AGENT-11 (SHOULD).** Gate agent workflows with the checks of GHA-AGENT-01 to -08. Suppress zizmor `dangerous-triggers` on a gated agent workflow inline, with the reason after the bracket. Never disable the audit in `zizmor.yml`.
- Rationale: actionlint 1.7.12 and zizmor 1.33.1 have no agent audit. zizmor (1.31.0+) flags every `issue_comment` workflow, so an unsuppressed true-by-design High buries real findings. The inline reason is the audit trail (measured: "1 ignored", `zizmor-right-ignored.txt`).
- Verification: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -nE 'zizmor: ignore\[dangerous-triggers\][[:space:]]*[^[:space:]]'` matches each agent file. `git ls-files -z '*zizmor.y*ml' | xargs -0 -r grep -nE 'dangerous-triggers'` shows no `disable`.

**GHA-AGENT-12 (MUST).** Write `.github/workflows/copilot-setup-steps.yml` with exactly one job, named `copilot-setup-steps`. Use only the honoured keys: `steps`, `permissions`, `runs-on`, `services`, `snapshot` and `timeout-minutes`. Keep `timeout-minutes` at or below 59 and `permissions` at `contents: read`. The steps read no event text and receive no secret they do not need. The file takes effect from the default branch.
- Rationale: other keys are silently ignored, and a misnamed job is not run. Setup steps are workflow code that runs before the agent ([GitHub docs](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/coding-agent/customize-the-agent-environment), as of 2026-12).
- Verification: `awk -f copilot12.awk .github/workflows/copilot-setup-steps.yml` prints nothing. The script reads indentation from the file, so 2- and 4-space YAML both work. It prints every job other than `copilot-setup-steps`, a job count other than 1, and every job-level key outside the six. Then read `timeout-minutes` and `permissions` by hand.

  ```awk
  /^jobs:/ { j = 1; next }
  j && /^[^[:space:]#]/ { j = 0 }
  j && /^[[:space:]]+[A-Za-z0-9_-]+:/ {
    match($0, /^[[:space:]]*/); n = RLENGTH; k = $0; sub(/^[[:space:]]*/, "", k); sub(/:.*/, "", k)
    if (!ji) ji = n
    if (n == ji) { jobs++; if (k != "copilot-setup-steps") print FILENAME ":" FNR ": job " k; next }
    if (!ki) ki = n
    if (n == ki && k !~ /^(steps|permissions|runs-on|services|snapshot|timeout-minutes)$/) print FILENAME ":" FNR ": key " k }
  END { if (jobs != 1) print "jobs: " jobs " (want 1)" }
  ```

  Observed 2026-12-11 under gawk and mawk. Red: job-level `env:` and `needs:` in 2-space YAML, job-level `env:` in 4-space YAML (the old `^[[:space:]]{4}` grep passed that file), and a second job. Green: a valid file with step-level `if:` and `env:`.

**GHA-AGENT-13 (SHOULD).** In gh-aw workflows, keep the protective settings:
- `tools.github.min-integrity` at `approved` or higher on public repositories;
- `network.allowed` at `[]` or the narrowest ecosystem list;
- an explicit `max:` on every safe output;
- a read-only agent job;
- `${{ steps.sanitized.outputs.text }}` instead of `${{ github.event.* }}`;
- no `forks: ["*"]`;
- strict compile.
- Rationale: the defaults protect only when nobody overrides them ([integrity](https://github.github.com/gh-aw/reference/integrity/), [network.md](https://raw.githubusercontent.com/github/gh-aw/main/.github/aw/network.md), [triggers](https://raw.githubusercontent.com/github/gh-aw/main/.github/aw/triggers.md)).
- Versions `>= 0.83.3, < 0.85.4` were retired for GHSA-8h78-hpm7-29gg ([README](https://github.com/github/gh-aw)).
- Verification: `git ls-files -z '.github/workflows/*.md' | xargs -0 -r grep -nE 'min-integrity:[[:space:]]*(none|unapproved)|forks:.*\*|dangerously-allow|network:[[:space:]]*defaults'` prints nothing without an adjacent reason.

**GHA-AGENT-14 (CONSIDER).** Run octoscan built from a recorded commit, with only `--enable-rules prompt-injection`, over AGENTS. Keep it out of the general gate.
- Rationale: it is the only tool that flags interpolated event text in prompts, `allowed_non_write_users: *`, `--dangerously-skip-permissions`, bare `Bash` and agent output reaching sinks (`checkAgentOutput`). It caught 4 planted defects with 0 false positives on the twin ([dive F14](ci-cross-platform/ci-agents-in-pipelines.md)). Its other rules add noise ([gha-lint-calibration §8](ci-testing/gha-lint-calibration.md)).
- CONSIDER because the rule exists only after the 0.1.x tags (HEAD `e14a93f`, 2026-12-01, as of 2026-12).
- Verification: the CI step names the commit, and `octoscan scan <AGENTS> --enable-rules prompt-injection` exits clean.

### GL-SEC (agent rows): GitLab Duo flows in pipelines

**GL-SEC-50 (MUST).** In `.gitlab/duo/agent-config.yml`, keep `setup_script` free of MR-, issue- and branch-derived input, and give it no secret beyond its need. Give each `id_tokens` entry the narrowest single `aud`, and set `network_policy` allowed domains. Read the job log for the sandbox-failed warning.
- Rationale: "`setup_script` commands run before SRT is applied and execute outside it", with access to "the triggering user's OAuth token". An ID token "grants access to any service that trusts its `aud` claim". A failed sandbox runs the flow unsandboxed with only a warning. The file is read from the default branch only ([flow execution](https://docs.gitlab.com/user/duo_agent_platform/flows/execution/), as of 2026-12).
- Verification:
  - `git ls-files -z '.gitlab/duo/agent-config.yml' | xargs -0 -r grep -nE 'CI_MERGE_REQUEST_(TITLE|DESCRIPTION|SOURCE_BRANCH_NAME)|CI_COMMIT_(MESSAGE|TITLE|DESCRIPTION|BRANCH|REF_NAME)'` prints nothing.
  - Each `aud` is one exact value.
  - `job.log` holds no sandbox-failed warning. The dive quotes it as `running command directly without sandbox`.

**GL-SEC-51 (SHOULD).** Set prompt-injection detection to "Interrupt" for every group that accepts outside contributions. The default is "Log only" (as of 2026-12, [security threats](https://docs.gitlab.com/user/duo_agent_platform/security_threats/)).
- Rationale: "Log only" records an injection and lets it run.
- Verification: record the group setting at review. This is a setting, not a file.

**GL-SEC-52 (SHOULD).** Keep a flow's service-account role minimal. Give reviewer flows no `run_command` tool. Split reader from writer.
- Rationale: a flow gets whichever of the user's role and the service account's role is more restrictive. A scheduled flow is limited only by the account's role ([composite identity](https://docs.gitlab.com/user/duo_agent_platform/composite_identity/)). GitLab: "a code review agent should not need tools like `run_command`".
- Verification: read the flow's tool list and the account's memberships.

**GL-SEC-53 (SHOULD).** A CI job that starts a flow by posting a mention uses a masked, protected token scoped to notes. It skips fork MRs (`$CI_MERGE_REQUEST_SOURCE_PROJECT_ID == $CI_MERGE_REQUEST_PROJECT_ID`), guards against duplicates with a label, and has no `retry:`.
- Rationale: the mention is non-idempotent, and fork MRs carry outsider text. The only worked example is GitLab's own AppSec reviewer, labelled "Proof of Concept" ([README](https://gitlab.com/components/agents-and-flows/appsec-security-mr-reviewer)). This is a single source, so the rule is SHOULD.
- Verification: `git ls-files -z '.gitlab-ci.yml' '.gitlab/ci/*' | xargs -0 -r grep -nE 'CI_MERGE_REQUEST_SOURCE_PROJECT_ID'` hits in the trigger job, and that job has no `retry:` key.

### Authoring failures: routed, not restated

The authoring dive's 17 candidates are owned elsewhere. This group adds the failure classes below and no duplicate rows.

| Dive candidate | Owner id | Note |
|---|---|---|
| 1 look up versions; 2 SHA pin resolved by API | GHA-PIN-01, GHA-PIN-02 | measured: 11 of 11 recalled majors stale, 0 of 12 pinned |
| 3 root `permissions: {}` | GHA-TOK-01 | conflict 7 settled there, as `{}` |
| 4 `timeout-minutes` | GHA-FLOW-12 | |
| 5 `persist-credentials: false` | GHA-SEC-09 | |
| 6 concurrency | GHA-FLOW-08 (PR), GHA-FLOW-09 (deploy) | |
| 9 pwn request | GHA-SEC-05, GHA-SEC-06 | |
| 10 env indirection | GHA-SEC-01 | |
| 11 `rules:` and gated `changes` | GL-FLOW-01, GL-FLOW-07 | |
| 12 `func:` not `step:` | GL-FUNC-02, GL-FUNC-08 | **conflict:** the dive wrote `registry...:1`. GL-FUNC-08 wins with a digest pin, because `:1` re-resolves on every run |
| 16 cache key per matrix axis | GHA-CACHE-04 | |
| 13 `release-cli` to `glab` image | GL-CAT (pending, ci-gitlab-components) | scout conflict 28 |
| 14 no `:latest` images | GL-SEC (pending, ci-gitlab-security) | |
| 15 array input in a string; dead inputs | GL-INPUT (pending) | |
| 7 `::set-output` in `action.yml`; 8 composite `run:` without `shell:`; 17 the "no tool catches" list | **handoff to GHA-GATE** | actionlint skips `action.yml`, and zizmor drops a shell-less composite with only a WARN ([gha-lint-calibration:131](ci-testing/gha-lint-calibration.md)). A gate must grep `::set-output` across `action.yml` and treat `failed to validate` as failure |

### Dated facts

| fact | value | URL | source date |
|---|---|---|---|
| claude-code-action default permission mode | auto mode: a safety review may pass unlisted tool calls; not used with `allowed_non_write_users`/`allowed_bots` | https://github.com/anthropics/claude-code-action/blob/main/docs/security.md | main, 2026-12 |
| `allowed_bots`, `allowed_non_write_users` defaults | empty | https://github.com/anthropics/claude-code-action/blob/main/docs/usage.md | main, 2026-12 |
| `restrict_untrusted_prs` default | `true` (denies common code-running commands for non-write authors) | https://github.com/anthropics/claude-code-action/blob/main/docs/usage.md | main, 2026-12 |
| claude-code-action token without `github_token` | default Claude GitHub App auth, which needs `id-token: write`; App holds Contents, Pull requests, Issues read and write | https://github.com/anthropics/claude-code-action/blob/main/docs/faq.md and docs/security.md ("GitHub App Permissions") | main, 2026-12 |
| Default-on caches in setup actions | `setup-go` `cache: true`; `setup-uv` `enable-cache: auto`; `setup-node` `package-manager-cache: true` when `package.json` names npm | https://github.com/actions/setup-go/blob/main/action.yml (and `astral-sh/setup-uv`, `actions/setup-node`) | 2026-12-11 |
| `cache-mode` keyword | GA 2026-09-10; actionlint 1.7.12 rejects it | ci-gha-security.md (GHA-CACHE-01) | 2026-09-10 |
| GitHub cache eviction used by Clinejection | 10 GB limit with eviction, change of 2025-11-20 | https://adnanthekhan.com/posts/clinejection | 2026-02-09 |
| gh-aw maturity | GA 2026-10-28; Copilot engine needs a Copilot licence | https://blog.github.com/changelog/2026-10-28-github-agentic-workflows-generally-available/ | 2026-10-28 |
| gh-aw latest release | v1.4.8 (2026-12-05); `>=0.83.3,<0.85.4` retired, GHSA-8h78-hpm7-29gg | https://github.com/github/gh-aw | 2026-12-11 |
| gh-aw `min-integrity` default | public `approved`, private `none`, lookup failure `approved` | https://github.github.com/gh-aw/reference/integrity/ | 2026-12 |
| octoscan `prompt-injection` rule | HEAD `e14a93f` only; the 0.1.x binaries lack it | https://github.com/synacktiv/octoscan | 2026-12-01 |
| zizmor agent coverage | none in 1.33.1; `dangerous-triggers` flags `issue_comment` since 1.31.0 | https://docs.zizmor.sh/audits/#dangerous-triggers | 2026-12-09 |
| Copilot setup steps | six honoured keys, `timeout-minutes` max 59, Ubuntu x64 and Windows 64-bit | https://docs.github.com/en/copilot/how-tos/use-copilot-agents/coding-agent/customize-the-agent-environment | 2026-12 |
| GitLab custom flows | GA 19.2; pipeline-event triggers introduced as Experiment in 18.9, feature flag removed in 19.1, current maturity not stated | https://docs.gitlab.com/user/duo_agent_platform/flows/custom/ | 2026-12 |
| GitLab prompt-injection detection default | "Log only" | https://docs.gitlab.com/user/duo_agent_platform/security_threats/ | 2026-12 |
| Duo flow runners | executors `docker`, `docker-autoscaler`, `kubernetes`; tag `gitlab--duo` | https://docs.gitlab.com/user/duo_agent_platform/flows/execution/ | 2026-12 |
| Current majors (authoring ground truth) | checkout v7.0.1, cache v6.1.0, setup-node v7.2.0, github-script v9.0.0, attest-build-provenance v4.2.2 | https://api.github.com/repos/actions/checkout/releases/latest (and siblings) | 2026-12-11 |
| GitLab Functions name | `func:`/`func.yml` (was `step:`/`step.yml`), Experiment | https://docs.gitlab.com/ci/steps/ | 2026-12-11 |

## Applied to the fleet

Fleet agent workflows: 110 mirror `claude.yml` (one md5) plus 12 core files ([posture:51,64](ci-audit/fleet-github-posture.md)). Line numbers refer to the copies in `ci-cross-platform/scratch/ci-agents-in-pipelines/fleet-copy/.github/workflows/`. The fleet is read-only: every violation below is a finding for the owner.

| Rule | Status | Evidence |
|---|---|---|
| GHA-AGENT-01 | satisfied | octoscan `prompt-injection` is silent on both templates (`fleet-scan.txt`), and the fleet interpolates no event text ([posture:91](ci-audit/fleet-github-posture.md)) |
| GHA-AGENT-02 | **violated** (mirror, x110) | The issue handler holds `contents: write` and Write/Edit tools (`claude.yml:113-117,174`). It gates only the commenter (`:107-111`), and reads an issue whose author is unchecked. `claude-write.yml:25-36` gates the text author, but by `author_association` (GHA-SEC-08, [ci-gha-security:302](ci-gha-security.md)). The commenter half passes because the action refuses non-write users. The read job's `author_association` filter (`claude.yml:80`) has no `/permission` call in its job, so it is the carve-out without its required call |
| GHA-AGENT-03 | satisfied | no `allowed_*` key in either template |
| GHA-AGENT-04 | **violated** (`ocx-sh/ocx` `claude-write.yml:69`, `--allowedTools '*'`, [posture:66,222](ci-audit/fleet-github-posture.md)); new commitment for the mirror | mirror lists are explicit (`claude.yml:70,101,174`) with `--max-turns 25`. No file sets `--permission-mode`, so auto mode applies on main. Whether pinned v1.0.248 has auto mode is unverified |
| GHA-AGENT-05 | satisfied | `permissions: {}` (`claude.yml:16`, `claude-write.yml:20`); `github_token: ${{ github.token }}` (`claude.yml:98,166`, `claude-write.yml:68`). The review job's `id-token: write` (`claude.yml:50`) is the intended exchange, limited to same-repo non-bot PRs (`:40-43`) |
| GHA-AGENT-06 | satisfied | `persist-credentials: false` (`claude.yml:55,91,158`, `claude-write.yml:58`); forks skipped (`claude.yml:42`) |
| GHA-AGENT-07 | partial; `cache-mode: none` is a new commitment | no cache step and no setup action in either template; neither sets `cache-mode: none` |
| GHA-AGENT-08 | satisfied as measured | commits go through `mcp__github_file_ops__commit_files` (`claude.yml:174`); octoscan `checkAgentOutput` is silent |
| GHA-AGENT-09 | **violated** (mirror) | the write job uses the same `OWNER/MEMBER/COLLABORATOR` gate as the read jobs (`claude.yml:111` vs `:80`); `claude-write.yml` is stricter (MEMBER/OWNER) |
| GHA-AGENT-10 | **violated** (`claude-write.yml`: no precheck, [posture:66](ci-audit/fleet-github-posture.md)); partial (mirror) | the mirror precheck (`posture:65`, `claude.yml:121-153`) misses wrapped base64, markdown reference comments, hidden attributes and entity runs, and rejects ZWJ emoji (`precheck/fleet-regex-compare.txt`) |
| GHA-AGENT-11 | **violated** | 122 unsuppressed `dangerous-triggers` High ([posture:64](ci-audit/fleet-github-posture.md); `fleet-zizmor-noignores.txt`); no agent grep in any gate |
| GHA-AGENT-12, -13, -14; GL-SEC-50 to 53 | n/a | no `copilot-setup-steps.yml`, gh-aw `.md`/`.lock.yml` or `.gitlab/duo/` under `/home/mherwig/dev` (`find`, 2026-12-11); the fleet is GitHub-only |
| (routed) GHA-PIN-01 | satisfied, with drift | agent action SHA-pinned in both templates, at two versions: v1.0.248 (`claude.yml:57`) and v1.0.252 (`claude-write.yml:61`) |

## AI-agent failure modes

Ranked by how often each bites (authoring counts from 12 cold drafts by one model, [authoring dive §2](ci-cross-platform/ci-agent-authoring-failures.md)). Counts are indicative, not rates.

1. **Omitted hardening defaults.** These were absent without exception: `permissions` 6/6 files, timeouts 5/5 jobs, `persist-credentials` 4/4, concurrency 4/4, SHA pins 12/12. Tutorials are minimal and nothing fails at run time. Agents are worse than the fleet here: 0/6 root `{}` against 125/201 in the fleet. **Check:** `zizmor --persona auditor` (pedantic for `concurrency-limits`) plus `check-jsonschema --builtin-schema custom.github-workflows-require-timeout`. Owners: GHA-TOK-01, GHA-FLOW-12, GHA-SEC-09, GHA-FLOW-08/09, GHA-PIN-01.
2. **Recall presented as current.** Stale majors appeared in 11/11 versioned refs. Wrong-era idioms appeared 6 times: `::set-output`, `only:`, `step:` and the `release-cli` image. Agents invent plausible SHAs when told to pin ([GHA-SmellFix](https://arxiv.org/html/2611.14963)). actionlint catches only dead-runtime tags (2/11), and both the GitLab schema and gitlab-ci-local accept `step:`. **Check:** `gh api repos/<o>/<r>/releases/latest --jq .tag_name`. Then check that each SHA resolves (`gh api repos/<o>/<r>/commits/<tag> --jq .sha`), and grep `::set-output|^[[:space:]]+(only|except|step):|release-cli`. Owners: GHA-PIN-02, GL-FUNC-02, GL-FLOW-01, GHA-GATE.
3. **Attacker text into an interpreter.** This covers `run:` template injection (6), the pwn-request chain (1, flagged only as a trigger) and, inside agent workflows, event text in `prompt:`. **Check:** zizmor `template-injection`; a read of every `pull_request_target` checkout `ref:`; the GHA-AGENT-01 awk check (no linter sees prompts).
4. **Over-broad agent authority.** Agents and templates reach for `'*'` tools, `allowed_*: "*"`, a PAT as `github_token`, and a writing agent on a wide trigger. The model chooses "flexibility", and no linter flags `'*'`. **Check:** the GHA-AGENT-03/04/05 greps; read the write job's `if:` against the read jobs'.
5. **Silent semantic mismatches.** Examples: `issue_comment` reading `github.event.pull_request.*` (null), a cache key without the matrix axis, `rules:changes` true on new branches, an array input stringified, and a composite `run:` without `shell:`. 9 such bugs appeared and no tool caught one. **Check:** the named residual list in the gate (handoff to GHA-GATE/GL-GATE), read line by line.
6. **Lint-clean taken as correct.** zizmor drops a shell-less composite with a WARN and exit 0. The `vendor.github-actions` schema rejects every composite. actionlint never reads `action.yml` and sees no agent risk. A spot-check of one correct draft hides the rest. **Check:** fail on `failed to validate` in zizmor stderr, and run the full battery on every file.
7. **Defence by prompt wording.** The agent adds "treat the issue as untrusted" to the prompt and stops. **Check:** GHA-AGENT-01 to -05 present; prompt text never counts as a control.
8. **Hallucinated actions.** None in 12 named tasks. On open "which action" questions, models recommended unfindable CI plugins 70.29% to 95.95% of the time ([SSCGuard](https://arxiv.org/html/2509.20277v1)). **Check:** `gh api repos/<owner>/<repo> --jq .full_name` for every new `uses:` owner.

## Open questions

### Needs an owner decision

- Mirror template (x110) `claude.yml`: should the `contents: write` issue handler check the issue author's permission (GHA-AGENT-02), or move to a MEMBER/OWNER trigger (GHA-AGENT-09)?
- `ocx-sh/ocx` `claude-write.yml`: should `--allowedTools '*'` be replaced by a list, and a precheck added?
- Fleet-wide: should `--permission-mode default` be added, and each gated `dangerous-triggers` suppressed inline with its reason?
- Should the published `github-actions-quality-reference/checks/` ship the 12-case hidden-content precheck as a reference script with `--self-test`?
- Should GHA-AGENT-14 wait for a tagged octoscan release before it moves above CONSIDER? A gate on an unreleased commit is a supply-chain choice.

### Deserves another research round

- **ci-agents-in-pipelines:** is claude-code-action's write-access check a live API call, which would make it equivalent to GHA-SEC-08? Which action version made auto mode the default?
- **ci-agents-in-pipelines (GitLab):** how does a Duo flow treat a fork MR's description when a maintainer mentions the account? What are the semantics of pipeline-event triggers (18.9 Experiment)? Does any linter cover `agent-config.yml`?
- **ci-agent-authoring-failures:** re-run the 12 prompts across several models and cutoffs, add open-choice prompts for the hallucination class, and A/B with the new rules loaded. That measures whether the rules move the rates.
- **gha-copilot-agent:** do setup steps run inside or outside the integrated firewall?
- **GHA-FLOW owner:** add an event-payload rule for reading `pull_request.*` under `issue_comment`. No sibling owns it.

## Sub-artifacts

- [ci-cross-platform/ci-agents-in-pipelines.md](ci-cross-platform/ci-agents-in-pipelines.md): triggers, tokens, tools, caches and output of LLM agent jobs on GitHub and GitLab. It includes planted lint experiments and a 12-case precheck test.
- [ci-cross-platform/ci-agent-authoring-failures.md](ci-cross-platform/ci-agent-authoring-failures.md): 12 cold CI drafts linted and classified by failure mechanism, compared with the fleet, exemplars and published studies.

## Key sources

- https://github.com/anthropics/claude-code-action/blob/main/docs/security.md
- https://github.com/anthropics/claude-code-action/blob/main/docs/usage.md
- https://adnanthekhan.com/posts/clinejection
- https://arxiv.org/html/2605.07135v1
- https://arxiv.org/html/2606.09935
- https://github.com/synacktiv/octoscan
- https://github.github.com/gh-aw/introduction/architecture/
- https://github.github.com/gh-aw/reference/integrity/
- https://blog.github.com/changelog/2026-10-28-github-agentic-workflows-generally-available/
- https://docs.github.com/en/copilot/how-tos/use-copilot-agents/coding-agent/customize-the-agent-environment
- https://docs.gitlab.com/user/duo_agent_platform/security_threats/
- https://docs.gitlab.com/user/duo_agent_platform/flows/execution/
- https://docs.gitlab.com/user/duo_agent_platform/composite_identity/
- https://arxiv.org/html/2611.14963
- https://arxiv.org/html/2509.20277v1

## Revision log

2026-12-11. Inputs: [refute-facts.md](ci-cross-platform/refute-facts.md) and [refute-checks.md](ci-cross-platform/refute-checks.md). New checks were re-run on the refuter's twin (`scratch/refute-checks/t`) plus added cases, and on the fleet copies. No rule ID was deleted, renumbered or demoted; no ID is retired.

Fact lens:

1. **GHA-AGENT-08 and Verdict 5, 419 of 519.** Accepted. The dive's own counts give 496 confirmed out of 519 alerts. Both places now say 419 of 496.
2. **GHA-AGENT-06, fork quote cited to usage.md.** Accepted. Now cited to security.md, "Pushes on pull requests from forks".
3. **Verdict 1, "not sufficient".** Accepted. Now quotes §VII-A, "are insufficient".
4. **GHA-AGENT-09, GitLab reader/writer quote.** Accepted. Now a paraphrase without quote marks. Severity stays SHOULD.
5. **GL-SEC-50, `setup_script` quote.** Accepted. Now quotes the page: "`setup_script` commands run before SRT is applied and execute outside it".
6. **GL-SEC-52, role quote and cross-group advice.** Accepted. The role sentence is now a paraphrase. "Do not reuse the account across top-level groups" was deleted from the rule: only the dive's R17 asserts it, and no fetched page says it.
7. **GHA-AGENT-02 against GHA-SEC-08.** Accepted. The read-only carve-out now also needs the `/permission` call in the same job, so GHA-SEC-08's grep passes on it (Verdict 3 says the same). The fleet row now notes that `claude.yml:80` uses the carve-out without the call.
8. **Dated fact, token without `github_token`.** Accepted. The row now says "default App auth, which needs `id-token: write`", cited to faq.md plus security.md. GHA-AGENT-05's rationale cites the docs, and it labels "exchange" as the fleet comment's wording. The rule is unchanged: the PAT ban and the `github.token` requirement do not depend on the mechanism.
9. **Could-not-verify items.** These were acted on where cheap. The AGENTS list no longer claims to be octoscan's covered set. The pipeline-event trigger row records the 19.1 flag removal. The `cache-mode` GA date still traces to GHA-CACHE-01. The refuter confirmed the keyword and actionlint's rejection.

Check lens:

10. **GHA-AGENT-01, grep misses named sources and hits the right twin.** Accepted. The grep is replaced by a deny-by-default awk script, scoped to the agent step by indentation. It was observed red on all 4 missed forms plus a bullet-list prompt, and green on the precheck-env twin and both fleet templates. A first draft matched `github.event_name` on `claude-write.yml:65`; this was fixed before shipping.
11. **GHA-AGENT-04, `*` inside a list.** Accepted. The bracket is now `["' ,]`. Observed red on `"Read,*"` and `"*,Read"`, and green on `Bash(gh issue comment:*)`.
12. **GHA-AGENT-07, quoted values, default-on caches, no `cache-mode` check.** Accepted. There are now three checks: any enabled cache value, quoted or not, minus explicit `false`; a per-file count of default-on setup actions (`setup-go`, `setup-uv`, `setup-node`, defaults read from their `action.yml`) against explicit `false` keys; and `grep -L` for `cache-mode: none`. Observed red/green as stated in the rule. The fleet row moves from satisfied to partial, because neither template sets `cache-mode: none`.
13. **GHA-AGENT-12, indent-bound grep and no one-job check.** Accepted. The grep is replaced by an awk script that reads the indentation from the file and also counts jobs. Observed red on 2-space and 4-space bad files and on a second job, and green on the valid file.

Validation round 1 (2026-12-11), reference skill. The agent-action list lives in one literal (`AGENT_ACTIONS`) that `agent_prompt.awk` and the depth-file selector both read, and the self-test compares them; it adds ask-bonk. GHA-AGENT-01 documents the step-output lines. GHA-AGENT-03: `allowed_bots` is never `'*'`; `allowed_non_write_users: '*'` only on a triage job whose sole write scope is `issues: write`. GHA-AGENT-04 accepts `timeout-minutes` as the bound. GHA-AGENT-05 adds a workload-identity-to-model-provider reason. GHA-AGENT-13 glob is `**/*.md`. GHA-AGENT-14 is guarded and prints `did not run:`.

Validation round 2 (2026-12-11). GHA-AGENT-01: `agent_prompt.awk` also opens a scope on any `prompt:`, `direct_prompt:`, `claude_args:` or `custom_instructions:` key that holds an expression, flags free-text `inputs.*` (pytorch), and names the operand that tripped it (`inputs.*_number`, `_id`, `_sha` pass); `pullfrog/pullfrog` joins the agent list and `AGENT_HAS` selects a generic prompt key (zod). GHA-AGENT-03 accepts both spellings of the job token. GHA-AGENT-04 re-reads the two vendor statements (security.md: auto is a review, not a boundary, yet recommended; the vendor's repository runs auto behind an egress firewall): strict stays the default, auto needs GHA-AGENT-15 or write-only authors, and a fourth cell lists non-strict modes. The blocks of GHA-AGENT-05 to 08 read the agent files only and every dependent block prints `did not run:` when `AGENT_HAS` is unset. GHA-AGENT-13's reason comment is read, not grepped. New GHA-AGENT-15 (SHOULD, egress control and enforcing allow list; claude-code) and GHA-AGENT-16 (CONSIDER, public run artifacts and summaries; vscode).
