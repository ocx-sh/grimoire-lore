# Refute: verification lens, ci-cross-platform.md

Scratch: `scratch/refute-checks/t` (git repo with wrong/miss/right workflows, AGENTS command run as written), `z/` (zizmor 1.33.1), `c/` (actionlint 1.7.12).

## GHA-AGENT-01: grep misses named event-text sources and false-hits the right twin
Problem: the rule text lists branch names, commit messages and `toJSON(github.event)`, but the regex catches only `github.event.<x>.(title|body|message|name)` and `github.head_ref`. A precheck step (required by AGENT-10) puts `github.event.comment.body` in `env:`, so the right file also goes red; the "inside agent step's with:" filter is manual.
Evidence: `miss.yml` prompt with `github.event.pull_request.head.ref`, `github.event.commits[0].message`, `github.event['comment']['body']`, `github.event.workflow_run.head_branch`: grep printed nothing. `right.yml` (prompt = issue number only, precheck step with `env: BODY: ${{ github.event.comment.body }}`): grep hit `right.yml:7`. `wrong.yml` hit `:12` as expected.
Fix: add `pull_request\.head\.(ref|label)`, `workflow_run\.head_(branch|commit)`, `commits\[`, `github\.event\[` to the alternation; say the grep is a candidate list, and scope it to the agent step (e.g. awk from the `uses:` agent line to the next `- ` step) or state that env-indirection hits in non-agent steps are expected.

## GHA-AGENT-04: `'*'` check misses `*` inside a list
Problem: `allowedTools[^#]*["' ]\*["' ]` needs quote/space on both sides of `*`.
Evidence: `claude_args: --allowedTools "Read,*"` printed nothing. `'*'` form and `Bash(gh issue comment:*)` right twin behave correctly (wrong hit, right clean).
Fix: use `["' ,]\*["' ,]`.

## GHA-AGENT-07: cache grep misses quoted values and default-on caches
Problem: (a) `cache:[[:space:]]*(npm|...)` requires unquoted values; (b) `actions/setup-go` (cache default true) and `astral-sh/setup-uv` (enable-cache auto on hosted runners) cache with no key present; (c) list lacks poetry, pipenv, gradle, maven, cargo; (d) nothing verifies the required `cache-mode: none`.
Evidence: `miss.yml` with `cache: 'npm'`, `cache: poetry`, bare `setup-go@v5`, bare `setup-uv@v5`: grep printed nothing.
Fix: `cache:[[:space:]]*["']?[A-Za-z]` and `enable-cache`/`cache-dependency-path` hits, plus a positive check: every agent job's checkout/setup step is followed by explicit `cache: false` or `enable-cache: false`, and `setup-go`/`setup-uv` in AGENTS are listed for manual review.

## GHA-AGENT-12: indent-bound grep
Problem: `^[[:space:]]{4}` assumes 2-space YAML indent. A 4-space-indented file puts job keys at 8 spaces and the grep passes a file with job-level `env:`.
Evidence: `cs-4space.yml` with job-level `env:` at 8 spaces: no output. 2-space `cs-bad.yml` (env, needs): hits `:4`, `:6`; good file: clean.
Fix: `^[[:space:]]+(if|env|...):` restricted by the job-body indent, or parse with `python -c yaml` / `yq '.jobs[]|keys'` and diff against the six honoured keys. Also the "exactly one job named copilot-setup-steps" half has no check.

## Could NOT refute (ran, behaved as written)
- AGENTS command: lists all three planted agent files; single `-n` outputs lack filename when one file (cosmetic).
- GHA-AGENT-03: hit on `'*'` and `"*"`, clean on right twin.
- GHA-AGENT-05: grep hits `${{secrets.X}}` and `${{ secrets.X }}`.
- GHA-AGENT-06 grep: hits `pull_request.head.ref` (counting half manual).
- GHA-AGENT-11: zizmor 1.33.1 on wrong file reports `dangerous-triggers` high; inline `# zizmor: ignore[dangerous-triggers] reason` gives "No findings (2 ignored)"; the rule's grep matches the reason form. (Reason-less ignore also suppresses; grep correctly requires a reason.)
- GHA-AGENT-07 dated claim: actionlint 1.7.12 rejects `cache-mode` (`unexpected key "cache-mode" for "job" section`), confirmed.
- No MUST row violated by an exemplar: no exemplar under `~/.cache/research-lang/exemplars/ci/` contains an agent action.
- Not a command (manual/read-only, nothing to run): GHA-AGENT-02, -08, -09, -10, -13 (grep syntax portable, not exercised), -14, GL-SEC-50..53 (greps POSIX-portable on read; not exercised), GL-SEC-51/52.
- Portability: all greps use `-E -n -l -L -B` and `xargs -0 -r`; no `-r/-P/--include/rg`. `xargs -r` and `-B` are GNU/BSD, not POSIX (minor).
