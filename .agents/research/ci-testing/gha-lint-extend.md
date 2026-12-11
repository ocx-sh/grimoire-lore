---
title: "GitHub Actions lint stack extension: CodeQL actions queries, zizmor auditor, action.yml schema check"
topic: ci-testing
agent: gha-lint-extend (wave 2)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 14
scope: |
  Measures three candidate additions to the actionlint 1.7.12 + zizmor 1.33.1 gate on the 59-pair planted corpus of
  gha-lint-calibration plus 11 new pairs: CodeQL CLI 2.27.6 with `codeql/actions-queries` 0.6.41, zizmor `--persona auditor`
  (incl. `secrets-outside-env`), and check-jsonschema 0.40.0 against SchemaStore `github-action.json`.
  Not covered: CodeQL on GitHub-hosted code scanning (NOT MEASURED), Scorecard, poutine, octoscan (already in gha-lint-calibration).
---

# GitHub Actions lint stack extension

## Table of contents
1. Summary
2. Findings (1 setup and cost, 2 CodeQL on the corpus, 3 CodeQL on new shapes, 4 zizmor auditor, 5 schema check, 6 unpinned-images scope, 7 decisions)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary
- CodeQL `actions` (CLI 2.27.6, pack 0.6.41) caught 9 of 59 planted defects, every one already caught by actionlint or zizmor; it caught 0 of the 13 defects both miss. Twin false positives: 0.
- CodeQL's one detection the pair lacks: artifact poisoning (`workflow_run` then `download-artifact` then an executed file), `actions/artifact-poisoning/critical`, no twin false positive.
- The TOCTOU queries (`actions/untrusted-checkout-toctou/*`) did not fire on 4 planted shapes that match the documented preconditions. Treat them as unproven.
- CodeQL costs 748 MB CLI + 19 MB pack, a 399 MB download, ~6 s database build and 10-19 s analysis at ~590 MB RSS per run, against 0.014 s for actionlint.
- GHA-GATE-12 stays CONSIDER for the local gate; make it SHOULD at repository level only where a workflow uses `workflow_run` with `download-artifact`.
- zizmor `--persona=auditor` over pedantic adds exactly one audit on the corpus, `secrets-outside-env`, and it fired on 3 of 4 clean twins that use a secret.
- `secrets-outside-env` fired 136 times across 17 of 21 local fleet repositories (offline, regular config): not blockable. Keep auditor advisory (GHA-GATE-06 unchanged).
- `check-jsonschema --schemafile github-action.json` (0.28 s for 8 files) catches 4 `action.yml` classes both linters miss: composite output without `value`, composite `runs.post`/`pre`/`pre-if`/`post-if`, a mis-spelled key (`deprecation-message`), and a shell-less composite `run:`.
- The schema accepts `node20` (and `node12`, `node16`), unpinned `runs.image` and `::set-output`: GHA-GATE-10's greps for those stay.
- zizmor `unpinned-images` does cover `runs.image` of a docker action (`docker://alpine:latest` at regular, `docker://alpine:3.20` at pedantic). A `Dockerfile` path is not checked.
- zizmor silently accepts composite `post:`, output without `value` and the wrong key; only the shell-less composite is dropped with a `WARN ... failed to validate`.
- Add the schema check as a MUST gate layer with a vendored, pinned schema copy; it replaces the GHA-UNIT-05 and GHA-UNIT-11 greps and the `shell:` half of GHA-GATE-10; it does not touch GHA-UNIT-09.

## Findings

### 1. Versions, install and cost
Installed under `~/.cache/research-lang/ci-tools/`:

| tool | version | install | runtime on the corpus (59 workflows+actions) |
|---|---|---|---|
| actionlint | 1.7.12 | existing | 0.014 s |
| zizmor | 1.33.1 | existing `zz/` | pedantic offline 0.02 s; online 2.2 s (twins) to 5.6 s (bad) |
| check-jsonschema | 0.40.0 | existing `gatebin/` | 0.275 s for 7 `action.yml` |
| CodeQL CLI | 2.27.6 (release 2026-11-24 [releases](https://github.com/github/codeql-cli-binaries/releases)) | 399 MB zip, 748 MB unpacked | `database create` 5.5-6.0 s; `database analyze` 9.9-18.8 s; peak RSS 350-596 MB |
| `codeql/actions-queries` | 0.6.41 (depends `codeql/actions-all` 0.7.3) | `codeql pack download`, 19 MB, no token needed | included above |

Install notes that bite: Python `zipfile` extraction drops exec bits (no `unzip` on this host), so `find . -path '*/tools/*' -exec chmod +x {} +` is needed or `database create` fails with `could not process any of it` (exit 32). The Actions extractor filters to `.github/workflows/*.y(a)ml`, `**/action.y(a)ml` and `.github/reusable_workflows/**` (`actions/tools/autobuild.sh` in the CLI). CodeQL needs `CODEQL_ALLOW_INSTALLATION_ANYWHERE=true` when unpacked outside a standard path. Commands: scratch `gha-lint-extend/` (`sarif.py`, `sarif-summary.txt`).

```sh
codeql database create DB --language=actions --source-root=.
codeql database analyze DB codeql/actions-queries/0.6.41/codeql-suites/actions-security-extended.qls \
  --format=sarif-latest --output=out.sarif --additional-packs=PACKDIR
```

### 2. CodeQL on the 59-pair corpus
Query list: 26 queries ([query help index](https://codeql.github.com/codeql-query-help/actions/)); suites in the pack: `actions-code-scanning`, `-security-extended`, `-security-and-quality`, `-security-experimental`, `-all`, plus code-quality ones. Run on `fixtures/bad` and `fixtures/good` (60 files scanned each; `CodeQL scanned 60 out of 60`).

| suite | bad hits | twin false positives |
|---|---|---|
| code-scanning | 3 (perm-missing, secrets-toJSON, pin-vulnerable) | 0 |
| security-extended | 9 | 0 |
| security-and-quality | 10 (adds cond-unsound-block) | 0 |
| all, security-experimental | 10 / 9 | 0 / 0 |

Per detected fixture (rule id): perm-missing `actions/missing-workflow-permissions`; secrets-toJSON `actions/excessive-secrets-exposure`; pin-vulnerable `actions/vulnerable-action` and `actions/unpinned-tag`; pin-branch `actions/unpinned-tag`; trig-prt-checkout `actions/untrusted-checkout/medium`; inj-script, inj-title, comp-input-inject `actions/code-injection/medium`; cond-unsound-block `actions/if-expression-always-true/high`. Everything else (50 of 59) is missed, including `inj-head-ref`, `inj-github-env`, `artipacked`, `cache-poison-release`, `trig-workflow-run`, `perm-write-all`, `perm-root-write`, all concurrency, timeout, matrix, YAML and `action.yml` classes. All 9 detected defects are in `ci-testing/scratch/gha-lint-calibration/table.md` rows already caught by actionlint or zizmor; the 13 `uncaught_by_any` classes got 0 CodeQL hits. Raw: `gha-lint-extend/codeql-{bad,good}-*.sarif`.

### 3. CodeQL on the shapes the corpus lacks (new pairs, `fixtures/`)

| defect | actionlint | zizmor auditor | CodeQL (extended/all) | twin FP |
|---|---|---|---|---|
| `workflow_run` + `download-artifact` + `bash ./out/deploy.sh` (`art-poison`) | none | `dangerous-triggers`, `excessive-permissions` (generic) | `actions/artifact-poisoning/critical` | CodeQL none; zizmor `dangerous-triggers` also on the twin |
| `pull_request_target` labelled-gate checkout of `head.ref` + `./build.sh` (`toctou`, `toctou2` issue_comment, `toctou3` label+`npm install`) | none | `dangerous-triggers` | TOCTOU never fired; only `actions/untrusted-checkout/medium` | CodeQL medium fires on the twin (the twin still checks out PR code under `pull_request_target`, so it is a true positive; the twin is not safe) |
| secret written to a file then uploaded (`secret-artifact`) | none | `artipacked`, `template-injection`, `secrets-outside-env` | none (`actions/secrets-in-artifacts` did not fire) | n/a |
| PR-target checkout then `actions/cache` (`cache-prt`) | none | `dangerous-triggers` | `untrusted-checkout/medium` only; no cache-poisoning query | none on the pull_request twin |
| user text into `$GITHUB_ENV` (`envvar`) | `expression` | `template-injection` | `code-injection/medium` | none |

The TOCTOU query help names the preconditions (`pull_request_target`, mutable `head.ref`, an approval gate, later push) ([TOCTOU critical](https://codeql.github.com/codeql-query-help/actions/actions-untrusted-checkout-toctou-critical/)); the .ql also needs a `PoisonableStep` after the checkout and a recognised `ControlCheck`. Four shapes (environment gate, label-name gate, `contains(...labels...)` gate, `author_association` gate) did not satisfy it. Result: the TOCTOU claim is NOT MEASURED as working; an upstream-style fixture from the CodeQL repo's `actions/ql/test` would settle it ([tree](https://github.com/github/codeql/tree/main/actions/ql/src)).

Fleet noise (read-only local copy of `.github`, security-and-quality, 13-18 s each): `ocx-sh/conventions` 0; `ocx-sh/ocx` 2 and `grimoire-rs/grimoire` 1, all `untrusted-checkout/medium` ("unsafe checkout of untrusted pull request", `deep-repo.yml:212,275`, `verify-deep.yml:454`). Not triaged (`zout/fleet-codeql.txt`).

### 4. zizmor auditor on the GHA-GATE-06 config
Command: `zizmor --offline --config .github/zizmor.yml --persona=<p> --format=json --no-exit-codes .` on `bad` and `good` (config copied from `gha-lint-calibration/config/zizmor.yml`). Personas: regular is "high-signal, low-noise", pedantic adds code smells, auditor "everything ... including findings that are likely to be false positives" ([usage](https://docs.zizmor.sh/usage/)).

| persona / mode | bad findings | twin findings | runtime |
|---|---|---|---|
| pedantic offline | 37 | 6 | 0.02 s |
| auditor offline | 40 | 9 | 0.01 s |
| pedantic online | 45 | 9 | 2.4-5.6 s |
| auditor online | 48 | 12 | 1.8-2.4 s |

Auditor minus pedantic = exactly 3 findings in both directions, all `secrets-outside-env` (the audit shows only under auditor since 1.24.0; `GITHUB_TOKEN` never flagged; `rules.secrets-outside-env.config.allow` lists exempt names) ([audits](https://docs.zizmor.sh/audits/)). The 3 on the twins sit in fixtures that correctly use a repository secret without an `environment:` (`app-token-broad`, `hardcoded-cred`, `secrets-toJSON`): 3 of 3 are noise by design. Fleet scale (offline, no config, auditor, `zout/fleet-soe.txt`): 136 `secrets-outside-env` hits in 17 of 21 repos with workflows (largest `e2e-mirror` 46, `ocx` 20, `ocx-mirror` 13).
Decision: it cannot join the blocking gate: no per-line ignore for composite files, the fix is a platform-design change (environments) and the audit's own docs gate it behind auditor. It stays advisory as GHA-GATE-06 says.

### 5. Schema check against `github-action.json`
Schema: SchemaStore `src/schemas/json/github-action.json`, 31027 bytes, git blob `659b89cf` fetched 2026-12-11 ([schemastore](https://www.schemastore.org/github-action.json)). Command: `check-jsonschema --schemafile github-action.json action.yml` (0.40.0).

| planted defect | actionlint | zizmor | schema |
|---|---|---|---|
| composite output without `value` (`out-no-value`) | not run on actions | silent | `$.outputs.result: 'value' is a required property` |
| composite `post: cleanup.sh` | not run | silent | `$.runs ... is not valid under any of the given schemas` |
| composite `pre:`, `pre-if:`, `post-if:` | not run | not tested | all rejected |
| wrong key `deprecation-message` (the real key is camelCase `deprecationMessage`) | not run | silent | `Additional properties are not allowed ('deprecation-message' was unexpected)` |
| composite `run:` without `shell:` (`comp-no-shell`) | not run | `WARN ... failed to validate`, 0 findings | rejected (exit 1) |
| `using: node20` (`node20`) | not run | silent | accepted |
| `runs.image: docker://alpine:latest` | not run | `unpinned-images` | accepted |
| `::set-output` in `run:` | not run | `obsolete` n/a | accepted |
| `$/x` in composite `uses:` | not run | self-repository | accepted |

Twins (correct spelling, `value`, `node24`, digest image): 0 failures. The schema's `runs-javascript.using` enum is `["node12","node16","node20","node24"]`, while the GitHub docs list `node20` and `node24` ([metadata syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax)). Composite `post:` is documented only for JavaScript actions there. The brief's "deprecated kebab key" is not a real deprecation: GitHub's key is `deprecationMessage`, and the schema correctly rejects the kebab spelling. Evidence: `gha-lint-extend/cj-out.txt`, `fixtures/{bad,good}/actions/*`.

### 6. zizmor `unpinned-images` scope
Docs say it checks `container.image` values ([audits](https://docs.zizmor.sh/audits/#unpinned-images)) and name Workflow and Action types. Measured on `actions/*/action.yml` (`zact-out.txt`): `image: docker://alpine:latest` flagged at regular; `docker://alpine:3.20` flagged only at pedantic; `image: Dockerfile` not flagged; the digest twin is quiet. So `runs.image` is covered; the doc text alone would not say so.

### 7. Decisions
- GHA-GATE-12: stays CONSIDER; becomes SHOULD (repository level, hosted) for repositories with `workflow_run` plus `download-artifact`. Not in the local gate: local CodeQL cost is 20-25 s plus 770 MB for 0 additional detections on the corpus.
- GHA-GATE-06: unchanged. Auditor and `secrets-outside-env` stay non-blocking.
- GHA-GATE-10 / UNIT-05/09/11: add the schema check; it replaces the UNIT-05 and UNIT-11 greps and the `shell:` grep; keep the node and `::set-output` greps; UNIT-09 unaffected.

## Normative guidance candidates
1. **Run `check-jsonschema --schemafile <vendored github-action.json> $(git ls-files 'action.yml' ...)` in the gate (MUST).** Rationale: catches 4 classes both linters miss in 0.3 s. Verify: `git ls-files -z -- '.github/*' '*askfile*.y*ml' 'Makefile' '*.sh' | xargs -0 -r grep -n -E 'check-jsonschema[^|;]*github-action'` is non-empty.
2. **Vendor the schema file with its SchemaStore blob hash in a header comment or sidecar; never fetch it at gate time (SHOULD).** Rationale: a moving third-party schema changes verdicts silently. Verify: no `--schemafile http` match: `git ls-files -z | xargs -0 -r grep -n -E 'check-jsonschema[^|;]*--schemafile +https?://'` prints nothing.
3. **Drop the GHA-UNIT-05 (`value`) and GHA-UNIT-11 (`pre`/`post`/`pre-if`/`post-if`) greps once rule 1 runs (SHOULD).** Rationale: schema covers both, with fewer false matches. Verify: reading heuristic on the gate script.
4. **Keep the `node12|node16|node20` and `::set-output|::save-state` greps (MUST).** Rationale: the schema enum accepts all of them. Verify: GHA-GATE-10's grep still present.
5. **Never put `--persona=auditor` or `secrets-outside-env` in a blocking step (MUST).** Rationale: 136 fleet hits, 3 of 3 twin hits are noise. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'persona[= ]auditor'` hits only steps marked `continue-on-error: true` or a non-gate job.
6. **Enable CodeQL `actions` at repository level where any workflow has `workflow_run` and `download-artifact` (SHOULD).** Rationale: only tool that flags artifact poisoning (`actions/artifact-poisoning/critical`). Verify: `git ls-files -z '.github/workflows/*' | xargs -0 -r grep -l -E 'workflow_run'` and `... grep -l 'download-artifact'` share a file, then `gh api repos/OWNER/REPO/code-scanning/default-setup --jq .languages` contains `actions`.
7. **Do not claim TOCTOU coverage from CodeQL (MUST).** Rationale: 0 of 4 planted shapes fired. Verify: reading heuristic; a review claim cites a SARIF result id `actions/untrusted-checkout-toctou/`.
8. **Where a docker action sets `runs.image`, pin by digest and run zizmor at pedantic (SHOULD).** Rationale: `unpinned-images` flags tags only at pedantic. Verify: `git ls-files -z 'action.yml' 'action.yaml' ':(glob)**/action.yml' | xargs -0 -r grep -n -E 'image:[[:space:]]*.docker://' | grep -v -E '@sha256:[0-9a-f]{64}'` prints nothing.
9. **Print CodeQL under `did not run:` in the gate log when it is hosted only (SHOULD).** Rationale: GHA-GATE-11 requires named gaps. Verify: log contains `did not run:` with `codeql`.

## AI-agent angle
- Writes `deprecation-message` (kebab) by analogy with `pre-if`, `post-if`, `cache-dependency-path`: the key is camelCase `deprecationMessage`. Catch: schema check.
- Adds `post:` to a composite action, as JavaScript actions allow it: not valid. Catch: schema check.
- Declares composite `outputs:` with `description` only. Catch: schema check (`'value' is a required property`).
- Assumes zizmor's silence on an `action.yml` is a pass; only the shell-less composite WARNs. Catch: GHA-GATE-08 `failed to validate` grep plus schema.
- Treats CodeQL as a superset of zizmor. Measured: 9 of 59 versus zizmor's much larger set. Catch: reviewer cites the matrix, not the tool name.
- Uses `docker://alpine:3` believing it is pinned. Catch: rule 8 grep.

## Contested / evolving
- Whether `secrets-outside-env` should be on by default: zizmor moved it to auditor-only in 1.24.0 because platform limits make fixes hard; trend is toward keeping it opt-in (as of 2026-12).
- CodeQL `actions` query set grows by release (pack 0.6.41); the TOCTOU and cache-poisoning queries may fire on shapes this corpus lacks. Re-run the extended pairs at each pack bump.
- SchemaStore `github-action.json` lags GitHub: it still lists `node12` and `node16`; a schema-valid file can be runtime-invalid.
- NOT MEASURED: hosted CodeQL default setup behaviour, `--build-mode`/threat-model settings, and detection on GHES. Experiment: enable `actions` default setup on a scratch public repo and diff its alerts against the local SARIF.

## Sources
| URL | what | era | why |
|---|---|---|---|
| https://codeql.github.com/codeql-query-help/actions/ | query list (26) | 2026-12 | which queries exist |
| https://codeql.github.com/codeql-query-help/actions/actions-artifact-poisoning-critical/ | query help, precision very-high, severity 9 | 2026-12 | the only unique detection |
| https://codeql.github.com/codeql-query-help/actions/actions-untrusted-checkout-toctou-critical/ | TOCTOU preconditions | 2026-12 | fixture design |
| https://github.com/github/codeql/tree/main/actions/ql/src | query source tree | 2026-12 | Security, codeql-suites |
| https://github.com/github/codeql-cli-binaries/releases | CLI v2.27.6, 2026-11-24 | 2026-11 | version pin |
| https://docs.zizmor.sh/usage/ | personas, exit codes | zizmor 1.33 | persona definitions |
| https://docs.zizmor.sh/audits/ | audit catalogue incl. `secrets-outside-env`, `unpinned-images` | zizmor 1.33 | scope and persona gating |
| https://www.schemastore.org/github-action.json | JSON schema for `action.yml` | fetched 2026-12-11 | enum and required keys |
| https://github.com/SchemaStore/schemastore/blob/master/src/schemas/json/github-action.json | schema source, blob 659b89cf | 2026-12 | provenance |
| https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax | action metadata reference | 2026-12 | `deprecationMessage`, `using`, composite keys |
| `.agents/research/ci-testing.md` | existing consolidation, GHA-GATE-06/10/12 | 2026-12 | rules extended |
| `.agents/research/ci-testing/scratch/gha-lint-calibration/table.md` | 59-pair matrix | 2026-12 | baseline |
| `.agents/research/ci-gha-reuse.md` | GHA-UNIT-05/09/11 | 2026-12 | rules replaced |
| `~/.cache/research-lang/ci-tools/codeql-packs/.../codeql-suites/*.qls`, `Security/CWE-367/*.ql` | local pack source | 0.6.41 | suite membership, query logic |
