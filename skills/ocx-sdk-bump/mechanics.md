# Pin mechanics

Where each pin lives per SDK, and the commands that move it. [SKILL.md](SKILL.md) holds the order and the reasons.

These are the facts of each repository read on 2026-12-21. The repository's own `AGENTS.md` and task files win when they differ. Correct this file when you find a difference. Every command runs from the repository root under `ocx exec --`.

Contents: [Rust](#rust) · [Java](#java) · [Python](#python)

## Rust

Repository `ocx-sdk-rust`.

- Pin sites:
  - `ocx.toml`, the `sdkgen = "ghcr.io/ocx-sh/ocx/sdkgen:<tag>"` binding;
  - `Cargo.toml`, `[package.metadata.ocx-sdk]`, `sdkgen = "<ref>:<tag>@sha256:<index digest>"`;
  - `ocx.lock`, written by `ocx lock`.
- Regenerate: `ocx exec -- task sdkgen:generate` writes `src/generated/`. `task sdkgen:check` regenerates into an empty directory and diffs.
- Vendored with the generator:
  - `tests/conformance/`, from `crates/ocx_schema/contract/conformance`. No script re-vendors it. Replace the directory content with the content of the package's `SDKGEN_CORPUS` directory, added and removed files included. Then rewrite `PROVENANCE` so it lists exactly the vendored files as sorted `<sha256>  <path>` lines. The corpus `README.md` is a listed file.
  - `tests/fixtures/contract/`: `cli.json`, `errors.json` and `reports.json` from `crates/ocx_schema/tests/golden/`. It is the base of `task sdkgen:additive-proof`.
  - Both `PROVENANCE` files: `generator:` must equal the `Cargo.toml` record (`scripts/version_records.py` enforces it). `commit:` is information.
- Find the corpus directory: `ocx --format json package env <record>` has an `SDKGEN_CORPUS` row.
- Independent of the bump: `tests/fixtures/www-setup-knobs.toml`.
- Version records (`task scripts:records`):
  - `Cargo.toml` `tested-ocx`, `TESTED_OCX` in `src/bootstrap/mod.rs`, the core version of the `ocx` binding in `ocx.toml`, the README line "tested against `ocx` X.Y.Z" and `docs/reference/api.md`;
  - `Cargo.toml` `minimum-ocx` against `docs/reference/api.md`.
- Hand places that follow the generated surface:
  - `tests/api.rs`: command traits, `#[non_exhaustive]` on every public enum, the explicit list of root items;
  - `src/session/tests.rs`: every session name is a public variable;
  - `src/retry/tests.rs`: every command is classed once;
  - `src/conformance_tests.rs`: the floors `DECODE_FLOOR` and `SPAWN_FLOOR`, and the spawn case reader;
  - `tests/docs.rs` with `tests/docs/*.rs`: compiled guide examples;
  - the guides under `docs/guide/`.
- Gate order after the edits: `task sdkgen:check`, `task sdkgen:corpus-check`, `task scripts:records`, `task test:conformance`, `task test:unit`, `task test:docs`, `task family:check`, `task rust:semver`, `task lock:check`, `task sdkgen:additive-proof`.
- Full gate: `ocx exec -- task verify`. `task rust:semver` red on generated code means a major release.

## Java

Repository `ocx-sdk-java`.

- Pin sites:
  - `ocx.toml`, the `sdkgen` binding;
  - `gradle.properties`, `ocx-sdk.sdkgen=<ref>:<tag>@sha256:<index digest>`;
  - `ocx.lock`.
- Regenerate: `ocx exec -- task sdkgen:generate` writes `ocx-sdk/src/generated/java`. `task sdkgen:check` diffs.
- Vendored with the generator, all under `ocx-sdk/src/test/resources/`:
  - `conformance/`. Re-vendor with `python3 scripts/corpus_check.py vendor <SDKGEN_CORPUS dir> --commit <sha> --generator <full record>`. It rewrites the directory and its `PROVENANCE`.
  - `contract/`: `cli.json`, `errors.json` and `reports.json` from `crates/ocx_schema/tests/golden/`. Copy them by hand, then rewrite its sha256 lines and header.
  - `tables/mutating.txt`: extract it by hand from the `MUTATING` block of `crates/ocx_sdkgen/src/command_traits.rs`, one command path per line, whenever that block changed.
  - `task sdkgen:corpus-check` requires the `generator:` line of `conformance/PROVENANCE` and `contract/PROVENANCE` to equal `ocx-sdk.sdkgen`.
- Independent of the bump: `knobs/`, `cache/`, `serde/`, `JSONTestSuite/`.
- Version records (`task scripts:records`):
  - `ocx-sdk.tested-ocx` is the reference for the core version of the `ocx` binding in `[group.test.tools]`, the README line and the literal `Provision.testedOcx()` returns;
  - `ocx-sdk.minimum-ocx` must equal the generated `Contract.MINIMUM_OCX`, so set the property to the regenerated value;
  - the binding `ocx-previous` is the refused older build. It moves only when the minimum crosses it.
- Derived data: `ocx exec -- task api:generate` rewrites `site/api-data/` when a public generated type changed. `task api:check` decides.
- Hand places that follow the generated surface:
  - `ContractTablesTest`: hard-coded counts of public variables, commands, reports and roots, and the vendored mutating table;
  - `SettingClasses` in the Gradle plugin with `SettingClassesTest.everyPublicNameHasOneClass`: every public variable needs a class (owned, transport, result or secret), and the class decides whether the value enters a task's cache key;
  - `HintTable` with `HintTableTest`: one hint per error category;
  - `ProvisionParityTest`: knob rows against public variables;
  - the docs gates `doc_errors.py` and `doc_facts.py`: a new `with*` setter of `SelfSetupArgs` or `ConfigSetupArgs` must be named on `docs/reference/setup-inputs.md`;
  - the samples in `ocx-sdk-consumers` and `ocx-docs-examples`, which break only on a rename or removal.
- Gate order after the edits: `task lock:check`, `task sdkgen:check`, `task sdkgen:corpus-check`, `task scripts:records`, `task api:check`, `task api:test`, `task sdkgen:additive-proof`, `task test:basic`, `task plugin:functional -- --rows current`, `task test:integration`.
- Full gate: `ocx exec -- task verify`. `apiCompat` prints `SKIPPED` while `ocx-sdk.api-baseline` is empty. That is a gap, not a pass.

## Python

Repository `ocx-sdk-python`. Its page `docs/contributing/generated-layer.md` is the repository's own description of these steps.

- Pin sites:
  - `ocx.toml`, the `sdkgen` binding;
  - `pyproject.toml`, `[tool.ocx-sdk]`: `sdkgen = "<ref>:<tag>@sha256:<index digest>"` and `generated-sha256`, the digest of the generated tree;
  - `ocx.lock`.
- Move the record: after `ocx lock`, run `ocx exec -- task sdkgen:repin IMAGE=<ref>:<tag>@sha256:<index digest>`. It rewrites the record and the `generator:` line of both `PROVENANCE` files, leaves `commit:` alone, and then runs the regenerate-and-diff check.
- Regenerate: `ocx exec -- task sdkgen:generate` rewrites `src/ocx_sdk/_generated/` and `generated-sha256`. Commit both together. When the new build changes the output, the check at the end of `repin` names the differing files, and this task is the next step. That order is read from the task descriptions and was not run.
- `task sdkgen:digest-check` hashes the tree against `generated-sha256` and needs no generator.
- Vendored with the generator:
  - `tests/conformance/`, compared with the package's `SDKGEN_CORPUS` directory. The harness files at its top level (`conftest.py`, `_corpus.py`, `test_*.py`) are not vendored. Keep them.
  - `tests/fixtures/contract/`, compared with the `ocx` source at the commit its `PROVENANCE` records. When the contract documents changed in the range, copy them from the checkout at `<to>` and set `commit:` to `<to>`.
- Independent of the bump: `tests/fixtures/envmodel/`, `tests/fixtures/slug/` and the `www-setup` knob fixture.
- Version records (`task scripts:records`):
  - `tested-ocx` of `[tool.ocx-sdk]` is the reference for `TESTED_OCX` in `src/ocx_sdk/bootstrap.py`, the core version of the `ocx` binding in `[group.test.tools]`, the README line "Tested with ocx X.Y.Z." and `docs/reference/api.md`;
  - `minimum-ocx` against `docs/reference/api.md`.
- Hand places that follow the generated surface: the facades `types`, `env` and `contract`, and the re-export list in `src/ocx_sdk/__init__.py`. `task api:check` reports a change of the public surface. This list is shorter than the Rust and Java ones because it was not read test by test. Extend it after the first bump.
- Gate order after the edits: `task lock:check`, `task sdkgen:digest-check`, `task sdkgen:check`, `task sdkgen:corpus-check`, `task scripts:records`, `task api:check`, `task family:check`, `task sdkgen:additive-proof`, `task test:unit`, `task test:conformance`, `task test:integration`.
- Full gate: `ocx exec -- task verify`.
