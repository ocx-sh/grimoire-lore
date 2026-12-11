---
title: "Standard flag and short-letter census: 24 tools measured or read against the FAM-VOC registry"
topic: "Which spelling does the majority of widely used CLIs use for each common concept, what does each short letter mean in practice, and which FAM-VOC-01..20 registry choices does that census confirm, sharpen or contradict?"
agent: research follow-up (clijson wave 2, standard-flag-census)
model: claude-sonnet-5-5 (sonnet)
date_researched: 2026-12-11
sources_count: 29
scope: "12 requested tools walked locally (git, gh, cargo, uv, pip, npm, docker, curl, rg, jq, ruff, rustup) plus 4 extra (ocx, grim, tar, make) = 16 measured; 8 requested tools not installed (kubectl, terraform, go, aws, gcloud, az, helm, deno) read from official reference pages = 24 tools. Attaches to FAM-VOC-01..20 and the standard flag table in clijson-family-vocabulary.md."
---

# Standard flag and short-letter census

## Table of contents

- [Method and limits](#method-and-limits)
- [Summary](#summary)
- [Findings](#findings)
  - [1. Concept spellings](#1-concept-spellings)
  - [2. Short letters](#2-short-letters)
  - [3. Dangerous letters](#3-dangerous-letters)
  - [4. Against the GNU table and clig.dev](#4-against-the-gnu-table-and-cligdev)
  - [5. Ranked glossary](#5-ranked-glossary)
- [Effect on the existing ruleset](#effect-on-the-existing-ruleset)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Method and limits

- **Measured (16 tools).** `<tool> [subcommand...] --help` captured per walk (root plus 5 to 11 subcommands each; git 11, gh 9, cargo 10, uv 9, pip 7, npm 8, docker 10, ruff 6, rustup 7, ocx 13, grim about 40 via an existing walk dump plus 8 of mine, curl `--help all`, rg `--help`, jq, tar, make). Option-definition lines were parsed by a scratch script (`/tmp/claude-1000/s/645331188365/scratchpad/parse.py`, `census.py`, `c2.py`); selected rows were re-read by hand. A tool counts once per spelling however many subcommands carry it.
- **Read (8 tools).** kubectl, terraform, go, aws, gcloud, az, helm and deno are not installed. Reference pages were fetched; each is read at the page level of one command plus its global flags, not a full walk. Anything the page did not show is marked UNVERIFIED.
- **Limits.** Version-specific: git 2.43.0, gh 2.105.0, cargo 1.100.1, uv 0.13.9, pip 26.3, npm 11.20.0, docker 29.10.0, curl 8.5.0, jq 1.7, ruff 0.17.5, rustup 1.29.3, tar 1.35, make 4.3, rg 15.0.0, grim 0.16.0, ocx 0.6.8 (installed). Git help is man-page text, so git short letters were taken from `git commit/push/clean/clone/log` only. The census is of what flags exist; it does not weigh by usage frequency.
- **Tool classes.** Counts below use "of 24" only when all 24 are covered; otherwise "of 16 measured".

## Summary

1. **`--help`/`-h` is the only universal pair.** `-h` is help in 11 of 16 measured tools (cargo, curl, grim, jq, make, ocx, pip, rg, ruff, rustup, uv) and in kubectl, az, gcloud, helm; it is something else in docker (`run -h` = `--hostname`) and tar (`-h` = `--dereference`). Reserve `-h` for help: confirmed.
2. **Root version is `--version` in 14 of 15 measured tools that accept it, with a letter split.** `-V` works in cargo, uv, pip, curl, jq, ruff, rustup, grim, rg (9); `-v` prints the version in git, npm, docker, make and rustup (5). ocx rejects both `--version` and `-V` (it has an `ocx version` subcommand).
3. **`-v` is verbose in 9 of 12 measured tools that bind it (cargo, curl, git, ocx, pip, ruff, rustup, tar, uv) and version in docker and make; it is also invert-match (rg), volume (docker run), and gcloud's page lists `--version, -v`.** FAM-VOC-05's `-v` verbose, `-V` version is the measured majority.
4. **`--verbose` is the majority long spelling (11 of 24); the next most common "more detail" spelling is `--debug` (8 of 24: aws, az, docker, helm, make, pip, rg, plus cargo install where it means a build profile).** FAM-VOC's forbid of `--debug` "for verbosity" is contradicted for cloud and container tools, where `--debug` is a second, stronger level beside `--verbose`.
5. **`--quiet` beats `--silent` 11 to 4 of 24 and `-q` is quiet in 9 of 12 binding tools.** Confirmed. `-q` means "disable" in curl, `--jq` in gh, `--question` in make; gcloud documents `--quiet, -q` without a description on the page I read, so its assume-yes behaviour is UNVERIFIED here.
6. **`-f` has no majority: `--force` 4 (cargo install, docker, git, ocx) versus `--file` 4 (docker, make, rg, tar), plus kubectl `--filename`, helm `--values`, pip/uv `--find-links`, curl `--fail`, az `--force-deletion-types`.** Reserved-not-bound (R4) is the only choice the census supports.
7. **`-n` has no majority either: dry-run in git, cargo, make (and go prints commands without running them), no-cache in uv and ruff, namespace in kubectl and helm, line-number in rg, null-input in jq, netrc in curl, max-count in git log, no-verify in git commit.** FAM-VOC's `-n` = dry-run is a plurality only; the nearest siblings (uv, ruff) bind it to `--no-cache`.
8. **`-o` splits into destination versus format.** Destination: curl, docker build, grim, ocx, go, ruff (`--output-file`). Format: kubectl, helm, az. `-o json` guessed from kubectl on a destination-typed `-o` creates a file named `json`. FAM-VOC's `--output` = path is the GNU/clig reading and stays, but `-o` becomes a "dangerous letter" with an agent guard.
9. **`-l` is label or selector in 5 tools (docker run, gh, helm, kubectl, tar `--label` long only) and log-level in 2 (docker root, ocx).** FAM-VOC's family-wide `-l` = `--log-level` is contradicted by the tools agents know best.
10. **`-i` is interactive, ignore-case, include or index-url in 9 tools; `--identifier` is spelled `-i` in exactly one (ocx).** FAM-VOC's `-i` = `--identifier` has no census support.
11. **`-p` is package, port, project, publish, python, patch, parallel, preview, prerelease, password; `--platform` has no short anywhere measured.** FAM-VOC's `-p` = `--platform` has no census support.
12. **`-c` is config in ocx, git (`-c key=value`), deno, curl (as `-K`); constraint in pip and uv; context in docker; cookie-jar in curl.** `-c` = `--config` is a plurality of about 3 of 24 and contested, not a standard.
13. **Working directory is the most consistent gap in the registry: `-C` (git, make, tar, go, cargo nightly), `--directory` (make, tar, uv), `-chdir` (terraform) in 7 of 24 tools; the registry has no row.** uv spends `-C` on `--config-setting`, so `-C` is only safe where `--directory` is not already bound to something else.
14. **`--dry-run` is valued in kubectl (`none|server|client`) and helm (`[=client|server]`) and boolean elsewhere (9 measured).** The registry row types it `bool`; the cloud-native tools type it as a string.
15. **`--frozen` has three meanings among tools that carry it: cargo `--locked` plus `--offline`, uv "sync without updating the lock file", ocx "locked, network still reachable".** Pinning Cargo semantics (FAM-VOC-09) is right but is not the practice of the closest sibling (uv).
16. **`--no-input` is spelled five ways (pip `--no-input`, terraform `-input=false`, aws `--no-cli-auto-prompt`, az `--yes`, gcloud `--quiet`) and appears once in 16 measured tools.** The registry calls `--non-interactive` a synonym of `--yes`; the census shows `--yes` (answer a prompt) and `--no-input` (never prompt) are different concepts, as clig.dev lists them separately.
17. **`--timeout` has two grammars: unit-suffixed duration (kubectl, helm, terraform `-lock-timeout=3s`) and integer or fractional seconds (pip, aws, az, curl).** ARGS-VAL's `30s` is the Kubernetes/Terraform half; no spelling majority exists (`--timeout` appears in 4 of 24).
18. **`--profile` has four unrelated meanings (cargo build profile, rustup install profile, aws credentials profile, kubectl pprof capture) and `--tag` has four (docker, cargo, npm, uv) where grim retired it.** Add both to the registry as "reserved, one meaning per tool" candidates.
19. **Valued `--version` below the root exists in cargo install and helm install.** FAM-VOC-02 and R6 forbid it for new flags; the census shows it is established practice in the package-tool class, so the rule is a family choice with precedent against it, not a standard.
20. **Single-dash long flags (go `-n -x -p`, terraform `-out`, `-var`, `-lock=false`) exist in 2 of 24 tools.** A parser that normalises `-x` to a short letter will mislead on them; the census scripts treat them as out of scope.

## Findings

### 1. Concept spellings

Counts are per tool, "of 24" unless stated. Sources: measured help files (listed in the Sources table as M1..M16) and fetched pages (W1..W11).

| Concept | Majority spelling (count) | Other spellings (count) | Notes and evidence |
|---|---|---|---|
| verbose | `--verbose` 11 (cargo, curl, gh, git, ocx, pip, ruff, rustup, tar, uv, az) | `--debug` 8; gcloud `--verbosity=LEVEL`; helm/aws `--debug` only; docker `-D/--debug` + `--log-level` | `cargo build -v` "Use verbose output (-vv very verbose)"; az: "`--verbose` Increase logging verbosity. Use `--debug` for full debug logs." [W3](https://learn.microsoft.com/en-us/cli/azure/group) |
| quiet | `--quiet` 11 | `--silent` 4 (curl, gh, make, ruff); az `--only-show-errors` | `ruff check -q, --quiet` and `-s, --silent` both exist: ruff accepts both spellings |
| help | `--help` 19 | terraform `-help`, go `go help`, deno UNVERIFIED | `-h` is `--help` in 15, other in docker run (`-h, --hostname string`) and tar (`-h, --dereference`) |
| version | `--version` ~20 | helm/kubectl also take `--version` as a valued flag | measured run table in finding 2.1 |
| output destination | `--output` (path) 6: curl, git, docker, grim, ocx, go `-o` | `--output-file` ruff, `--out-dir` uv, `--target-dir` cargo, `--dest` pip, `--out` grim | curl: `-o, --output <file> Write to file instead of stdout`; go: "-o forces build to write the resulting executable or object to the named output file or directory" [W6](https://pkg.go.dev/cmd/go) |
| output format | `--format` 7 (docker, git, grim, ocx, pip, tar, gcloud) | `--output FORMAT` 4 (kubectl, helm, az, aws), `--output-format` ruff, uv; `--message-format` cargo | kubectl `-o, --output string  Output format. One of: (json, yaml, ...)` [W1](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/); az `--output -o  Output format ... json, jsonc, none, table, tsv, yaml, yamlc` [W3](https://learn.microsoft.com/en-us/cli/azure/group); aws `--output` accepts `json, text, table, yaml, yaml-stream, off` [W4](https://docs.aws.amazon.com/cli/latest/reference/) |
| json output | `--json` 5 measured (curl, gh, npm, ocx, rg) | `--format json` (docker, gcloud), `-o json`, `--output json`, terraform `-json`, go `-json` | not one meaning: gh `--json fields` (valued field list), curl `--json <data>` (an HTTP request body), rg `--json` (boolean output mode) |
| dry run | `--dry-run` 11 (9 measured: cargo, gh, git, grim, make, npm, ocx, pip, uv; kubectl, helm valued) | `--check` 7 (verify, not preview), `--what-if` (make), `-n`/`--just-print` make, `-n` go | kubectl: `--dry-run string[="unchanged"]` "Must be none, server, or client"; helm `--dry-run string[="unset"]` |
| force | `--force` 8 (cargo install, docker, git, grim, ocx, rustup, uv, kubectl) | helm `--force-replace`, `--force-conflicts`; git `--force-with-lease`; az `--force-deletion-types` | kubectl: `--force  If true, immediately remove resources from API and bypass graceful deletion` |
| yes / assume-yes | `--yes` 3 (grim, pip, az) | npm `-y` (init), apt `--assume-yes`; helm none | `pip uninstall -y, --yes  Don't ask for confirmation`; `az group delete --yes -y  Do not prompt for confirmation` |
| no-input | none (1 each) | pip `--no-input`; terraform `-input=false`; aws `--no-cli-auto-prompt`; gcloud `--quiet` (UNVERIFIED description) | clig.dev lists `--no-input` as a standard flag distinct from `-y` |
| config file | `--config` 8 (cargo, curl, docker, git, grim, ocx, ruff, deno) | pip `--config-settings` (build settings, other meaning), uv `--config-file`, kubectl `--kubeconfig`, aws via env, gcloud `--configuration` (a named config, not a file) | docker `--config string  Location of client config files` (a directory) |
| working directory | `-C`/`--directory` 7 (git `-C`, make `-C`, tar `-C`, go `-C`, cargo `-C` nightly, uv `--directory`, terraform `-chdir`) | `--cwd` 0, `--manifest-path` cargo (file), `--workdir` docker (inside container), `--prefix` pip/npm | make: `-C DIRECTORY, --directory=DIRECTORY`; tar: `-C, --directory=DIR change to directory DIR`; go "-C dir: Change to dir before running the command"; terraform "`-chdir` ... a different working directory" |
| color | `--color WHEN` 9 (cargo, git, grim, ocx, rg, ruff, uv, helm, aws) | `--no-color` 4 (git, pip, terraform `-no-color`, + curl none) | helm: `--color string`, `--colour string`; aws `--color` on/off/auto |
| jobs / parallelism | `--jobs`/`-j` 4 (cargo, git, make, ocx) | `--threads` 2 (ocx, rg), `--parallel` curl, go `-p`, terraform `-parallelism` | rg: `-j NUM, --threads=NUM`; make: `-j [N], --jobs[=N]  infinite jobs with no arg` |
| timeout | `--timeout` 4 (pip, kubectl, helm, az wait) | `--request-timeout` kubectl, `--connect-timeout`, `--max-time` curl (`-m`), `--cli-read-timeout` aws, `-lock-timeout` terraform | kubectl "`--timeout duration`"; aws "`--cli-read-timeout` (int) ... seconds"; curl `-m, --max-time <fractional seconds>` |
| offline | `--offline` 4 (cargo, grim, ocx, uv) | pip/uv `--no-index`, deno `--cached-only`/`--no-remote` | cargo: `--offline  Run without accessing the network` |
| locked / frozen | `--locked` 3 and `--frozen` 3 | deno `--frozen-lockfile`, npm `--package-lock-only` | cargo: `--frozen  Equivalent to specifying both --locked and --offline`; uv: `--frozen  Sync without updating the uv.lock file`; ocx `--frozen` "Unlike --offline and Cargo's ..." |
| all | `--all` 8 | `--all-namespaces` kubectl (`-A`), `--workspace` cargo/uv | kubectl quick reference: "`-A` shorthand for `--all-namespaces`" [W11](https://kubernetes.io/docs/reference/kubectl/quick-reference/) |
| recursive | `--recursive` 2 measured (git, a cargo subcommand: meaning UNVERIFIED) + kubectl `-R` = 3 | `--recurse-submodules` git, `--depth` | kubectl: `-R, --recursive Process the directory used in -f` |
| filter / selector | `--filter` 2 measured (docker, git) | kubectl `--selector -l`, ruff `--select`, `--query` (aws, az, JMESPath), `--jq` (gh) | kubectl: `-l, --selector string  Selector (label query) to filter on` |
| limit | `--limit` 3 (gh `-L`, grim, gcloud UNVERIFIED) | `--max-count` 2 (git `-n`, rg `-m`), docker `--tail`/`-n`, `--max-depth` rg | gh: `-L, --limit int Maximum number of items to fetch (default 30)` |
| include / exclude | `--exclude` 6 / `--include` 5 | `--glob` 2, `--ignore` ruff, `--exclude-from` tar | no majority collision found; `-i` as `--include` (curl, gh, git) conflicts with `--ignore-case` |
| tag / label | `--tag` 4 (cargo, docker, npm, uv) / `--label` 4 (docker, gh, tar, helm `-l --labels`) | az `--tags` (space-separated), `--annotation` | `-t` = tag in docker only |
| name | `--name` 3 (docker, grim, az `-n`) | `--bin`, `--package` | az: `--name --resource-group -g -n` |
| debug / log-level | `--debug` 8 | `--log-level` 4 (docker, grim, ocx, deno UNVERIFIED), `--verbosity` gcloud, `--trace` 3 (curl, make, rg) | docker root: `-l, --log-level string`, `-D, --debug` |
| profile | `--profile` 4, four unrelated meanings | aws credentials profile, cargo `--profile` build profile, rustup `--profile` toolchain profile, kubectl pprof | aws: "`--profile` Use a specific profile from your credential file"; kubectl: "`--profile` Name of profile to capture. One of (none|cpu|heap|...)" |
| token | `--token` 2 (uv, kubectl) | `--password`, `--username`, `--user`; grim/ocx/docker `--password-stdin` | kubectl: `--token string Bearer token for authentication to the API server` |

Measured excerpts used above (full lines): `docker --help`: `-v, --version  Print version information and quit`, `-D, --debug  Enable debug mode`, `-l, --log-level string  Set the logging level`; `ocx --help`: `-c, --config <FILE>`, `-g, --global`, `-r, --remote`, `-q, --quiet`, `-l, --log-level <LOG_LEVEL>`, `--frozen`; `uv sync --help`: `-n, --no-cache`, `-p, --python`, `-U, --upgrade`, `-C, --config-setting`, `-i, --index-url`, `-f, --find-links`, `--frozen  Sync without updating the uv.lock file`; `git push --help`: `-n, --dry-run`, `-f, --force`, `-d, --delete`, `-o <option>, --push-option`, `-u, --set-upstream`; `git commit --help`: `-n, --[no-]verify`, `-F <file>`, `-C <commit>`, `-c <commit>`, `-i, --include`, `-o, --only`, `-v, --verbose`.

### 1.1 Root `--version`, measured

```
git --version => git version 2.43.0      git -v => git version 2.43.0      git -V => unknown option: -V
gh  --version => gh version 2.105.0      gh -V/-v => unknown shorthand flag
npm --version => 11.20.0                 npm -v => 11.20.0                  npm -V => npm <command>
docker --version => Docker version 29.10.0      docker -v => same           docker -V => unknown shorthand flag: 'V'
cargo -V/--version => cargo 1.100.1      cargo -v => Rust's package manager (help)
uv/pip/curl/jq/ruff/rustup -V and --version => version      jq -v => Unknown option; uv -v / ruff -v => requires a subcommand
rustup -v => rustup 1.29.3                (both -v and -V print the version)
make -v/--version => GNU Make 4.3        make -V => invalid option
tar --version => tar (GNU tar) 1.35      tar -V requires an argument
ocx --version/-V/-v => error: unexpected argument     grim --version/-V => grim 0.16.0   grim -v => error: unexpected argument
```

Result: `--version` accepted by 14 of the 15 measured tools that have a root (all except ocx; rg `-V` assumed from `--help`, not run). `-V` prints the version in cargo, uv, pip, curl, jq, ruff, rustup, grim, rg (9). `-v` prints the version in git, npm, docker, make, rustup (5), and means verbose in curl, ruff (as flags after a command), pip, tar. These runs were measured directly.

### 2. Short letters

Measured and read bindings. A cell lists meaning and tools; "(r)" marks a tool read from docs rather than measured. Counts are tools, not flags.

| Letter | Meanings seen (tool count) | Plurality | Conflict level |
|---|---|---|---|
| `-a` | all: docker ps, gh, git commit (3) + `-A` kubectl alias; append: curl, git; text: rg; attach: docker; assignee: gh | all (3) | medium |
| `-b` | branch: git, gh; body: gh; cookie: curl; byte-offset: rg | branch | medium |
| `-c` | config: ocx, git (`key=value`), deno (r); constraint: pip, uv; context: docker; cookie-jar: curl; compact-output: jq; count: rg; clear: uv | config (3) vs constraint (2) | high |
| `-d` | data: curl; detach: docker; draft: gh; delete: git push; dest: pip; max-depth: rg; diff: tar | none | high |
| `-e` | editable: pip, uv; env: docker; editor: gh; edit: git; exit-status: jq; exit-zero: ruff; regexp: rg; referer: curl | editable (2) | high |
| `-f` | force: cargo install, docker, git, ocx (4); file: docker, make, rg, tar (4), kubectl `--filename` (r), helm `--values` (r); find-links: pip, uv; fail: curl; fill: gh; raw-field: gh | tie force/file | very high |
| `-g` | global: grim, ocx, npm; group: ocx; generate-name: helm (r); resource-group: az (r); glob: rg | global | medium |
| `-h` | help: 15; hostname: docker run; dereference: tar | help | low (reserve) |
| `-i` | include: curl, gh, git; interactive: docker, git; ignore-case: git, rg; index-url: pip, uv; identifier: ocx; ignore-errors: make | none | very high |
| `-j` | jobs: cargo, git, make; threads: ocx, rg; join-output: jq; bzip2: tar; junk-session-cookies: curl | jobs (3) | low |
| `-k` | insecure: curl; keep: git; keep-going: make; kind: grim; kustomize: kubectl (r); keep-old-files: tar | none | medium |
| `-l` | label/selector: docker run, gh, helm (r), kubectl (r) (4); log-level: docker root, ocx (2); local: git, pip; list: tar, git; location: az (r) | label | high |
| `-m` | message: git; max-time: curl; memory: docker; milestone: gh; manifest-path: cargo; max-count: rg; metadata: ocx | none | high |
| `-n` | dry-run: git, cargo, make (3); no-cache: uv, ruff; namespace: kubectl (r), helm (r); name: grim, az (r); line-number: rg; null-input: jq; netrc: curl; max-count: git log; no-verify: git commit; no-checkout: git clone; tail: docker logs; notes: gh; seek: tar; print commands without running: go (r) | dry-run family ~4 | very high |
| `-o` | output file/path: curl, docker build, grim, ocx, go (r), ruff `--output-file`, uv `--out-dir` (4 to 7); output format: kubectl (r), helm (r), az (r); only-matching: rg; only: git; push-option: git; origin: git clone | destination 5 vs format 3 | very high |
| `-p` | package: cargo, kubectl no; port (clig.dev); project: gh; publish: docker; python: uv; patch: git; platform: none; password: uv; parallel: go (r), preview: gh; prune: git; preserve-permissions: tar | none | very high |
| `-q` | quiet: 9 measured + gcloud (r); disable: curl; jq: gh; question: make | quiet | low |
| `-r` | release: cargo; requirements: pip, uv; reviewer: gh; raw-output: jq; remote: ocx; range: curl; replace: rg; recursive: git/GNU | none | high |
| `-R` | recursive: kubectl (r); repo: gh; raw-input: jq; remote-time: curl; no-builtin-variables: make | none | medium |
| `-s` | silent: curl, make, ruff; server: kubectl (r); short: git; size: docker; state: gh; slurp: jq; subscription: az `-s` (r, via `az account set -s`) | silent | medium |
| `-t` | target: pip, rustup, uv; template: gh, git; tag: docker; tty: docker; title: gh; type: rg; list: tar; token: uv | none | high |
| `-u` | user/username: curl, docker, gh, grim, ocx, uv (6); upstream: git push; update: tar; unrestricted: rg; upgrade: no | user | low |
| `-v` | verbose: 9; version: docker, make, gcloud (r); volume: docker run; invert-match: rg | verbose | high |
| `-V` | version: 9; label: tar | version | low |
| `-w` | workspace: cargo; write-out: curl; workdir: docker; web: gh; watch: ruff; ignore-all-space: git | none | high |
| `-x` | proxy: curl; line-regexp: rg; extract: tar; print-commands: go (r); exclude: unrelated | none | high |
| `-y` | yes: pip uninstall, az (r), npm init; speed-time: curl | yes | low |
| `-z` | gzip: tar; search-zip: rg; time-cond: curl; null: git | gzip | medium |
| `-A` | allow-all: deno (r); all-namespaces: kubectl (r); allow lint: cargo; after-context: rg; user-agent: curl; author: gh; catenate: tar | none | very high |
| `-C` | chdir: git, make, tar, go (r), cargo nightly; config-setting: pip, uv; context: rg; continue-at: curl; color-output: jq | chdir (5) | high (uv, curl) |
| `-D` | debug: docker; deny: cargo; dump-header: curl | none | medium |
| `-E` | extended-regexp: git; cert: curl; encoding: rg; eval: make; save-exact: npm | none | high |
| `-F` | fixed-strings: git, rg; features: cargo `-F`; file: git commit; field: gh; form: curl | fixed-strings (2) | high |
| `-H` | header: curl, gh; host: docker; with-filename: rg; head: gh | header (2) | medium |
| `-I` | head: curl; ignore-installed: pip; include-dir: make; no-filename: rg | none | medium |
| `-K` | config: curl; kubeconfig: no | one | low |
| `-L` | location: curl; limit: gh; follow: rg; modules path: jq | none | medium |
| `-M`, `-N`, `-O`, `-P`, `-Q`, `-R`, `-S`, `-T`, `-U`, `-W`, `-X`, `-Y`, `-Z`, `-B`, `-G`, `-J` | each 3 or more unrelated meanings (see raw table in the scratch run `census.out`) | none | uppercase letters are free per tool and meanings are not shared |

Evidence for each cell is the measured help line (examples: `gh pr create -f, --fill`, `curl -f, --fail`, `curl -n, --netrc`, `uv -n, --no-cache`, `ruff check -n, --no-cache`, `make -n, --just-print, --dry-run`, `cargo update -n, --dry-run`, `cargo publish -n, --dry-run`, `rg --threads`, `tar -C, --directory`, `jq -n, --null-input`, `docker run -l, --label list`, `ocx -l, --log-level`, `pip -V, --version`). kubectl's page for `apply` gives `-f, --filename`, `-k, --kustomize`, `-l, --selector`, `-n, --namespace`, `-o, --output`, `-R, --recursive`, `-s, --server`, `-h, --help` and nothing else with a short letter [W1](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/). Helm install gives `-g, --generate-name`, `-l, --labels`, `-o, --output`, `-f, --values`, `-n, --namespace` [W5](https://helm.sh/docs/helm/helm_install/).

### 3. Dangerous letters to reserve

Ranked by the number of distinct meanings observed and by whether one meaning is destructive.

1. **`-f`** (force vs file; 4 vs 4). A wrong guess at `-f` either deletes or reads the wrong thing. Keep reserved and unbound.
2. **`-n`** (dry-run vs no-cache vs namespace vs name vs line-number). The wrong guess on a mutating command either runs it or pins a namespace. Keep `-n` = `--dry-run` for new tools (plurality, clig.dev), exempt grim's `-n --name`.
3. **`-o`** (destination vs format). An agent used to `kubectl -o json` that types `tool -o json` against a path-typed `-o` writes a file named `json`. Mitigate with FAM-VOC-21.
4. **`-i`** (interactive/include/ignore-case/index-url/identifier): free of census support for `--identifier`.
5. **`-p`** (10 meanings; platform none).
6. **`-A`**, **`-C`**, **`-e`**, **`-t`**, **`-d`**, **`-r`**: 5 or more meanings each.
7. **`-v` and `-V`**: `-v` is verbose or version; the family binds both consistently.
8. **`-x`**, **`-k`**: `-k` is `--insecure` in curl, which an agent could carry; keep `-k` tool-local only for non-security meanings (grim `-k` = `--kind` is harmless but note the curl hazard).
9. **`-y`**: safe (yes in pip, az, npm; curl's `-y` is a speed-time rarity).

### 4. Against the GNU table and clig.dev

GNU's option table lists `all` -a (du, ls, nm, stty, uname, unexpand), `archive` -a (cp), `force` -f (cp, ln, mv, rm) and `interactive` -i (cp, ln, mv, rm); -e (m4); -p (xargs), and says quiet and silent should each be accepted as a synonym of the other [W7](https://www.gnu.org/prep/standards/html_node/Option-Table.html). My fetch returned a condensed summary of the page, not the full table: individual entries for `dry-run`, `jobs`, `output`, `verbose`, `version`, `recursive` and the exact short-letter column are UNVERIFIED in this follow-up and must be read from the page before a rule cites them.

clig.dev's standard flag list reads `-a/--all`, `-d/--debug`, `-f/--force`, `--json`, `-h/--help` ("should only mean help"), `-n/--dry-run`, `--no-input`, `-o/--output` ("Output file"), `-p/--port`, `-q/--quiet`, `-u/--user`, `--version`, and "`-v`: this can often mean either verbose or version" [W8](https://clig.dev/).

Registry comparison: where the registry and clig.dev disagree, the census sides with the registry on `-f` (force vs file split), `-v`, `-q`, `-h`, `-o` = destination; it sides with clig.dev against the registry on `--no-input` (missing) and `-d`/`--debug` (registry forbids `--debug` for verbosity; clig lists it as a standard flag); the registry's `-f` reserved choice diverges from both GNU and clig (`-f` = force) and is justified only by the 4:4 tie and the destructive risk.

### 5. Ranked glossary

Rank = tools using the spelling for that concept. Confidence: H = measured in 3 or more tools or confirmed by two primary sources; M = 2; L = 1 or docs only.

| Rank | Concept | Spelling | Short | Count | Conf |
|---|---|---|---|---|---|
| 1 | help | `--help` | `-h` | 19 | H |
| 2 | version (root) | `--version` | `-V` (9) / `-v` (5) | 20 | H |
| 3 | verbose | `--verbose` | `-v` (9) | 11 | H |
| 4 | quiet | `--quiet` | `-q` (9) | 11 | H |
| 5 | color | `--color WHEN` | none | 9 | H |
| 6 | dry run | `--dry-run` (bool in 9, valued in 2) | `-n` (3) | 11 | H |
| 7 | force | `--force` | `-f` (4 of 8) | 8 | H |
| 8 | config file | `--config` | `-c` (3) | 8 | H |
| 9 | all | `--all` | `-a` (3) | 8 | M |
| 10 | debug | `--debug` | `-D` (docker), `-d` (make) | 8 | M |
| 11 | output destination | `--output` | `-o` (5) | 6 | H |
| 12 | exclude | `--exclude` | none | 6 | M |
| 13 | include | `--include` | `-i` (3) | 5 | M |
| 14 | jobs | `--jobs` | `-j` (3) | 4 | H |
| 15 | offline | `--offline` | none | 4 | H |
| 16 | tag | `--tag` | `-t` (docker only) | 4 | M |
| 17 | yes | `--yes` | `-y` | 3 | M |
| 18 | locked | `--locked` | none | 3 | M |
| 19 | frozen | `--frozen` | none | 3 (3 meanings) | M |
| 20 | limit | `--limit` | `-L` (gh) | 3 | L |
| 21 | working directory | `-C`/`--directory` | `-C` (5) | 7 | H |
| 22 | timeout | `--timeout` | none | 4 | L (two grammars) |
| 23 | no-input | `--no-input` | none | 1 | L |
| 24 | profile | `--profile` | none | 4 (4 meanings) | M |

## Effect on the existing ruleset

| Rule ID | Verdict | Exact new rule text proposed | Evidence |
|---|---|---|---|
| FAM-VOC-01 (registry file) | CONFIRMED | no change | no tool among the 24 ships a machine registry of its own short letters; kubectl's convention page is prose [W9] |
| FAM-VOC-02 (one name, one type) | SHARPENED | Add: "A registered boolean `--dry-run` is never also a valued flag in the same tool. When interoperating with a valued Kubernetes-style `--dry-run=client\|server`, the family tool spells the value flag `--dry-run-mode`." | kubectl `--dry-run string[="unchanged"]`, helm `--dry-run string[="unset"]` vs 9 measured booleans |
| FAM-VOC-02 / R6 (valued `--version` below root) | CONTRADICTED | Keep the ban for new flags but record: "A valued `--version` is established practice in cargo install and helm install; the family bans it because agents also type `--version` as the root probe, not because the ecosystem agrees." | `cargo install --version <VERSION> Specify a version to install`; helm install `--version string` |
| FAM-VOC-03 forbid `--threads` | SHARPENED | Forbid list keeps `--threads` but add "rg `--threads` (`-j NUM`) and ocx's own `--threads` show the synonym already exists; the registry must decide per tool". | `rg -j NUM, --threads=NUM`; cargo, git, make, ocx use `--jobs` |
| FAM-VOC-03 forbid `--silent` (for `--quiet`) | SHARPENED | "`--quiet` is canonical; `--silent` is accepted as a hidden alias only where the tool already ships it (curl, ruff, make). GNU treats the two as synonyms." | `--quiet` 11 of 24, `--silent` 4; ruff accepts both; GNU option table [W7] |
| FAM-VOC-03 forbid `--debug` "for verbosity" | CONTRADICTED | "`--debug` is allowed as a boolean that enables diagnostic trace output, distinct from `-v` count (more detail) and `--log-level` (threshold). It never replaces `--verbose`." | `--debug` in aws, az, docker `-D`, helm, make `-d`, pip, rg; az: "`--debug` Increase logging verbosity to show all debug logs" and "`--verbose` Increase logging verbosity" [W3] |
| FAM-VOC-04 (short letters registered) | SHARPENED | Add the "dangerous letters" tier: `-f` reserved; `-n`, `-o`, `-i`, `-p`, `-c`, `-l`, `-A`, `-C` each carry a one-line `why` in the registry listing the competing meanings. | finding 3 |
| FAM-VOC-04 `-i` = `--identifier` | CONTRADICTED | "Unbind `-i`. `-i` is reserved because it means interactive, ignore-case, include or index-url in 9 of 16 measured tools. `--identifier` has no short." | `-i` rows: curl, gh, git (include); docker, git (interactive); git, rg (ignore-case); pip, uv (index-url); ocx only for identifier |
| FAM-VOC-04 `-p` = `--platform` | CONTRADICTED | "Unbind `-p`. `--platform` has no short." | `-p`: cargo `--package`, docker `--publish`, gh `--project`, git `--patch`, uv `--python`; no tool binds `--platform` to a letter |
| FAM-VOC-04 `-l` = `--log-level` | CONTRADICTED | "Unbind `-l` family-wide: it means label or selector in docker run, gh, helm, kubectl. ocx keeps `-l` as a tool-local exemption until its next major line (ARGS-EVO-05)." | `docker run -l, --label list`; `gh pr create -l, --label name`; kubectl `-l, --selector`; helm `-l, --labels`; docker root `-l, --log-level` is the only counterpart |
| FAM-VOC-04 `-c` = `--config` | SHARPENED | "Keep `-c` = `--config` only as `bound-weak`; list the `-c` = `--constraint` meaning in pip and uv and git's `-c key=value` in the `why`." | `-c` config: ocx, git (inline), deno; constraint: pip, uv; context: docker |
| FAM-VOC-04 `-n` = `--dry-run` | SHARPENED | "`-n` = `--dry-run` is the plurality (git, cargo, make, clig.dev); list `-n` = `--no-cache` in uv and ruff and `-n` = `--namespace` in kubectl and helm in the `why`." | `uv -n, --no-cache`; `ruff check -n, --no-cache`; kubectl `-n, --namespace`; `cargo update -n, --dry-run`; `make -n, --just-print, --dry-run` |
| FAM-VOC-05 (`-h -V -v`) | CONFIRMED | no change; add: "`-v` is also the version probe in git, npm, docker, make; a family tool that rejects `-v` as version must exit with the usage class, never print the version." | measured runs (finding 1.1): `git -v`, `npm -v`, `docker -v`, `make -v` print versions |
| FAM-VOC-06 (`--force` no short) | SHARPENED | "The family's choice diverges from 4 of the 8 tools that carry `--force` (cargo install, docker, git, ocx bind `-f`); `-f` is also `--file` in 4 others. Record this as a house decision." | `git push -f, --force`, `cargo install -f, --force`, `docker rm -f`; make/rg/tar `-f` = file |
| FAM-VOC-07 (`--config` vs `--project`) | SHARPENED | Add a "whose file?" counterexample row: docker `--config` = a directory of client configs; kubectl `--kubeconfig` is the file. | `docker --config string Location of client config files`; kubectl `--kubeconfig` |
| FAM-VOC-08 (`--dry-run` vs `--check`) | CONFIRMED | no change | `--check` is a verify in ruff, cargo fmt, docker build (7 tools); `--dry-run` is a preview in 11 |
| FAM-VOC-09 (`--locked`/`--frozen`) | SHARPENED | "`--frozen` = `--locked` plus `--offline` is Cargo's meaning. uv's `--frozen` ('Sync without updating the uv.lock file') and ocx's differ, so an adopter that ships `--frozen` with another meaning sets an exemption row; prefer `--locked` for the lock-must-not-change meaning." | `cargo build --frozen Equivalent to specifying both --locked and --offline`; `uv sync --frozen Sync without updating the uv.lock file` |
| FAM-VOC-12 (value names) | CONFIRMED | no change | no tool beyond clap/click tools tests value names |
| standard flag table `--output -o` | SHARPENED | See FAM-VOC-21 candidate. | `-o` format: kubectl, helm, az; destination: curl, docker, grim, ocx, go |
| standard flag table `--yes` forbids `--non-interactive` | CONTRADICTED | "`--yes` answers a prompt; `--no-input` never prompts. `--non-interactive` is not a synonym of `--yes`; add a separate row `--no-input` (bool, no short)." | clig.dev lists `--no-input` and `-f`, not `--yes`; pip `--no-input`; terraform `-input=false`; az `--yes`/`-y` |
| standard flag table `--timeout` (ARGS-VAL duration) | SHARPENED | "`--timeout <DURATION>` with a unit suffix; a tool that must also accept bare seconds documents the unit in the help." | kubectl/helm/terraform use a unit duration; pip/aws/az/curl use seconds |
| standard flag table `--jobs` (0 = all) | SHARPENED | "`-j N`; absent value means all logical cores only if the tool documents it (make: `-j [N]` infinite with no arg)." | `make -j [N], --jobs[=N]`; cargo `-j, --jobs <N> defaults to # of CPUs` |
| standard flag table `--user`/`--username` | SHARPENED | "`--username` is the family spelling for registry login; `--user` is the majority spelling for an end-user identity (curl, docker run, gh) and a different concept in kubectl (the kubeconfig user)." | `curl -u, --user`; `docker run -u, --user`; `ocx/grim --username`; kubectl `--user` = kubeconfig user |
| standard flag table (no working-directory row) | NEW | See FAM-VOC-22 | `-C`/`--directory` in 7 tools |
| standard flag table (no `--no-input` row) | NEW | See FAM-VOC-23 | finding 1 |
| standard flag table (no `--limit`, `--include`/`--exclude`, `--tag`, `--profile` rows) | NEW | See FAM-VOC-24 | counts above |
| FAM-VOC-13 ("same concept?" test) | SHARPENED | Add to the test: "check the census table first (`followup-standard-flag-census.md`) for the majority spelling and the letter's dangerous tier". | this document |

## Normative guidance candidates

New rules only. Check class: DET = deterministic with a probe algorithm; JUDGE = judgment with a named reading heuristic.

| ID | Rule | Rationale | Verification | Check |
|---|---|---|---|---|
| FAM-VOC-21 | Type `-o` as a destination path or leave it unbound; a tool that wants a format selector spells it `--format`, never `-o`. A path-typed `-o` rejects a value that names a registered format (`json`, `yaml`, `table`, `text`) with the usage exit class and the message "`-o` is a file path; use `--format json`". | `-o json` is typed from kubectl, helm and az; against a path-typed `-o` it silently writes a file named `json`. 3 of 8 cloud/container tools bind `-o` to format; 5 of 16 measured tools bind it to a destination. | P1: every row with short `-o` has type `path`. P2 probe: run `<tool> <cmd> -o json` in a scratch directory; require rc equal to the registry usage class and no file named `json` created. | DET |
| FAM-VOC-22 | Bind working-directory change as `-C <DIR>` with long `--directory` and never as `--cwd`, `--workdir`, `--chdir` or a positional directory; a tool that already binds `-C` to something else (uv: `--config-setting`) exempts the letter and keeps the long name. | `-C`/`--directory`/`-chdir` in git, make, tar, go, cargo (nightly), uv, terraform (7 of 24); no tool measured uses `--cwd`. Registry currently has `--root` (tree) and `--work-dir` (scratch) but nothing for "run as if started in DIR". | P1: any row with long in `{--cwd, --chdir, --workdir, --working-dir}` is a finding; `-C` rows must have long `--directory`. | DET |
| FAM-VOC-23 | Provide `--no-input` (bool, no short) on every command that can prompt; with it set the command never reads a prompt and fails with the usage class when it needs an answer. `--yes` answers a prompt; the two are never merged or aliased. | Five spellings in five tools today (pip `--no-input`, terraform `-input=false`, aws `--no-cli-auto-prompt`, az `--yes`, gcloud `--quiet`); clig.dev lists `--no-input` and `--force` for the same purposes separately. An agent that cannot answer a prompt hangs. | P2: run a prompt-capable command with stdin closed and `--no-input`; require non-zero exit within 5 seconds and no wait. P1: `--no-input` row exists wherever a `--yes` row exists. | DET |
| FAM-VOC-24 | Register the remaining high-frequency concepts: `--limit N` (maximum items; no `-n`), `--include`/`--exclude` (glob, repeatable, no short), `--tag` (a version label on a publish or build; a registry tag, never a build profile), and reserve `--profile` (no family meaning; a tool that ships it documents which of the four meanings it has). | `--exclude` 6 of 16, `--include` 5, `--limit` gh/grim/gcloud, `--tag` 4, `--profile` 4 unrelated meanings (cargo, rustup, aws, kubectl). | P1: group by long across tools; `--profile` rows must carry a documented meaning; `--limit` rows must be integer type. | DET |
| FAM-VOC-25 | Before binding any short letter outside the family-bound set, run the **"letter census"** reading: for the letter, list the meaning in git, curl, docker, kubectl, cargo and uv; if two of those six disagree with the proposed meaning, the letter is registered as `reserved` or `local` with a `why`, never `bound`. | The census shows `-f -n -o -i -p -c -l -A -C -e -t -d -r` have 4 to 10 meanings each; a bound letter that contradicts the agent's training prior costs a wrong call, not an error. | JUDGE: "do two of the six reference tools disagree with this meaning?" recorded as a `why` line in `[[short]]`. DET half: P5 requires a non-empty `why` on every `bound` letter outside the core set (`-h -V -v -q -j`). | DET (P5) + JUDGE |
| FAM-VOC-26 | A valued dry-run is spelled `--dry-run=client\|server` only in a tool that mirrors a Kubernetes API; every other family tool keeps `--dry-run` boolean. | kubectl and helm type it as a string with a default of `none`/`unset`; the 9 other measured tools use a boolean. Mixing the two across the family breaks FAM-VOC-02. | P1: group rows named `--dry-run`; more than one type across tools is a finding unless exempt. | DET |

## AI-agent angle

- **Training priors dominate.** The most frequent letters in agent-visible corpora are git, curl, docker, kubectl, npm, cargo. Where those disagree (`-f`, `-n`, `-o`, `-l`, `-v`, `-A`, `-C`), no registry binding survives a plain guess. The census therefore recommends error-on-guess for the dangerous tier (reserved letters fail with the usage class) and a "do not guess a letter" line in the skill that reads the registry.
- **`-o json` and `--output json`.** From kubectl, helm, az and aws agents learn `-o json`/`--output json` as a format selector (in aws `--output` takes `json, text, table, yaml, yaml-stream, off`). In a family where `--output` is a path, the same text creates a file or errors. FAM-VOC-21 closes this with a typed rejection.
- **`-n`.** git push `-n`, cargo `-n`, kubectl `-n ns`. A kubectl-trained agent that types `ocx -n something` believes it sets a namespace; the usage error is the safe outcome, a silent dry-run is the hazard. Prefer a usage error where a tool has no `-n`.
- **`-v` as version.** `git -v`, `npm -v`, `docker -v`, `make -v` all print versions; the family `-v` verbose runs a command instead. Where a tool has no `-v`, a guessed `-v` must exit with the usage class (grim and ocx do: `error: unexpected argument '-v' found`, measured).
- **`--no-input`.** Agents run without a TTY; a prompt is a hang. This is the highest-cost gap found by the census: the family has no spelling for it today.
- **Single-dash long flags** (go, terraform) are parsed by agents as clustered short letters in some wrappers; the family should never adopt them.

## Contested / evolving

- **`-n` = dry-run versus no-cache versus namespace.** No majority; clig.dev picks dry-run, the Python toolchain picks no-cache, Kubernetes picks namespace. A decision needed by the owner: bind (current), reserve like `-f`, or leave local.
- **`--verbose` count versus `--debug`.** Cloud tools use both as two levels; the registry has one level. Tracked; FAM-VOC-03 text is proposed to relax.
- **`--timeout` grammar.** Duration string (Kubernetes, Terraform) versus seconds (pip, aws, az, curl). ARGS-VAL picked the first; no majority.
- **`--frozen`.** Three meanings across cargo, uv, ocx; deno uses `--frozen-lockfile` (page text read: "The page has no `--frozen` flag") [W10](https://docs.deno.com/runtime/reference/cli/run/). Unresolved whether to rename ocx's.
- **`-A`.** all-namespaces in kubectl, allow-all in deno; not in the registry, highest overload seen, recommended reserved.
- **gcloud `--version, -v`.** The global flags page lists `--version`, `-v` and also `--verbosity`; I did not confirm the `-v` description. UNVERIFIED.
- **deno short flags.** `-q`, `-L`, `-h`, `-V`, `-P`, `-N`, `-R`, `-W`, `-E`, `-S` could not be confirmed from the run page; UNVERIFIED. The run page confirms `-A`, `-c`, `-r` only.
- **GNU option table entries** for dry-run, jobs, output, verbose, version, recursive: not read in full; UNVERIFIED. The census compares to the GNU table only for the rows the fetch returned.
- **Recursion and filter rows.** Cargo `--recursive` and the `--filter` count in gcloud are parse artefacts and not hand-verified. The counts in those two rows are L confidence.

## Sources

| # | Source | Kind | Used for |
|---|---|---|---|
| M1 | `git --version; git commit/push/clean/clone/log/fetch/branch/rm/status/diff --help` (git 2.43.0), measured | primary | letters, `-v`/`-n`/`-f`, dry-run |
| M2 | `gh --version; gh pr create/pr list/issue list/repo clone/run list/release create/api/workflow run --help` (2.105.0), measured | primary | `-f --fill`, `-L --limit`, `--json fields` |
| M3 | `cargo --version; cargo build/test/run/install/update/publish/fmt/clippy/add --help` (1.100.1), measured | primary | `-v -q -j -p -r -F`, `--locked --frozen --offline`, `-n --dry-run`, `install --version` |
| M4 | `uv --version; uv pip install/run/sync/add/build/publish/venv/lock --help` (0.13.9), measured | primary | `-n --no-cache`, `--frozen` text |
| M5 | `pip --version; pip install/uninstall/list/download/freeze/wheel --help` (26.3), measured | primary | `-r -c -e -U -i -t`, `--no-input`, `-y --yes` |
| M6 | `npm --version; npm install/publish/run/ls/update/audit/pack --help` (11.20.0), measured | primary | `-g -S -E`, `-v` version |
| M7 | `docker --version; docker run/build/ps/rm/pull/push/logs/images/exec --help` (29.10.0), measured | primary | `-h` hostname, `-l`, `-D`, `-v` |
| M8 | `curl --version; curl --help all` (8.5.0), measured | primary | single-letter map |
| M9 | `rg --help` (ripgrep 15.0.0, vscode-bundled binary), measured | primary | `-j --threads`, `--json`, `-v` |
| M10 | `jq --help` (1.7), measured | primary | `-n -r -s -c` |
| M11 | `ruff --version; ruff check/format/rule/config/server --help` (0.17.5), measured | primary | `-n --no-cache`, `-o --output-file`, `--silent` |
| M12 | `rustup --version; rustup update/toolchain install/target add/component add/show/run --help` (1.29.3), measured | primary | `-v -q -V` |
| M13 | `ocx --help; ocx add/lock/login/clean/env/upgrade/pull/update/package create/exec --help` (0.6.8), measured | primary | fleet baseline |
| M14 | `grim --version; grim --help; 40 subcommand help dumps` (0.16.0), measured | primary | fleet baseline |
| M15 | `tar --help` (GNU tar 1.35), `make --help` (GNU Make 4.3), `rsync --version` header, measured | primary | `-C --directory`, `-n --just-print`, `-f --file` |
| M16 | `<tool> --version, -V, -v` run over 15 tools, measured | primary | root version map |
| W1 | [kubectl apply reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/) | primary | `-f -k -l -n -o -R -s`, `--dry-run`, `--force`, `--timeout`, `--token` |
| W2 | [kubectl root reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl/) | primary | global flags: only `-h -n -s` short; `--version` valued |
| W3 | [az group reference](https://learn.microsoft.com/en-us/cli/azure/group) | primary | `--debug`, `--verbose`, `--only-show-errors`, `-o`, `-y`, `-g -n -l` |
| W4 | [AWS CLI v2 reference](https://docs.aws.amazon.com/cli/latest/reference/) | primary | global options: `--debug`, `--output`, `--query`, `--profile`, `--color`, timeouts, `--no-cli-auto-prompt`, no short letters |
| W5 | [helm install reference](https://helm.sh/docs/helm/helm_install/) | primary | `-g -l -o -f -n`, `--dry-run`, `--version`, `--debug`, `--color`, `--kube-context` |
| W6 | [go command reference](https://pkg.go.dev/cmd/go) | primary | `-C -a -n -p -x -v -o -json -mod`; single-dash long flags |
| W7 | [GNU Coding Standards option table](https://www.gnu.org/prep/standards/html_node/Option-Table.html) | primary | `-a -f -i`, quiet/silent synonyms (partial read) |
| W8 | [clig.dev](https://clig.dev/) | primary | standard flags list |
| W9 | [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan) | primary | single-dash options, `-input=false`, `-lock-timeout`, `-chdir` |
| W10 | [deno run reference](https://docs.deno.com/runtime/reference/cli/run/) | primary | `-A -c -r`, `--frozen-lockfile`, `--cached-only` |
| W11 | [kubectl quick reference](https://kubernetes.io/docs/reference/kubectl/quick-reference/) | primary | `-A` shorthand, `-o`, `-f` |
| W12 | [gcloud reference global flags](https://docs.cloud.google.com/sdk/gcloud/reference) | primary | `--quiet -q`, `--verbosity`, `--version -v`, `--format` |
| S1 | FAM-VOC consolidation: `.agents/research/clijson-family-vocabulary.md` | secondary (project) | the registry compared against |

Total: 29 distinct sources, 28 primary (measured commands and official reference pages); 1 project document.
