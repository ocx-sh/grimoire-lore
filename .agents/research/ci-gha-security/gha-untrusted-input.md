---
title: "GitHub Actions untrusted input: attacker-controlled contexts and every sink they reach"
topic: gha-untrusted-input
agent: gha-untrusted-input (ci-gha-security, wave 1)
model: sonnet
date_researched: 2026-12-11
sources_count: 19
scope: |
  Covers which Actions expression contexts carry attacker text (classified by who controls them), the eight sink families where an expansion
  executes or reinterprets, the fix per sink, the secrets/actor-in-run severity question (scout conflict 16), bot-actor checks, and LLM prompts.
  Local experiment: 30 planted workflow/action files, actionlint 1.7.12, zizmor 1.33.1 (regular + pedantic), act 0.2.99 in host mode.
  Not covered: shell quoting inside run: (SH-CI-07/08/23/24 in skills/shell-quality-reference/ci.md), trigger choice (pull_request_target), pinning.
---

# GitHub Actions untrusted input

## Table of contents
1. Summary
2. Findings (F1 trust classes, F2 the expansion model, F3 per-sink wrong/right, F4 tool matrix, F5 act demonstrations, F6 conflict 16, F7 bot actors, F8 LLM prompts, F9 fleet evidence)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- `${{ }}` is substituted into the text of the script/YAML value BEFORE the shell or JS engine parses it; quoting around it is irrelevant. Data must travel by `env:` and be read with the interpreter's own variable syntax.
- Four trust classes decide what a rule may print: attacker (event text, `head_ref`, branch names, `client_payload`), collaborator (`workflow_dispatch` `inputs.*`), workflow-derived (`needs.*.outputs`, `steps.*.outputs`, `matrix.*`, `env.*`), platform (`github.sha`, `runner.*`, `github.run_id`).
- Workflow-derived is NOT trusted: it inherits the class of whatever wrote it. A job output built from a PR title is attacker text two jobs later (experiment 09: injection executed in the downstream job).
- `env:` indirection fixes `run:`, `github-script` `script:`, composite `run:` and downstream `run:`. It does NOT fix `$GITHUB_OUTPUT`/`$GITHUB_ENV` newline injection (experiment 19: `admin=false` overridden to `admin=true` through an env-indirected title).
- Third-party action inputs that the action itself templates/evals (gajira-comment, github-script `script`, yq `cmd`) are sinks that no `run:` rule covers; zizmor knows 14 by hardcoded list only.
- `github.actor`/`secrets.*` in `run:` are NOT the same class: zizmor 1.33.1 rates `actor` High/Regular and `secrets.GITHUB_TOKEN` Low/Pedantic-only (measured). Rule: MUST for the attacker class, SHOULD for these two.
- `github.actor == 'x[bot]'` is spoofable (last actor on the triggering context); replace with `github.event.pull_request.user.login` on `pull_request`, or `dependabot/fetch-metadata`, and never gate privilege on it under `pull_request_target`.
- LLM prompt text is a sink with no escape syntax: never splice event text into `prompt:`; pass identifiers, let the agent fetch with a read-only tool, give no write token to a prompt that saw outside text.
- actionlint 1.7.12 flags only direct `github.event.*`/`head_ref` use in `run:`/`script:`; it misses `needs.*.outputs`, `matrix`, `inputs`, `env`, actions inputs, composite actions and prompts. zizmor `template-injection` covers more but misses third-party inputs outside its 14-entry list and all LLM prompts.
- `github-env` fires on the TRIGGER (pull_request_target, workflow_run), not on the value: a literal `>> $GITHUB_PATH` is flagged (measured), a `$GITHUB_OUTPUT` write never is.
- Branch names are attacker text: `zzz";echo${IFS}"hello";#` is a valid ref (Security Lab). Ultralytics (Dec 2024) was a branch-name injection through a composite action under `pull_request_target`.
- `${{ env.X }}` inside `run:` is still an expansion (zizmor fixture 15 flagged); use `$X` / `${env:X}` / `%X%`.
- Dynamic matrix from `fromJSON` re-expands every cell string at each use; treat `matrix.*` from a non-literal matrix as workflow-derived and route it through `env:`.
- Verification split: lint covers about half the sinks; the rest (GITHUB_OUTPUT newline, action input templating, prompts, downstream outputs) need a named reading heuristic.

## Findings

### F1. Classifying contexts by who controls them (as of 2026-12)

GitHub says: "Certain contexts should be treated as untrusted input, as an attacker could insert their own malicious content" ([contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)), and that such contexts "typically end with `body`, `default_branch`, `email`, `head_ref`, `label`, `message`, `name`, `page_name`, `ref`, and `title`" ([script-injections concept](https://docs.github.com/en/actions/concepts/security/script-injections)). The Security Lab list (2021-08-04, still the canonical enumeration) is ([source](https://securitylab.github.com/resources/github-actions-untrusted-input/)):

`github.event.issue.title`, `.issue.body`, `.pull_request.title`, `.pull_request.body`, `.comment.body`, `.review.body`, `.pages.*.page_name`, `.commits.*.message`, `.head_commit.message`, `.head_commit.author.email`, `.head_commit.author.name`, `.commits.*.author.email`, `.commits.*.author.name`, `.pull_request.head.ref`, `.pull_request.head.label`, `.pull_request.head.repo.default_branch`, `github.head_ref`.

It also states branch names cannot contain spaces or colons "but command injection is still possible" (`zzz";echo${IFS}"hello";#`), and that emails such as `` `echo${IFS}hello`@domain.com `` are valid.

The list is incomplete by design. zizmor's generated table `crates/zizmor/data/context-capabilities.csv` (4,608 rows at commit `fb30559`, 2026-12-09) classifies 2,910 `github.event.*` paths `arbitrary`, 195 `structured`, 1,503 `fixed` ([zizmor source](https://github.com/zizmorcore/zizmor/blob/main/crates/zizmor/data/context-capabilities.csv)). Notable rows measured by `grep`: `github.event.pull_request.head.ref`, `.base.ref`, `.head.label`, `.head.repo.full_name`, `.title`, `.user.login`, `github.event.sender.login`, `github.event.release.tag_name`, `github.event.client_payload(.*)`, `github.event.inputs(.*)`, `github.event.head_commit.message` are all `arbitrary`; `github.sha`, `github.run_id`, `github.repository`, `github.event_name`, `github.triggering_actor`, `runner.os`, `runner.temp`, `github.event.issue.number`, `github.event.pull_request.number`, `github.event.pull_request.head.sha`, `github.event.comment.author_association` are `fixed`. `github.head_ref`, `github.ref`, `github.ref_name`, `github.actor` are NOT in the table and fall to a catch-all (below).

Decision table (the list a rule may print):

| Class | Contexts | Safe inline in `run:`/`script:`? | Why |
|---|---|---|---|
| attacker | every `github.event.*` text field above; `github.head_ref`; `github.ref`/`github.ref_name` on `pull_request*`/tag triggers; `github.event.pull_request.head.ref`, `.label`; `github.event.client_payload.*`; `github.event.release.name/body/tag_name`; commit/author `name`/`email`/`message`; `github.event.workflow_run.head_branch/head_commit.message/display_title`; artifact contents; issue/PR/comment/review text and titles | NO | any user can set; branch/email charsets still permit `"`, `$(`, backtick, `;`, `${IFS}` |
| collaborator | `inputs.*` / `github.event.inputs.*` of `workflow_dispatch` and `workflow_call` | NO (SHOULD-fix): zizmor rates `inputs.*` of unknown type High/Regular (fixture 16: `error`) | writer needs write access, but a reusable workflow's caller may pass attacker text, and string inputs have no charset guarantee |
| workflow-derived | `needs.*.outputs.*`, `steps.*.outputs.*`, `matrix.*` (non-literal), `env.*`, `vars.*` | NO unless the producer is proven literal/validated; `needs.*.result`, `steps.*.outcome|conclusion` are safe enums | inherits the producer's class (experiment 09, 10) |
| platform | `github.sha`, `github.run_id`, `github.run_number`, `github.repository`, `github.repository_owner`, `github.event_name`, `github.workspace`, `github.action_path`, `runner.os|arch|temp`, numeric `*.number` | yes, but SHOULD still go through `env:` for uniformity | zizmor marks `fixed`, no finding |
| masked/operator | `secrets.*`, `github.token` | SHOULD NOT, not a security MUST (F6) | value is operator-set; zizmor `continue`s on `secrets` in the heuristic tail |

### F2. The expansion model

GitHub: "the value of the `${{ github.event.pull_request.title }}` expression is stored in memory" when passed via `env:`, versus inline where "those strings might be interpreted as code which is then executed on the runner" ([secure-use](https://docs.github.com/en/actions/reference/security/secure-use), [script-injections](https://docs.github.com/en/actions/concepts/security/script-injections)). The GitHub Security Lab best practice: set the untrusted value "to an intermediate environment variable" and double-quote the shell variable ([source](https://securitylab.github.com/resources/github-actions-untrusted-input/)). GitHub's second option, "create a JavaScript action that processes the context value as an argument", is not vulnerable "since the context value is not used to generate a shell script" ([secure-use](https://docs.github.com/en/actions/reference/security/secure-use)).

GitHub's own caveat on CodeQL-style mitigations: env/quoting "won't make the input trusted, but it will help to protect you from some of the ways attackers could" ([blog 2025-07-16](https://blog.github.com/security/vulnerability-research/how-to-catch-github-actions-workflow-injections-before-attackers-do/)). The input is still data that can steer logic (see GITHUB_OUTPUT, prompts).

zizmor remediation text: move the expansion into an environment variable, "Do not" use `${{ env.VARNAME }}` (still a template expansion) but the shell's own syntax: `${VARNAME}` in bash, `${env:VARNAME}` in PowerShell; `shell: bash` avoids per-runner handling ([template-injection](https://docs.zizmor.sh/audits/#template-injection)). Measured: fixture `15-env-expr-bad` (`run: echo "${{ env.TITLE }}"` where `env.TITLE` is an event field) is flagged `help`, confidence High.

### F3. Per-sink wrong and right

Fixtures: `.agents/research/ci-gha-security/scratch/gha-untrusted-input/fx/.github/workflows/NN-*-{bad,good}.yml` and `fx/actions/05-*/action.yml`.

**S1 `run:` bash.** (01)
```yaml
# wrong
- run: echo "title is ${{ github.event.issue.title }}"
# right
- env:
    TITLE: ${{ github.event.issue.title }}
  run: echo "title is $TITLE"
```
**S1b pwsh / cmd.** (02, 03) Same shape; read with `$env:TITLE` (pwsh) and `%TITLE%` (cmd).
```yaml
- shell: pwsh
  env: { TITLE: "${{ github.event.issue.title }}" }
  run: Write-Output "title is $env:TITLE"
- shell: cmd          # zizmor misfeature: cmd is not a safe shell to quote in; prefer pwsh
  env: { TITLE: "${{ github.event.issue.title }}" }
  run: echo title is %TITLE%
```
`%TITLE%` is re-parsed by cmd.exe on the way out (`&`, `|`, `^` in a later `call`), so env indirection narrows but does not close cmd; zizmor reports `misfeature` on cmd even on the good twin (measured: `03-run-cmd-good` regular = 1 `misfeature`). Rule: no `shell: cmd` for steps that touch attacker text.

**S2 `actions/github-script` `script:`.** (04) The README: "It's highly recommended to _not_ evaluate expressions directly in the `script`"; pass via `env` and read `process.env` ([github-script README](https://github.com/actions/github-script), v9 is current, Node 24 runtime).
```yaml
# wrong
with: { script: 'console.log("title: ${{ github.event.issue.title }}")' }
# right
env: { TITLE: "${{ github.event.issue.title }}" }
with: { script: 'console.log("title: " + process.env.TITLE)' }
```
GHSL-2025-091 is a real code injection via `issue_comment` into github-script (index page read only through search results: UNVERIFIED primary).

**S3 composite-action `run:` reading `inputs.*`.** (05) The Ultralytics case: the composite action `ultralytics/actions` ran `git pull origin <${{ github.head_ref || github.ref }}>` and the attacker branch name executed; the post says it is "a classic GitHub Actions template injection" and zizmor then could not audit composite actions ([yossarian 2024-12-06](https://blog.yossarian.net/2024/12/06/zizmor-ultralytics-injection)). As of zizmor 1.33.1 composite `action.yml` IS audited (fixture 05-bad: `error[template-injection]`).
```yaml
# wrong (action.yml)
runs: { using: composite, steps: [ { shell: bash, run: 'echo "title ${{ inputs.title }}"' } ] }
# right
- shell: bash
  env: { TITLE: "${{ inputs.title }}" }
  run: echo "title $TITLE"
```
The composite author cannot know the caller passes attacker text, so every `inputs.*` in a composite `run:` is treated as attacker class. actionlint does NOT lint `action.yml` (`syntax-check: "jobs" section is missing in workflow`, measured).

**S4 third-party action input the action templates itself.** (06) GHSL-2020-173: gajira-comment's `comment` input supports undocumented `{{ }}` templating evaluated as JavaScript via lodash, so `comment: ${{ github.event.comment.body }}` gives "double template evaluation if the user input contains `{{}}` itself", "arbitrary code execution in the context of a GitHub runner"; tested 2.0.1, "fixed in v2.0.2", published 2020-12-03 ([advisory](https://securitylab.github.com/advisories/GHSL-2020-173-gajira-comment-action)). `env:` cannot help: the action reads inputs, not env. Right form: never pass attacker text to an input that is an interpreter, template, command or message body; pass identifiers (`github.event.comment.id`) and let the action fetch, or sanitise in a prior step to a validated literal. zizmor's fixed list of such inputs (`crates/zizmor/data/codeql-injection-sinks.json`, 14 actions): `8398a7/action-slack custom_payload`, `actions/github-script script`, `appleboy/ssh-action script`, `azure/cli inlineScript`, `azure/powershell inlineScript`, `devorbitus/yq-action-output cmd`, `gautamkrishnar/blog-post-workflow item_exec`, `imjohnbo/issue-bot body ...`, `lucasbento/auto-close-issues issue-close-message`, `mikefarah/yq cmd`, `roots/issue-closer-action *-close-message`, `sergeysova/jq-action cmd`, `skitionek/notify-microsoft-teams overwrite`, `tibdex/backport *_template`. gajira is not in it (measured: fixture 06-bad reports only `unpinned-uses`).

**S5 `$GITHUB_ENV` / `$GITHUB_PATH` / `$GITHUB_OUTPUT`.** (07, 08, 17, 18, 19) Workflow commands doc: "Make sure the delimiter you're using won't occur on a line of its own within the value." and "If the value is completely arbitrary then you shouldn't use this format. Write the value to a file instead." `NODE_OPTIONS` cannot be set via `GITHUB_ENV` ([workflow commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands)). zizmor `github-env`: "Detects dangerous writes to the `GITHUB_ENV` and `GITHUB_PATH` environment variables" under dangerous triggers (`LD_PRELOAD`, PATH shadowing of `ssh`); `GITHUB_OUTPUT` is the recommended alternative and is NOT audited ([github-env](https://docs.zizmor.sh/audits/#github-env)).
```yaml
# wrong (expression inside the redirect: injection AND newline)
- run: echo "BRANCH=${{ github.head_ref }}" >> "$GITHUB_ENV"
# wrong even with env: indirection (a newline in the value adds a second KEY=VAL)
- env: { TITLE: "${{ github.event.issue.title }}" }
  run: echo "title=$TITLE" >> "$GITHUB_OUTPUT"
# right: validate to a literal charset first, or keep arbitrary text out of the files
- env: { HEAD_REF: "${{ github.head_ref }}" }
  run: |
    case "$HEAD_REF" in (*[!A-Za-z0-9._/-]*) echo "bad ref" >&2; exit 1;; esac
    echo "BRANCH=$HEAD_REF" >> "$GITHUB_ENV"
# right for arbitrary text: file, or random delimiter
- env: { BODY: "${{ github.event.pull_request.body }}" }
  run: printf '%s' "$BODY" > "$RUNNER_TEMP/notes.txt"
```
Measured: `17-github-env-prt-bad` (pull_request_target, `echo "NOTES=$BODY" >> $GITHUB_ENV`) = `error[github-env]`; the file-based good twin is clean of `github-env`. `18-path-prt-bad` (a LITERAL path appended to `GITHUB_PATH` under `workflow_run`) is also flagged: `github-env` is trigger-based, not value-based, so its High finding is a hint to read, not proof. Under `pull_request`/`push` the audit stays quiet while the newline injection (experiment 19) still works.

**S6 job `outputs:` re-interpolated downstream.** (09) Right: producer validates/limits; consumer takes the output through `env:`.
```yaml
# wrong
- run: echo "got ${{ needs.a.outputs.t }}"
# right
- env: { T: "${{ needs.a.outputs.t }}" }
  run: echo "got $T"
```
Measured: zizmor flags the wrong form at `info`, confidence Low (visible in regular persona because `needs.*` falls to the `else` branch); actionlint is silent. act showed the payload executing (F5).

**S7 dynamic `matrix` from `fromJSON`.** (10) `matrix.*` where the matrix is not literal: zizmor Medium/Medium (`warning[template-injection]`, measured). Right: `env: V: ${{ matrix.v }}`; also validate each cell in the producer.

**S8 LLM prompt.** (11) See F8; no tool reports it.

### F4. Tool matrix (all measured; commands and outputs under `scratch/gha-untrusted-input/out/`)

Commands: `actionlint <file>`; `zizmor --offline --no-progress --persona {regular,pedantic} --format plain <file>`. Ids below omit noise (`anonymous-definition`, `concurrency-limits`, `unpinned-uses`, `undocumented-permissions`). zizmor plain severities: error=High, warning=Medium, help=Low, info=Informational.

| # | sink (bad twin) | actionlint 1.7.12 | zizmor regular | zizmor pedantic delta | good twin clean? | needs reading rule? |
|---|---|---|---|---|---|---|
| 01 | run bash, event title | `[expression]` flagged | `template-injection` | same | yes (both) | no |
| 02 | run pwsh | `[expression]` | `template-injection` | same | yes | no |
| 03 | run cmd | `[expression]` | `template-injection` + `misfeature` | same | `misfeature` remains (cmd) | no |
| 04 | github-script script | `[expression]` | `template-injection` | same | yes | no |
| 05 | composite run `inputs.*` | cannot lint action.yml | `template-injection` (error) | same | yes | no |
| 06 | gajira-comment `comment:` | silent | silent | silent | n/a | YES |
| 07 | `echo ... ${{head_ref}} >> $GITHUB_ENV` | `[expression]` | `template-injection` (the run) | same | yes | partly (newline in good twin is handled by validation, not lint) |
| 08 | `$GITHUB_OUTPUT` with event title | `[expression]` | `template-injection` | same | yes, but the env-indirected form is also injectable (19) | YES |
| 09 | `needs.a.outputs.t` in run | silent | `template-injection` info/Low confidence | same | yes | partly |
| 10 | `fromJSON` matrix cell in run | silent | `template-injection` warning/Medium | same | yes | partly |
| 11 | LLM `prompt:` with event text | silent | silent | silent (only `undocumented-permissions`) | n/a | YES |
| 12 | `github.actor == 'dependabot[bot]'` | silent | `bot-conditions` error | same | yes | no |
| 13 | `secrets.GITHUB_TOKEN` + `github.actor` in run | silent | one finding: actor, High | + secrets: Low (`help`) | yes | no |
| 14 | `github.head_ref || github.ref` in run | `[expression]` | 2x `template-injection` (error) | same | yes | no |
| 15 | `${{ env.TITLE }}` in run | silent | `template-injection` help (Low) | same | n/a | no |
| 16 | `inputs.name` of workflow_dispatch | silent | `template-injection` error (High) | same | n/a | no |
| 17 | `>> $GITHUB_ENV` under pull_request_target | silent | `github-env` + `dangerous-triggers` | same | good twin only `dangerous-triggers` | no |
| 18 | literal `>> $GITHUB_PATH` under workflow_run | silent | `github-env` + `dangerous-triggers` | same | n/a | no (false-positive-prone) |
| 19 | env-indirected `echo "t=$T" >> $GITHUB_OUTPUT` with newline | silent | silent | silent | n/a | YES |

Reading: actionlint catches direct `github.event.*`/`head_ref` text only (its message: `"github.event.issue.title" is potentially untrusted. avoid using it directly in inline scripts. instead, pass it through an environment variable`); it never touches `needs`, `matrix`, `inputs`, `env`, `action.yml`, third-party inputs, prompts. Only a reading rule catches 06, 08-env, 11, 19 (and whether a `needs.*.outputs` producer is literal).

### F5. Execution under act (act 0.2.99, host mode `-P ubuntu-24.04=-self-hosted --pull=false`)

Hostile issue title `x"; echo INJECTED > <scratch>/out/PWNED.marker; "` (`scratch/.../hostile-issue.json`):
```
$ act issues -e hostile-issue.json -W fx/.github/workflows/01-run-bash-bad.yml ...
01-run-bash-bad exit=0 marker=INJECTED       # file created: the title ran as shell
01-run-bash-good exit=0 marker=none          # env: indirection, title stayed data
$ act ... 09-job-output-bad.yml
[09-job-output-bad/b] Run Main echo "got x"; echo INJECTED > .../PWNED.marker; echo ""
09 marker=INJECTED                            # job output re-interpolated in job b executed
```
Title `hi\nadmin=true` through env-indirected `echo "title=$TITLE" >> $GITHUB_OUTPUT` (fixture 19):
```
::set-output:: admin=true
::set-output:: title=hi
Run Main echo "admin resolved to $ADMIN"
| admin resolved to true                      # earlier admin=false overridden
```
This is act's emulation of the file-command parser; the GitHub-hosted runner's parser handling of a second `KEY=VAL` line is documented only through the multiline-delimiter warning above (UNVERIFIED on a real runner).

### F6. Scout conflict 16: `secrets.*` and `github.actor` in `run:`

Side A (scout: zizmor High on both, 56 core / 900 contrib findings); side B (posture audit: hygiene). Evidence:
- zizmor audit page: pedantic/auditor "will flag all template expansions in code contexts", expansions are "code smells", because "selectively permitting them is more error-prone than forbidding them outright" ([docs](https://docs.zizmor.sh/audits/#template-injection), paraphrased from fetch).
- zizmor source `template_injection.rs` at `fb30559` (2026-12-09): `if context.child_of("secrets") { // While not ideal, secret expansion is typically not exploitable. continue; }`; for `github.*` not in the capability table: "TODO: Filter these more finely; not everything in the event context is actually attacker-controllable." then `Severity::High, Confidence::High, Persona::default()`. So `github.actor` is High only because it falls to the catch-all, and `github.triggering_actor` is `fixed` (no finding).
- Measured with 1.33.1: fixture 13 — `github.actor` = `error` High/Regular; `secrets.GITHUB_TOKEN` = `help` Low/Pedantic only (JSON: `{'severity': 'Low', 'persona': 'Pedantic'}` vs `{'severity': 'High', 'persona': 'Regular'}`).
So the scout's "High on secrets" is wrong for current zizmor; the High on actor is a heuristic artifact. The posture audit's reading is right on exploitability: logins are `[A-Za-z0-9-]` plus `[bot]` and `_` suffixes on Enterprise Managed Users (EMU shortcodes, UNVERIFIED here), so not injectable in practice; the secret is masked but IS written into the generated script file and can break quoting if it contains `"` or `$` (correctness, not injection).

Decision: any `${{ }}` of a non-allowlisted context in `run:` is a MUST violation (attacker, collaborator, workflow-derived classes). `secrets.*` and `github.actor` in `run:` are SHOULD (fix with `env:`; real reason: the allowlist rule becomes one grep instead of a special-case list, and a leaked or oddly-formed secret never reaches script text). A project that wants zero exceptions may promote them. Do not demand a baseline tolerance of 956 findings; use `env:` for new code.

### F7. Bot-actor conditions

zizmor `bot-conditions` (introduced v1.2.0, safe auto-fix): "Detects potentially spoofable bot conditions"; `github.actor` is "the last actor to act on the triggering context", so an attacker can craft a PR whose HEAD commit passes while history carries attacker code; use `github.event.pull_request.user.login` instead, and `pull_request` not `pull_request_target` ([docs](https://docs.zizmor.sh/audits/#bot-conditions)). Source (`bot_conditions.rs`): spoofable name contexts are `github.actor` and `github.triggering_actor`; `github.actor_id` compared to known bot ids (29110, 49699333, 27856297 dependabot*, 29139614 renovate) is ALSO flagged, so "plus `actor_id`" is not a fix per zizmor ([source](https://github.com/zizmorcore/zizmor/blob/main/crates/zizmor/src/audit/bot_conditions.rs)). GitHub's Dependabot docs gate on `github.event.pull_request.user.login == 'dependabot[bot]' && github.repository == 'owner/my_repo'` ([Dependabot automation](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/automating-dependabot-with-github-actions)); `dependabot/fetch-metadata` outputs are populated only if the PR "was opened by Dependabot" and "contains only Dependabot-created commits", which is the check `actor` alone lacks, and it warns "do not make such secrets available to steps that run code from the pull request" ([README](https://github.com/dependabot/fetch-metadata)). Measured: `12-actor-bot-bad` = `error[bot-conditions]`; the `user.login` + head-repo-equals-base twin is clean.

Right (privilege-bearing step on `pull_request`, no secrets from PR code):
```yaml
if: github.event.pull_request.user.login == 'dependabot[bot]' && github.event.pull_request.head.repo.full_name == github.repository
steps:
  - id: meta
    uses: dependabot/fetch-metadata@<sha>   # verifies commits, not just the label
```

### F8. LLM prompts

The prompt is a sink with no escaping. Aikido "PromptPwnd" (2025-12-04): attack pattern "Untrusted user input -> injected into prompts -> AI agent executes privileged tools -> secrets leaked or workflows manipulated"; vulnerable shape `prompt: Title: "${{ github.event.issue.title }}"`; mitigations: restrict the agent's toolset, avoid injecting untrusted input into prompts, treat AI output as untrusted code, restrict blast radius of tokens ([Aikido](https://www.aikido.dev/blog/promptpwnd-github-actions-ai-agents)). Anthropic's `claude-code-action` docs: runs require write access; `allowed_non_write_users` is "RISKY" and only for "extremely limited permissions"; hidden HTML comments/invisible characters are sanitised but "new bypass techniques may emerge"; text from an outside contributor "could try to get Claude to edit a file and then run it" ([docs](https://github.com/anthropics/claude-code-action/blob/main/docs/security.md)). zizmor 1.33.1 has no audit for prompts (42 audits listed, none about AI) — measured fixture 11 silent.

Rule: an agent step that can write (`contents: write`, shell, `--allowedTools '*'`) must not see outside text in `prompt:`. Pass `${{ github.event.issue.number }}` (fixed) and let the agent read it with a read-only tool (`gh issue view`), then the output goes to a separate low-privilege job that applies it. Residual risk remains (the agent still reads attacker text); the control is least privilege, not escaping. Fleet note: `ocx-sh/ocx/.github/workflows/claude-write.yml` gates on `MEMBER|OWNER` with `contents: write` and `--allowedTools '*'` (posture audit line 66), whose own residual is an owner quoting third-party text.

### F9. Fleet evidence (read-only)

From `.agents/research/ci-audit/fleet-github-posture.md:78-93`: zero event fields, zero `head_ref`, zero `client_payload` expanded in `run:` across core and mirror; 249 core / 4,425 mirror `matrix.*` expansions; 55/900 `secrets.*` and 55/900 `github.actor`; residual real surface is `matrix.version.version` / `needs.discover.outputs.versions` carrying upstream release tag strings into `run:` of all 150 `mirror-*.yml`, with no sanitiser found (UNVERIFIED whether the version type rejects metacharacters; this research did not re-read the generator). That is exactly sinks S6/S7 above, and the one class no fleet rule prevents today.

## Normative guidance candidates

1. **MUST NOT expand an attacker-class context (F1 table) inside `run:`, `github-script` `script:`, or any `shell:` script text. Pass it via `env:` and read it with `$VAR` / `${env:VAR}` / `process.env.VAR`.** Rationale: expansion happens before the shell parses (act: marker file created). Verify: `actionlint` (`[expression]`) and `zizmor --persona regular` (`template-injection`); grep fallback `git ls-files -z '.github/*' | xargs -0 -r grep -nE '\$\{\{[^}]*(github\.event\.(issue|pull_request|comment|review|head_commit|commits|pages|client_payload|release)|head_ref|github\.ref_name|head\.ref)'` then read each hit's surrounding key: only `env:`/`with:` of non-interpreter inputs are acceptable.
2. **MUST treat `needs.*.outputs`, `steps.*.outputs`, non-literal `matrix.*`, and `inputs.*` as the class of their producer; expand them in `run:` only after the producer is proven literal/validated, otherwise through `env:`.** Rationale: experiments 09/10; fleet mirror workflows. Verify: `zizmor --persona regular` flags `needs`/`matrix`/`inputs` at Low-Medium confidence; reading heuristic: trace each `outputs:` entry to its writer.
3. **MUST NOT use `${{ env.X }}` in `run:`; use the shell's own variable syntax.** Rationale: `env` is still a template expansion (zizmor fixture 15). Verify: `git ls-files -z '.github/*' | xargs -0 -r grep -nE 'run:.*\$\{\{ *env\.'` plus multi-line `run: |` reading, or `zizmor` `template-injection` (Low).
4. **MUST NOT write attacker text to `$GITHUB_ENV` or `$GITHUB_PATH`; MUST NOT write unvalidated multi-line text to `$GITHUB_OUTPUT` as `key=value`.** Use a validated charset (`case ... [!A-Za-z0-9._/-]`), a file under `$RUNNER_TEMP`, or a delimiter generated per write. Rationale: env indirection leaves newline injection open (experiment 19). Verify: `zizmor` `github-env` under dangerous triggers; elsewhere reading heuristic "every `>> $GITHUB_(ENV|OUTPUT|PATH)` line: is the right-hand side a literal, a validated var, or raw env text?".
5. **MUST NOT put attacker text, or any non-literal value, into an input of an action that interprets it (script, command, template, message body): github-script `script`, yq/jq `cmd`, ssh/azure `script|inlineScript`, gajira `comment`, slack `custom_payload`, `*_template`.** Rationale: `env:` cannot protect an input the action evaluates (GHSL-2020-173). Verify: `zizmor` for the 14 listed; reading heuristic "does the action README say this input is code, a template, or a command?" for the rest.
6. **MUST pass composite-action `inputs.*` to scripts through `env:` inside the composite `run:`.** Rationale: the author cannot know the caller's data class (Ultralytics). Verify: `zizmor <dir>` (audits `action.yml`; actionlint cannot).
7. **MUST NOT interpolate untrusted text into an LLM `prompt:`; the agent may only receive identifiers and fetch text through a read-only tool, and an agent with a write-capable token or shell tool MUST NOT run on a trigger where outsiders author the text.** Rationale: no escape syntax exists; PromptPwnd; claude-code-action docs call outside-user runs "RISKY". Verify: reading heuristic `git ls-files -z '.github/*' | xargs -0 -r grep -nE '(prompt|system_prompt|instructions|task)\s*:.*\$\{\{[^}]*github\.event'` and the multi-line `prompt: |` block; plus check `permissions:` and `allowedTools` of the same job.
8. **MUST NOT gate privilege on `github.actor`/`github.triggering_actor` (or `actor_id`) equalling a bot; use `github.event.pull_request.user.login` on `pull_request`, plus `dependabot/fetch-metadata` where commit provenance matters.** Rationale: `actor` is the last pusher. Verify: `zizmor` `bot-conditions`; grep `grep -nE "github\.(triggering_)?actor(_id)? *[=!]=" `.
9. **SHOULD (not MUST) route `secrets.*` and `github.actor` through `env:` instead of expanding them in `run:`; MUST once a project turns on pedantic zizmor as a gate.** Rationale: measured Low/Pedantic (secrets) and heuristic-High (actor), not exploitable; one uniform "no `${{ }}` in `run:` except numbers/sha" rule is simpler than an exception list. Verify: `zizmor --persona pedantic`, id `template-injection`, severity Low.
10. **MUST NOT use `shell: cmd` for any step that handles event, input or output text.** Rationale: `%VAR%` is re-parsed; zizmor `misfeature` fires even on the right twin. Verify: `zizmor` `misfeature`; `grep -nE 'shell: *cmd'`.
11. **MUST quote the shell variable after indirection (`"$TITLE"`) and treat the indirected value as data (never `eval`, `sh -c "$X"`, `source`, or as an option to a command without `--`); cite SH-CI-07/08/23/24 for shell detail.** Rationale: indirection only prevents expansion-time injection (blog 2025-07-16: "won't make the input trusted"). Verify: reading heuristic; `shellcheck` on extracted scripts per shell-quality-reference.
12. **MUST give lint a gate: `actionlint` and `zizmor --persona regular` in CI, and a fixture workflow per sink proving the tool still flags it (bad twin) and stays silent (good twin).** Rationale: composite, third-party inputs and prompts are silent in both (F4), so the rule layer must hold. Verify: CI config shows both commands; `ls` of the fixtures dir.
13. **SHOULD build `github.ref`/`ref_name`/`head_ref` into commands only via `env:` and `--` separators (`git fetch origin -- "$REF"`).** Rationale: refs are attacker text and option-injection (`-x...`) survives quoting. Verify: reading heuristic on `git`/`gh` calls with `$REF`.

## AI-agent angle

- Writes `run: echo "PR title: ${{ github.event.pull_request.title }}"` because most training examples (tutorials, 2019-2022) do. Check: rule 1 lint.
- "Fixes" injection by quoting around the expression (`"${{ ... }}"`, `'${{ ... }}'`). Quotes do not matter for expansion (act proved a double-quoted title executes). Check: grep every `${{` inside `run:`.
- Believes env indirection solves `$GITHUB_OUTPUT`/`$GITHUB_ENV` writes. It does not (experiment 19). Check: reading rule 4.
- Treats `needs.*.outputs`, `matrix.*`, `inputs.*` as trusted because they are not "event" fields. Check: rule 2; zizmor Low/Medium confidence hits.
- Writes `${{ env.VAR }}` in `run:` right after adding `env:`. Check: rule 3 grep.
- Uses `github.actor == 'dependabot[bot]'` for auto-merge. Check: `bot-conditions`.
- Splices `${{ github.event.issue.body }}` into AI-agent `prompt:` and gives the step `contents: write`. Check: rule 7 grep and permissions read.
- Passes event text to third-party action inputs without checking whether the input is evaluated. Check: README read (rule 5).
- Calls `core.setOutput('x', title)` or `echo "::set-output name=x::$T"`; the latter is deprecated and (per workflow-commands doc) the file-based form is current. Check: grep `::set-output|::set-env|::add-path`.
- Claims `github.actor` or `secrets.*` in `run:` is "High severity". Measured: only actor, and it is a heuristic. Check: run zizmor and read `severity`/`persona`.

## Contested / evolving

- Is `${{ secrets.X }}` in `run:` ever acceptable? zizmor source says "typically not exploitable" yet the pedantic persona flags it; trend (2025-2026): zizmor moving to flag everything under auditor persona. As of 2026-12 this is SHOULD.
- zizmor's `github.*` catch-all (High for anything not in the table) is documented as a TODO to refine, so finding severities for `github.actor`, `github.ref_name` may drop in later releases.
- `actor_id` as a spoof fix: the brief assumed it; zizmor flags it too. Current best practice is PR author (`user.login`) plus commit verification (fetch-metadata), and avoiding `pull_request_target`.
- LLM prompt safety: vendor docs (claude-code-action) say sanitising "reduces but does not eliminate" risk; trend is toward least-privilege tokens and read-only tools, not content filtering. As of late 2026 research (GitInject, arXiv 2606.09935) still reports reproduced cases; UNVERIFIED (search excerpt only).
- Third-party sink list is a hardcoded 14 entries: expect it to grow; do not rely on it for completeness.
- Immutable/version pinning of the action that you hand text to is out of scope here (gha-pin-or-lock).

## Sources

| URL | what it is | date/era | why worth reading |
|---|---|---|---|
| https://securitylab.github.com/resources/github-actions-untrusted-input/ | GitHub Security Lab list of untrusted `github.event.*` fields | 2021-08-04 | canonical list, branch/email examples |
| https://docs.github.com/en/actions/reference/security/secure-use | GitHub secure-use reference, script injection section | read 2026-12 | official fix: env var vs action |
| https://docs.github.com/en/actions/concepts/security/script-injections | concept page, risky context suffixes | read 2026-12 | names the `body/head_ref/title` list |
| https://blog.github.com/security/vulnerability-research/how-to-catch-github-actions-workflow-injections-before-attackers-do/ | GitHub blog on CodeQL workflow-injection | 2025-07-16 | "won't make the input trusted" |
| https://blog.yossarian.net/2024/12/06/zizmor-ultralytics-injection | Ultralytics branch-name injection write-up | 2024-12-06 | composite + pull_request_target case |
| https://docs.zizmor.sh/audits/ | zizmor audit pages (template-injection, github-env, bot-conditions) | read 2026-12 (v1.33 docs) | remediation text, personas, fixes |
| https://github.com/zizmorcore/zizmor/blob/main/crates/zizmor/src/audit/template_injection.rs | zizmor severity logic | commit fb30559, 2026-12-09 | settles conflict 16 |
| https://github.com/zizmorcore/zizmor/blob/main/crates/zizmor/data/context-capabilities.csv | zizmor context capability table (4,608 rows) | 2026-12-09 | machine-readable trust classes |
| https://github.com/zizmorcore/zizmor/blob/main/crates/zizmor/src/audit/bot_conditions.rs | bot-conditions logic incl. actor_id | 2026-12-09 | shows actor_id is also flagged |
| https://securitylab.github.com/advisories/GHSL-2020-173-gajira-comment-action | gajira-comment double-evaluation advisory | 2020-12-03 | the third-party-input sink |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands | workflow commands, multiline delimiter | read 2026-12 | `GITHUB_ENV/OUTPUT` rules |
| https://docs.github.com/en/actions/reference/workflows-and-actions/contexts | contexts reference | read 2026-12 | untrusted-input warning |
| https://github.com/actions/github-script | github-script README (v9, Node 24) | 2026 | "not evaluate expressions in script" |
| https://securitylab.github.com/resources/github-actions-preventing-pwn-requests/ | Preventing pwn requests | 2021-08-03 | artifacts as untrusted data |
| https://docs.github.com/en/code-security/dependabot/working-with-dependabot/automating-dependabot-with-github-actions | Dependabot automation | read 2026-12 | `user.login` guard |
| https://github.com/dependabot/fetch-metadata | dependabot/fetch-metadata README | read 2026-12 | commit verification |
| https://www.aikido.dev/blog/promptpwnd-github-actions-ai-agents | PromptPwnd, AI agents in Actions | 2025-12-04 | LLM prompt sink |
| https://github.com/anthropics/claude-code-action/blob/main/docs/security.md | claude-code-action security doc | read 2026-12 | outside-user risk, tool scoping |
| local: scratch/gha-untrusted-input/{fx,out}/ | 30 planted fixtures and raw tool outputs | 2026-12-11 | reproducible evidence |

UNVERIFIED: GHSL-2025-091 (404 on the one page tried, search snippet only); EMU login charset; arXiv 2606.09935 details; real-runner behaviour of a second `KEY=VAL` line in `GITHUB_OUTPUT` (observed under act only); whether the fleet mirror generator validates version strings.
