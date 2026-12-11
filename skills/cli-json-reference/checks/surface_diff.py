#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Extract the argument surface of one tool into one surface.json v1; it decides no rule about the surface.

Two routes. `--extractor help` walks a binary's --help tree breadth first (clap, argparse and
cobra layouts) and runs the binary once per node. `--extractor argparse-ast` reads one Python
file with `ast` and never runs it. The dump goes to stdout or `-o PATH`; the fidelity line is the
only stderr line of a successful run. The script checks its own dump against surface.schema.json
and the provenance rule before writing, and a mismatch is exit 2, never a silent bad dump.

Rules its self-test proves (the extractor side of the rule, not a verdict on the tool):
FAM-GATE-25 (writer: provenance on every field, no lost field in any object), FAM-GATE-26 (row
filter and dropped-row counts), FAM-GATE-28 (a node is parsed when its help yields a heading or a
flag row, never by exit code), FAM-GATE-29 (documented markers versus heuristic guesses),
FAM-GATE-30 (layout profiles clap, argparse, cobra; argparse AST).

Does not decide: any rule about the surface (surface_lint.py does). Hidden flags (no completion
merge), constraint edges, switch defaults and value types on a help walk. Dynamic argparse source:
a non-literal help, default, choices, type, nargs, required or action moves that field to
lost_fields; a non-literal flag name, a loop that adds arguments or `parents=` is a dropped row
(counted under suspect.dropped_rows.f2_count, no `dynamic` note: the schema has no slot for one).
Runtime captures (argparse runtime, click, commander), git, cargo and npm layouts, fish
completion merge, and the tool version are not read.

Exit 0 dump written. Exit 1 dump written but incomplete: the node cap was hit or more than 10% of
candidate option rows were dropped. Exit 2 usage error, the binary did not start, the root help
did not parse, or the file did not parse. There is no --format, --must-only or --exemptions.
"""

from __future__ import annotations

# --- shared v1 begin: paste verbatim; a repo test compares this block across scripts ---
import argparse
import datetime
import json
import os
import pathlib
import re
import sys
import tomllib

SHARED_VERSION = 1
EXIT_CLEAN, EXIT_FINDINGS, EXIT_USAGE = 0, 1, 2
MAX_SAFE_INT = 9007199254740991
RULE_RE = re.compile(
    r"^(ARGS-(VAL|CMD|EVO)|JDOC-(NAME|SHAPE|EVO)|JSCH|SEAM|FAM-VOC|FAM-GATE)-\d+[a-z]?$"
)
NOT_EXEMPTIBLE = frozenset(
    {
        "ARGS-VAL-14",
        "ARGS-EVO-05",
        "JDOC-NAME-17",
        "JDOC-NAME-20",
        "JDOC-NAME-27",
        "FAM-GATE-05",
        "FAM-GATE-16",
    }
)
NOTE_ORDER = ("exempt", "acknowledged", "absent", "unverified", "info", "verdicts")


class Usage(Exception):
    """Bad invocation or broken input. Exit 2, stdout empty in plain mode."""

    def __init__(self, message: str, kind: str = "usage_error") -> None:
        super().__init__(message)
        self.kind = kind


class StrictJSONError(ValueError):
    """JSON input that strict_loads refuses; code names the class of defect."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class JInt(int):
    """An int parsed by strict_loads; .token keeps the source text."""


class JFloat(float):
    """A float parsed by strict_loads; .token keeps the source text."""


def _jint(text: str) -> JInt:
    value = JInt(text)
    value.token = text
    return value


def _jfloat(text: str) -> JFloat:
    value = JFloat(text)
    if value in (float("inf"), float("-inf")):
        raise StrictJSONError("non_finite", f"number {text} overflows to a non-finite value")
    value.token = text
    return value


def _no_constant(text: str) -> None:
    raise StrictJSONError("non_finite", f"non-standard constant {text}")


def _pairs(pairs: list) -> dict:
    out: dict = {}
    for key, value in pairs:
        if key in out:
            raise StrictJSONError("duplicate_key", f"duplicate key {key!r}")
        out[key] = value
    return out


def strict_loads(data: bytes) -> object:
    """Parse one JSON document from bytes, refusing what RFC 8259 and I-JSON refuse."""
    if data.startswith(b"\xef\xbb\xbf"):
        raise StrictJSONError("bom", "byte order mark")
    if b"\x00" in data:
        raise StrictJSONError("encoding", "NUL byte (UTF-16 or UTF-32 input?)")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as err:
        raise StrictJSONError("encoding", f"not UTF-8 at byte {err.start}") from None
    try:
        doc = json.loads(
            text,
            object_pairs_hook=_pairs,
            parse_int=_jint,
            parse_float=_jfloat,
            parse_constant=_no_constant,
        )
    except StrictJSONError:
        raise
    except json.JSONDecodeError as err:
        raise StrictJSONError(
            "syntax", f"line {err.lineno} column {err.colno}: {err.msg}"
        ) from None
    except (ValueError, RecursionError) as err:
        raise StrictJSONError("limit", str(err)) from None
    stack = [doc]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            stack.extend(node.keys())
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
        elif isinstance(node, str) and any(0xD800 <= ord(c) <= 0xDFFF for c in node):
            raise StrictJSONError("surrogate", "lone surrogate in a string")
    return doc


def read_json(path: pathlib.Path) -> object:
    """Read and strictly parse a JSON file; a missing or broken file is exit 2."""
    try:
        return strict_loads(path.read_bytes())
    except OSError as err:
        raise Usage(f"{display_path(path)}: cannot read: {err.strerror}", "invalid_input") from None
    except StrictJSONError as err:
        raise Usage(f"{display_path(path)}: not strict JSON: {err}", "invalid_input") from None


def read_toml(path: pathlib.Path) -> dict:
    """Read a TOML file; a missing or broken file is exit 2."""
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except OSError as err:
        raise Usage(f"{display_path(path)}: cannot read: {err.strerror}", "invalid_input") from None
    except tomllib.TOMLDecodeError as err:
        raise Usage(f"{display_path(path)}: not TOML: {err}", "invalid_input") from None


def display_path(path: pathlib.Path | str) -> str:
    """The finding path: relative to the working directory when inside it, '/'-separated."""
    absolute = pathlib.Path(os.path.normpath(pathlib.Path(path).absolute()))
    try:
        return absolute.relative_to(pathlib.Path.cwd()).as_posix()
    except ValueError:
        return absolute.as_posix()


def one_line(text: str) -> str:
    """Escape control characters so a message is one line with no ANSI."""
    return "".join(c if c.isprintable() or c == " " else f"\\x{ord(c):02x}" for c in str(text))


def _check_table(where: str, row: object, required: set, optional: set) -> dict:
    if not isinstance(row, dict):
        raise Usage(f"{where}: expected a table", "invalid_input")
    missing = sorted(required - row.keys())
    unknown = sorted(row.keys() - required - optional)
    if missing:
        raise Usage(f"{where}: missing key {', '.join(missing)}", "invalid_input")
    if unknown:
        raise Usage(f"{where}: unknown key {', '.join(unknown)}", "invalid_input")
    return row


VALUE_TYPES = frozenset(
    {
        "bool",
        "count",
        "int",
        "string",
        "path",
        "glob",
        "regex",
        "url",
        "key_value",
        "duration",
        "instant",
        "enum",
        "identifier",
        "platform",
    }
)
VOCAB_ARRAYS = {
    "tool": (
        {"name"},
        {
            "runtime",
            "owned",
            "env_prefix",
            "local_verbs",
            "report_then_fail",
            "key_order",
            "presence",
        },
    ),
    "flag": (
        {"name", "type"},
        {"short", "meaning", "scope", "value_name", "forbid", "values", "owner", "repeatable"},
    ),
    "short": ({"letter", "policy"}, {"long", "tool", "why"}),
    "term": ({"concept", "canonical"}, {"flag", "forbidden", "type_ref"}),
    "env_exception": ({"tool", "env", "reason"}, {"flag", "key"}),
    "operand_pair": ({"tool", "command", "operands", "category"}, set()),
    "concept": ({"key", "names"}, set()),
}
VOCAB_TABLES = {
    "exit": {"usage"},
    "kind": {"values"},
    "limits": {"depth", "top_level"},
    "json": {
        "key_case",
        "enum_case",
        "discriminator",
        "timestamp_digits",
        "enums_open",
        "map_paths",
        "float_paths",
        "portable_paths",
        "unitless_keys",
        "mirrors",
        "presence",
    },
}
VOCAB_MAPS = {"verbs", "aliases", "error_kinds"}
VOCAB_LISTS = {"noun_leaves", "plural_ok", "orphans_allow", "foreign_env"}
VOCAB_SCALARS = {"schema_version", "family", "key_order"}
VOCAB_ENUMS = (
    ("tool", "runtime", {"rust", "go", "node", "swift", "python"}),
    ("tool", "key_order", {"declaration", "sorted"}),
    ("tool", "presence", {"omit", "null"}),
    ("flag", "type", VALUE_TYPES | {"reserved"}),
    ("flag", "scope", {"root", "global", "command"}),
    ("short", "policy", {"bound", "bound-weak", "reserved", "local"}),
)


def load_vocabulary(path: pathlib.Path | None) -> dict | None:
    """Load and shape-check vocabulary.toml; a shape error is exit 2. None without a path."""
    if path is None:
        return None
    raw = read_toml(path)
    where = display_path(path)

    def bad(message: str) -> Usage:
        return Usage(f"{where}: {message}", "invalid_input")

    if raw.get("schema_version") != 1:
        raise bad("schema_version must be 1")
    unknown = sorted(
        raw.keys()
        - VOCAB_SCALARS
        - VOCAB_LISTS
        - VOCAB_MAPS
        - VOCAB_TABLES.keys()
        - VOCAB_ARRAYS.keys()
    )
    if unknown:
        raise bad(f"unknown key {', '.join(unknown)}")
    if raw.setdefault("key_order", "declaration") not in ("declaration", "sorted"):
        raise bad("key_order must be declaration or sorted")
    for name, (required, optional) in VOCAB_ARRAYS.items():
        rows = raw.setdefault(name, [])
        if not isinstance(rows, list):
            raise bad(f"{name} must be an array of tables")
        for index, row in enumerate(rows):
            _check_table(f"{where}: {name}[{index}]", row, required, optional)
    for table, key, allowed in VOCAB_ENUMS:
        for index, row in enumerate(raw[table]):
            if key in row and row[key] not in allowed:
                raise bad(f"{table}[{index}].{key} {row[key]!r} is not one of {sorted(allowed)}")
    for table, key in (("tool", "name"), ("flag", "name"), ("short", "letter")):
        names = [row[key] for row in raw[table] if table != "short" or row["policy"] != "local"]
        if len(names) != len(set(names)):
            raise bad(f"{table} rows repeat a {key}")
    for index, row in enumerate(raw["short"]):
        if row["policy"] != "reserved" and "long" not in row:
            raise bad(f"short[{index}]: policy {row['policy']} needs long")
        if row["policy"] == "local" and "tool" not in row:
            raise bad(f"short[{index}]: policy local needs tool")
    for name, allowed in VOCAB_TABLES.items():
        _check_table(f"{where}: {name}", raw.setdefault(name, {}), set(), allowed)
    for name in VOCAB_LISTS:
        if not isinstance(raw.setdefault(name, []), list):
            raise bad(f"{name} must be an array")
    for name in VOCAB_MAPS:
        if not isinstance(raw.setdefault(name, {}), dict):
            raise bad(f"{name} must be a table")
    for verb, row in raw["verbs"].items():
        _check_table(f"{where}: verbs.{verb}", row, {"effect"}, {"inverse", "gloss", "forbidden"})
    presence = raw["json"].setdefault("presence", {})
    _check_table(f"{where}: json.presence", presence, set(), {"policy", "opaque_paths"})
    if presence.get("policy", "omit") not in ("omit", "null"):
        raise bad("json.presence.policy must be omit or null")
    usage = raw["exit"].get("usage", {})
    codes = {v for k, v in usage.items() if k != "class"}
    if usage and set(usage.get("class", [])) != codes:
        raise bad("exit.usage.class must equal the per-runtime codes")
    for index, row in enumerate(raw["term"]):
        for pattern in row.get("forbidden", []):
            try:
                re.compile(pattern)
            except re.error as err:
                raise bad(f"term[{index}] forbidden {pattern!r}: {err}") from None
    return raw


JSON_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, int | float) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}
SUBSET_KEYWORDS = frozenset(
    {
        "$schema",
        "$defs",
        "$ref",
        "title",
        "description",
        "type",
        "properties",
        "required",
        "additionalProperties",
        "propertyNames",
        "items",
        "enum",
        "const",
        "pattern",
        "minLength",
        "maxLength",
        "minimum",
        "maximum",
        "uniqueItems",
        "if",
        "then",
    }
)


def validate(value: object, schema: dict, root: dict, where: str = "") -> list[str]:
    """Validate against the JSON Schema subset that surface.schema.json uses; return errors."""
    unknown = schema.keys() - SUBSET_KEYWORDS
    if unknown:
        raise AssertionError(f"schema keyword outside the subset: {sorted(unknown)}")
    if "$ref" in schema:
        target = root
        for part in schema["$ref"].removeprefix("#/").split("/"):
            target = target[part]
        return validate(value, target, root, where)
    at = where or "/"
    if "type" in schema and not JSON_TYPES[schema["type"]](value):
        return [f"{at}: expected {schema['type']}"]
    errors: list[str] = []
    if "const" in schema and value != schema["const"]:
        errors.append(f"{at}: expected {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{at}: {value!r} is not one of {schema['enum']}")
    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{at}: {value!r} does not match {schema['pattern']}")
        if not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", len(value)):
            errors.append(f"{at}: length out of range")
    number = isinstance(value, int) and not isinstance(value, bool)
    if number and not schema.get("minimum", value) <= value <= schema.get("maximum", value):
        errors.append(f"{at}: {value} out of range")
    if isinstance(value, list):
        distinct = {json.dumps(v, sort_keys=True) for v in value}
        if schema.get("uniqueItems") and len(distinct) != len(value):
            errors.append(f"{at}: items repeat")
        for index, item in enumerate(value):
            errors += validate(item, schema.get("items", {}), root, f"{where}/{index}")
    if isinstance(value, dict):
        errors += [f"{at}: missing {key}" for key in schema.get("required", []) if key not in value]
        properties = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        for key, item in value.items():
            pointer = f"{where}/{key.replace('~', '~0').replace('/', '~1')}"
            if "propertyNames" in schema:
                errors += validate(key, schema["propertyNames"], root, pointer)
            if key in properties:
                errors += validate(item, properties[key], root, pointer)
            elif extra is False:
                errors.append(f"{pointer}: unexpected key")
            elif isinstance(extra, dict):
                errors += validate(item, extra, root, pointer)
    if "if" in schema and not validate(value, schema["if"], root, where):
        errors += validate(value, schema.get("then", {}), root, where)
    return errors


def load_surface(path: pathlib.Path) -> dict:
    """Read a surface.json and check it against the surface.schema.json beside this script."""
    dump = read_json(path)
    schema_path = pathlib.Path(__file__).with_name("surface.schema.json")
    schema = read_json(schema_path)
    errors = validate(dump, schema, schema)
    if errors:
        shown = "; ".join(errors[:5]) + (f"; and {len(errors) - 5} more" if len(errors) > 5 else "")
        raise Usage(f"{display_path(path)}: not a surface.json v1: {shown}", "invalid_input")
    return dump


def family_tool(vocabulary: dict | None, tool: str) -> dict | None:
    """The [[tool]] row of a family tool, {} without a registry, None for a foreign tool."""
    if vocabulary is None:
        return {}
    for row in vocabulary["tool"]:
        if row["name"] == tool:
            return row
    return None


class Report:
    """Collects findings and notes, prints them, and returns the exit code."""

    def __init__(self, decides: tuple[str, ...]) -> None:
        self.decides = decides
        self.findings: list[dict] = []
        self.notes: list[dict] = []
        self.skipped: list[dict] = []
        self.ran: set[str] = set()
        self.did_not_run: dict[str, str] = {}
        self.fidelity: list[str] = []

    def finding(  # noqa: PLR0913 - one keyword per optional record field
        self,
        path: str,
        rule: str,
        severity: str,
        message: str,
        *,
        line: int | None = None,
        column: int | None = None,
        tool: str | None = None,
        command: str | None = None,
        flag: str | None = None,
        pointer: str | None = None,
    ) -> None:
        self.checked(rule)
        record: dict = {"path": path}
        for key, value in (
            ("line", line),
            ("column", column),
            ("tool", tool),
            ("command", command),
            ("flag", flag),
            ("pointer", pointer),
        ):
            if value is not None:
                record[key] = value
        record.update(rule=rule, severity=severity, message=one_line(message))
        self.findings.append(record)

    def checked(self, rule: str) -> None:
        """Mark a rule as run; call it whenever a rule was evaluated, findings or not."""
        if rule not in self.decides:
            raise AssertionError(f"{rule} is not decided by this script")
        self.ran.add(rule)

    def note(
        self, type_: str, message: str, *, rule: str | None = None, path: str | None = None
    ) -> None:
        record: dict = {"type": type_}
        if rule is not None:
            record["rule"] = rule
        if path is not None:
            record["path"] = path
        record["message"] = one_line(message)
        self.notes.append(record)

    def missing(self, rule: str, input_: str) -> None:
        """Record that a rule could not run, naming the missing input (FAM-GATE-02)."""
        self.did_not_run.setdefault(rule, input_)

    def skip(self, path: str, reason: str) -> None:
        """Record an input file left out on purpose, such as a borrowed format (G1)."""
        self.skipped.append({"path": path, "reason": one_line(reason)})

    @staticmethod
    def _sort_key(f: dict) -> tuple:
        return (
            f["path"],
            f.get("line", 0),
            f["rule"],
            f["message"],
            f.get("column", 0),
            f.get("tool", ""),
            f.get("command", ""),
            f.get("flag", ""),
            f.get("pointer", ""),
        )

    @staticmethod
    def location(f: dict) -> str:
        if "command" in f or "flag" in f:
            parts = [f.get("tool", ""), f.get("command", ""), f.get("flag", "")]
            return " ".join(p for p in parts if p)
        loc = f["path"]
        if "line" in f:
            loc += f":{f['line']}" + (f":{f['column']}" if "column" in f else "")
        if "pointer" in f:
            loc += "#" + f["pointer"]
        return loc

    def document(self) -> dict:
        ran = sorted(self.ran)
        notes = [{"type": "fidelity", "message": line} for line in self.fidelity]
        notes += [{"type": "ran", "rule": r} for r in ran]
        notes += [
            {"type": "did_not_run", "rule": r, "input": self.did_not_run[r]}
            for r in sorted(self.did_not_run)
            if r not in self.ran
        ]
        notes += sorted(
            self.notes,
            key=lambda n: (
                NOTE_ORDER.index(n["type"]),
                n.get("rule", ""),
                n.get("path", ""),
                n["message"],
            ),
        )
        doc: dict = {"schema_version": 1, "findings": sorted(self.findings, key=self._sort_key)}
        if self.skipped:
            doc["skipped"] = sorted(self.skipped, key=lambda s: (s["path"], s["reason"]))
        doc["notes"] = notes
        return doc

    def emit(self, fmt: str, must_only: bool) -> int:
        if not self.ran:
            raise Usage("no rule ran: every input this script needs is missing", "invalid_input")
        doc = self.document()
        if fmt == "json":
            text = json.dumps(doc, indent=2, ensure_ascii=False, allow_nan=False)
            if len(text.encode("utf-8")) > 65536:
                text = json.dumps(doc, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
            write_stdout(text + "\n")
        else:
            lines = [f"fidelity: {line}" for line in self.fidelity]
            lines += [
                f"{self.location(f)}: {f['rule']} {f['severity'].upper()}: {f['message']}"
                for f in doc["findings"]
            ]
            for n in doc["notes"]:
                if n["type"] in NOTE_ORDER:
                    rule = f"{n['rule']} " if "rule" in n else ""
                    lines.append(f"{n['type']}: {rule}{n['message']}".rstrip())
            lines += [f"skipped: {s['path']} ({s['reason']})" for s in doc.get("skipped", [])]
            lines.append("ran: " + (", ".join(sorted(self.ran)) or "none"))
            missing = [
                f"{r} ({self.did_not_run[r]})"
                for r in sorted(self.did_not_run)
                if r not in self.ran
            ]
            lines.append("did not run: " + ("; ".join(missing) or "none"))
            write_stdout("\n".join(lines) + "\n")
        gate = [f for f in self.findings if f["severity"] == "must" or not must_only]
        return EXIT_FINDINGS if gate else EXIT_CLEAN


def write_stdout(text: str) -> None:
    sys.stdout.buffer.write(text.encode("utf-8", "backslashreplace"))
    sys.stdout.buffer.flush()


def fidelity_line(dump: dict | None, label: str = "files", files: int = 0) -> str:
    """The FAM-GATE-02 line body for one surface dump, or for a run over plain files."""
    e = dump["extractor"] if dump else {"kind": "files", "framework": label, "node_count": files}
    s = e.get("suspect", {})
    dropped = s.get("dropped_rows", {})
    c = e.get("crosscheck", {})
    classes = ",".join(k.split("_")[0].upper() for k, v in sorted(dropped.items()) if v)
    return (
        f"extractor={e['kind']}({e.get('framework', '-')},{e.get('help_flag', '-')}) "
        f"version={dump.get('tool_version', '-') if dump else '-'} "
        f"| walked nodes={e.get('node_count', 0)} invocations={e.get('invocation_count', 0)} "
        f"seconds={e.get('elapsed_ms', 0) / 1000:g} capped={str(e.get('capped', False)).lower()} "
        f"| recovers={','.join(e.get('recovered_fields', []))} "
        f"| lost={','.join(e.get('lost_fields', []))} "
        f"| suspect rows_dropped={sum(dropped.values())} classes={classes} "
        f"prose_defaults={s.get('prose_default_count', 0)} "
        f"heuristic_choices={s.get('heuristic_choice_count', 0)} "
        f"| crosscheck={c.get('kind', 'none')}:nodes={c.get('completion_gap_count', 0)},"
        f"only_there={c.get('completion_only_count', 0)},only_here={c.get('help_only_count', 0)}"
    )


EXEMPTION_KEYS = ({"rule", "tool", "pointer", "reason", "decision"}, {"expires_on"})
PIN_KEYS = ({"rule", "tool", "scope", "decision"}, {"reason"})


class Exemptions:
    """exemptions.toml: exact (rule, tool, pointer) matches, tool-wide pins, stale detection."""

    def __init__(self, path: pathlib.Path | None, today: datetime.date) -> None:
        self.path = display_path(path) if path else ""
        self.rows: list[dict] = []
        if path is None:
            return
        raw = read_toml(path)
        unknown = sorted(raw.keys() - {"schema_version", "exemption", "pin"})
        if unknown:
            raise Usage(f"{self.path}: unknown key {', '.join(unknown)}", "invalid_input")
        base = path.parent
        for table, keys in (("exemption", EXEMPTION_KEYS), ("pin", PIN_KEYS)):
            for index, row in enumerate(raw.get(table, [])):
                where = f"{self.path}: {table}[{index}]"
                _check_table(where, row, *keys)
                if not RULE_RE.match(row["rule"]) or row["rule"] in NOT_EXEMPTIBLE:
                    raise Usage(
                        f"{where}: rule {row['rule']} is not exemptible here", "invalid_input"
                    )
                if not str(row.get("reason", "x")).strip():
                    raise Usage(f"{where}: empty reason", "invalid_input")
                if not (base / row["decision"].split("#", 1)[0]).is_file():
                    raise Usage(
                        f"{where}: decision {row['decision']} does not exist", "invalid_input"
                    )
                expires = row.get("expires_on", "")
                if expires and datetime.date.fromisoformat(str(expires)) < today:
                    raise Usage(f"{where}: expired on {expires}", "invalid_input")
                self.rows.append(dict(row, table=table, used=False))

    def apply(self, report: Report, tools: set[str]) -> None:
        """Drop exempted findings, print exempt: notes, and report stale rows as findings."""
        if self.path:
            report.ran.add("FAM-GATE-05")
        kept = []
        for f in report.findings:
            if "command" in f or "flag" in f:
                pointer = " ".join(p for p in (f.get("command", ""), f.get("flag", "")) if p)
            else:
                pointer = f.get("pointer", "")
            row = self._match(f["rule"], f.get("tool", ""), pointer, f.get("command", ""))
            if row is None:
                kept.append(f)
                continue
            row["used"] = True
            report.note("exempt", f"{pointer or f['path']} -> {row['decision']}", rule=f["rule"])
        report.findings = kept
        for row in self.rows:
            if not row["used"] and row["rule"] in report.ran and row["tool"] in tools:
                label = row.get("pointer", row.get("scope", ""))
                report.findings.append(
                    {
                        "path": self.path,
                        "rule": "FAM-GATE-05",
                        "severity": "must",
                        "message": one_line(
                            f"stale: {row['table']} {row['rule']} "
                            f"{row['tool']} {label!r} matches no finding"
                        ),
                    }
                )

    def _match(self, rule: str, tool: str, pointer: str, command: str) -> dict | None:
        for row in self.rows:
            if row["rule"] != rule or row["tool"] != tool:
                continue
            if row["table"] == "exemption" and row["pointer"] == pointer:
                return row
            scope = row.get("scope")
            if row["table"] == "pin" and (
                scope in ("all", command) or command.startswith(scope + " ")
            ):
                return row
        return None


LEDGER_KEYS = ({"document", "subjects", "rule", "pointer", "reason"}, set())


def load_ledger(path: pathlib.Path | None) -> list[dict]:
    """ledger.toml [[break]] rows; unknown keys or an empty reason are exit 2."""
    if path is None:
        return []
    raw = read_toml(path)
    where = display_path(path)
    unknown = sorted(raw.keys() - {"schema_version", "break"})
    if unknown:
        raise Usage(f"{where}: unknown key {', '.join(unknown)}", "invalid_input")
    rows = []
    for index, row in enumerate(raw.get("break", [])):
        _check_table(f"{where}: break[{index}]", row, *LEDGER_KEYS)
        if not str(row["reason"]).strip():
            raise Usage(f"{where}: break[{index}]: empty reason", "invalid_input")
        rows.append(dict(row, used=False))
    return rows


def ledger_gate(
    report: Report, changes: list[dict], ledger: list[dict], ledger_path: str, documents: set[str]
) -> None:
    """Turn unacknowledged changes into findings; report stale ledger rows (FAM-GATE-16).

    A change is {document, code, pointer, subjects, rule, severity, verdict, message};
    verdict is BREAKING, UNDECIDABLE, WARN, DOC or INFO. INFO never gates.
    """
    for change in changes:
        report.checked(change["rule"])
        if change["verdict"] == "INFO":
            continue
        for row in ledger:
            if (row["document"], row["pointer"]) != (change["document"], change["pointer"]):
                continue
            wanted = "doc" if change["verdict"] == "DOC" else change["code"]
            if row["rule"] not in (wanted, "semantic"):
                continue
            if row["subjects"] != ["*"] and not set(change["subjects"]) <= set(row["subjects"]):
                continue
            row["used"] = True
            report.note(
                "acknowledged",
                f"{change['code']} {change['document']}#{change['pointer']} -> {row['reason']}",
                rule=change["rule"],
            )
            break
        else:
            report.finding(
                change["path"],
                change["rule"],
                change["severity"],
                f"{change['code']} {change['verdict']}: {change['message']}",
                pointer=change["pointer"],
            )
    for row in ledger:
        if not row["used"] and row["rule"] != "semantic" and row["document"] in documents:
            report.findings.append(
                {
                    "path": ledger_path,
                    "rule": "FAM-GATE-16",
                    "severity": "must",
                    "message": one_line(
                        f"stale: break {row['rule']} "
                        f"{row['document']}#{row['pointer']} matches no change"
                    ),
                }
            )
    if ledger_path:
        report.ran.add("FAM-GATE-16")


class Parser(argparse.ArgumentParser):
    """argparse with allow_abbrev=False and errors raised as Usage, never printed and exited."""

    def __init__(self, **kwargs) -> None:
        kwargs["allow_abbrev"] = False
        super().__init__(**kwargs)

    def error(self, message: str) -> None:
        raise Usage(message)


def add_common(parser: Parser) -> None:
    """The flags every check script shares (section "Shared command-line contract")."""
    parser.add_argument(
        "--format", choices=("plain", "json"), default=None, help="report format (default: plain)"
    )
    parser.add_argument("--json", action="store_true", help="exact alias of --format json")
    parser.add_argument(
        "--must-only", action="store_true", help="report SHOULD findings but fail only on MUST"
    )
    parser.add_argument(
        "--vocabulary",
        type=pathlib.Path,
        metavar="PATH",
        help="the family registry, vocabulary.toml",
    )
    parser.add_argument(
        "--exemptions", type=pathlib.Path, metavar="PATH", help="exemptions.toml (FAM-GATE-05)"
    )
    parser.add_argument(
        "--today",
        type=datetime.date.fromisoformat,
        metavar="YYYY-MM-DD",
        default=datetime.date.today(),
        help="clock override for expires_on",
    )
    parser.add_argument("--self-test", action="store_true", help="run over bundled fixtures")


def output_format(args: argparse.Namespace) -> str:
    """Resolve --format and --json; a contradiction is a usage error (SEAM-20)."""
    if args.json and args.format == "plain":
        raise Usage("--json contradicts --format plain")
    return "json" if args.json or args.format == "json" else "plain"


def scan_format(argv: list[str]) -> str:
    """Bounded scan for the output mode after a parse failure (SEAM-20)."""
    for index, arg in enumerate(argv):
        if arg == "--":
            break
        if arg in ("--json", "--format=json") or (
            arg == "--format" and argv[index + 1 : index + 2] == ["json"]
        ):
            return "json"
    return "plain"


def run(main, argv: list[str], prog: str) -> int:
    """Call main(argv); map Usage and crashes to exit 2 with the family error document."""
    try:
        return main(argv)
    except Usage as err:
        kind, message = err.kind, str(err)
    except Exception as err:  # a crash must not read as exit 1 (findings)
        kind, message = "internal", f"{type(err).__name__}: {err}"
    sys.stderr.write(f"{prog}: error: {one_line(message)}\n")
    if scan_format(argv) == "json":
        doc = {
            "schema_version": 1,
            "command": "",
            "exit_code": EXIT_USAGE,
            "error": {
                "kind": kind,
                "message": one_line(message),
                "retryable": False,
                "context": {},
            },
        }
        write_stdout(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    return EXIT_USAGE


# --- shared v1 end ---

import subprocess  # noqa: E402 - the shared block above is pasted verbatim

DECIDES = (
    "ARGS-EVO-01",
    "ARGS-EVO-02",
    "ARGS-EVO-03",
    "ARGS-EVO-04",
    "ARGS-EVO-05",
    "ARGS-EVO-09",
    "ARGS-EVO-10",
    "ARGS-EVO-22",
    "FAM-GATE-16",
    "FAM-GATE-17",
    "FAM-GATE-21",
    "FAM-GATE-22",
)
SHOULD = frozenset({"ARGS-EVO-10", "ARGS-EVO-22", "FAM-GATE-17", "FAM-GATE-21", "FAM-GATE-22"})
# code -> (rule, verdict, fields both dumps must supply)
CODES = {
    "G01": ("ARGS-EVO-02", "BREAKING", ()),
    "G02": ("ARGS-EVO-02", "BREAKING", ()),
    "G03": ("ARGS-EVO-02", "BREAKING", ()),
    "G04": ("ARGS-EVO-04", "BREAKING", ("required",)),
    "G05": ("ARGS-EVO-01", "BREAKING", ("choices",)),
    "G06": ("ARGS-EVO-04", "BREAKING", ("value_type", "value_name")),
    "G07": ("ARGS-EVO-04", "BREAKING", ("arity", "passthrough")),
    "G08": ("ARGS-EVO-01", "BREAKING", ("global",)),
    "G09": ("ARGS-EVO-03", "BREAKING", ("default_values",)),
    "G10": ("ARGS-EVO-01", "WARN", ("requirements", "conflicts")),
    "G11": ("ARGS-EVO-01", "BREAKING", ("equals_required", "hyphen_values_allowed")),
    "G12": ("ARGS-EVO-01", "BREAKING", ("output_mode",)),
    "G13": ("ARGS-EVO-02", "BREAKING", ("env_vars",)),
    "R01": ("ARGS-EVO-01", "BREAKING", ("exit_codes",)),
    "R02": ("ARGS-EVO-01", "BREAKING", ("exit_codes",)),
    "R03": ("ARGS-EVO-01", "BREAKING", ("exit_codes",)),
    "D01": ("FAM-GATE-17", "DOC", ("help", "summary")),
}
HELP_KINDS = frozenset({"help", "help_completion"})
SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)")
SHORT = re.compile(r"-[^-]")


def severity(rule: str) -> str:
    return "should" if rule in SHOULD else "must"


def can(dump: dict, field: str) -> bool:
    """True when the dump's route supplies the field: recovered, or a parser model that kept it."""
    e = dump["extractor"]
    return field in e["recovered_fields"] or (
        e["kind"] not in HELP_KINDS and field not in e["lost_fields"]
    )


def version(dump: dict) -> tuple[int, int, int] | None:
    match = SEMVER.match(dump.get("tool_version", ""))
    return tuple(int(g) for g in match.groups()) if match else None


def index(dump: dict) -> tuple[dict, dict]:
    """Commands by path and args by (path, key), each with its RFC 6901 pointer."""
    cmds: dict = {}
    args: dict = {}

    def walk(node: dict, ptr: str) -> None:
        path = tuple(node["path"])
        cmds[path] = (node, ptr)
        for i, a in enumerate(node["args"]):
            if "long" in a:
                key = ("long", a["long"])
            elif "short" in a:
                key = ("short", a["short"])
            else:
                key = ("pos", a.get("position", 0))
            args[(path, key)] = (a, f"{ptr}/args/{i}")
        for i, c in enumerate(node["commands"]):
            walk(c, f"{ptr}/commands/{i}")

    walk(dump["root"], "/root")
    return cmds, args


def spellings(args: dict, path: tuple) -> dict:
    """Every flag spelling usable on a command, own or global on an ancestor, with its pointer."""
    out: dict = {}
    for (p, _key), (a, ptr) in args.items():
        if p != path and not (a.get("global") and path[: len(p)] == p):
            continue
        names = [a[k] for k in ("long", "short") if k in a]
        out.update({n: ptr for n in names})
        out.update({al["name"]: f"{ptr}/aliases/{i}" for i, al in enumerate(a.get("aliases", []))})
    return out


def has_window(dump: dict, *spells: str) -> bool:
    return any(r["status"] == "window" and r["old"] in spells for r in dump.get("retirements", []))


class Diff:
    """One baseline-versus-current comparison; collects changes, then joins them to the ledger."""

    def __init__(self, report: Report, base: dict, cur: dict, paths: tuple[str, str]) -> None:
        self.report, self.base, self.cur = report, base, cur
        self.base_path, self.cur_path = paths
        self.document = f"surface:{cur['tool']}"
        self.changes: list[dict] = []
        self.removals: list[tuple] = []
        self.breaking = False
        self.info = 0

    def need(self, rule: str, *fields: str) -> bool:
        """True when both dumps supply every field; else record did not run and say why."""
        for field in fields:
            if not (can(self.base, field) and can(self.cur, field)):
                self.report.missing(rule, f"field {field} not comparable")
                return False
        self.report.checked(rule)
        return True

    def add(  # noqa: PLR0913 - one keyword per change attribute
        self,
        code: str,
        pointer: str,
        subject: str,
        message: str,
        *,
        exp: bool = False,
        addition: bool = False,
        verdict: str | None = None,
    ) -> None:
        rule, default, _fields = CODES[code]
        verdict = verdict or default
        if exp:
            verdict = "INFO"
        if verdict == "INFO":
            self.info += 1
            return
        self.breaking |= verdict == "BREAKING"
        self.changes.append(
            {
                "document": self.document,
                "code": code,
                "pointer": pointer,
                "subjects": [subject],
                "rule": rule,
                "severity": severity(rule),
                "verdict": verdict,
                "message": message,
                "path": self.cur_path if addition else self.base_path,
            }
        )

    def removal(self, code: str, pointer: str, subject: str, spell: str, *, exp: bool) -> None:
        window = has_window(self.base, spell, f"{subject} {spell}".strip())
        if code == "G13" and window:
            self.info += 1
            return
        self.add(code, pointer, subject, f"{spell!r} removed", exp=exp)
        if not exp:
            self.removals.append((code, pointer, subject, spell, window))

    def compare(self) -> None:
        bc, ba = index(self.base)
        cc, ca = index(self.cur)
        self.commands(bc, cc)
        for path in bc.keys() & cc.keys():
            self.flags(path, bc[path][0], ba, ca, cc)
        self.operands_and_args(bc, ba, ca)
        self.env_and_exit()
        self.retirements(cc, ca)
        self.versions()

    def commands(self, bc: dict, cc: dict) -> None:
        self.report.checked("ARGS-EVO-02")
        gone = {p for p in bc if p not in cc}
        for path in sorted(gone):
            if path[:-1] in gone:
                continue
            node, ptr = bc[path]
            name = " ".join(path)
            self.removal("G01", ptr, name, name, exp=node.get("stability") == "experimental")
        hidden = self.need("ARGS-EVO-02", "hidden")
        for path in bc.keys() & cc.keys():
            (b, bptr), (c, _cptr), name = bc[path], cc[path], " ".join(path)
            exp = b.get("stability") == "experimental"
            if hidden and c.get("hidden") and not b.get("hidden"):
                window = has_window(self.cur, name)
                self.add(
                    "G01",
                    bptr,
                    name,
                    f"command {name!r} hidden" + ("" if window else " with no retirements row"),
                    exp=exp,
                    verdict="WARN" if window else "BREAKING",
                )
            if self.need("ARGS-EVO-02", "aliases"):
                kept = {a["name"] for a in c.get("aliases", [])}
                for i, a in enumerate(b.get("aliases", [])):
                    if a["name"] not in kept:
                        self.removal("G01", f"{bptr}/aliases/{i}", name, a["name"], exp=exp)
            if (
                self.need("ARGS-EVO-01", "output_mode")
                and "output_mode" in b
                and b["output_mode"] != c.get("output_mode")
            ):
                msg = f"output_mode {b['output_mode']} -> {c.get('output_mode', 'absent')}"
                self.add("G12", bptr, name, msg, exp=exp)
            if self.need("FAM-GATE-17", "summary") and b.get("summary") != c.get("summary"):
                self.add("D01", f"{bptr}/summary", name, "summary text changed", exp=exp)

    def flags(self, path: tuple, bcmd: dict, ba: dict, ca: dict, cc: dict) -> None:
        name = " ".join(path)
        exp_cmd = bcmd.get("stability") == "experimental"
        now = spellings(ca, path)
        for key, (a, ptr) in ba.items():
            if key[0] != path or key[1][0] == "pos":
                continue
            exp = exp_cmd or a.get("stability") == "experimental"
            names = [a[k] for k in ("long", "short") if k in a]
            names += [al["name"] for al in a.get("aliases", [])]
            for spell in names:
                if spell not in now:
                    code = "G03" if SHORT.fullmatch(spell) else "G02"
                    self.removal(code, ptr, name, spell, exp=exp)
        # a short letter bound to another long in the current dump is reassigned, never ledgerable
        self.report.checked("ARGS-EVO-05")
        bound = {
            a["short"]: a["long"]
            for k, (a, _p) in ba.items()
            if k[0] == path and "long" in a and "short" in a
        }
        for k, (a, ptr) in ca.items():
            if k[0] == path and "short" in a and "long" in a:
                old = bound.get(a["short"])
                if old and old != a["long"]:
                    self.direct(
                        "ARGS-EVO-05",
                        ptr,
                        f"short {a['short']} was bound to {old}, now {a['long']}",
                    )

    def direct(self, rule: str, pointer: str, message: str, path: str | None = None) -> None:
        self.report.finding(path or self.cur_path, rule, severity(rule), message, pointer=pointer)

    def operands_and_args(self, bc: dict, ba: dict, ca: dict) -> None:
        for key, (b, bptr) in ba.items():
            path = key[0]
            if path not in bc:
                continue
            name = " ".join(path)
            exp = b.get("stability") == "experimental" or bc[path][0].get("stability") == (
                "experimental"
            )
            if key not in ca:
                if key[1][0] == "pos" and self.need("ARGS-EVO-04", "arity", "passthrough"):
                    self.add("G07", bptr, name, f"operand {key[1][1]} removed", exp=exp)
                continue
            c = ca[key][0]
            if key[1][0] == "pos" and b["id"] != c["id"] and self.need("ARGS-EVO-04", "arity"):
                self.add("G07", bptr, name, f"operand {key[1][1]} order changed", exp=exp)
            self.arg_fields(name, b, c, bptr, exp)
        for key, (c, cptr) in ca.items():
            fresh = key not in ba and key[0] in bc and self.need("ARGS-EVO-04", "required")
            if fresh and c.get("required"):
                msg = f"required {c.get('long') or 'operand'} added"
                self.add("G04", cptr, " ".join(key[0]), msg, addition=True)

    def arg_fields(self, name: str, b: dict, c: dict, ptr: str, exp: bool) -> None:
        label = b.get("long") or b.get("short") or f"operand {b.get('position', 0)}"

        def add(code: str, msg: str) -> None:
            self.add(code, ptr, name, f"{label}: {msg}", exp=exp)

        if self.need("ARGS-EVO-04", "required") and c.get("required") and not b.get("required"):
            add("G04", "became required")
        if self.need("ARGS-EVO-01", "choices") and c.get("choices"):
            gone = [v for v in b.get("choices", []) if v not in c["choices"]]
            if gone:
                add("G05", f"choice removed {gone}")
        if self.need("ARGS-EVO-04", "value_type", "value_name"):
            if b.get("value_type") != c.get("value_type"):
                add("G06", f"value_type {b.get('value_type')} -> {c.get('value_type')}")
            elif ("long" in b or "short" in b) and bool(b.get("value_name")) != bool(
                c.get("value_name")
            ):
                add("G06", "switch and valued flag swapped")
        if self.need("ARGS-EVO-04", "arity", "passthrough"):
            lo, hi = b.get("arity", {}), c.get("arity", {})
            narrowed = bool(lo and hi) and (
                hi["min"] > lo["min"] or hi.get("max", 1 << 30) < lo.get("max", 1 << 30)
            )
            if narrowed or bool(b.get("passthrough")) != bool(c.get("passthrough")):
                add("G07", "arity narrowed or passthrough changed")
        if self.need("ARGS-EVO-01", "global") and b.get("global") and not c.get("global"):
            add("G08", "no longer global")
        if self.need("ARGS-EVO-03", "default_values") and b.get("default_values", []) != c.get(
            "default_values", []
        ):
            add("G09", f"default {b.get('default_values', [])} -> {c.get('default_values', [])}")
        if self.need("ARGS-EVO-01", "requirements", "conflicts"):
            for field in ("requirements", "conflicts"):
                new = [i for i in c.get(field, []) if i not in b.get(field, [])]
                if new:
                    add("G10", f"{field} gained {new}")
        if self.need("ARGS-EVO-01", "equals_required", "hyphen_values_allowed") and (
            (c.get("equals_required") and not b.get("equals_required"))
            or (b.get("hyphen_values_allowed") and not c.get("hyphen_values_allowed"))
        ):
            add("G11", "equals_required on or hyphen_values_allowed off")
        if self.need("FAM-GATE-17", "help") and b.get("help") != c.get("help"):
            self.add("D01", f"{ptr}/help", name, f"{label}: help text changed", exp=exp)

    def env_and_exit(self) -> None:
        if self.need("ARGS-EVO-02", "env_vars"):
            now = {e["name"] for e in self.cur.get("env_vars", [])}
            for i, e in enumerate(self.base.get("env_vars", [])):
                if e["name"] not in now:
                    self.removal("G13", f"/env_vars/{i}", "", e["name"], exp=False)
        if not self.need("ARGS-EVO-01", "exit_codes"):
            return
        old = {e["code"]: (e["name"], i) for i, e in enumerate(self.base.get("exit_codes", []))}
        new = {e["code"]: e["name"] for e in self.cur.get("exit_codes", [])}
        renumbered = {e["name"] for e in self.cur.get("exit_codes", [])}
        for code, (label, i) in old.items():
            if code not in new:
                kind = "R03" if label in renumbered else "R01"
                msg = f"exit code {code} {label} " + ("renumbered" if kind == "R03" else "removed")
                self.add(kind, f"/exit_codes/{i}", "", msg)
            elif new[code] != label:
                self.add("R02", f"/exit_codes/{i}", "", f"exit code {code} {label} -> {new[code]}")

    def retirements(self, cc: dict, ca: dict) -> None:
        """ARGS-EVO-05 reuse, ARGS-EVO-09 hard breaks, ARGS-EVO-22 missing replacements."""
        self.report.checked("ARGS-EVO-05")
        present = {" ".join(p) for p in cc}
        for (path, _key), (a, _ptr) in ca.items():
            for spell in [a.get(k) for k in ("long", "short")]:
                if spell:
                    present |= {spell, f"{' '.join(path)} {spell}".strip()}
        for i, row in enumerate(self.base.get("retirements", [])):
            if row["status"] == "removed" and row["old"] in present:
                self.direct(
                    "ARGS-EVO-05",
                    f"/retirements/{i}",
                    f"retired spelling {row['old']!r} is back in the current dump",
                    self.base_path,
                )
        known = {r["old"] for r in self.base.get("retirements", [])}
        self.report.checked("ARGS-EVO-22")
        for i, row in enumerate(self.cur.get("retirements", [])):
            fresh = row["status"] == "window" and row["old"] not in known
            if fresh and row.get("new") and row["new"] not in present:
                self.direct(
                    "ARGS-EVO-22",
                    f"/retirements/{i}",
                    f"window for {row['old']!r} names {row['new']!r}, absent from this dump",
                )

    def versions(self) -> None:
        bv, cv = version(self.base), version(self.cur)
        if cv is None:
            self.report.missing("ARGS-EVO-09", "field tool_version not comparable")
        else:
            self.report.checked("ARGS-EVO-09")
            for code, ptr, _subject, spell, window in self.removals:
                if cv[0] >= 1 and not window:
                    self.direct(
                        "ARGS-EVO-09",
                        ptr,
                        f"{code} removal of {spell!r} at {self.cur['tool_version']} has no "
                        "window row in the baseline",
                        self.base_path,
                    )
        if bv is None or cv is None:
            self.report.missing("ARGS-EVO-10", "field tool_version not comparable")
            return
        self.report.checked("ARGS-EVO-10")
        raised = cv[0] > bv[0] if bv[0] >= 1 else cv[:2] > bv[:2]
        if self.breaking and not raised:
            level = "major" if bv[0] >= 1 else "minor"
            self.direct(
                "ARGS-EVO-10",
                "/tool_version",
                f"BREAKING change at {self.base['tool_version']} -> {self.cur['tool_version']}: "
                f"raise the {level}",
            )


def main(argv: list[str]) -> int:
    parser = Parser(prog="surface_diff.py", description=__doc__.split("\n\n", 1)[0])
    add_common(parser)
    parser.add_argument("--baseline", type=pathlib.Path, metavar="DUMP", help="release dump")
    parser.add_argument("--ledger", type=pathlib.Path, metavar="PATH", help="ledger.toml")
    parser.add_argument("current", nargs="*", type=pathlib.Path, metavar="CURRENT")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    fmt = output_format(args)
    if args.baseline is None or len(args.current) != 1:
        raise Usage("need --baseline DUMP and exactly one CURRENT dump")
    base, cur = load_surface(args.baseline), load_surface(args.current[0])
    if base["tool"] != cur["tool"]:
        raise Usage(f"tools differ: baseline {base['tool']!r}, current {cur['tool']!r}")
    vocabulary = load_vocabulary(args.vocabulary)
    ledger = load_ledger(args.ledger)
    exemptions = Exemptions(args.exemptions, args.today)
    report = Report(DECIDES)
    report.fidelity = [fidelity_line(base), fidelity_line(cur)]
    diff = Diff(report, base, cur, (display_path(args.baseline), display_path(args.current[0])))
    diff.compare()
    if args.ledger is None:
        report.missing("FAM-GATE-16", "ledger")
    ledger_gate(
        report,
        diff.changes,
        ledger,
        display_path(args.ledger) if args.ledger else "",
        {diff.document},
    )
    report.note(
        "verdicts",
        f"document={diff.document} direction=input safe={diff.info} "
        f"breaking={sum(c['verdict'] != 'DOC' for c in diff.changes)} undecidable=0 share=0%",
        rule="ARGS-EVO-01",
    )
    if family_tool(vocabulary, cur["tool"]) is None:  # foreign tool: every hit is a note
        for f in report.findings:
            report.note("info", f"{f['message']} (foreign tool)", rule=f["rule"], path=f["path"])
        report.findings = []
    exemptions.apply(report, {cur["tool"]})
    report.checked("FAM-GATE-21")
    if report.findings:
        misses = args.baseline.parent / "KNOWN-MISSES.md"
        report.note("info", f"known misses: {display_path(misses)}", rule="FAM-GATE-21")
        if not misses.is_file():
            report.finding(
                display_path(misses),
                "FAM-GATE-21",
                severity("FAM-GATE-21"),
                "red run and no KNOWN-MISSES.md beside the baseline dump",
            )
    return report.emit(fmt, args.must_only)


RED_CODES = tuple(CODES)


def self_test() -> int:
    root = pathlib.Path(__file__).resolve().parent / "fixtures" / "surface_diff"
    cases = (
        sorted(p for p in root.iterdir() if (p / "case.toml").is_file()) if root.is_dir() else []
    )
    if not cases:
        raise Usage(f"no fixture directory under {display_path(root)}", "invalid_input")
    env = {"NO_COLOR": "1", **({"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {})}
    failed: list[str] = []
    red: set[str] = set()
    green: set[str] = set()
    for case in cases:
        spec = read_toml(case / "case.toml")
        plain = spec.get("plain", False)
        argv = [*spec["argv"], "--today", "2026-12-11"] + ([] if plain else ["--format", "json"])
        proc = subprocess.run(  # noqa: S603 - this script under sys.executable, fixture argv
            [sys.executable, "-I", str(pathlib.Path(__file__).resolve()), *argv],
            cwd=case,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=60,
            check=False,
        )
        problem = check_case(case.name, spec, proc, plain)
        if problem:
            failed.append(f"FAIL {case.name}: {problem}")
        elif spec["exit_code"] == 1:
            red.update(spec["rules"])
        elif case.name.endswith("-green"):
            green.update(spec["ran"])
    names = {c.name for c in cases}
    gaps = [f"no red case for {c}" for c in RED_CODES if f"{c.lower()}-red" not in names]
    gaps += [f"no red case for {r}" for r in DECIDES if r not in red and r != "FAM-GATE-22"]
    gaps += [f"no green twin for {r}" for r in DECIDES if r not in green and r != "FAM-GATE-22"]
    gaps += [
        f"missing case {n}"
        for n in ("usage-abbrev", "usage-missing-input", "plain-tail", "fam-gate-16-red")
        if n not in names
    ]
    for line in failed + gaps:
        sys.stdout.write(line + "\n")
    code_gaps = any(g.startswith("no red case for") and g[-3:] in CODES for g in gaps)
    covered = sum(
        (r in red and r in green) if r != "FAM-GATE-22" else not code_gaps for r in DECIDES
    )
    sys.stdout.write(
        f"self-test: {len(cases) - len(failed)} cases passed, {covered} of {len(DECIDES)} rules covered\n"
    )
    return EXIT_FINDINGS if failed or gaps else EXIT_CLEAN


def check_case(name: str, spec: dict, proc: subprocess.CompletedProcess, plain: bool) -> str:
    if proc.returncode != spec["exit_code"]:
        return f"exit {proc.returncode}, expected {spec['exit_code']}: {proc.stderr[-200:]!r}"
    text = proc.stdout.decode("utf-8", "replace")
    if plain:
        lines = text.splitlines()
        if not lines or not lines[0].startswith("fidelity: "):
            return "first line is not the fidelity line"
        if not (lines[-2].startswith("ran: ") and lines[-1].startswith("did not run: ")):
            return "last two lines are not ran: and did not run:"
        gone = [s for s in spec.get("stdout_contains", []) if s not in text]
        return f"stdout lacks {gone}" if gone else ""
    doc = strict_loads(proc.stdout)
    if spec["exit_code"] == 2:
        return "" if "error" in doc else "no error document"
    rules = {f["rule"] for f in doc["findings"]}
    ran = {n["rule"] for n in doc["notes"] if n["type"] == "ran"}
    skipped = {n["rule"] for n in doc["notes"] if n["type"] == "did_not_run"}
    if rules != set(spec["rules"]):
        return f"finding rules {sorted(rules)}, expected {spec['rules']}"
    if not set(spec.get("ran", [])) <= ran:
        return f"ran lacks {sorted(set(spec['ran']) - ran)}"
    if not set(spec.get("did_not_run", [])) <= skipped:
        return f"did not run lacks {sorted(set(spec['did_not_run']) - skipped)}"
    code = name.removesuffix("-red").upper()
    named = any(f["message"].startswith(code + " ") for f in doc["findings"])
    if name.endswith("-red") and code in CODES and not named:
        return f"no finding message starts with {code}"
    return ""


if __name__ == "__main__":
    sys.exit(run(main, sys.argv[1:], "surface_diff.py"))
