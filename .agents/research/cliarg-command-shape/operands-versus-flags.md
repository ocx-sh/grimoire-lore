---
title: Operands versus flags - the subject-only operand rule, required flags, sibling consistency, declared relations
topic: Operands, verbs and command taxonomy - operand/flag boundary and when a required flag is acceptable
agent: research-worker (cliarg-command-shape / operands-versus-flags)
model: sonnet
date_researched: 2026-12-11
sources_count: 14
scope: |
  Covers: which inputs are operands and which are flags; when a required flag is acceptable; operand/flag consistency of one concept inside a tool;
  sibling-consistent operand names and plurality; declared flag relations (clap/cobra) and their error shape; surface-dump probes for each violation.
  Not covered: verb choice and command-tree naming (sibling dive), flag spellings and short letters (FAM-VOC), value syntax, env/config precedence.
  Fleet numbers are measured from the existing audits in .agents/research/clijson-audit/ plus live probes of the installed ocx and grim binaries (2026-12-11).
---

# Operands versus flags

## Table of contents
1. Summary
2. Findings
   1. What the sources say (convergence and the one real split)
   2. The operand rule: subject only, one kind, obvious order
   3. The named-role test
   4. When a required flag is acceptable
   5. One concept, one form, everywhere in a tool
   6. Sibling-consistent operand names and plurality
   7. Declared flag relations and the error that names both flags
   8. Fleet measurements
   9. Surface-dump queries
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary
- An operand is the subject the command acts on: at most one kind per command, positionally obvious. Everything else (role, mode, option, second kind of thing) is a named flag.
- Two or more operands of different roles is a design error unless it is a primary copy-shaped action (`cp SRC DST`); even then a named form must also exist or the roles must be unmistakable.
- Named-role test: "Can the user say what role this value plays without looking at the usage line? If swapping two values would still parse, name both."
- A required flag is acceptable only when (a) the command has another operand-shaped input and the flag disambiguates its role, or (b) the value has no sensible default AND is a role, not the subject.
- The subject of a command is never a required flag. `--identifier` as the only required input is the smell; fleet has 3 such cases (`config push`, `patch push`, `package test`).
- A required boolean flag is always a defect: a switch that must be passed carries zero information.
- A concept is an operand in every command of a tool or a flag in every command; mixed forms for one concept are a consistency defect (grim `kind`: 3 forms over 9 commands).
- Same concept = same operand name, same plurality convention, same position, same requiredness across siblings (ocx package reference: `PACKAGES` 14, `IDENTIFIER` 5, `PACKAGE` 3, `SOURCE` 1).
- Name an operand by role singular if one, plural if repeatable; never encode type (`IDENTIFIER`) when the sibling already says `PACKAGE`.
- Variadic operand: at most one per command, and it is last. Two variadics force a named flag (ocx `package test --identifier <ID> [LAYERS]... -- <COMMAND>...`).
- Declare flag relations in the parser (`conflicts_with`, `requires`, `ArgGroup`, cobra `MarkFlags*`); never hand-check in the body. Fleet: one declared site (ocx-mirror `sbom.rs`) versus many hand-coded.
- The parser error must name both flags; test it by probing the binary with the conflicting pair and grepping both spellings.
- Always accept `--` and treat `-` as stdin/stdout only for file-valued operands.
- Agents call by copying shapes: a subject-first single-operand tool is predictable; mixed forms cause wrong calls. Check with `--help` walk before trusting a flag name copied from another tool.
- For agent-facing tools, named-only parameters are a defensible house policy (Alpic, 2026) but not the industry norm; the fleet rule is the narrower subject-operand rule.
- Era note: clap 4.x and cobra 1.8+ flag groups are the declarative tools; Go cobra `MarkFlagsOneRequired` is newer than `MarkFlagsMutuallyExclusive`.

## Findings

### 1. What the sources say
The sources agree on the direction and differ on the strength.

| Source | Position |
|---|---|
| [clig.dev](https://clig.dev/) | "Prefer flags to args." Two or more args for different things "you're probably doing something wrong"; exception: a common primary action like `cp <source> <destination>`. Multiple args fine for the same thing (`rm file1 file2`). |
| [Heroku CLI style guide](https://devcenter.heroku.com/articles/cli-style-guide) | "Flags are preferred to args", but unnecessary "where there is only 1 argument, or the arguments are obvious and in an obvious order". Fix for ambiguous two-arg: required flags (`heroku fork --from A --to B`). `heroku access:add user@example.com --privileges deploy` = one operand plus a required role flag. |
| [Fuchsia CLI rubric](https://fuchsia.dev/fuchsia-src/development/api/cli) | "Only use ordered arguments for parameters where the sequence is crucial"; "avoid positional arguments and prefer exact text arguments with specific options"; "Avoid using more than one positional argument in the same command." |
| [GNU standards](https://www.gnu.org/prep/standards/html_node/Command_002dLine-Interfaces.html) | Ordinary file arguments are input files; output files are set by option (`-o`/`--output`). |
| [POSIX 12.2](https://pubs.opengroup.org/onlinepubs/9699919799/basedefs/V1_chap12.html) | Guideline 9: options precede operands; 10: `--` ends options; 12: operand order may matter; 13: `-` means stdin/stdout only. Section 12.1 item 8: an option shown without brackets is required in that synopsis (required options are legal but unusual). |
| [Azure CLI guidelines](https://github.com/Azure/azure-cli/blob/dev/doc/command_guidelines.md) | "Avoid having multiple arguments that simply represent different ways of getting the same thing"; one descriptive name, overloaded. Marks `--name -n` as `[Required]`: Azure's subject is a required named flag, uniformly. |
| [Willison, CLI tools in Python (2023)](https://simonwillison.net/2023/Sep/30/cli-tools-python/) | Arguments are positional, options usually optional; he sometimes makes an option required when a command has many positionals, to read better. "Most important... consistency with other existing commands and options." |
| [Alpic (Apr 2026)](https://alpic.ai/blog/agents-should-be-first-class-citizens-of-your-cli) | "Use only named parameters": "agents (and actually humans as well!) struggle with positional parameters". Single-vendor design choice, not a standard (Docker's agent CLI uses positional required inputs). |
| [kubectl conventions](https://kubernetes.io/docs/reference/kubectl/conventions/) | Silent on operand/flag choice; its useful rule is "Don't rely on context, preferences, or other implicit states" (explicit inputs for scripts). Supports "no hidden subject". |

Real split: Azure and Alpic make everything named (subject included); clig/Heroku/Fuchsia/GNU keep a subject operand when it is single and obvious. The fleet already uses subject operands heavily (67 positionals, 59 ocx commands; 31 in grim), so the fleet rule follows the second camp. The jdx "12 Factor CLI Apps" article ("flags over args") could not be fetched (403 on medium, 301/404 on jdx.dev); its position is cited only through clig.dev, which says the same thing. Not used as a source.

### 2. The operand rule: subject only, one kind, obvious order
Rule: operands carry the subject of the verb. Everything else is a flag.

Correct:
```
ocx package install <PACKAGES>...            # subject, repeatable, one kind
grim remove skill my-skill                   # only if kind is an operand in EVERY sibling (see 5)
heroku access:add user@example.com --privileges deploy   # subject operand + required role flag
```
Incorrect:
```
heroku fork sourceapp destapp                # two operands, same kind, order carries the role
grim remove my-skill skill                   # swapped order parses wrongly; roles are not named
```
Obvious order means: the verb's grammar fixes it (`copy SRC DST`, `config set KEY VALUE`, `grim remove KIND NAME` = noun-type then name). Where the order is only a convention, name them.

Variadic rule: clap/cobra both allow only one trailing variadic; Fuchsia says avoid more than one positional. A command with `[LAYERS]...` and a trailing `-- <COMMAND>...` already has two variadic slots, one of which is delimited by `--`; the subject there (`--identifier`) must then be a flag.

### 3. The named-role test
Wording for the reviewer (judgment heuristic, "named-role test"):
> For each operand in the usage line: (1) name its role in one noun phrase without reading the help; (2) if two operands have roles that could be swapped and still parse, or the usage needs a sentence to explain order, make the less-primary one a named flag; (3) if the operand's role is "which thing to act on", it stays an operand; if its role is "how", "where to", "as what", it is a flag.

Subject-vs-role test pairs: `package install PKG --platform P` (subject, how); `package copy SRC --to DST` (subject, where to). The fleet already has this shape: `package copy <SOURCE> --to <REGISTRY>`.

### 4. When a required flag is acceptable
Sources: Heroku explicitly endorses required flags for roles (fork, access:add); POSIX lists them as legal but unusual; Willison uses them for readability when many positionals; cobra offers `MarkFlagRequired` ([cobra flags how-to](https://cobra.dev/docs/how-to-guides/working-with-flags/)). No source endorses a required flag as the only input: that is Azure's uniform-named style, which makes the flag the operand in disguise.

Acceptable required flag (all must hold):
1. It names a role or mode, not the subject, OR it is the subject but the command has two or more variadic/positional slots so the subject cannot be positional (ocx `package test`).
2. No sensible default exists (otherwise make it optional with the default).
3. It takes a value (never a bare required switch).
4. The same role is required-by-flag in all siblings that need it.

Unacceptable:
```
ocx patch push --identifier PKG      # subject as required flag; acceptable only if it mirrors `package push` and has 2+ variadic slots, else make it <PACKAGE>
ocx-mirror patch --metadata-only     # required boolean (patch.rs:77): carries no information, replace with an enum flag or subcommand
```
Fleet required-flag audit (ocx 12 required flags): `config push --identifier`, `index sign --registry`, `vendor/export/package export/package vendor --output`, `package attest --predicate --type`, `package claim --repository`, `package test --identifier`, `patch publish --descriptor`, `patch push --identifier`. By test: `--output` x4 = role, no default (OK); `--predicate`/`--type`/`--descriptor`/`--repository` = role (OK); `--identifier` x3 = subject as required flag: OK only where a sibling-mirroring or two-variadic reason is recorded (`package test`'s help says "Mirrors the argument shape of `ocx package push`"). Live probe confirms the parser error lists both missing inputs: `error: the following required arguments were not provided: --identifier <IDENTIFIER> <COMMAND>...`.

### 5. One concept, one form, everywhere in a tool
Within a tool, a concept is an operand in all commands or a flag in all commands. Evidence:
- grim `kind`: positional `<KIND>` (remove, uninstall, why), `-k, --kind` (add, install, search), `--kind` (build, release, schema): 3 forms over 9 commands ([grim audit](/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/grim-argument-surface.md) 4.1 #6). `schema --kind` additionally has a different vocabulary under the same name (#13).
- ocx package target: flag `--identifier -i` on 6, positional `IDENTIFIER` x5, `PACKAGE` x3, `SOURCE` x1 ([ocx audit](/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/ocx-argument-surface.md) class 1).
- ocx-mirror `--spec`: flag on 10 pipeline commands (default `./mirror.yml`), positional `spec` on 6 (`package sync/check/validate`, `sign`, `registry sync`, `dist sync`); indexer `[root]` positional on 9 of 12 commands vs `--root` on `validate` (main.ts:271) ([secondary audit](/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/scripts-and-secondary-clis.md) #6).

Note that a defaulted input (`--spec` default `./mirror.yml`) is a good flag by the named-role test (optional context); `[root]` default `.` is a good optional operand only if every command takes it that way. Pick one per concept per tool, record the pick in the tool's rule. Cross-tool: the same concept in two tools gets the same form unless a tool-level reason exists (Willison: consistency "with other existing commands and options").

### 6. Sibling-consistent operand names and plurality
- Name: one name per concept per tool. ocx has 4 spellings for the package reference (`PACKAGES` 14, `IDENTIFIER` 5, `PACKAGE` 3, `SOURCE` 1); project tier uses `NAMES` x6 and `IDENTIFIERS` x2 for the same shape.
- Plurality: operand is plural iff repeatable (clig: multiple args fine for the same thing). `PACKAGE` (singular, 3) beside `PACKAGES` (repeatable, 14) is legitimate only if the singular commands truly act on one thing; the audit found 8 single-target sites split 3 vs 5 between `PACKAGE` and `IDENTIFIER`.
- Position/requiredness: ocx has 0 swapped-order and 2 required-vs-optional mismatches between siblings (`patch publish [BASE-ID]` vs `patch test/why <BASE-ID>`; `index catalog [REGISTRY]...` vs `index sync/regenerate <REGISTRY>...`).
- Type word as name (`IDENTIFIER`): names the type, not the role; prefer the role name (`PACKAGE`) and put the type in help. Exception only when the value is a typed reference with its own grammar and the tool already uses it everywhere.

### 7. Declared flag relations and the error that names both flags
Parsers can declare relations; hand-coded checks are invisible to `--help`, to completion and to surface dumps.

| Library | Declarative form | Source |
|---|---|---|
| clap 4.x (docs.rs showed 4.6.10 as latest on 2026-12-11) | `Arg::conflicts_with` / `conflicts_with_all`, `Arg::requires`, `Arg::exclusive`, `ArgGroup::new(..).required(true)`, `.multiple(false)` default; error kinds `ArgumentConflict`, `MissingRequiredArgument` | [ArgGroup](https://docs.rs/clap/latest/clap/struct.ArgGroup.html), [Arg](https://docs.rs/clap/latest/clap/struct.Arg.html) |
| cobra (Go) | `MarkFlagsRequiredTogether`, `MarkFlagsMutuallyExclusive`, `MarkFlagsOneRequired` (+ mutually exclusive = exactly one); positional validators `NoArgs`, `ArbitraryArgs`, `MinimumNArgs`, `MaximumNArgs`, `ExactArgs`, `RangeArgs`, `OnlyValidArgs`, `NoDuplicateArgs`, `MatchAll`; unset `Args` defaults to `ArbitraryArgs` | [cobra user guide](https://github.com/spf13/cobra/blob/main/site/content/user_guide.md) |
| argparse | `add_mutually_exclusive_group(required=...)` (stdlib; not fetched this run, listed from the stdlib, unverified here) | - |

Note the cobra flags how-to page shows manual `PreRunE` checks for `--stdout` vs `--out`; the user guide documents the declarative API. Prefer the declarative.

Cobra unset `Args` defaulting to `ArbitraryArgs` is a trap: a command with zero declared operand validation accepts typos silently. Always set `Args` (`NoArgs` for leaf commands without operands).

Fleet: the only declared site found is `ocx-mirror/src/command/package/pipeline/sbom.rs:57-77` (`bundles_dir` `requires = "out_dir"`, `conflicts_with_all = ["pull_only", "content_dir"]`; `pull_only` `requires = "content_dir"`). Note that same struct hand-codes a "which of three forms" dispatch below the declarations, so even there the relation is half-declared. Other relation sites in the fleet (`options.rs`, `push.rs`) are in ocx-mirror; none found in ocx or grim argument structs by the audit.

Error shape: clap's default for `conflicts_with` is `error: the argument '--a' cannot be used with '--b'` (names both); a missing `requires` names the missing flag. The docs.rs page shows only the error kind names, so the exact text is verified by probe, not by citation (see check 9.6). A hand-coded `bail!("invalid combination")` names neither.

### 8. Fleet measurements (2026-12-11)
| Item | Count | Where |
|---|---|---|
| ocx positionals | 67 over 59 commands (46 required, 38 repeatable) | ocx audit M2/M8 |
| ocx required flags | 12 (3 are `--identifier`, 4 are `--output`) | ocx audit M2 |
| ocx package-target spellings | 6 (flag `--identifier` 6; `IDENTIFIER` 5, `PACKAGE` 3, `SOURCE` 1; `PACKAGES` 14) | ocx audit class 1, 6 |
| grim positionals | 31 across 26 nodes (8 optional, 3 variadic) | grim audit 3.1 |
| grim `kind` forms | 3 over 9 commands; `schema --kind` different vocabulary | grim audit 4.1 |
| ocx-mirror `--spec` | flag 10 / operand 6; required flags 6 incl. 1 required boolean | secondary audit |
| indexer `[root]` | operand 9 / flag 1 | secondary audit |
| indexbot required flags | 7, all flags | secondary audit |
| scripts `required=True` | 12; ~30 flag-inputs vs positional `paths`/`files` in 40+ scripts | secondary audit #13, #6 |
| Declared flag relations | 1 site (ocx-mirror sbom.rs) | grep over fleet |

Live probes: `grim remove --help` shows `Usage: grim remove [OPTIONS] <KIND> <NAME>` (type-then-name operands) while `grim add --kind` takes the kind as a flag; `ocx package test` shows `--identifier` required plus `[LAYERS]...` plus `-- <COMMAND>...`.

### 9. Surface-dump queries
Assume `cli.json` (ocx golden, `.root | recurse(.commands[])`) or a recursive `--help` walk for tools without a dump.

1. **Mixed form for one concept** (named-role/consistency). Normalise each flag long name and operand name (strip `-`, `_`, case, trailing `s`) into a concept key; report keys that appear as both flag and operand in one tool:
   `jq -r '[.root|recurse(.commands[])|.args[]|{k:((.long // .id)|ascii_downcase|rtrimstr("s")), form:(if .long then "flag" else "operand" end)}]|group_by(.k)|map(select((map(.form)|unique|length)>1))|.[].[0].k' cli.json`
   (Concept aliases such as `identifier`/`package`/`source` need a small synonym map kept in the tool's rule.)
2. **Two operand kinds in one command**: for each command, list operands; flag if `count(non-variadic operands) >= 2` and not in an allowlist (`config set KEY VALUE`, `copy SRC DST`). `jq '.root|recurse(.commands[])|select([.args[]|select(.long|not)]|length>=2)|.name'`.
3. **Variadic not last / two variadics**: operand list index of any `repeatable` operand must equal length-1 and at most one per command.
4. **Required flag audit**: `jq '[.root|recurse(.commands[])|.args[]|select(.long and .required)]'`; fail any with `value.type=="switch"` (required boolean); warn on any named `identifier|package|source|name|spec|root|path` (subject-shaped) unless the command has >=2 variadic slots.
5. **Sibling operand drift**: group commands by parent; for each operand position compare `(name, plural, required)` across siblings of the same parent group; report mismatches. Group by concept key across the whole tool for cross-group drift.
6. **Declared relation present and names both flags**: for each pair listed in the tool's relation table, run the binary with both flags and assert stderr matches both spellings:
   `out=$("$B" cmd --a --b 2>&1); grep -q -- '--a' <<<"$out" && grep -q -- '--b' <<<"$out"`.
7. **Hand-coded relation detector** (static): `rg -n 'if .*\.is_some\(\).*&&.*\.is_some\(\)|\bbail!\(.*(cannot|can.t|mutually|together|requires)' --glob '*.rs'` in command modules; each hit must have a matching `conflicts_with`/`requires`/`ArgGroup` or an allow comment. Python: `rg 'parser\.error\(' ` outside a group.
8. **cobra `Args` unset**: static parse of `cobra.Command{...}` literals; flag any without an `Args:` field.
9. **Subject-as-flag with no second variadic**: from check 4, intersect required flags whose name is subject-shaped with commands having <2 variadic slots.

## Normative guidance candidates

1. **Subject operand rule.** A command takes at most one kind of operand, and it is the subject of the verb; every other input (role, mode, destination, option) is a named flag. Rationale: positional order is the main source of silent wrong calls (clig, Heroku, Fuchsia). Verify: read usage line; apply named-role test. CHECK CLASS: judgment. Heuristic "named-role test": for each operand, state its role in a noun phrase; if two operands could be swapped and still parse, name one. Question: "Would swapping two values still parse?"
2. **No second positional of a different kind.** More than one non-variadic operand needs the verb to fix roles (`copy SRC DST`, `config set KEY VALUE`) or an entry in the tool's allowlist. CHECK CLASS: deterministic. Probe: binary `--help` walk / cli.json. Algorithm: per command, count operands with `.long == null`; fail when count >= 2 and the `(command, operand names)` tuple is not in `operand-allowlist.toml`.
3. **Variadic last, at most one.** CHECK CLASS: deterministic. Probe: surface dump. Algorithm: operands in order; fail if any `repeatable` operand is not last, or if two are repeatable.
4. **Required flag must be a role, never a required boolean.** Rationale: a required switch has one legal value (zero information). CHECK CLASS: deterministic. Probe: surface dump. Algorithm: select `.long and .required`; fail when `.value.type=="switch"`. Fleet hit: ocx-mirror `patch --metadata-only`.
5. **Subject as required flag only with a recorded reason.** A required flag with a subject-shaped name (`identifier|package|source|name|spec|root|path`) is allowed only when the command has 2+ variadic/positional slots or mirrors a sibling documented in help ("Mirrors the argument shape of ..."). CHECK CLASS: deterministic for the screen (probe 9.4/9.9), judgment for the reason: heuristic "could this be the single operand?"; question: "If I delete the other variadic slots, would the flag become `<PACKAGE>`?".
6. **One concept, one form per tool.** If a concept is an operand in any command it is an operand in all commands that take it. Rationale: agents copy the shape from a sibling. CHECK CLASS: deterministic. Probe: surface dump. Algorithm: build concept key (lowercase, hyphen/underscore stripped, trailing `s` stripped, plus tool synonym map) for every flag long name and operand name; fail when a key has both `flag` and `operand` forms in one tool. Fleet baseline: grim `kind` (3 forms), ocx package target, ocx-mirror `spec`, indexer `root`.
7. **Sibling-consistent operand name, plurality, requiredness.** Siblings under one parent group use the same operand name for the same concept; plural iff repeatable; required iff siblings are. CHECK CLASS: deterministic. Algorithm: group commands by parent; for each operand index compare `(name, repeatable, required)`; plural-name/repeatable mismatch also fails (`PACKAGES` non-repeatable, `PACKAGE` repeatable). Fleet baseline: ocx 2 required-mismatches, 4 package spellings.
8. **Name operands by role, not type.** `PACKAGE` over `IDENTIFIER`/`STRING`/`ARG`. CHECK CLASS: deterministic. Algorithm: deny-list of type-words in operand names (`IDENTIFIER, STRING, VALUE, ARG, ARGS, INPUT, PATH`) except allowlisted per tool; judgment fallback: "does the name say what the value is FOR?".
9. **Declare relations in the parser.** Mutually exclusive, required-together, one-of-required and dependent flags use `conflicts_with`/`requires`/`ArgGroup` (clap) or `MarkFlags*` (cobra) or `add_mutually_exclusive_group` (argparse); never `if a && b { bail!(..) }`. CHECK CLASS: deterministic. Probe: static source parse. Algorithm: `rg` for two-option boolean tests followed by `bail!/error!/parser.error` in command modules; each hit must be paired with a declaration or `// allow-handcoded: <reason>`.
10. **Relation error names both flags.** CHECK CLASS: deterministic. Probe: binary probe. Algorithm: for every declared pair in the relation table, run the binary with both flags, assert exit code is the usage code (64 for ocx, 2 for argparse) and stderr contains both long names. Missing-requires: stderr contains the missing flag.
11. **Relation table is in the surface dump.** Conflicts/requires appear in `--help` or `cli.json` (exporter emits `conflicts_with`, `requires`, `overrides_with`). The ocx audit found exporter gaps for `overrides_with` (10 flags show empty `overrides` though source declares it), so the source is authoritative. CHECK CLASS: deterministic. Probe: schema diff of dump vs a clap `Command::get_arguments` introspection test. Algorithm: for each source-declared relation assert it appears in the dump.
12. **cobra `Args` always set.** Leaf commands: `NoArgs`; subject commands: `MinimumNArgs(1)`/`ExactArgs(n)`. CHECK CLASS: deterministic. Probe: static parse. Algorithm: every `cobra.Command{` literal with `Run`/`RunE` has `Args:`.
13. **Accept `--`, and `-` only for file-valued operands.** CHECK CLASS: deterministic. Probe: binary probe. Algorithm: `"$B" cmd -- -x` must not report an unknown flag; for file operands `"$B" cmd -` must read stdin (POSIX guideline 13).
14. **Defaulted context inputs are optional flags, not optional operands, unless uniform.** A value with a default (`--spec ./mirror.yml`, `--root .`) is a flag; if a tool picks an optional operand (`[root]`) it must do so on every command taking it (indexer: 9 vs 1). CHECK CLASS: deterministic (rule 6 probe) with judgment on the pick: "Is the value the subject?".
15. **Do not require a flag for the primary subject when the command has exactly one operand slot.** Rationale: required-flag subject doubles typing, defeats `xargs`, differs from sibling subject-operand commands. CHECK CLASS: deterministic via probe 9.9 plus judgment on the exception.
16. **One-sentence synopsis rule.** Usage line shows at most `<SUBJECT>` plus `[OPTIONS]`; anything the usage line explains with a sentence in help is a flag. CHECK CLASS: judgment. Heuristic: "usage-line sentence test": if the Arguments section needs an ordering explanation, convert.
17. **Cross-tool: same concept, same form across the family.** Concept map (`package`, `kind`, `root`, `spec`, `registry`) lives in the family rule; each tool's dump is checked against it. CHECK CLASS: deterministic. Probe: surface dump join against `concepts.toml`.

## AI-agent angle

When DESIGNING:
- Invents the operand shape per command from the prompt wording instead of from siblings; produces `--identifier` in one command and `<PACKAGE>` in the next. Mechanical check: probe 9.1 and 9.5 on the new command's dump line against siblings.
- Adds a second positional because "it is shorter" (`copy SRC DST` copied as `rename OLD NEW KIND`). Check: rule 2 count.
- Makes the subject a required flag when told "named parameters are clearer" (Alpic-style), splitting the tool. Check: rule 5 probe.
- Marks a required boolean (`--metadata-only` required). Check: rule 4.
- Hand-codes conflict checks in the body and forgets help/completion. Check: rule 9 `rg`.
- Defaults cobra `Args` and ships a command that silently accepts junk. Check: rule 12.

When CALLING:
- Copies the flag shape from another tool or sibling (`grim remove --kind skill name`), gets `unexpected argument '--kind' found` with a `tip: a similar argument exists`. Check: always run `<cmd> --help` and read the `Usage:` line first; script it: `grep -E '^Usage:' <(<cmd> --help)`.
- Passes operands in the wrong order for two-operand commands (`grim remove NAME KIND`). Check: usage-line walk; for such commands name the roles in the prompt.
- Passes the subject as a flag when it is an operand (and vice versa). Check: parse the `Usage:` line, any `<UPPER>` token is an operand.
- Forgets `--` before trailing command (`ocx exec true` fails with "required arguments ... <ARGV>..."). Check: when usage contains `-- <`, always insert `--`.
- Passes conflicting flags that the parser cannot catch because the relation is hand-coded. Check: read the help prose "cannot be combined with ..." (ocx `package test` help says "Requires `--script`; cannot be combined with a trailing command").

## Contested / evolving
- **Named-only vs subject operand.** Azure CLI (`--name` required everywhere) and Alpic (2026: "Use only named parameters", motivated by agent confusion) vs clig/Heroku/Fuchsia/GNU (single obvious operand is fine). Trend as of 2026-12: agent-first tools drift toward named-only; established CLIs keep subject operands. Not settled; this note picks subject operands because the fleet has 67+31 and rewriting them is a breaking change. Revisit if agent-call error rates (probe 9.1 mismatches in transcripts) justify.
- **Required flags.** POSIX says options are optional by convention (Guideline 7: option-arguments should not be optional; 12.1 allows required options); Heroku endorses them for roles. Cobra `MarkFlagRequired` exists; clap `required(true)`. Trend: stable; acceptance is by role, not by library.
- **Declarative relations.** cobra added flag groups after 1.0 (user guide documents 3 functions; `MarkFlagsOneRequired` is the newest, its exact release not verified here). clap `ArgGroup`/`conflicts_with` stable in 4.x. Trend: more declarative, but fleet adoption is 1 site.
- **Exact clap error text** can change between minor versions (4.x observed `the argument '--a' cannot be used with '--b'`); pin by regex on both flag names, not full string.
- **jdx "12 Factor CLI Apps"**: could not be fetched; the "flags over args" claim is cited through clig.dev only. Era: 2018-2019 guidance, still current.
- **Willison (2023) / Alpic (2026)** are practitioner posts, not standards; Alpic's page carries conflicting dates (April 13 vs December 8 2026 metadata); treat as 2026.

## Sources
| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://clig.dev/ | Command Line Interface Guidelines | 2020, maintained | "Prefer flags to args", multiple args for same thing, order independence, `-` for stdin |
| https://devcenter.heroku.com/articles/cli-style-guide | Heroku CLI style guide | maintained | Only primary source with worked required-flag examples (`fork`, `access:add`) and "arguments obvious and in obvious order" |
| https://fuchsia.dev/fuchsia-src/development/api/cli | Fuchsia CLI rubric | maintained | Strongest wording: avoid more than one positional; order only if crucial |
| https://www.gnu.org/prep/standards/html_node/Command_002dLine-Interfaces.html | GNU Coding Standards, command-line interfaces | maintained | Input files as operands, output by option |
| https://pubs.opengroup.org/onlinepubs/9699919799/basedefs/V1_chap12.html | POSIX 2018 utility conventions | 2018 | Guidelines 7, 9, 10, 12, 13; required options in synopsis |
| https://github.com/Azure/azure-cli/blob/dev/doc/command_guidelines.md | Azure CLI command guidelines | dev branch 2026 | One argument per concept; `--name -n [Required]` named-subject style |
| https://simonwillison.net/2023/Sep/30/cli-tools-python/ | Willison, CLI tools in Python | 2023-09 | Required options for readability; consistency as top rule |
| https://alpic.ai/blog/agents-should-be-first-class-citizens-of-your-cli | Alpic agent-first CLI write-up | 2026-04 (page metadata conflicts) | "Use only named parameters" for agent callers |
| https://kubernetes.io/docs/reference/kubectl/conventions/ | kubectl conventions | k8s 1.37 docs | Explicit-state rule; confirms no operand/flag doctrine |
| https://docs.rs/clap/latest/clap/struct.ArgGroup.html | clap ArgGroup docs | clap 4.6.10 | Declarative relations and error kinds |
| https://docs.rs/clap/latest/clap/struct.Arg.html | clap Arg docs (partial read: first 100k chars) | clap 4.6.10 | `requires`, `exclusive`, `last`, `trailing_var_arg` |
| https://github.com/spf13/cobra/blob/main/site/content/user_guide.md | cobra user guide | main, 2026 | `Args` validators, flag groups |
| https://cobra.dev/docs/how-to-guides/working-with-flags/ | cobra flags how-to | 2026 | `MarkFlagRequired`, manual PreRunE exclusion example |
| /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/ocx-argument-surface.md, grim-argument-surface.md, scripts-and-secondary-clis.md | Fleet audits | 2026-12 | Measured counts used above (not external) |
| ocx and grim installed binaries, `ocx-mirror/src/command/package/pipeline/sbom.rs:50-85` | Live probes and source | 2026-12-11 | Verified help/usage text and the single declared-relations site |
