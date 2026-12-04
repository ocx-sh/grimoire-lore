#!/usr/bin/env python3
"""Offline lint for Grafana dashboard JSON (TEL-DASH-02, 03, 04, 15).

    python3 -I dashboard_lint.py PATH...     PATH is a file or a directory (walked for *.json)
    python3 -I dashboard_lint.py --self-test

Reads Classic JSON, the v1 resource wrapper and the v2 form; a Perses file is skipped
with a note. Prints one line per finding and nothing on a clean run. Exit 0 clean, 1 findings (unreadable files count), 2 usage error (missing path, no files).

TEL-DASH-02  no datasource variable, or a panel or query names a datasource
TEL-DASH-03  panel without a unit or a question, or a ratio without percentunit
TEL-DASH-04  average of a quantile, or histogram_quantile not over sum by (le)
TEL-DASH-15  a title or legend names a statistic (avg, mean, pNN, median) its query does not compute
rate-interval  a fixed rate window ($__range exempts stat panels only)
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
from pathlib import Path

DS_NAMES = ("ds", "datasource")  # always accepted; datasource-typed variables add their own names
NO_UNIT_TYPES = (
    "nodeGraph",
    "logs",
    "alertlist",
    "news",
    "dashlist",
    "traces",
)  # panels with no unit
RATIO = re.compile(r"\)\s*/\s*[a-z(]|(?<![A-Za-z])ratio")
AGGREGATE = re.compile(r"\b(avg|sum|min|max|quantile)(_over_time)?\b(\s*(by|without)\s*\([^)]*\))?\s*\(\s*([0-9.]+\s*,\s*)?histogram_quantile\(")  # fmt: skip
AVG_SERIES = re.compile(r"\bavg(_over_time)?\s*\(\s*[a-z_:]*\{[^}]*quantile\s*=|\bavg(_over_time)?\(.*\bp\d\d\b")  # fmt: skip
FIXED_WINDOW = re.compile(r"(?<!_)\b(rate|irate|increase)\(\w[^\[]*\[\d+[smhd]\]")
QUANTILE_CALL = re.compile(r"histogram_quantile\(\s*([\d.]+)\s*,")
MEAN_WORD = re.compile(r"\b(avg|average|mean)\b", re.IGNORECASE)
MEAN_FORM = re.compile(r"\bavg(_over_time)?\s*\(|_sum\b.*/.*_count\b", re.DOTALL)
QUANTILE_WORD = re.compile(r"\b(?:p|quantile[_ ]?)(\d{2,3})\b|\b(median)\b", re.IGNORECASE)
UNIT_FREE = (None, "", "none", "short")


class NotDashboard(Exception):
    pass


class Skipped(Exception):
    pass


def classic_unit(p):
    """Effective unit of a Classic panel; "n/a" when the type has none."""
    if p["type"] in NO_UNIT_TYPES:
        return "n/a"
    fc = p.get("fieldConfig", {})
    unit = fc.get("defaults", {}).get("unit")
    if p["type"] == "heatmap":
        o = p.get("options", {})
        unit = (o.get("yAxis") or {}).get("unit") or (o.get("cellValues") or {}).get("unit") or unit
    over = [x.get("value") for o in fc.get("overrides", []) for x in o.get("properties", []) if x.get("id") == "unit"]  # fmt: skip
    if p["type"] == "table" and over:
        # shortcut: a column override anywhere counts for the whole table, upgrade to a column match
        return "percentunit" if "percentunit" in over else unit or over[0]
    return unit


def panels(doc):
    """Yield (title, locator, viz, unit, description, [(expr, datasource)])."""
    body = doc.get("spec", doc)
    if "elements" in body:
        for key, el in body["elements"].items():
            sp = el["spec"]
            viz = sp["vizConfig"]
            qs = [(q["spec"]["query"]["spec"].get("expr", ""), (q["spec"]["query"].get("datasource") or {}).get("name"), q["spec"]["query"]["spec"].get("legendFormat"))
                  for q in sp["data"]["spec"]["queries"]]  # fmt: skip
            yield sp["title"], f"element {key}", viz["group"], viz["spec"]["fieldConfig"]["defaults"].get("unit"), sp.get("description"), qs  # fmt: skip
        return
    flat = [
        q for p in body.get("panels", []) for q in (p, *p.get("panels", []))
    ]  # rows nest panels
    for p in flat:
        if p.get("type") in ("text", "row"):
            continue
        qs = [(t.get("expr", ""), ds_ref(t.get("datasource") or p.get("datasource")), t.get("legendFormat")) for t in p.get("targets", [])]  # fmt: skip
        g = p.get("gridPos", {})
        loc = f"id {p.get('id', '?')} at {g.get('x', '?')},{g.get('y', '?')}"
        yield p.get("title") or "", loc, p["type"], classic_unit(p), p.get("description"), qs  # fmt: skip


def ds_ref(ds):
    return ds.get("uid") if isinstance(ds, dict) else ds


def ds_variables(doc):
    """Names of the dashboard's datasource-typed variables."""
    body = doc.get("spec", doc)
    if "elements" in body:
        return [(v.get("spec") or v).get("name") for v in body.get("variables") or [] if v.get("kind") == "DatasourceVariable"]  # fmt: skip
    return [v.get("name") for v in body.get("templating", {}).get("list", []) if v.get("type") == "datasource"]  # fmt: skip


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


def claimed_quantiles(text):
    """Quantiles a title or legend names: p95 -> 0.95, p999 -> 0.999, median -> 0.5."""
    return {
        0.5 if m.group(2) else float("0." + m.group(1)) for m in QUANTILE_WORD.finditer(text or "")
    }


def stat_findings(title, queries):
    """TEL-DASH-15: the statistic a title or legend names must be the one its expr computes."""
    out = []
    qs = [(set(map(float, QUANTILE_CALL.findall(e))), e, lg or "") for e, _, lg in queries]
    every = set().union(*(q for q, _, _ in qs)) if qs else set()
    for scope, text, subset in [
        ("title", title, qs),
        *[("legend", lg, [(q, e, lg)]) for q, e, lg in qs if lg],
    ]:
        named = claimed_quantiles(text)
        used = set().union(*(q for q, _, _ in subset))
        if named and used - named:
            out.append(f"TEL-DASH-15 {title!r}: {scope} names quantile {sorted(named)} but a query computes {sorted(used - named)}")  # fmt: skip
        if (
            MEAN_WORD.search(text or "")
            and subset
            and not any(MEAN_FORM.search(e) for _, e, _ in subset)
        ):
            out.append(f"TEL-DASH-15 {title!r}: {scope} names a mean but no query is avg() or _sum / _count")  # fmt: skip
    if len(every) > 1:
        out += [f"TEL-DASH-15 {title!r}: a query at quantile {sorted(q)} has a legend that does not name it" for q, _, lg in qs if q and not q <= claimed_quantiles(lg)]  # fmt: skip
    return out


def lint(path):
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or not isinstance(doc.get("spec", doc), dict):
        raise NotDashboard
    if isinstance(doc.get("spec", {}).get("panels"), dict) and "elements" not in doc["spec"]:
        raise Skipped("Perses format")
    names = ds_variables(doc)
    ds_ok = re.compile(
        r"\$\{?(" + "|".join(map(re.escape, (*DS_NAMES, *filter(None, names)))) + r")\}?"
    )
    out = (
        []
        if names
        else ["TEL-DASH-02 no datasource variable (add a ds variable of type datasource)"]
    )
    for title, loc, viz, unit, desc, queries in panels(doc):
        add = lambda msg, out=out, loc=loc: out.append(f"{msg} ({loc})")  # noqa: E731
        if unit in (None, "", "none"):
            add(f"TEL-DASH-03 {title!r}: unit missing")
        if not desc:
            add(f"TEL-DASH-03 {title!r}: description (the one question) missing")
        out += stat_findings(title, queries)
        for expr, ds, _ in queries:
            if ds and not ds_ok.fullmatch(ds):
                add(f"TEL-DASH-02 {title!r}: hardcoded datasource {ds!r}")
            if AGGREGATE.search(expr) or AVG_SERIES.search(expr):
                add(f"TEL-DASH-04 {title!r}: average or other aggregate of a quantile")
            for a in quantile_args(expr):
                if not keeps_le(a):
                    add(
                        f"TEL-DASH-04 {title!r}: histogram_quantile argument is not sum by (le) (...)"
                    )
            if (
                unit in UNIT_FREE or (unit == "percent" and not re.search(r"\*\s*100", expr))
            ) and RATIO.search(expr):
                add(f"TEL-DASH-03 {title!r}: ratio expression needs unit percentunit")
            if (
                unit == "s"
                and re.search(r"_milliseconds_", expr)
                and not re.search(r"/\s*1000\b", expr)
            ):
                add(f"TEL-DASH-03 {title!r}: milliseconds metric needs / 1000 for unit s")
            if FIXED_WINDOW.search(expr) and not (viz == "stat" and "$__range" in expr):
                add(f"rate-interval {title!r}: fixed rate window, use $__rate_interval")
    return list(dict.fromkeys(out))  # one line per panel and problem, not per target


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
        except Skipped as e:
            print(f"{f}: skipped: {e}")
            continue
        except (NotDashboard, AttributeError):
            found = ["not a dashboard JSON"]
        except (ValueError, KeyError, TypeError, OSError) as e:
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
    found = lint(fixtures / "neg-shapes.json")
    expect(not any("'Table override'" in x or "'Graph no unit'" in x or "'Heatmap unit'" in x for x in found), "table override, nodeGraph and heatmap unit are not flagged")  # fmt: skip
    expect(
        not any("no datasource variable" in x for x in found),
        "a renamed datasource variable counts",
    )
    for needle in ("'Percent ratio': ratio expression", "'Millis as s': milliseconds", "'Dup targets': hardcoded datasource 'abc'"):  # fmt: skip
        expect(any(needle in x for x in found), f"neg-shapes.json must report {needle!r}")
    expect(sum("'Dup targets': hardcoded" in x for x in found) == 1, "findings dedupe per panel")
    expect(all("(id " in x for x in found if "'" in x), "findings carry a locator")
    with tempfile.TemporaryDirectory() as tmp:
        perses, arr = Path(tmp, "p.json"), Path(tmp, "a.json")
        perses.write_text('{"kind": "Dashboard", "spec": {"panels": {"a": {"kind": "Panel"}}}}')
        arr.write_text("[1]")
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            expect(
                run([str(perses)]) == 0 and "skipped: Perses format" in buf.getvalue(),
                "Perses is skipped",
            )
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            expect(
                run([str(arr)]) == 1 and "not a dashboard JSON" in buf.getvalue(),
                "an array is not a dashboard",
            )
    stats = lint(fixtures / "neg-stats.json")
    for needle in ("'Average Duration by Span Name': title names a mean", "'Latency quantile95': title names quantile [0.95]", "'Latency quantile95': a query at quantile [0.5] has a legend", "'Latency': legend names quantile [0.99]"):  # fmt: skip
        expect(any(needle in line for line in stats), f"neg-stats.json must report {needle!r}")
    expect(not any("'Honest" in line for line in stats), "named, matching statistics must pass")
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
