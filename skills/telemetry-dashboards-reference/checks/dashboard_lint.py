#!/usr/bin/env python3
"""Offline lint for Grafana dashboard JSON (TEL-DASH-02, TEL-DASH-03, TEL-DASH-04).

    python3 -I dashboard_lint.py PATH...     PATH is a file or a directory (walked for *.json)
    python3 -I dashboard_lint.py --self-test

Reads Classic JSON, the v1 resource wrapper and the v2 form. Prints one line per
finding and nothing on a clean run. Exit 0 clean, 1 findings (unreadable files count), 2 usage error (missing path, no files).

TEL-DASH-02  no datasource variable, or a panel or query names a datasource
TEL-DASH-03  panel without a unit or a question, or a ratio without percentunit
TEL-DASH-04  average of a quantile, or histogram_quantile not over sum by (le)
rate-interval  a fixed rate window ($__range exempts stat panels only)
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import sys
from pathlib import Path

DS_VAR = re.compile(r"\$\{?(ds|datasource)\}?")
AGGREGATE = re.compile(r"\b(avg|sum|min|max|quantile)(_over_time)?\b(\s*(by|without)\s*\([^)]*\))?\s*\(\s*([0-9.]+\s*,\s*)?histogram_quantile\(")  # fmt: skip
AVG_SERIES = re.compile(r"\bavg(_over_time)?\s*\(\s*[a-z_:]*\{[^}]*quantile\s*=|\bavg(_over_time)?\(.*\bp\d\d\b")  # fmt: skip
FIXED_WINDOW = re.compile(r"(?<!_)\b(rate|irate|increase)\(\w[^\[]*\[\d+[smhd]\]")
UNIT_FREE = (None, "", "none", "short")


def panels(doc):
    """Yield (title, viz, unit, description, [(expr, datasource)])."""
    body = doc.get("spec", doc)
    if "elements" in body:
        for el in body["elements"].values():
            sp = el["spec"]
            viz = sp["vizConfig"]
            qs = [(q["spec"]["query"]["spec"].get("expr", ""), (q["spec"]["query"].get("datasource") or {}).get("name"))
                  for q in sp["data"]["spec"]["queries"]]  # fmt: skip
            yield sp["title"], viz["group"], viz["spec"]["fieldConfig"]["defaults"].get("unit"), sp.get("description"), qs  # fmt: skip
        return
    flat = [
        q for p in body.get("panels", []) for q in (p, *p.get("panels", []))
    ]  # rows nest panels
    for p in flat:
        if p.get("type") in ("text", "row"):
            continue
        qs = [(t.get("expr", ""), ds_ref(t.get("datasource") or p.get("datasource"))) for t in p.get("targets", [])]  # fmt: skip
        yield p.get("title", "?"), p["type"], p.get("fieldConfig", {}).get("defaults", {}).get("unit"), p.get("description"), qs  # fmt: skip


def ds_ref(ds):
    return ds.get("uid") if isinstance(ds, dict) else ds


def has_ds_variable(doc):
    body = doc.get("spec", doc)
    if "elements" in body:
        return any(v.get("kind") == "DatasourceVariable" for v in body.get("variables") or [])
    return any(v.get("type") == "datasource" for v in body.get("templating", {}).get("list", []))


def close_paren(text, start):
    """Index of the parenthesis that closes the one opened just before start."""
    depth = 1
    for i in range(start, len(text)):
        depth += {"(": 1, ")": -1}.get(text[i], 0)
        if depth == 0:
            return i
    return len(text)


def quantile_args(expr):
    for m in re.finditer(r"histogram_quantile\(\s*[\d.]+\s*,", expr):
        yield expr[m.end() : close_paren(expr, m.end())].strip()


def keeps_le(arg):
    """True when arg is a sum that groups by le, or without a list that leaves le in."""
    pre = re.match(r"sum\s*(by|without)\s*\(([^)]*)\)\s*\(", arg)
    post = re.match(r"sum\s*\(.*\)\s*(by|without)\s*\(([^)]*)\)\s*$", arg, re.DOTALL)
    m = pre or post
    if not m:
        return False
    listed = re.search(r"\ble\b", m.group(2)) is not None
    return listed == (m.group(1) == "by")


def lint(path):
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    out = (
        []
        if has_ds_variable(doc)
        else ["TEL-DASH-02 no datasource variable (add a ds variable of type datasource)"]
    )
    for title, viz, unit, desc, queries in panels(doc):
        if unit in (None, "", "none"):
            out.append(f"TEL-DASH-03 {title!r}: unit missing")
        if not desc:
            out.append(f"TEL-DASH-03 {title!r}: description (the one question) missing")
        for expr, ds in queries:
            if ds and not DS_VAR.fullmatch(ds):
                out.append(f"TEL-DASH-02 {title!r}: hardcoded datasource {ds!r}")
            if AGGREGATE.search(expr) or AVG_SERIES.search(expr):
                out.append(f"TEL-DASH-04 {title!r}: average or other aggregate of a quantile")
            out += [f"TEL-DASH-04 {title!r}: histogram_quantile argument is not sum by (le) (...)" for a in quantile_args(expr) if not keeps_le(a)]  # fmt: skip
            if unit in UNIT_FREE and re.search(r"\)\s*/\s*[a-z(]|(?<![A-Za-z])ratio", expr):
                out.append(f"TEL-DASH-03 {title!r}: ratio expression needs unit percentunit")
            if FIXED_WINDOW.search(expr) and not (viz == "stat" and "$__range" in expr):
                out.append(f"rate-interval {title!r}: fixed rate window, use $__rate_interval")
    return out


def files_of(args):
    for a in args:
        p = Path(a)
        if p.is_dir():
            yield from sorted(p.rglob("*.json"))
        else:
            yield p


def run(args):
    missing = [a for a in args if not Path(a).exists()]
    files = list(files_of(args)) if not missing else []
    if missing or not files:
        print(f"dashboard_lint: no such path {missing}" if missing else f"dashboard_lint: no *.json under {args}")  # fmt: skip
        return 2
    bad = 0
    for f in files:
        try:
            found = lint(f)
        except (ValueError, KeyError, AttributeError, TypeError, OSError) as e:
            found = [f"unreadable ({e!r})"]
        for line in found:
            print(f"{f}: {line}")
        bad += len(found)
    return 1 if bad else 0


def expect(cond, msg):
    if not cond:
        raise SystemExit(f"self-test failed: {msg}")


def self_test():
    for arg, ok in [
        ("sum by (le, job) (rate(x_bucket[$__rate_interval]))", True),
        ("sum(rate(x_bucket[1m])) by (le)", True),
        ("sum without (instance) (rate(x_bucket[1m]))", True),
        ("sum(rate(x_bucket[1m]))", False),
        ("sum by (job) (rate(x_bucket[1m]))", False),
        ("sum without (le) (rate(x_bucket[1m]))", False),
        ("rate(x_bucket[1m])", False),
    ]:
        expect(keeps_le(arg) == ok, f"keeps_le({arg!r}) should be {ok}")
    fixtures = Path(__file__).resolve().parent / "fixtures" / "dashboards"
    expect(lint(fixtures / "good.json") == [], "good.json must lint clean")
    found = lint(fixtures / "neg-classic.json")
    for needle in ("no datasource variable", "'No unit': unit missing", "'No question': description", "hardcoded datasource 'abc123'", "'Ratio as short': ratio expression", "'Average of quantiles': average", "'No le': histogram_quantile argument", "'Bare rate': histogram_quantile argument", "'Fixed window': fixed rate window", "'Hidden in row': unit missing", "'Hidden in row': description", "'Hidden in row': hardcoded datasource 'abc'", "'Hidden in row': average"):  # fmt: skip
        expect(any(needle in line for line in found), f"neg-classic.json must report {needle!r}")
    expect(
        not any("'Stat exempt'" in line for line in found), "a stat panel with $__range is exempt"
    )
    with contextlib.redirect_stdout(io.StringIO()):
        status = run([str(fixtures / "neg-classic.json")])
    expect(status == 1, "findings must exit 1")
    with contextlib.redirect_stdout(io.StringIO()):
        expect(run([str(fixtures / "missing.json")]) == 2, "a missing path must exit 2")
        expect(run([str(fixtures.parent / "alerts")]) == 2, "a directory with no json must exit 2")
    print("dashboard_lint self-test ok")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        sys.exit(self_test())
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0 if len(sys.argv) > 1 else 2)
    sys.exit(run(sys.argv[1:]))
