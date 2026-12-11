---
title: "CLI and JSON audit: Python check scripts and secondary CLIs"
agent: sonnet worker (clijson program, measurement lane)
model: claude-sonnet-5-5
date: 2026-12-11
scope: "72 Python scripts (70 skills/*/checks/*.py, 1 scripts/make-mark.py, 1 .claude/skills/research-lang/scripts/check-artifacts.py) in grimoire-lore; plus grim-indexer (TypeScript, commander) at grimoire-rs/indexer@fbe4229, ocx-mirror (Rust, clap) at ocx-sh/ocx-mirror@f190a42b, indexbot (Python, argparse) at ocx-sh/indexbot@c94eb20. Read-only. No --help was executed; every argument surface was read from source."
method: "AST walk of every add_argument call plus grep/regex counts. Commands inlined next to each result below; the AST extractor is in the Appendix and writes a.json to a scratch dir. Run from /home/mherwig/dev/ocx-sh/grimoire-lore with python3 -I."
---

# CLI and JSON audit: scripts and secondary CLIs

## Verdict on the hypothesis

The hypothesis "the fleet's arguments and JSON are inconsistent" is **half right**. Measured on the 72 scripts:

- **Convergent by default (no rule exists for it):** exit codes 0/1/2, `--self-test`, `--format text|json`, kebab-case, `store_true` booleans, zero short flags, `--root`, `--today`, `--timeout`. These are emergent, not documented in any rule (no CLAUDE.md in the repo; `grep -rn "must-only\|Exit codes" rules docs` finds only one prose mention, docs/ux-agent-interfaces.md:41).
- **Divergent (drift classes below):** the meaning of `--repo`, severity gating polarity, the JSON envelope and finding-location key, list-value style, baseline/update/check semantics, and, across the four tool families, exit-code families (2 vs 64/65/69/75), the human-format enum word (`text` vs `plain`), and how a tree root is named.
- **Biggest gap is absence, not inconsistency:** only 14 of 72 scripts (19%) offer any machine output at all, and none of those 14 carries a `schema_version`.

## Method, with counts

Working dir: `/home/mherwig/dev/ocx-sh/grimoire-lore`. Unless noted, `FILES = skills/*/checks/*.py scripts/*.py .claude/skills/*/scripts/*.py`.

| Measure | Command | Result |
|---|---|---|
| Scripts | `ls skills/*/checks/*.py \| wc -l` (+ scripts/make-mark.py, .claude/skills/research-lang/scripts/check-artifacts.py) | 70 + 2 = **72** |
| Using argparse | `grep -L argparse $FILES` lists the non-users | 61 yes, **11 hand-parse sys.argv**: page_type, prose, burn_lint, dashboard_lint, errors-run-lint, ps-enc-step-shell, ci-gl-extract, ci-job-shell-lint, ci-pwsh-run-lint, ci-tf-extract, ci-win-task-lint |
| `add_argument` calls | AST walk (Appendix) | **432** = 342 flag declarations + 90 positionals |
| Distinct flag names | AST walk | **209** (underscored: 0; short flags other than -h: **0**) |
| Scripts with subparsers | `grep -l add_subparsers $FILES \| wc -l` | 10 |
| Flags per script | AST walk | 11 scripts 0 flags, median 4, max 17 (comment_census 17, linkage_check 16, cli_matrix 13 AST-counted) |
| Help text on flags | AST: flag decls with `help=` | 153 of 342 (**45%**) |
| `metavar` on flags | AST | 38 of 342 |
| Typed values | AST `type=` | Path 32, float 16, int 12, none 282 (**82% untyped strings**) |
| Boolean style | AST `action=` | store_true 97, `BooleanOptionalAction` **0** (`grep -c BooleanOptionalAction $FILES`), `--no-*` forms **1** (`--no-links`, channels_check.py:318) |
| List value: repeat | AST `action='append'` | 34 declarations (20 files by `grep -l "action=.append."`) |
| List value: comma string | `grep -n 'split(","' $FILES` | 6 flags: head_check `--only`, optout_matrix `--signals` (252), json_output_check `--classes` (210), mcp_tools_check `--writers`/`--gated` (295-296), actions_scan `--only` (215); cli_matrix `--only` (665) and `--forwarding` document commas by help text |
| List value: nargs | AST `nargs` on flags | 7 declarations (`+` 4, `*` 3 beside `nargs=2` 2) |
| Multi positionals | AST `nargs in (*, +)` on positionals | 41 (`*` 33, `+` 8); names: `files` 13, `paths` 11, `command` 2, `dirs` 2, plus 12 singletons (inputs, pages, urls, hosts, drafts, args, cmd, cli, derive, text, surface, interps) |
| `required=True` | `grep -c 'required=True' $FILES` summed | 12 |
| Self-test | `grep -l -- '--self-test' $FILES`; `--selftest` | **63** `--self-test`, 1 `--selftest` (scripts/make-mark.py:191), **8 none** (all shell/powershell family, the hand-parsers except page_type, prose, burn_lint, dashboard_lint) |
| Exit codes in docstring | regex on first 4000 chars | 70 of 72 document exit codes; undocumented: scripts/make-mark.py, comment_census.py |
| Exit code family | docstring regex | **0/1/2: 58**; **0/1/64/69/78 sysexits: 7** (errors-run-lint, ci-pwsh-run-lint, ci-job-shell-lint, ci-win-task-lint, ci-gl-extract, ci-tf-extract, ps-enc-step-shell); other prose 7. Codes above 2 outside that family: 0 (`grep -E 'return [3-9]\b' $FILES`) |
| Usage returns 2 | `grep -lE 'return 2\b\|exit\(2\)\|SystemExit\(2\)'` | 57 files |
| Stdin `-` handling | `grep -lE '== "-"\|stdin'` | 15 files |
| Env var reads | `grep -l os.environ $FILES` | 11 files |
| `--format` own flag | AST | **14** scripts, all `choices=(text,json)` default `text` (one spells the choices as a list, comment_census.py:1356). 0 deviations. |
| `--json` own flag | AST | **1**, and it is an *input* file: repo_card_check.py:338 `--json FILE` ("gh repo view --json output, or - for stdin") |
| `--quiet`/`-q`/`-v`/`--verbose`/`--no-color` | `grep -n -- '--quiet\|"-q"' $FILES` | 0 as argparse flags (hits are `git init -q` calls and cli_matrix probing a target). |
| Scripts that print JSON | `grep -l 'json.dumps\?(' $FILES` | 20 files, of which 13 emit findings (14 with `--format`, minus landing_check which delegates to strip_prose.emit); 7 are fixtures/internal (positioning_check, mb_check `--parse`, verify_dashboards, carrier_continuity, count_check, mcp_tools_check, text_scan) |
| `schema_version` in output | `grep -ln 'schema_version' skills/*/checks/*.py` | 0 of 14 emitters (hit in json_output_check.py is a probe of other CLIs) |

## Table of all flags (342 declarations, 209 names, grouped by name)

`kind` is derived from the AST: bool = store_true, repeat = append, otherwise `type=` and choices. Scripts listed are file stems; `+N more` is truncated for readability, regenerate full lists with the Appendix script.

| flag | n scripts | kind(s) | scripts |
|---|---|---|---|
| `--self-test` | 51 | bool | check-artifacts, channels_check, facts_check, factsheet_check, cleanup_check, +46 more |
| `--root` | 18 | Path/str | check-artifacts, boundary_check, channels_check, cleanup_check, comment_census, +13 more |
| `--format` | 14 | choices | cleanup_check, comment_census, guard_recogniser, interface_leak, linkage_check, +9 more |
| `--must-only` | 9 | bool | community_check, registry_manifest_check, repo_card_check, li_draft_check, head_check, +4 more |
| `--timeout` | 5 | float | canary_payload, carrier_continuity, header_sink, optout_matrix, json_output_check |
| `--today` | 5 | str | channels_check, facts_check, claims_lint, live_site_check, yt_manifest_check |
| `--base` | 4 | str | cleanup_check, linkage_check, claims_lint, positioning_check |
| `--config` | 4 | Path/str | comment_census, linkage_check, community_check, notes_check |
| `--repo` | 4 | str | boundary_check, community_check, repo_card_check, yt_manifest_check |
| `--decision` | 3 | Path | inventory_check, report_check, utm_check |
| `--only` | 3 | str | head_check, cli_matrix, actions_scan |
| `--update` | 3 | bool/str | comment_census, linkage_check, run_recipes |
| `--allow` | 2 | Path/repeat | interface_leak, optout_matrix |
| `--allow-regression` | 2 | bool | comment_census, linkage_check |
| `--arm` | 2 | repeat | canary_payload, text_scan |
| `--baseline` | 2 | Path/float | report_check, release_gap |
| `--built` | 2 | str | doc_declaration, landing_check |
| `--check` | 2 | str | comment_census, linkage_check |
| `--env` | 2 | repeat | carrier_continuity, header_sink |
| `--facts` | 2 | Path/repeat | draft_check, li_draft_check |
| `--fixture-dir` | 2 | Path | canary_payload, optout_matrix |
| `--host` | 2 | repeat/str | utm_check, head_check |
| `--keep` | 2 | repeat | canary_payload, optout_matrix |
| `--list` | 2 | nargs'+'/str | doc_declaration, scan_wv |
| `--need` | 2 | str | doc_declaration, positioning_check |
| `--page` | 2 | Path/str | draft_check, cast_check |
| `--plan` | 2 | repeat/str | link_target_check, li_draft_check |
| `--record` | 2 | str | link_target_check, positioning_check |
| `--seed` | 2 | bool/int | comment_census, doc_declaration |
| `--source` | 2 | Path/bool | interface_leak, li_draft_check |
| `--strict` | 2 | bool | interface_leak, yt_manifest_check |
| `--url` | 2 | str | venue_check, verify_dashboards |
| `--about` | 1 | str | positioning_check |
| `--acronyms` | 1 | str | venue_check |
| `--alias-flag` | 1 | str | json_output_check |
| `--allow-absent` | 1 | repeat | check-artifacts |
| `--allow-home` | 1 | repeat | cast_check |
| `--allow-stderr-bytes` | 1 | int | exit_budget |
| `--alpha` | 1 | float | report_check |
| `--anim-cmd` | 1 | str | cli_matrix |
| `--anim-optout` | 1 | str | cli_matrix |
| `--api` | 1 | choices | verify_dashboards |
| `--arm-env` | 1 | repeat | exit_budget |
| `--arm-value` | 1 | str | optout_matrix |
| `--artifacts` | 1 | nargs'*' | plan_check |
| `--assets` | 1 | Path | release_gap |
| `--at-least` | 1 | bool | count_check |
| `--auth` | 1 | str | verify_dashboards |
| `--back-allow` | 1 | str | head_check |
| `--bin` | 1 | str | cli_matrix |
| `--budget-ms` | 1 | int | exit_budget |
| `--build-robots` | 1 | str | live_site_check |
| `--canaries` | 1 | str | canary_payload |
| `--canary` | 1 | repeat | canary_payload |
| `--channel-record` | 1 | str | yt_manifest_check |
| `--channels` | 1 | Path | boundary_check |
| `--check-links` | 1 | bool | community_check |
| `--check-script` | 1 | str | derive_ids |
| `--cites` | 1 | repeat | cleanup_check |
| `--claims` | 1 | str | claims_lint |
| `--classes` | 1 | str | json_output_check |
| `--clean-dir` | 1 | Path | errors-signal |
| `--coc` | 1 | str | community_check |
| `--compare` | 1 | str | mb_check |
| `--completion-cmd` | 1 | str | cli_matrix |
| `--cookieless` | 1 | bool | inventory_check |
| `--datasource-uid` | 1 | str | verify_dashboards |
| `--decorative-allow` | 1 | str | cli_matrix |
| `--delay` | 1 | float | errors-signal |
| `--diff` | 1 | nargs2 | cast_check |
| `--disc` | 1 | str | make-mark |
| `--discover` | 1 | bool | linkage_check |
| `--dist` | 1 | str | positioning_check |
| `--docs` | 1 | Path nargs'+' | release_gap |
| `--docs-home` | 1 | str | positioning_check |
| `--duckdb` | 1 | str | run_recipes |
| `--earlier` | 1 | nargs'*' | yt_manifest_check |
| `--earlier-manifest` | 1 | nargs'*' | yt_manifest_check |
| `--emits-span` | 1 | bool | carrier_continuity |
| `--error` | 1 | bool | mcp_tools_check |
| `--exclude` | 1 | repeat | boundary_check |
| `--exempt-description` | 1 | str | head_check |
| `--expect` | 1 | str | header_sink |
| `--expect-protocol-error` | 1 | bool | mcp_tools_check |
| `--expected` | 1 | int | count_check |
| `--fetch-images` | 1 | bool | head_check |
| `--file` | 1 | str | live_site_check |
| `--files` | 1 | bool | canary_payload |
| `--final` | 1 | bool | li_draft_check |
| `--flag-values` | 1 | str | cli_matrix |
| `--flagship` | 1 | bool | repo_card_check |
| `--flatten` | 1 | str | cast_check |
| `--forbid` | 1 | repeat | check-artifacts |
| `--forbid-header` | 1 | repeat | header_sink |
| `--format-flag` | 1 | str | json_output_check |
| `--forwarding` | 1 | str | cli_matrix |
| `--gate-flag` | 1 | str | mcp_tools_check |
| `--gated` | 1 | str | mcp_tools_check |
| `--git-remote` | 1 | bool | canary_payload |
| `--glyph-fill` | 1 | str | make-mark |
| `--glyph-stroke` | 1 | str | make-mark |
| `--group` | 1 | choices | comment_census |
| `--harness` | 1 | str | doc_examples |
| `--has-discussions` | 1 | choices | community_check |
| `--head` | 1 | str | linkage_check |
| `--headline` | 1 | str | cli_matrix |
| `--help-walk` | 1 | repeat | interface_leak |
| `--hosts` | 1 | Path | facts_check |
| `--identity` | 1 | repeat | cast_check |
| `--idle-limit` | 1 | float | cast_check |
| `--ignore-arg` | 1 | repeat | carrier_continuity |
| `--ignore-env` | 1 | repeat | carrier_continuity |
| `--image` | 1 | str | repo_card_check |
| `--index` | 1 | repeat | live_site_check |
| `--ink` | 1 | str | make-mark |
| `--insert-body` | 1 | str | yt_manifest_check |
| `--install-host` | 1 | str | link_target_check |
| `--internal` | 1 | bool | repo_card_check |
| `--inventory` | 1 | str | cli_matrix |
| `--invite` | 1 | str | venue_check |
| `--json` | 1 | str | repo_card_check |
| `--kill-after-s` | 1 | float | exit_budget |
| `--kind` | 1 | choices | comment_census |
| `--lang` | 1 | choices | interface_leak |
| `--lint-writes` | 1 | nargs'+' | repo_card_check |
| `--list-blocks` | 1 | bool | comment_census |
| `--live-categories` | 1 | bool | registry_manifest_check |
| `--log` | 1 | str | optout_matrix |
| `--log-cmd` | 1 | str | cli_matrix |
| `--margin-ms` | 1 | int | exit_budget |
| `--max-tools` | 1 | int | mcp_tools_check |
| `--mde` | 1 | float | report_check |
| `--min-block` | 1 | int | comment_census |
| `--name` | 1 | repeat | positioning_check |
| `--no-links` | 1 | bool | channels_check |
| `--normalise` | 1 | repeat | cast_check |
| `--not-found` | 1 | str | json_output_check |
| `--notes` | 1 | Path | notes_check |
| `--off` | 1 | repeat | optout_matrix |
| `--off-env` | 1 | repeat | exit_budget |
| `--org-repo` | 1 | bool | community_check |
| `--over-cap` | 1 | bool | comment_census |
| `--own` | 1 | repeat | inventory_check |
| `--package` | 1 | str | link_target_check |
| `--page-list` | 1 | Path | page_structure |
| `--pair` | 1 | nargs2 | doc_declaration |
| `--parse` | 1 | bool | mb_check |
| `--pilot` | 1 | str | yt_manifest_check |
| `--policy` | 1 | str | live_site_check |
| `--port` | 1 | int | stub_server |
| `--power` | 1 | float | report_check |
| `--previous-build` | 1 | str | head_check |
| `--print0` | 1 | bool | positioning_check |
| `--private-domain` | 1 | repeat | cast_check |
| `--probe` | 1 | str | cli_matrix |
| `--product` | 1 | repeat | venue_check |
| `--prose` | 1 | nargs'+' | mb_check |
| `--ps1` | 1 | Path | emitter_check |
| `--published` | 1 | bool | interface_leak |
| `--readback` | 1 | str | yt_manifest_check |
| `--reading` | 1 | bool | claims_lint |
| `--refetch` | 1 | bool | facts_check |
| `--releases` | 1 | Path | release_gap |
| `--relocation` | 1 | repeat | cleanup_check |
| `--report` | 1 | bool | comment_census |
| `--reviews-allow` | 1 | str | head_check |
| `--run-checks` | 1 | bool | claims_lint |
| `--run-extract` | 1 | bool | positioning_check |
| `--runs` | 1 | int | exit_budget |
| `--rust-cli04` | 1 | bool | json_output_check |
| `--sample` | 1 | int | comment_census |
| `--scenario` | 1 | str | cast_check |
| `--scheme` | 1 | choices | live_site_check |
| `--scope` | 1 | choices | comment_census |
| `--selftest` | 1 | bool | make-mark |
| `--sentinel` | 1 | str | json_output_check |
| `--server-key` | 1 | str | mcp_tools_check |
| `--sh` | 1 | Path | emitter_check |
| `--signal` | 1 | choices | count_check |
| `--signals` | 1 | str | optout_matrix |
| `--site-name` | 1 | str | head_check |
| `--sitemap` | 1 | Path | page_structure |
| `--skip` | 1 | repeat | notes_check |
| `--span` | 1 | float | make-mark |
| `--split-at-blank` | 1 | bool | comment_census |
| `--statement` | 1 | Path | inventory_check |
| `--success` | 1 | str | json_output_check |
| `--support` | 1 | str | community_check |
| `--tag` | 1 | repeat | form_fields |
| `--tags` | 1 | Path | release_gap |
| `--target` | 1 | str | yt_manifest_check |
| `--tests` | 1 | str | doc_examples |
| `--theme` | 1 | str | cast_contrast |
| `--threads-payload` | 1 | str | mb_check |
| `--threshold` | 1 | int | linkage_check |
| `--tokens` | 1 | str | form_fields |
| `--tool-var` | 1 | str | exit_budget |
| `--url-var` | 1 | str | header_sink |
| `--usage` | 1 | str | json_output_check |
| `--usage-code` | 1 | int | cli_matrix |
| `--var` | 1 | str | optout_matrix |
| `--vertical` | 1 | bool | cast_check |
| `--weekly` | 1 | float | report_check |
| `--weeks` | 1 | float | report_check |
| `--width-px` | 1 | repeat | cast_check |
| `--workdir` | 1 | str | cli_matrix |
| `--workflows` | 1 | Path | notes_check |
| `--write-canaries` | 1 | str | canary_payload |
| `--writers` | 1 | str | mcp_tools_check |


Positionals are 90 declarations; there is no flag-for-input-file vs positional rule: the same concept is a positional in one script and a flag in another (see drift 6).

## Drift classes, measured

1. **Same flag name, different meaning (collisions).**
   - `--repo`: filesystem path in boundary_check.py:214 (required) and yt_manifest_check.py:583 (default `.`); `OWNER/REPO` slug in community_check.py:231 and repo_card_check.py:337. 2 vs 2 across 4 scripts. Three more names mean "tree root": `--root` (15 scripts), `--repo-root` (ocx-mirror generate ci), `--dir`/`--index-dir`/`--base-dir` (indexbot).
   - `--baseline`: float conversion baseline (report_check.py:368) vs file path (release_gap.py:152).
   - `--update`: valued with BASELINE metavar (comment_census.py:1377, linkage_check.py:638) vs boolean "rewrite golden outputs" (run_recipes.py:154). `--check` has the same split: valued BASELINE (comment_census.py:1374, linkage_check.py:637) vs boolean drift check in grim-indexer `ci` (main.ts:174), indexbot `ci`/`render` (ci_cmd.py, main.py:60) and ocx-mirror `generate ci` (ci.rs:100). 2 valued, 5 boolean.
   - `--json`: input file (repo_card_check.py:338) in a fleet where json_output_check.py:208 and the ux-agent-interfaces skill define `--json` as the output alias. Agents copying the flag will pass nothing.
   - `--host`: single string (head_check.py:480, no scheme) vs repeat (utm_check.py:192) vs positional `hosts` (live_site_check) vs `--hosts` = allowlist file path (facts_check.py:233). Same stem, four types.
   - `--arm`: KEY=VALUE repeat (canary_payload.py:261) vs bare arm name repeat (text_scan.py:213).
   - `--allow`: Path (interface_leak) vs repeat GLOB (optout_matrix). `--only`: comma list of rule numbers (head_check) vs of check names (cli_matrix) vs of arms (actions_scan). `--env` metavar `NAME=VALUE` (carrier_continuity.py:245) vs `KEY=VALUE` (header_sink.py:108).
2. **Severity gating has two opposite polarities.** `--must-only` (9 scripts: community_check, registry_manifest_check, repo_card_check, li_draft_check, head_check, cast_check, json_output_check, cli_matrix:688, page_structure) means default fails on MUST and SHOULD, flag narrows to MUST. `--strict` in yt_manifest_check.py:586/605 means default fails on MUST only, flag widens to SHOULD. interface_leak.py:617 `--strict` means "advisory source scan becomes blocking". An agent that learns `--must-only` from nine scripts and passes it to yt_manifest_check gets argparse exit 2.
3. **JSON envelope.** Of 14 `--format json` scripts: bare array 10 (cleanup_check.py:874, doc_examples.py:333, doc_declaration.py:517, nav_depth.py:298, interface_leak.py:538, strip_prose.py:249, landing_check via strip_prose, guard_recogniser.py:180, focus_outline.py:352, comment_census.py:1417/1457/1475 three different shapes in one script), object `{findings, ...}` 4 (links_raw.py:217 + skipped, linkage_check.py:577 + extra, actions_scan.py:232 + notes, page_structure.py:358 + pages). Extra keys differ: skipped, notes, pages, extra. guard_recogniser.py:193 emits a third object `{fires, rules}` with no indent. Indent: 1 (5 scripts) vs 2 (8) vs none (1). No `sort_keys` on any finding output (`grep -c sort_keys`: only comment_census baseline file and count_check internals). No `schema_version`.
4. **Finding record shape.** Location key is `path` (cleanup_check Finding dataclass, strip_prose NamedTuple, guard_recogniser.py:160, interface_leak, linkage_check), `page` (doc_declaration, doc_examples, links_raw, nav_depth: the docs-quality family), `file` (actions_scan.py:66) or `where` (page_structure.py:359, focus_outline.py:352). `rule` is near-universal; `severity` appears in one (page_structure), `blocking` in one (cleanup_check.py:158), `verdict` in one (focus_outline: PASS/FAIL rows). Text lines vary too: `path:line: ID: message` vs `{where}: {rule} ({SEV}): {message}` (page_structure.py:365) vs TSV (focus_outline.py:360).
5. **List-value style.** repeat 34, comma string 6-8, nargs 7. No script uses a delimiter plus repeat. Inside one tool family: ocx-mirror mixes `--version a,b` (value_delimiter, package/options.rs:25) with repeated `--version` (patch.rs:86) and repeated `--platform` (prepare.rs:57), and comma `--tags` (sign.rs:94, sbom.rs:77).
6. **Positional vs flag for the primary input.** Scripts: `--plan`, `--record`, `--decision`, `--page`, `--source`, `--channel-record`, `--built`, `--dist` as flags (about 30 declarations of an input path) beside positional `paths`/`files` in 40+ scripts. ocx-mirror: `--spec` flag in 10 pipeline commands (default `./mirror.yml`) vs positional `spec` in `package sync/check/validate`, `sign.rs:74`, `registry sync`, `dist sync`. grim-indexer: positional `[root]` default `.` in 9 of 12 commands vs `--root <dir>` in `validate` (main.ts:271).
7. **Default for a tree root.** `default="."` string (11 scripts), `Path()` (2), `None` or absent (3); `type=Path` only on 4 of 18 `--root` declarations.
8. **Cross-tool: human-format enum word.** Scripts `--format text|json` (14). ocx-mirror `--format plain|json` plus root `--json` (main.rs:26-29, command.rs:25-31 explains per-command `--format` predates the root group). indexer and indexbot: no format flag at all.
9. **Cross-tool: exit codes.** Scripts 0/1/2 (58) or sysexits 64/69/78 (7). grim-indexer 0/1/64/65/69 (exit.ts:12-22), usage is 64. indexbot 0/1/65/75 (exit_codes.py), usage is argparse's built-in 2 (never 64). ocx-mirror uses ocx_exit (`kind_exit_code`, main.rs:97), sysexits family. Net: usage error is 2 in 58 scripts + indexbot, 64 in 9 (7 scripts + indexer + ocx-mirror). Findings is 1 everywhere except indexer/ocx-mirror where data errors are 65.
10. **Short flags.** Scripts: none. ocx-mirror: `-l/--log-level` global (main.rs:24) and `-v/--verbose` on `version` (version.rs:23). indexer, indexbot: none. No conflicts exist because no short flag is reused; the risk is cross-tool, e.g. `-v` meaning verbose on `ocx-mirror version` while ocx's `-V`/`--version` is the version flag.
11. **Naming of dir-typed flags.** ocx-mirror is internally uniform (`--work-dir`, `--bundles-dir`, `--sbom-dir`, `--junit-dir`, `--locks-dir`, `--content-dir`, `--out-dir`: 7 `*-dir`). grim-indexer `--out-dir`, `--pr-tree`, `--root`. indexbot `--index-dir`, `--base-dir`, `--dir`, `--out` (two different `--out` meanings: render main.py:59 required vs seed-import main.py:90 default `p`). Unit suffixes on numeric flags are good in telemetry scripts (`--budget-ms`, `--margin-ms`, `--kill-after-s`) but `--timeout` (5 scripts, float 30.0) has no unit in the name, and `--delay` (errors-signal), `--idle-limit`, `--width-px` mix.
12. **PR identifier.** indexbot `--pr-number` (classify_pr.py, governance_check.py:109) vs `--pr` (governance_gate.py:99). Alias pair `--owner-login/--owner-github` and `--owner-id/--owner-github-id` in one parser (main.py) is the only multi-name flag found in the entire audit: 2 of 380 declarations.
13. **Required flags.** 12 `required=True` in scripts: inputs the script cannot run without are flags, not positionals (utm_check `--host`, report_check `--baseline`, boundary_check `--repo`). Prefer-positional never stated.

## Secondary CLIs

### grim-indexer (TypeScript, commander ^15) at /home/mherwig/dev/grimoire-rs/indexer/src/cli/main.ts

12 subcommands: init, ci, build, dev, enrich, state-key, site, ratings, downloads, stats-seed, probe, validate. Flags counted from `.option()`/`new Option()` calls: init 14 (`--quick --name --title --base-url --registry --registry-host --logo --forge --no-git --no-install --with-skills --publish --repo-url --force`, main.ts:126-153), ci 1 (`--check`, :174), build 1 (`--out-dir`, :183), dev 3 (`--out-dir --port --host [addr]`, :192-198), enrich 4 (`--grim --seed --concurrency --fresh --purge`, :209-213), state-key 1 (`--next`), validate 7 (`--root --pr-tree --policy --changed-from --forge --author-login --author-id`, :271-287). 32 `.option()`/`new Option()` declarations total (`grep -c "\.option(\|new Option(" main.ts`).
- Machine output flag: **none** (grep `--format\|--json` in src/cli finds only `JSON.stringify` of error text). Machine contract is the exit code and `validate`'s "eligible for auto-merge" line (validate.ts:210).
- Booleans: positive flags plus `--no-git`/`--no-install` (commander negatable pairs; main.ts:150 comment documents the getOptionValueSource workaround). 2 `--no-*`.
- Enums via `new Option().choices` (3: `--forge` x2, `--publish`).
- Optional-value flag `--host [addr]` (bare means all interfaces, main.ts:195-198): rare, comment documents why.
- Deliberately no global options (main.ts:109-113 comment explains the fail-closed gate depends on `argv[2]`), which conflicts with the "global flag position" guidance in ux-cli. Code is authoritative: the comment names a security reason.
- Exit: 0/1/64/65/69 (exit.ts:14-22); validate maps usage errors into 65 on purpose (main.ts:273 comment).
- Positional convention: `[root]` default `.` in 9 commands; `<site-url>` in probe; `[files...]` in validate; `[dir]` in init.

### ocx-mirror (Rust, clap derive) at /home/mherwig/dev/ocx-sh/ocx-mirror/src

Command tree: `package {sync, check, validate, pipeline {generate ci, plan, prepare, push, notify, describe, announce, patch, cascade, sign, sbom}}`, `registry sync`, `dist sync`, `schema` (feature-gated), `version`. 62 `#[arg]` attributes (grep in Appendix). Root: `--log-level/-l` global, `--color WHEN` global, flattened `ocx_console::Format` (`--format plain|json`, `--json`) before the subcommand (main.rs:24-36).
- `--format` also exists per command (7 places: dist/options.rs:22, package/options.rs:38, generate/ci.rs:104, plan.rs:303, sign.rs:102, version.rs:27 skipped) with default `plain` or Option; the root group folds in (command.rs:25-31). Two spellings of one thing, documented as intentional. This is the one place where the fleet has the pattern the ux-agent-interfaces skill recommends.
- Lists: comma (`value_delimiter`) for `--version`, `--tags`; repeat for patch `--version`, prepare `--platform`.
- Dry-run: `--dry-run` in 5 commands (dist/options.rs:18, package/options.rs:20, announce.rs:46, cascade.rs:66, sign.rs:78); `--force` once (sign.rs:82).
- `requires`/`conflicts_with` used in sbom.rs:57-77 for flag dependency (7 constraints): the only place in the fleet where flag relations are declared rather than checked by hand.
- 6 `required = true` flags (push.rs:70,75,79; patch.rs:77 `--metadata-only` as a *required boolean*, a smell; prepare.rs:42; notify.rs:31).
- Exit codes come from `ocx_exit::kind_exit_code` (main.rs:97), shared with ocx.

### indexbot (Python, argparse) at /home/mherwig/dev/ocx-sh/indexbot/src/ocx_indexbot/cli

14 subcommands (main.py `_ARG_POPULATORS`): reconcile, validate, validate-pr, render, seed-import, classify-pr, governance-check, governance-gate, governance-poll, label-failed-run, stale, ci, workflows-check, schema. 38 flag declarations by AST. Top-level `--version` (main.py `_build_parser`).
- Machine output: none via flags. Results are written as `result=` lines to `$GITHUB_OUTPUT` or `$INDEXBOT_OUTPUT` (_common.py:64-74), a third machine-output style in the fleet (neither `--format json` nor stdout JSON).
- Booleans: 15 `store_true`, 0 `--no-*` except `--no-arm` (governance_gate.py), paired with `--arm-only`: three tri-state flags where one enum would do.
- Required flags 7 (`--pr-number` x2, `--pr`, `--index-dir`, `--out`, `--catalog-md`, `--mirror-yml`, `--owner-*` x2); all are flags, none positional except validate `paths nargs=*`.
- Exit: ExitCode IntEnum 0/1/65/75 (exit_codes.py:11-27) with docstring "only four outcomes".

## Where docs and code disagree

- The ux-cli/ux-agent-interfaces skill text defines `--json` as the output alias (json_output_check.py:208 default `--json`); the fleet's own repo_card_check.py:338 uses it as input. Code is authoritative in practice; no script refuses the collision.
- ocx-mirror command.rs:25-31 doc says the root group "is the documented spelling" while seven per-command `--format` flags remain; both parse. The docs describe the destination, code ships both.
- grim-indexer main.ts:109-113 comment forbids global options; ux-cli guidance on global-flag position does not mention the exception. Code authoritative.
- Exit-code docstrings are accurate for the 70 documented scripts by spot check (grep of `return 1`/`return 2` in 10 sampled files); none claims a code above 2 or in the 64+ family except the 7 sysexits scripts. No doc/code mismatch found in the scripts themselves; the mismatch is between families.

## Top smells (ranked)

1. **Machine output is optional and unversioned**: 58 of 72 scripts (81%) have no machine output; 0 of 14 JSON emitters carry `schema_version`; 3 incompatible machine channels across the fleet (`--format json`, `$GITHUB_OUTPUT` result lines, exit code only).
2. **JSON envelope drift**: bare array 10 vs `{findings,...}` object 4; 4 location keys (`path` 6, `page` 4, `where` 2, `file` 1); 3 indent styles; 1 script emits 3 shapes.
3. **Exit-code family split across tools**: usage = 2 (58 scripts + indexbot) vs 64 (7 scripts + indexer + ocx-mirror); data error 65 in 3 tools, 75 in one, none in 58 scripts.
4. **Tree-root naming**: `--root` 15 scripts, `--repo` (path) 2, `--repo-root` 1, `--dir`/`--index-dir`/`--base-dir` 3, positional `[root]` 9 commands: at least 6 spellings for one concept; `--repo` also means `OWNER/REPO` slug in 2 scripts.
5. **Severity gating polarity**: `--must-only` 9 (narrow) vs `--strict` 2 (widen, one of them a different meaning).
6. **Same flag, different meaning**: `--json` input, `--baseline` x2, `--update`/`--check` valued vs boolean (2 vs 5), `--host`/`--hosts` four types, `--arm`, `--allow`, `--only` x3, `--env` metavar.
7. **Primary input as flag vs positional**: ocx-mirror `--spec` 10 vs positional 6; scripts ~30 flag-inputs vs 41 multi positionals; indexer `[root]` (9 commands) vs `--root` (1).
8. **List-value style**: repeat 34, comma 6-8, nargs 7, mixed inside ocx-mirror.
9. **Weak help/typing**: 55% of flags have no help text, 82% untyped strings (paths and ints as str), only 4 of 18 `--root` are `Path`.
10. **Human-format enum word**: `text` (14 scripts) vs `plain` (ocx-mirror, ocx).
11. **No verbosity/quiet/colour flags in scripts** (0 of 342) while ocx-mirror has `--log-level`, `--color`; `--timeout` unit-less (5 scripts).
12. **Hand-rolled argv in 11 scripts** (15%) with no `--self-test` in 8 of them.

## Patterns worth encoding (already consistent in the fleet)

- Exit 0 clean / 1 findings / 2 usage, documented in the module docstring: 58 of 72; no script exits above 2 outside the sysexits family (`grep` above).
- `--self-test` that runs the script over bundled fixtures: 63 of 72 (`--selftest` 1).
- `--format text|json` with identical choices and default `text`: 14 of 14, zero deviations.
- All flags kebab-case lowercase: 342 of 342; zero underscore forms; zero short flags (so no short-flag collisions: nothing to arbitrate).
- Booleans as presence-only `store_true` (97) with no `BooleanOptionalAction`; negation is rare (1 `--no-*`) and used only for opt-outs.
- `--today YYYY-MM-DD` override for clock-dependent checks: 5 of 5 identical (channels_check.py:317, facts_check.py:231, claims_lint, live_site_check.py:584, yt_manifest_check.py:587).
- `--timeout` float seconds default 30.0: 5 of 5 identical (canary_payload.py:265, carrier_continuity.py:248, header_sink.py:110, optout_matrix.py:257, json_output_check.py:209).
- `--base <git ref>` for diff base: 4 of 4 identical meaning (cleanup_check.py:949, linkage_check.py:644, claims_lint.py:620, positioning_check.py:945).
- `--root` default `.` with `--root` meaning repository root: 15 of 18 declarations.
- Unit suffix in numeric flag names where present (`--budget-ms`, `--margin-ms`, `--kill-after-s`, `--width-px`).
- Rule-id citation in every finding line plus severity MUST/SHOULD tiers (`--must-only` in 9).
- ocx-mirror: `--*-dir` suffix for 7 directory flags; root `--format`/`--json` folding; clap `requires`/`conflicts_with` for flag relations (sbom.rs:57-77); `--dry-run` spelled one way in 5 commands.
- grim-indexer: sysexits-style semantic exit table with a documented gate contract (exit.ts:9-12); `.choices()` on all enum flags; unusual optional-value `--host [addr]` documented in-line.
- indexbot: one exit enum with a docstring that limits outcomes to four.

## Appendix: extractor and re-run commands

```python
# python3 -I extract.py  (cwd = /home/mherwig/dev/ocx-sh/grimoire-lore)
import ast,glob,json
files=sorted(glob.glob('skills/*/checks/*.py')+glob.glob('scripts/*.py')+glob.glob('.claude/skills/*/scripts/*.py'))
out=[]
for f in files:
    t=ast.parse(open(f).read())
    r={'file':f,'flags':[],'pos':[]}
    for n in ast.walk(t):
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='add_argument':
            names=[a.value for a in n.args if isinstance(a,ast.Constant)]
            kw={k.arg:ast.unparse(k.value) for k in n.keywords}
            (r['flags'] if names and names[0].startswith('-') else r['pos']).append((names,kw))
    out.append(r)
print(sum(len(r['flags']) for r in out), sum(len(r['pos']) for r in out))   # 342 90
```

Other commands: `grep -n '\.option(\|new Option(\|\.command(\|\.argument(' /home/mherwig/dev/grimoire-rs/indexer/src/cli/main.ts` (grim-indexer); `grep -rn '#\[arg(' /home/mherwig/dev/ocx-sh/ocx-mirror/src --include='*.rs' | grep -v tests` (ocx-mirror, 62 hits plus 0 in tests); AST walk over `/home/mherwig/dev/ocx-sh/indexbot/src/ocx_indexbot/cli/*.py` with the same extractor (indexbot, 38 flags). Binaries were not built or run; `--help` output may differ from source for clap `flatten`ed groups (`ocx_console::Format`, whose own flags are read from main.rs:26-29 comment, not from the crate).

Counts that are estimates, not exact: the "about 30 declarations" of input-path flags in drift 6 (hand-classified from the flag table); the indent counts in drift 3 (read from the `json.dumps(..., indent=N)` call sites listed there); `path` count of 6 in smell 2 (regex plus guard_recogniser.py:160, not exhaustive).
