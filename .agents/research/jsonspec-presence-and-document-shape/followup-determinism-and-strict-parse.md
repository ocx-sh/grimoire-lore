---
title: "Follow-up to JDOC-SHAPE: measured output determinism, strict parsing and the canonical-form decision"
topic: "Environment-varied rerun of ocx, grim and five catalog check scripts; stdlib-only strict JSON reader with measured loader counts; RFC 8785 JCS versus stable key order and one trailing newline"
agent: sonnet subagent (workflow clijson, wave 2, follow-up to jsonspec-presence-and-document-shape.md)
model: sonnet
date_researched: 2026-12-11
sources_count: 17
scope: >
  Attaches to JDOC-SHAPE-01, 17, 18, 19, 20 and the open question "environment-varied rerun / M142" in
  jsonspec-presence-and-document-shape.md. Measured: 20 read-only JSON commands (ocx 0.6.8 installed binary, 11 commands;
  grim 0.16.0 installed binary, 9 commands) under 14 environment variants each; 5 check scripts (comment_census, links_raw,
  prose, page_type, landing_check) under 18 variants each; every JSON loader in the catalog's Python (207 files).
  Not covered: ocx 0.7.0 / grim 0.17.1 repo builds (installed binaries lag, per json-output-contracts.md); network-bound
  commands (all runs used --offline, empty fixtures); locale de_DE.UTF-8 (not installed on this host, see Contested);
  Windows. Scratch code lives in /tmp/claude-1000/s/645331188365/scratchpad/ (matrix.py, scr.py, strict_json.py, strict_test.py, jcsdiff.py).
---

# Follow-up: determinism, strict parsing and canonical form

## Table of contents

- [Summary](#summary)
- [Findings](#findings)
  - [1. Rerun determinism, ocx and grim](#1-rerun-determinism-ocx-and-grim)
  - [2. Rerun determinism, five check scripts](#2-rerun-determinism-five-check-scripts)
  - [3. The strict reader](#3-the-strict-reader)
  - [4. What fails the strict reader](#4-what-fails-the-strict-reader)
  - [5. Canonical form: JCS or not](#5-canonical-form-jcs-or-not)
- [Effect on the existing ruleset](#effect-on-the-existing-ruleset)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

Citation tags: **[JDS]** = jsonspec-presence-and-document-shape.md; **[JOC]** = clijson-audit/json-output-contracts.md; **[DED]** = jsonspec-presence-and-document-shape/document-envelope-and-determinism.md.

## Summary

1. **grim breaks JDOC-SHAPE-17 ("colour is the only allowed difference") on a TTY.** Its colour path re-sorts every object's keys alphabetically. 4 of 9 grim commands emit different key order (not only ANSI) under a pty or `CLICOLOR_FORCE=1`: `context`, `search`, `config get`, `status`. Cause: `serde_json::to_value` into a sorted map before `colored_json` (`src/cli/printer.rs:63-65`). ocx is clean: 0 of 11 differ after ANSI is stripped, `about` aside (see 3).
2. **The environment-varied half of JDOC-SHAPE-19 is now measured and passes.** Locale (`C` versus `en_US.UTF-8`), `TZ` (UTC versus Asia/Kolkata), `COLUMNS` (20 versus 500), `NO_COLOR`, cwd depth, and 8 parallel runs gave 0 byte differences for 20 of 20 ocx and grim commands. `PYTHONHASHSEED` (5 values), locale, `TZ`, `COLUMNS`, `NO_COLOR` and cwd gave 0 differences for 5 of 5 check scripts.
3. **Every remaining byte difference falls into 5 cause classes:** colour escape codes (pty, `CLICOLOR_FORCE`), CRLF from the pty line discipline (not the tool), key reordering (grim colour only), declared environment content (`HOME` in `ocx about.home` and `grim context.grim_home`, project directory in `ocx status.project` and `grim context.workspace`, the parent shell in `ocx about.shell`: `Zsh` versus `Dash`), and absolute paths echoed from an absolute `--root` argument. No timestamps, number formatting, or map-ordering differences were found.
4. **Check scripts leak absolute paths whenever `--root` is absolute.** 4 of 5 scripts (`links_raw`, `prose`, `page_type`, `landing_check`) copy the `--root` spelling into `path` or `page`, and `links_raw` also puts the resolved absolute path inside `message`. With `--root .` there are 0 absolute paths. Rule: finding paths are relative to the root, however the root is spelled.
5. **Rust and Python emit different bytes for the same text.** `serde_json` writes raw UTF-8 (`é😀`); the catalog's scripts write `é`. 0 of 20 catalog scripts that call `json.dumps` pass `ensure_ascii=False`. Pin raw UTF-8 for the whole family (also what RFC 8785 does).
6. **A catalog script can emit a document that no strict parser accepts.** `prose.py --root .` on a directory holding a file named `bad\xff.md` prints `"\udcff"` (a lone surrogate from `surrogateescape`) with rc 1 and valid-looking JSON. `json.loads` accepts it; the strict reader rejects it.
7. **`json.loads(bytes)` and `json.load(open(p, "rb"))` accept what the docs say Python rejects.** A UTF-8 BOM, UTF-16 input without BOM, and an encoded surrogate (`ED A0 80`) all parse silently, because CPython runs `s.decode(detect_encoding(s), 'surrogatepass')` on bytes. Only text-mode `json.load` and `json.loads(str)` reject a BOM. 12 of 24 probe cases are accepted by stdlib and rejected by the strict reader.
8. **A stdlib-only strict reader is 45 lines.** It combines a raw-bytes BOM and UTF-8 check, `object_pairs_hook` (duplicate keys), `parse_constant` plus `parse_float` (NaN, Infinity, `1e999`), `json.loads` "Extra data" (trailing data and multiple documents), and a `json.dumps(..., ensure_ascii=False).encode()` round trip (lone surrogates). It passes 24 of 24 cases and is in Finding 3.
9. **22 of 22 live ocx and grim documents, and 555 of 555 tracked `*.json` files plus 714 of 714 `.jsonl` lines in the catalog, pass the strict reader.** The fleet's emitters are clean; the gap is in the readers and in the scripts' non-UTF-8 path handling.
10. **0 of 101 `json.load(s)` sites in the catalog's Python use a strictness hook.** 101 sites in 55 files; 53 sites in 28 files under `skills/`; 51 of those in 26 of the 70 `skills/*/checks/*.py` scripts. 97 are `json.loads`, 4 are `json.load`.
11. **The catalog's conformance checker cannot see the defects JDOC-SHAPE-01 forbids.** `json_output_check.py:82` uses `JSONDecoder().raw_decode`. Measured: `{"schema_version":1,"schema_version":2}` returns `{'schema_version': 2}`, `NaN` parses to `nan`, `"\ud800"` parses, and `\n\n{...}\n\n\n` is accepted. A checker that accepts these cannot enforce rules 01 and 17.
12. **JCS is needed for exactly one situation: a hash or signature computed over a re-serialization of a logical JSON value, where producer and verifier are different programs.** ocx does this twice (the declaration hash in `ocx_project/src/hash.rs` and Rekor signed-entry-timestamp verification in `ocx_sign`); grim does it 0 times; the catalog's Python does it 0 times (5 files import `hashlib`, 0 also call `json.dumps`).
13. **For stdout reports, goldens and diffs, "fixed key order, 2-space indent, raw UTF-8, one trailing newline" is enough, and JCS would be wrong.** JCS output is one line with no newline (RFC 8785 §3.2.1, Appendix C), and its numeric rules differ from Python's `json.dumps`. 13 of 22 differential cases differed between `sort_keys=True` and ES `JSON.stringify` (floats, integers above 2^53, astral key order).
14. **"Stable key order" has two definitions that diverge.** Python `sort_keys` sorts by code point; JCS sorts by UTF-16 code unit. They differ for any key mixing astral characters (U+1F600) with U+E000 to U+FFFF (measured). Fleet keys are 100% ASCII (0 non-ASCII keys in 69 ocx conformance documents, 13 goldens, 555 catalog files), so the divergence is dormant, not absent.
15. **Never feed a stdout report's bytes to a hash.** The report ends in `\n` and is pretty-printed; the hash input must be the JCS form or the exact stored bytes (OCI, DSSE). Hashing the pretty form couples the digest to the indent.

## Findings

### 1. Rerun determinism, ocx and grim

**Method.** Harness `/tmp/claude-1000/s/645331188365/scratchpad/matrix.py`. Each command runs under a clean environment (`PATH`, `HOME`, `LC_ALL=C`, `TZ=UTC`) in a fixture project (`fx` for ocx after `ocx init`; `gx` for grim after `grim init`), stdout captured as bytes through a pipe, compared with a baseline run. Variants: rerun, `LC_ALL=LANG=en_US.UTF-8`, `LC_ALL=de_DE.UTF-8`, `TZ=Asia/Kolkata`, `COLUMNS=20`, `COLUMNS=500`, `NO_COLOR=1`, `CLICOLOR_FORCE=1 FORCE_COLOR=1`, pty via `script -qec "<cmd> 2>/dev/null" /dev/null`, cwd `a/b/c` below the project, `HOME` moved, project copied to a second path, `PYTHONHASHSEED=random`, and 8 parallel runs. All commands used `--offline --format json`.

Commands (ocx 0.6.8): `version`, `about`, `status`, `env`, `inspect`, `index catalog`, `index list nonesuch/x`, `clean --dry-run`, `self update --check` (rc 75), `package describe nonesuch/x` (rc 1, error document), `config list` (rc 64, usage error). Commands (grim 0.16.0): `context`, `config list`, `config registry list`, `search foo`, `describe nonesuch/x` (rc 81), `config get options.clients` (rc 1), `schema --kind lock`, `schema --kind config`, `status`. `ocx lock` and `grim lock` also ran once to build the fixtures; they write `ocx.lock` and `grimoire.lock` in the scratch project only and are excluded from the counts. `ocx` has no `--version` flag, so the version is `ocx version`.

**Tally** (counts of commands whose bytes differ from baseline; "after strip" removes `ESC[..m` and turns CRLF into LF):

| Variant | ocx raw (of 11) | ocx after strip | grim raw (of 9) | grim after strip |
|---|---|---|---|---|
| rerun, `en_US.UTF-8`, `de_DE.UTF-8` (not installed), `TZ=Asia/Kolkata`, `COLUMNS=20/500`, `NO_COLOR=1`, cwd `a/b/c`, `PYTHONHASHSEED=random`, 8 parallel runs | 0 | 0 | 0 | 0 |
| `CLICOLOR_FORCE=1` | 9 | 0 | 6 | **4** |
| pty (`script`) | 11 | 1 (`about`) | 9 | **4** |
| `HOME` moved | 1 (`about.home`) | 1 | 1 (`context.grim_home`) | 1 |
| project copied elsewhere | 1 (`status.project`) | 1 | 1 (`context.workspace`, `config_path`, `lock_path`) | 1 |

Every document ends in exactly one `0x0a`: 11 of 11 ocx and 9 of 9 grim have a single trailing LF, 0 have `\n\n`, 0 have a BOM (the script in the session printed `single trailing LF: 11 / 9, double LF: 0, BOM: 0`).

**Cause classes, with the byte evidence:**

| Cause class | Observed difference | Verdict |
|---|---|---|
| Terminal colour | `ocx --format json index catalog` under `CLICOLOR_FORCE=1`: 139 bytes versus 41. Identical after stripping `ESC[..m`. | allowed by JDOC-SHAPE-17 |
| Pty line discipline | `script` turns LF into CRLF (`package describe` 322 versus 312 bytes, identical after strip). | test artefact, not the tool |
| **Map ordering** | grim colour path: `config get` pipe order `key,value,set,scope`, colour order `key,scope,set,value`. `context`: first key `version` (pipe) versus `clients` (colour). `status`: `items,checked` versus `checked,items`. `search`: `sources[0]` keys `alias,locator,...,ok,error` versus `alias,capped,error,locator,...`. Values are equal (`json.loads(a) == json.loads(b)` is `True`); `schema --kind lock` (13102 bytes) is identical because its keys are already sorted. | **violates JDOC-SHAPE-17 and 18** |
| Declared environment | `ocx about`: `"shell": "Zsh"` (zsh parent) versus `"Dash"` (the `sh -c` that `script` starts); `"home"` follows `HOME`. | legitimate content, must be declared volatile (JDOC-SHAPE-20) |
| Absolute path | `ocx status.project`, grim `context.workspace`, `config_path`, `lock_path`, `grim_home`. | declared volatile (JDOC-SHAPE-20) |
| Locale number format | none found. serde_json and Python `json` never consult the locale. | not a cause |
| Timestamps | none in these 20 documents. (`ocx version` carries `commit.timestamp` and `build.timestamp`, but both are constant per binary: 0 differences across 14 runs.) | not a cause |
| Parallelism | 8 concurrent runs: 0 differences. | not a cause |

**Root cause of the grim key reordering** (code read, not guessed): `src/cli/printer.rs:62-65` in `render_json`:

```rust
if colored {
    let value = serde_json::to_value(value).map_err(io::Error::other)?;
    colored_json::to_colored_json(&value, colored_json::ColorMode::On)...
} else { serde_json::to_string_pretty(value)... }
```

`Cargo.toml:45` enables only `raw_value` on `serde_json`, not `preserve_order`. The `serde_json::Map` docs say that without `preserve_order` "all JSON maps are always kept in a sorted state" ([serde_json Map](https://docs.rs/serde_json/latest/serde_json/struct.Map.html)); so `to_value` sorts. The doc comment on `render_json` says the plain branch is "byte-identical to what every report emitted before", which is true, and claims nothing about the coloured one. [JOC] pinned this module as "pretty JSON, 2-space; colour through colored_json when `--color` resolves on" and did not compare the key order. Fix options: colourise the `to_string_pretty` text (`colored_json::to_colored_json_auto` takes a `&str`/`Value`; a tokenising pass keeps order), or enable `serde_json/preserve_order` (this also changes `Value` ordering everywhere), or pin the order explicitly and accept alphabetical in both paths (a break for pipe consumers that eyeball order, so it is the worst choice).

**Who is hit.** A consumer sees the coloured path only when stdout is a colour terminal, or when `CLICOLOR_FORCE` or `--color always` is set. An agent harness that allocates a pty therefore reads a different byte stream from CI. The values are the same, so a JSON-parsing consumer is unaffected; a byte-diff golden, `cmp`, or a `head -c` pipeline is.

**The same-environment half from [DED] is confirmed and extended.** [DED] measured 17 of 17 reruns identical; this run measured 20 of 20 identical on rerun and on the 8-way parallel run.

### 2. Rerun determinism, five check scripts

Harness `/tmp/claude-1000/s/645331188365/scratchpad/scr.py`. Scripts (each `python3 -I <script> --root <abs> --format json`, root = a copy of `skills/ux-cli` plus `skills/docs-quality-reference`): `code-docs-reference/checks/comment_census.py`, `docs-quality-reference/checks/links_raw.py`, `prose.py`, `page_type.py`, `landing_check.py`. A sixth, `guard_recogniser.py "some text here"`, ran as a control. 18 variants: rerun, `PYTHONHASHSEED` 1, 2, random, random, `en_US.UTF-8`, `de_DE.UTF-8`, `LC_ALL` empty, `TZ=Asia/Kolkata`, `COLUMNS=20`, `NO_COLOR=1`, pty, cwd `/`, cwd deep inside the root, `HOME` moved, `PYTHONIOENCODING=latin-1`, and the root copied to another directory.

| Script | rc | bytes | indent | Differences |
|---|---|---|---|---|
| comment_census | 0 | 641 | 2 | pty CRLF only |
| links_raw | 1 | 8701 | 2 | pty CRLF; **root copied: 9115 bytes, `page` and `message` differ** |
| prose | 1 | 17457 | 2 | pty CRLF; **root copied: `path` differs** |
| page_type | 1 | 7034 | 2 | pty CRLF; **root copied: `path` differs** |
| landing_check | 1 | 3407 | 2 | pty CRLF; **root copied: `path` differs** |
| guard_recogniser | 0 | 30 | none | pty CRLF only |

- **0 differences** from `PYTHONHASHSEED` (5 values), `LC_ALL` (`en_US.UTF-8`, `de_DE.UTF-8` falling back, empty), `TZ`, `COLUMNS`, `NO_COLOR`, cwd, `HOME`, `PYTHONIOENCODING`, or rerun, for 6 of 6 scripts. Python 3.14.10.
- **Absolute-path leak, cause class "absolute path":** the scripts print the `--root` argument as typed. Evidence: `--root .` from the root gives `"path": "d/docs-quality-reference/checks/fixtures/landing_check/fail-landing.md"`; `--root ..` from a subdirectory gives `"../d/docs-quality-reference/..."`; an absolute `--root` gives `/tmp/claude-1000/.../rootA/d/...`. `grep -c "/tmp/claude"` over the `links_raw --root .` output is 0. This breaks JDOC-SHAPE-20's "repo-relative `/`-separated paths" for 4 of 5 scripts unless the caller passes `--root .` from the root. The shipped skill instructions can still say `--root /abs/path` and produce machine-specific bytes.
- **Output encoding:** all five emit pure ASCII for ASCII input. For `é.md` and `é😀` content, `prose.py` printed `"path": "é.md"` (measured in `rootD`). Rust tools print the raw characters (Finding 4, item 1).
- **Indent and newline:** 5 of 6 are 2-space and end in one `\n`; `guard_recogniser` has no indent. JDOC-SHAPE-17 already records the indent drift.

### 3. The strict reader

Code (`/tmp/claude-1000/s/645331188365/scratchpad/strict_json.py`), Python 3.11+, stdlib only:

```python
import json, math

class StrictJSONError(ValueError): pass

def _pairs(pairs):
    seen = set()
    for k, _ in pairs:
        if k in seen: raise StrictJSONError(f"duplicate key {k!r}")
        seen.add(k)
    return dict(pairs)

def _const(name): raise StrictJSONError(f"non-finite literal {name}")   # NaN, Infinity, -Infinity

def _float(s):                       # 1e999 overflows to inf and never reaches parse_constant
    v = float(s)
    if not math.isfinite(v): raise StrictJSONError(f"number {s} overflows to non-finite")
    return v

def _int(s):                         # I-JSON: only +/-(2**53-1) interoperates
    v = int(s)
    if abs(v) > 2**53 - 1: raise StrictJSONError(f"integer {s} outside +/-(2**53-1)")
    return v

def strict_loads(data: bytes, *, i_json_ints=False):
    if not isinstance(data, (bytes, bytearray)): raise TypeError("pass bytes")
    if data[:3] == b"\xef\xbb\xbf": raise StrictJSONError("UTF-8 BOM")
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"): raise StrictJSONError("UTF-16 BOM")
    try: text = bytes(data).decode("utf-8")        # strict: rejects overlongs and encoded surrogates
    except UnicodeDecodeError as e: raise StrictJSONError(f"invalid UTF-8: {e}") from None
    try:
        doc = json.loads(text, object_pairs_hook=_pairs, parse_constant=_const,
                         parse_float=_float, parse_int=_int if i_json_ints else None)
    except json.JSONDecodeError as e:
        if e.msg.startswith("Extra data"):
            raise StrictJSONError(f"trailing data or second document at offset {e.pos}") from None
        raise StrictJSONError(f"syntax: {e}") from None
    try: json.dumps(doc, ensure_ascii=False).encode("utf-8")   # an escaped lone surrogate survives json.loads
    except UnicodeEncodeError: raise StrictJSONError("lone surrogate in a string or key") from None
    return doc
```

Why each piece is needed (documented behaviour, then measurement):

| Defect | Stdlib default | Hook | Source |
|---|---|---|---|
| Duplicate keys | "ignores all but the last name-value pair" | `object_pairs_hook` | [Python json docs](https://docs.python.org/3/library/json.html); RFC 8259 §4 "behavior ... is unpredictable"; RFC 7493 §2.3 "MUST NOT have members with duplicate names" |
| `NaN`, `Infinity`, `-Infinity` | "accepts and outputs ... as if they were valid" | `parse_constant` | Python docs; RFC 8259 §6 "not permitted" |
| `1e999` | becomes `inf`, `parse_constant` is not called (measured) | `parse_float` | measured |
| Lone surrogate (`"\ud800"`) | parsed into a `str` holding a surrogate | round-trip encode | RFC 8259 §8.2 "unpredictable"; RFC 7493 §2.1 "MUST NOT include code points that identify Surrogates"; RFC 8785 §3.2.2.2 "MUST cause ... terminate with an appropriate error" |
| BOM | `str` input raises; `bytes` input accepts | byte prefix check | see below |
| Trailing data, multiple documents | `json.loads` raises `Extra data` | map to a named error | measured |
| Non-UTF-8 bytes | `bytes` input auto-detects UTF-16/32 | strict `decode("utf-8")` | see below |

**The BOM and encoding asymmetry** is the non-obvious one. The Python docs say "This module's deserializer raises a `ValueError` when an initial BOM is present" ([docs](https://docs.python.org/3/library/json.html)), and that is true only for `str`. The CPython source ([Lib/json/__init__.py](https://raw.githubusercontent.com/python/cpython/main/Lib/json/__init__.py)) shows that for bytes it runs `s = s.decode(detect_encoding(s), 'surrogatepass')`, and `detect_encoding` returns `utf-8-sig`, `utf-16` or `utf-32` on a BOM. Measured, for a file holding `EF BB BF {"a":1}`:

```
open(p,"r",encoding="utf-8") -> REJECT JSONDecodeError Unexpected UTF-8 BOM
open(p,"rb")                 -> {'a': 1}
open(p,"r",encoding="utf-8-sig") -> {'a': 1}
Path(p).read_text()          -> REJECT Unexpected UTF-8 BOM
json.loads(open(p,"rb").read()) -> {'a': 1}
```

So the choice of file mode decides whether a BOM is an error. RFC 8259 §8.1 allows a parser to "ignore the presence of a byte order mark rather than treating it as an error" and forbids generators from adding one, so tolerance is legal; a rule that says "no BOM" has to be enforced on bytes. `surrogatepass` also means `ED A0 80` (a CESU-style encoded surrogate) is accepted by `json.loads(bytes)` and rejected by the strict reader (measured, case "raw encoded surrogate").

**Test results** (`strict_test.py`, 24 cases): 0 mismatches against the expected verdicts. The 12 cases that stdlib `json.loads(bytes)` accepts and the strict reader rejects: duplicate key, duplicate key via escape (`"a"`), `NaN`, `Infinity`, `-Infinity`, `1e999`, escaped lone high surrogate, lone low surrogate in a key, encoded surrogate bytes, UTF-8 BOM, UTF-16LE with BOM, UTF-16LE without BOM. Both reject trailing garbage, two concatenated documents, two JSONL lines, a trailing comma, empty input, single quotes and comments. Both accept a document with one trailing newline and a valid escaped surrogate pair. With `i_json_ints=True`, `9007199254740993` is rejected.

### 4. What fails the strict reader

**Emitted documents.**

| Corpus | Result | Command |
|---|---|---|
| ocx and grim live documents (12 ocx incl. a usage error, 10 grim incl. `lock`) | 22 pass, 0 fail | `strict_loads(stdout_bytes)` over the harness commands |
| Catalog tracked `*.json` | 555 pass, 0 fail | `git ls-files '*.json'` then `strict_loads` |
| Catalog tracked `*.jsonl` | 714 lines pass, 0 fail | split on LF, `strict_loads` per line |
| Check script `prose.py --root .` with a file named `bad\xff.md` | **1 fail: `lone surrogate in a string or key`** (output contains `"\udcff"`, rc 1) | `python3 -I strict_json.py o.bin` |

The failing case is a real emitter bug class, not a fixture artefact: `os.walk` and `Path.rglob` return filenames decoded with `surrogateescape`, and `json.dumps` with the default `ensure_ascii=True` writes them as `\udcff`. With `ensure_ascii=False` and a strict stdout encoding the script would crash loudly instead (Python raises `UnicodeEncodeError` on `str.encode("utf-8")` of a lone surrogate). Rust is not exposed: `serde_json` serializes strings from valid UTF-8 `String`s only, and the 0 floats in ocx reports (0 of 1901 integers in the goldens are above 2^53-1, 0 floats in 69 conformance documents) mean no NaN path. `serde_json` writing `null` for NaN is UNVERIFIED in a primary source (only a search result and a forked test); the ES behaviour was measured: `node -e 'JSON.stringify([NaN,Infinity,-0])'` prints `[null,null,0]`, while Python's `json.dumps([nan, inf, -0.0])` prints `[NaN, Infinity, -0.0]` (non-JSON).

**The catalog's own JSON loaders.**

| Scope | Sites | Files | Strictness hooks |
|---|---|---|---|
| All tracked Python (207 files; 79 import `json`) | 101 (`json.loads` 97, `json.load` 4) | 55 | **0** (`grep -l 'object_pairs_hook\|parse_constant'` is empty) |
| `skills/**` | 53 | 28 | 0 |
| `skills/*/checks/*.py` (70 top-level scripts) | 51 | 26 | 0 |
| `.agents/**` research and eval scratch | 48 | 27 | 0 |
| plus one `JSONDecoder().raw_decode` | `json_output_check.py:82` | 1 | 0 |

Of the 53 `skills/` sites, 31 read a file the catalog or a user authored (`read_text`, `open`), about 4 parse subprocess output, the rest parse inline strings or stdin. The load-bearing one is `one_document()` in `skills/ux-agent-interfaces/checks/json_output_check.py`, the conformance probe for UX-AGENT-04 and 09:

```
'{"schema_version":1,"schema_version":2}\n'  -> {'schema_version': 2}
'{"schema_version":1,"x":NaN}\n'             -> {'schema_version': 1, 'x': nan}
'﻿{"schema_version":1}\n'               -> None
'\n\n{"schema_version":1}\n\n\n'             -> {'schema_version': 1}
'{"a":"\\ud800"}'                            -> {'a': '\ud800'}
```

It rejects a BOM only because the subprocess decodes to `str` (`text=True`), accepts leading and trailing blank lines (JDOC-SHAPE-17 wants exactly one trailing LF), and sees a duplicated `schema_version` as the later value. JDOC-SHAPE-01 and 17 verify exactly those properties and name "reject duplicate keys with `object_pairs_hook`", yet the catalog's one shipped checker for that family does not.

### 5. Canonical form: JCS or not

**What RFC 8785 is.** "This specification defines how to create a canonical representation of JSON data" and exists because "Cryptographic operations like hashing and signing need the data to be expressed in an invariant format" ([RFC 8785](https://www.rfc-editor.org/rfc/rfc8785), Abstract and §1, fetched). Its rules: input is I-JSON (no duplicate names, numbers as IEEE 754 doubles; larger values "should be sent as JSON strings"); "Whitespace between JSON tokens MUST NOT be emitted" (§3.2.1); numbers use ECMAScript `Number.prototype.toString` (§3.2.2.3); strings escape only `"`, `\`, and U+0000 to U+001F (short forms `\b \t \n \f \r`, others lowercase `\u00xx`); lone surrogates "MUST cause a compliant JCS implementation to terminate with an appropriate error" (§3.2.2.2); property names sort as arrays of UTF-16 code units, "pure value comparisons" (§3.2.3); no Unicode normalization (§3.1). The output is a single line ("may be less than ideal for debugging and logging", Appendix C).

**Measured divergence between "stable key order" and JCS** (`jcsdiff.py`: Python `json.dumps(sort_keys=True, ensure_ascii=False, separators=(",",":"))` versus Node `JSON.stringify` over keys sorted with the default JS sort, which is the RFC 8785 reference algorithm, Appendix A). 13 of 22 cases differ:

| Input | Python sorted+compact | JCS (ES) |
|---|---|---|
| `[1.0]`, `[0.0]`, `[-0.0]` | `[1.0]`, `[0.0]`, `[-0.0]` | `[1]`, `[0]`, `[0]` |
| `[1e20]`, `[100000000000000000000.0]` | `[1e+20]` | `[100000000000000000000]` |
| `[1e-7]`, `[0.000001]` | `[1e-07]`, `[1e-06]` | `[1e-7]`, `[0.000001]` |
| `[-0.0000033333333333333333]` | `[-3.3333333333333333e-06]` | `[-0.0000033333333333333333]` |
| `[1E5]` | `[100000.0]` | `[100000]` |
| `[9007199254740993]` | `[9007199254740993]` | `[9007199254740992]` (precision lost; RFC says use a string) |
| `[12345678901234567890]` | unchanged | `[12345678901234567000]` |
| keys `€`, `\r`, `דּ` (U+FB33), `1`, `😀` (U+1F600), U+0080, `ö` | `... €, דּ, 😀` | `... €, 😀, דּ` (UTF-16 surrogate 0xD83D sorts before 0xFB33) |

Cases that match: `5e-324`, `1.7976931348623157e+308`, `295147905179352830000`, `1e21`, `1e23`, `333333333.3333333`, `1424953923781206.2`, ASCII key sort, and control-character escapes. So the two approaches are byte-identical when every number is an integer in ±(2^53-1) and keys have no astral characters mixed with U+E000 to U+FFFF. The fleet qualifies today: ocx reports hold 0 floats and 0 integers above 2^53-1 across 69 conformance documents and 13 goldens, and 0 non-ASCII keys. The catalog's 555 `*.json` carry 3033 floats (2760 non-integral) and 0 non-ASCII keys, almost all in research scratch.

**Fleet ground truth.** ocx already applies the rule, by dependency `serde_json_canonicalizer` (workspace `Cargo.toml:104`):

- `crates/ocx_project/src/hash.rs:43`: the lock's declaration hash is `sha256` of the JCS form of `{"default": [[name, identifier], ...], ...}`; the file says the corpus is "FROZEN" and the version constant must be bumped on any change. The rule works because the hash is recomputed from a logical value on every run and compared across machines.
- `crates/ocx_sign/src/verify/tlog.rs:60` (and `attestation_sidecar.rs:475`, `simplesigning_read.rs:504`): Rekor signed-entry-timestamp verification re-serializes the payload "as cosign does" in RFC 8785 form, because the signer is a different program.
- grim: 0 references to a canonicalizer in `Cargo.toml`, `Cargo.lock`, `crates/*/Cargo.toml`; digests are `Algorithm::Sha256.hash(<bytes>)` over bytes that are already stored (e.g. `src/oci/description.rs:166`).
- Catalog Python: 5 files import `hashlib`, 0 of them also call `json.dumps`.

**Counter-examples where canonicalization is the wrong tool.** The OCI image-spec says a digest "uniquely identifies content by taking a collision-resistant hash of the bytes" and "Content C is a string of bytes"; canonicalization is a `MAY` ([descriptor.md](https://github.com/opencontainers/image-spec/blob/main/descriptor.md)). DSSE says the protocol "SHOULD avoid depending on canonicalization for security", that "Two semantically different payloads could have the same canonical encoding", and prefers to "transmit the encoded byte stream exactly as it was signed, which the verifier verifies before parsing" ([DSSE background](https://github.com/secure-systems-lab/dsse/blob/master/background.md)). So when exact bytes travel with the hash, hash the bytes and skip JCS.

**Decision rule** (proposed as JDOC-SHAPE-35):

1. Does any program compute a hash, signature, MAC, or equality-by-digest over a value the producer *re-serializes* (so producer and verifier may not hold identical bytes)? **Yes: JCS** (RFC 8785), pinned by a frozen corpus and a version constant. **No: go to 2.**
2. Do the exact bytes travel or sit in storage with the hash (OCI blob, DSSE payload, a lock file's stored text)? **Hash the bytes.** No canonical form is needed, and canonicalizing is a (small) hazard.
3. Otherwise (stdout reports, goldens, diffs, caches keyed by the command line): use the family byte form of JDOC-SHAPE-17 and 18, which is fixed key order, 2-space indent, raw UTF-8, one trailing LF. Never hash that form: it carries indent and a newline.
4. If JCS is chosen: reject lone surrogates and duplicate names on input, forbid floats and integers above 2^53-1 in the hashed value (use strings), note that Python's `json.dumps` is not a JCS implementation (use a vetted library; no stdlib one exists, UNVERIFIED for 2026-12), and do not add a trailing newline to the hashed bytes.

## Effect on the existing ruleset

| Rule ID | Verdict | Exact new rule text proposed | Evidence |
|---|---|---|---|
| JDOC-SHAPE-01 | SHARPENED | Replace the duplicate-key clause with: "Every consumer in the catalog parses a tool's output with the shared `strict_loads` (JDOC-SHAPE-34): it rejects duplicate member names (also via escapes), `NaN`/`Infinity`, numbers that overflow to infinity, lone surrogates, a BOM, non-UTF-8, trailing data and a second document." | Findings 3, 4: `json.loads` accepts 12 of 24 probe cases; `json_output_check.one_document` returns `{'schema_version': 2}` for a duplicated key |
| JDOC-SHAPE-17 | CONTRADICTED (grim) and SHARPENED | "Write a single document 2-space indented, as UTF-8 **without escaping non-ASCII characters** and without BOM, with exactly one trailing `\n`. Write the same bytes to a pipe and a TTY: ANSI escape sequences are the only allowed difference, and removing them (`ESC[..m`) must give the piped bytes, including **key order**. Probe on raw bytes, not on a parsed document." | grim colour path re-sorts keys: 4 of 9 commands differ after ANSI strip (`printer.rs:62-65`); Python scripts write `é` where serde writes `é` (0 of 20 emitters pass `ensure_ascii=False`); `one_document` accepts `\n\n{..}\n\n\n` |
| JDOC-SHAPE-18 | CONFIRMED (ocx, scripts) and SHARPENED | Add: "A colour or TTY path never re-orders keys: declared order is part of the contract in every output mode. Where a rule means 'sorted', it states the comparison: code point for the family byte form, UTF-16 code unit only inside a JCS-hashed value." | ocx 0 of 11 reorder; grim 4 of 9 reorder under colour; sorted-key definitions diverge for astral keys (Finding 5) |
| JDOC-SHAPE-19 | CONFIRMED and SHARPENED | "A read-only JSON command run twice in one environment produces identical stdout. A third run varies exactly these and must still match byte for byte: `LC_ALL`/`LANG` (`C`, `en_US.UTF-8`), `TZ`, `COLUMNS`, `NO_COLOR`, cwd depth (project found by walk), `PYTHONHASHSEED`, and 8 concurrent copies. These are expected to differ and must be declared volatile pointers: `HOME`-derived paths, the project or workspace directory, the parent shell. A pty run must equal the pipe run after ANSI and CRLF removal." | 0 differences for 20 of 20 ocx and grim commands and 6 of 6 scripts across those variants (Findings 1, 2); differences only in the declared classes |
| JDOC-SHAPE-20 | SHARPENED | "A check script's finding `path` (and any path inside `message`) is relative to its root and `/`-separated, independent of how `--root` is spelled (absolute, `.`, `..`). The same tree scanned from two directories gives identical bytes." | 4 of 5 scripts print the `--root` argument verbatim: 9115 vs 8701 bytes (`links_raw`), `path` differs in `prose`, `page_type`, `landing_check`; `--root .` gives 0 absolute paths |
| JDOC-SHAPE-33 | NEW | See candidate G1. | Findings 3, 4 |
| JDOC-SHAPE-34 | NEW | See candidate G2. | Findings 3, 4 |
| JDOC-SHAPE-35 | NEW | See candidate G3. | Finding 5 |
| Open question "environment-varied rerun" | CONFIRMED (answered) | Close it: the matrix is run; the residual unknown is `de_DE.UTF-8`, which this host lacks (UNVERIFIED). | Findings 1, 2 |
| Open question M142 (duplicate keys, lone surrogates) | CONFIRMED (answered) | Close it with JDOC-SHAPE-33 and 34. | 22 of 22 live documents pass; 1 catalog script fails on a non-UTF-8 filename |
| UX-AGENT-04 checker `json_output_check.py` (E7) | SHARPENED | Add to E7: parse with `strict_loads` instead of `raw_decode`, and require exactly one trailing LF on the raw bytes. | Finding 4 |

## Normative guidance candidates

### G1. JDOC-SHAPE-33: emitted documents are strict-readable

- **Rule.** Every document a tool writes parses with `strict_loads` (Finding 3). Python emitters call `json.dumps(doc, ensure_ascii=False, allow_nan=False, indent=2)` and write UTF-8 with strict errors; a filename or other OS-derived string is made valid first (`os.fsdecode(p).encode("utf-8", "backslashreplace").decode("utf-8")`). Rust emitters keep floats out of reports, or reject non-finite values before serializing.
- **Rationale.** `ensure_ascii=True` turns a `surrogateescape` filename into the escaped lone surrogate `"\udcff"`, which RFC 8259 §8.2 calls unpredictable and RFC 8785 requires a canonicalizer to reject. `allow_nan=True` (the default) emits `NaN`, which is not JSON ([Python docs](https://docs.python.org/3/library/json.html)). Measured: `prose.py` emits the surrogate (rc 1, 170 bytes).
- **Verification.** Class **deterministic + probe**. Algorithm: (a) run each command or script on a fixture that contains a file named `bad\xff.md` (bytes `62 61 64 ff 2e 6d 64`), a name with `é😀`, and a value that would overflow; (b) feed stdout bytes to `strict_loads`; any `StrictJSONError` is a finding; (c) static grep at the emit site: `json.dumps?\(` without `ensure_ascii=False` and without `allow_nan=False`. False positives: scripts that print only ASCII constants.
- **Severity.** MUST for check scripts and any tool that echoes a path; SHOULD elsewhere.

### G2. JDOC-SHAPE-34: strict readers for tool output

- **Rule.** Code that parses JSON it did not author in the same process (a tool's stdout, a downloaded manifest, a research harness's captured samples) uses one vendored `strict_loads` (about 45 lines, in `skills/clijson-reference/checks/`), reading `bytes`, never `json.load(text_file)` and never `JSONDecoder().raw_decode` for a whole document. Reading a file the same repo wrote and tests (a config, a fixture) may use `json.loads`; the default there is `SHOULD`.
- **Rationale.** 0 of 101 loader sites use a hook; the shipped checker for UX-AGENT-04 returns the second `schema_version`. A reader that accepts a duplicate name hides exactly the bug JDOC-SHAPE-01 forbids ("RFC 8259 §4: behavior ... unpredictable"). The BOM outcome depends on `open(p)` versus `open(p, "rb")`, so reviewers cannot tell from the call site.
- **Verification.** Class **deterministic + probe**. Algorithm: (a) AST-walk each Python file; flag `json.load(`, `json.loads(` and `raw_decode(` calls whose enclosing module does not import `strict_loads`, scoped by an include list of "foreign input" modules; (b) behaviour probe with the 12 stdlib-accepts cases of `strict_test.py`: feed each to the reader under test via its CLI or API, and require rejection. A check script's `--self-test` carries these planted inputs. False positives: loaders of the repo's own tracked files (list them in the ledger).
- **Severity.** MUST for conformance checkers (`json_output_check.py`, `cli_matrix.py` style probes); SHOULD for the rest.

### G3. JDOC-SHAPE-35: canonical form decision rule

- **Rule.** Use RFC 8785 JCS if and only if a hash, signature or digest comparison runs over a value that the verifier re-serializes. Everywhere else the family byte form (JDOC-SHAPE-17 and 18) applies and is never hashed. Where JCS is used: the hashed value contains no floats and no integers beyond ±(2^53-1) (use strings), the JCS output carries no trailing newline, a frozen corpus of expected digests plus a version constant guard the algorithm, and the JCS implementation is a vetted library, never `json.dumps(sort_keys=True)`.
- **Rationale.** Sorted-key, compact `json.dumps` and JCS differ in 13 of 22 measured cases (numbers, big integers, astral key order). Using the stdlib form for a cross-implementation hash gives digests that no other language reproduces. Using JCS for stdout makes goldens unreadable and unstable under any number change. ocx applies exactly this split (2 JCS sites for hash and signature; stdout reports in the pretty form).
- **Verification.** Class **judgment + heuristic**, with a deterministic half. Judgment heuristic "who re-serializes?": name the hashed value, then ask whether a program other than the producer rebuilds the bytes from the logical value. Deterministic half: grep for `hashlib`/`Sha256`/`sha256` within 10 lines of `json.dumps`/`serde_json::to_`: each hit must be in a ledger as `jcs` (and then call a canonicalizer: `serde_json_canonicalizer`, an RFC 8785 library) or `bytes-as-stored`. Measured today: 0 hits in the catalog's Python (5 `hashlib` files, 0 with `json.dumps`).
- **Severity.** MUST when a hit is in a security-relevant path (signature, lock hash); SHOULD otherwise.

### G4. Sharpening candidates folded into existing rules (no new IDs)

- 17: colour-stripped equality check, including key order, via `script -qec "<cmd> 2>/dev/null" /dev/null`; deterministic probe: `strip_ansi(pty_stdout).replace("\r\n","\n") == pipe_stdout`.
- 19: the variant list above, with a ledger of declared-volatile pointers (`/home`, `/project`, `/workspace`, `/shell`).
- 20: path normalisation for scripts, probed by scanning the same tree via `--root <abs>` and `--root .` and comparing bytes.

## AI-agent angle

- **The pty trap.** An agent whose tool harness allocates a pty sees grim's coloured, key-reordered, ANSI-laden output; one that pipes sees plain output. `jq` and `json.loads` hide the reorder; `cmp`, `diff` and `head -c` against a golden do not. The rule "strip ANSI and compare" must be part of the probe, and agents should pass `--color never` or `NO_COLOR=1` when capturing output for byte comparison.
- **Shortest-code emission.** `json.dumps(findings)` is the one-liner an agent writes. It escapes non-ASCII, accepts NaN, and silently emits lone surrogates for odd filenames. The emit-site grep in G1 (`ensure_ascii=False` and `allow_nan=False` in one place) catches it; ship a helper `emit(doc)` and have the rule say "call `emit`".
- **Shortest-code reading.** `json.load(open(p))` is the agent default. It fails on a BOM (text mode) but accepts one in binary mode, so agent-written readers behave differently by accident. G2 gives agents one function to import; the self-test inputs are agent-proof because they are named cases.
- **"Looks canonical" bias.** Agents conflate `sort_keys=True` with canonical JSON and reach for it to hash content. Measured: it matches JCS only for ASCII keys and safe integers. The G3 heuristic ("who re-serializes?") is short enough to apply in a review.
- **Trusting stderr and exit codes.** A script that exits 1 with valid-looking JSON (the surrogate case) passes an agent's `rc` check and `json.loads` check, then crashes a strict consumer later, far from the cause.
- **Absolute `--root`.** Agents habitually pass absolute paths (the shell tool gives them `pwd`). The scripts then leak the machine's path into goldens and cached findings; the sharpened rule 20 means the output no longer depends on how the agent spelled the root.

## Contested / evolving

- **Pretty versus compact (carried from [JDS]).** Pretty output is pinned for diffs. JCS is single-line by definition. The two never meet if G3 holds (JCS is for hash inputs, not for stdout), but a future "hash the stdout" use would force the choice.
- **BOM tolerance.** RFC 8259 §8.1 lets parsers ignore a BOM; JSON Lines says one "must NOT be included" ([jsonlines.org](https://jsonlines.org/)); RFC 7493 is silent (fetched; it contains no BOM rule). The family rule chooses rejection for the strict reader. A reader of third-party files that start with a BOM (Windows editors) will need an explicit `utf-8-sig` opt-in, not a default.
- **Safe-integer bound in the reader.** `i_json_ints=True` enforces RFC 7493 §2.2 but rejects legitimate 64-bit IDs. It is opt-in. ocx has 8 `uint64` report fields without the 2^53-1 bound ([JOC] smell 7); none exceeded it in 345 sampled integers.
- **grim's colour path.** Whether to fix it (`colored_json` over the pretty text), enable `preserve_order`, or document alphabetical order for TTY consumers is a grim owner decision. `preserve_order` also changes `serde_json::Value` ordering across the crate, a wider blast radius than the printer.
- **Locale.** `de_DE.UTF-8` is not installed on this host (`locale -a` lists `C`, `C.utf8`, `en_US.utf8`, `POSIX`), so the setting fell back to `C`. The claim "locale does not change numbers" is measured for `en_US.UTF-8` and follows from `serde_json` and Python `json` not calling locale APIs, but a decimal-comma locale itself was not exercised: UNVERIFIED for de_DE specifically.
- **Version skew.** The installed binaries are ocx 0.6.8 and grim 0.16.0; repos are 0.7.0 and 0.17.1 ([JOC]). The grim printer source read is from the 0.17.1 checkout; the reordering was measured on the 0.16.0 binary, so both show it. ocx 0.7.0 behaviour is UNVERIFIED.
- **JCS libraries.** No JCS function is in the Python stdlib; third-party libraries exist but none was evaluated here. UNVERIFIED which one the catalog should vendor, if it ever needs JCS in Python.
- **`serde_json` NaN to `null`.** Plausible and consistent with ES `JSON.stringify` (measured), but a primary `serde_json` source was not read: UNVERIFIED.

## Sources

| # | Source | Kind | Used for |
|---|---|---|---|
| 1 | [RFC 8785, JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785) (fetched 2026-12-11) | primary spec | scope, §3.2.1 whitespace, §3.2.2.2 lone surrogates, §3.2.2.3 numbers, §3.2.3 UTF-16 sort, Appendix B table, Appendix C |
| 2 | [RFC 8259, JSON](https://www.rfc-editor.org/rfc/rfc8259) (fetched) | primary spec | §4 duplicate names, §6 NaN, §8.1 BOM and UTF-8, §8.2 unpaired surrogates |
| 3 | [RFC 7493, I-JSON](https://www.rfc-editor.org/rfc/rfc7493) (fetched) | primary spec | §2.1 surrogates, §2.2 2^53-1, §2.3 duplicates and order |
| 4 | [Python json module docs](https://docs.python.org/3/library/json.html) (fetched) | primary docs | `object_pairs_hook`, `parse_constant`, duplicate keys, BOM, `allow_nan`, `sort_keys`, `raw_decode` |
| 5 | [CPython Lib/json/__init__.py](https://raw.githubusercontent.com/python/cpython/main/Lib/json/__init__.py) (fetched) | primary source | bytes path `decode(detect_encoding(s), 'surrogatepass')` |
| 6 | [OCI image-spec descriptor.md](https://github.com/opencontainers/image-spec/blob/main/descriptor.md) (fetched) | primary spec | digest is over bytes, canonicalization is MAY |
| 7 | [DSSE background.md](https://github.com/secure-systems-lab/dsse/blob/master/background.md) (fetched) | primary spec | why signing exact bytes beats canonical JSON |
| 8 | [serde_json::Map docs](https://docs.rs/serde_json/latest/serde_json/struct.Map.html) (fetched, first 100k chars) | primary docs | maps sorted unless `preserve_order` |
| 9 | [jsonlines.org](https://jsonlines.org/) (fetched) | primary spec | UTF-8, LF, no BOM, no blank lines |
| 10 | [RFC 8259 §4 re-fetch](https://www.rfc-editor.org/rfc/rfc8259#section-4) (fetched) | primary spec | "unordered collection", last-pair-wins |
| 11 | Measured: `/tmp/claude-1000/s/645331188365/scratchpad/matrix.py`, `matrix_out.txt` (20 commands, 14 variants) | primary, measured | Finding 1 |
| 12 | Measured: `/tmp/claude-1000/s/645331188365/scratchpad/scr.py`, `scr_out.txt` (6 scripts, 18 variants) | primary, measured | Finding 2 |
| 13 | Measured: `strict_json.py`, `strict_test.py` (24 cases), loader greps over `git ls-files '*.py'` | primary, measured | Findings 3, 4 |
| 14 | Measured: `jcsdiff.py` with `node` v26.13.1 `JSON.stringify` and the RFC 8785 Appendix A sort | primary, measured | Finding 5 |
| 15 | Source read: `/home/mherwig/dev/grimoire-rs/grimoire/src/cli/printer.rs:50-85`, `Cargo.toml:45` | primary, source | grim colour path |
| 16 | Source read: `/home/mherwig/dev/ocx-sh/ocx/crates/ocx_project/src/hash.rs`, `crates/ocx_sign/src/verify/tlog.rs:60`, workspace `Cargo.toml:104` | primary, source | where ocx uses JCS |
| 17 | [WebSearch: serde_json NaN serialized as null](https://www.github.com/olson-sean-k/decorum/issues/36) (search snippets only, not fetched) | secondary, UNVERIFIED | NaN to `null` claim, flagged UNVERIFIED |
