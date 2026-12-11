# Phase 8 gate result (2026-12-11)

1. check-artifacts.py on the four skills: `clean`.
2. --self-test: _common 7, json_sample_lint 71 (29/29 rules), schema_diff 64 (16/16), schema_lint 91 (38/38), surface_diff 40 (12/12), surface_dump 26 (5/5), surface_lint 144 (60/60), json_output_check ok. All green.
3. Prose vs --help: every flag on every `python3 -I "$CHECKS"/...` line exists in that script's --help (--baseline --cases --contract --exemptions --extractor --ledger --max-nodes -o --retirements --self-test --surface --tool --tool-version --vocabulary). 0 mismatches, 0 edits.
4. grim build, rc 0, no warnings, grimoire.lock unchanged: cli-arguments, json-documents, cli-json-review, cli-json-reference, bundles/ux-essentials.toml, rules go/python/rust/swift/typescript/ux-quality, skills go-/rust-/swift-quality-reference, ux-agent-interfaces, ux-cli.
5. CI with TS_CONSUMER/BAZEL_CONSUMER=/nonexistent: first run red on ruff format (skills/ux-agent-interfaces/checks/fixtures/json/pass_cli.py line 25, comment wrap). Repaired with `ruff format` on that file. Rerun: rc 0, green.
   Plain `task ci`: rc 201, only 3 dead-glob findings, all the pre-existing local consumer-glob ones: rules/typescript-quality.md '**/.npmrc' and '**/bunfig.toml', rules/typescript-packaging.md '**/biome.jsonc'.
6. Leak scan: prints nothing.
7. Counts (rule rows MUST/SHOULD, other): checks 8/12 (+4 MUST pinned, 2 SHOULD pinned in table rows), command-shape 6/15, document-shape 8/14, family-vocabulary 3/16, flag-env-config 8/14, json-schema 9/13, naming-and-encoding 8/14, surface-evolution 8/12 +1 CONSIDER, value-grammar 9/13, versioning 7/14 (+1 mixed). 213 unique rule IDs total.
   Fixture files: 1422 under checks/fixtures. Total files 1442 (excl. ignored __pycache__). Size: 8.5M (`du -sh`, 8.6M with ignored __pycache__).
   Largest ten: surface_dump.py 57575, surface_lint.py 56612, schema_lint.py 53301, schema_diff.py 50740, json_sample_lint.py 42071, checks.md 36853, _common.py 34903, json-schema.md 34191, surface-evolution.md 33513, flag-env-config.md 32345 bytes.

Repairs: 1 (ruff format). Left red: none besides the pre-existing local glob-liveness trio.
