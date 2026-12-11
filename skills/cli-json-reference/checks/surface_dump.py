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

import ast  # noqa: E402
import collections  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402

DECIDES = ("FAM-GATE-25", "FAM-GATE-26", "FAM-GATE-28", "FAM-GATE-29", "FAM-GATE-30")

STUB_CLI = r"""
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
for row in json.loads((root / "stub.json").read_text(encoding="utf-8")):
    if row["argv"] == sys.argv[2:]:
        out = (root / row["stdout_file"]).read_bytes() if "stdout_file" in row else b""
        sys.stdout.buffer.write(out)
        sys.stderr.write(row.get("stderr", ""))
        sys.exit(row.get("exit_code", 0))
sys.stderr.write(f"stub: no row for {sys.argv[2:]!r}\n")
sys.exit(127)
"""

HELP_RECOVERED = [
    "long", "short", "aliases", "value_name", "value_optional", "equals_required",
    "repeatable", "position", "default_values", "choices", "env", "negates", "summary", "help",
]  # fmt: skip
HELP_LOST = [
    "value_type", "required", "conflicts", "requirements", "overrides", "delimiter", "arity",
    "hidden", "deprecated", "global", "output_mode", "hyphen_values_allowed", "passthrough",
    "config_key", "stability", "exit_codes",
]  # fmt: skip
AST_RECOVERED = [
    "long", "short", "aliases", "value_name", "value_type", "value_optional", "repeatable",
    "arity", "required", "default_values", "choices", "hidden", "deprecated", "negates",
    "conflicts", "passthrough", "position", "help", "summary",
]  # fmt: skip
AST_LOST = [
    "delimiter", "env", "config_key", "global", "stability", "requirements", "overrides",
    "equals_required", "hyphen_values_allowed", "output_mode", "exit_codes",
]  # fmt: skip
NO_PROVENANCE = frozenset({"id", "path", "args", "commands", "help_probe", "provenance"})
DROP_LIMIT = 0.10
FLAG_START = re.compile(r"^--?\[?(?:no-\])?[A-Za-z0-9]")
BULLET = re.compile(r"^[-*•]\s+")
HEADING = re.compile(r"^([A-Za-z][A-Za-z ]*):\s*$")
NAME_RE = re.compile(r"^[A-Za-z0-9][\w.-]*$")
OPERAND_RE = re.compile(r"^[<\[]?[\w.-]+[>\]]?(\.\.\.)?$")
DURATION_RE = re.compile(r"^(\d+)(ms|s|m)$")


def snake(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "arg"


def indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


# ---------------------------------------------------------------- help parsing


def section_kind(title: str) -> str:
    low = title.lower()
    if "command" in low:
        return "commands"
    if low.endswith(("options", "flags")) or low == "optional arguments":
        return "options"
    if low in ("arguments", "positional arguments"):
        return "positional"
    return "other"


def split_help(text: str) -> tuple[str, list[tuple[str, list[str]]]]:
    """Return (summary, [(kind, lines)]) for one help text (FAM-GATE-30 profiles)."""
    header: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    for line in text.replace("\r", "").split("\n"):
        heading = HEADING.match(line)
        if heading:
            sections.append((section_kind(heading.group(1)), []))
        elif sections:
            sections[-1][1].append(line)
        else:
            header.append(line)
    summary, skipping = "", False
    for line in header:
        if re.match(r"(?i)usage:", line):
            skipping = True
        elif not line.strip():
            skipping = False
        elif not skipping and not summary:
            summary = line.strip()
    return summary, sections


def parse_options(lines: list[str], layout: str, counts: dict) -> list[dict]:
    """Option rows by the FAM-GATE-26 filter; junk rows are counted by class."""
    live = [ln for ln in lines if ln.strip()]
    bases = [indent(ln) for ln in live if FLAG_START.match(ln.strip())]
    base = min(bases) if bases else (indent(live[0]) if live else 0)
    rows: list[dict] = []
    cur: dict | None = None
    in_values = False
    for line in live:
        ind, s = indent(line), line.strip()
        is_flag = bool(FLAG_START.match(s))
        near = ind <= base + 2 or (
            layout in ("clap", "cobra") and ind <= base + 4 and s.startswith("--")
        )
        if is_flag and near:
            parts = re.split(r"\s{2,}", s, maxsplit=1)
            cur = {"spec": parts[0], "desc": parts[1:], "values": []}
            rows.append(cur)
            in_values = False
        elif is_flag:
            counts["f3"] += 1
            if cur:
                cur["desc"].append(s)
        elif BULLET.match(s):
            if in_values and cur and ind > base + 2:
                cur["values"].append(BULLET.sub("", s).split()[0].strip("`:"))
            else:
                counts["f1" if ind > base + 2 else "f2"] += 1
        elif ind < base:
            break
        else:
            in_values = bool(re.match(r"(?i)possible values:?", s))
            if cur and not in_values:
                cur["desc"].append(s)
    return rows


def command_row(line: str) -> dict | None:
    parts = re.split(r"\s{2,}", line.strip(), maxsplit=1)
    names = [n.strip(" :,") for n in re.split(r",\s*", parts[0])]
    if not all(NAME_RE.match(n) for n in names):
        return None
    return {"name": names[0], "aliases": names[1:], "desc": parts[1] if len(parts) > 1 else ""}


def parse_commands(lines: list[str]) -> list[dict]:
    live = [ln for ln in lines if ln.strip()]
    base = min((indent(ln) for ln in live), default=0)
    rows = [command_row(ln) for ln in live if indent(ln) <= base]
    return [r for r in rows if r]


def parse_positional(lines: list[str]) -> tuple[list[dict], list[dict]]:
    """Operand rows, and the commands an argparse `{a,b}` line introduces."""
    live = [ln for ln in lines if ln.strip()]
    base = min((indent(ln) for ln in live), default=0)
    operands: list[dict] = []
    commands: list[dict] = []
    brace_ind: int | None = None
    names: list[str] = []
    cmd_base: int | None = None
    for line in live:
        ind, s = indent(line), line.strip()
        brace = re.match(r"^\{([^}]*)\}", s)
        if brace:
            brace_ind, cmd_base = ind, None
            names = [n.strip() for n in brace.group(1).split(",") if n.strip()]
        elif brace_ind is not None and ind > brace_ind:
            cmd_base = ind if cmd_base is None else cmd_base
            row = command_row(line) if ind <= cmd_base else None
            if row:
                commands.append(row)
        elif ind <= base:
            brace_ind = None
            parts = re.split(r"\s{2,}", s, maxsplit=1)
            if OPERAND_RE.match(parts[0]):
                operands.append({"spec": parts[0], "desc": parts[1:], "values": []})
        elif operands:
            operands[-1]["desc"].append(s)
    if names and not commands:
        commands = [{"name": n, "aliases": [], "desc": ""} for n in names if NAME_RE.match(n)]
    return operands, commands


def parse_spec(spec: str, layout: str) -> dict:
    """Flag tokens and the value shape of one option spec column."""
    info: dict = {"shorts": [], "longs": [], "route": {}}
    value = ""
    for part in re.split(r",\s+(?=-)", spec):
        m = re.match(r"^(-[A-Za-z0-9]|--[A-Za-z0-9\[][\w\[\]-]*)(.*)$", part.strip())
        if not m:
            continue
        token, rest = m.group(1), m.group(2).strip()
        info["longs" if token.startswith("--") else "shorts"].append(token)
        value = value or rest
    if value.endswith("..."):
        info["repeatable"] = True
        value = value[:-3].strip()
    equals = value.startswith("=")
    optional = re.match(r"^\[=\s*<?([^\]>]+)>?\]$", value)
    if optional:
        info.update(value_name=optional.group(1), value_optional=True, equals_required=True)
    elif re.match(r"^=?<([^>]+)>$", value):
        info["value_name"] = value.strip("=<>")
        if equals:
            info["equals_required"] = True
    elif re.match(r"^\{[^}]*\}$", value):
        info["value_name"] = value
        if layout in ("argparse", "cobra"):
            info["brace_choices"] = [c.strip() for c in value[1:-1].split(",") if c.strip()]
    elif re.match(r"^\[[^\]=][^\]]*\]$", value):
        info["value_name"] = value[1:-1]
        info["heuristic_choices"] = [c.strip() for c in value[1:-1].split("|") if c.strip()]
    elif re.match(r"^[A-Za-z_][\w.-]*$", value):
        info["value_name"] = value
    return info


def read_markers(text: str) -> dict:
    """Documented markers (FAM-GATE-29); backticks and a trailing = are allowed."""
    t = text.replace("`", "")
    found: dict = {}
    m = re.search(r"\[default:\s*([^\]]*?)\s*\]", t) or re.search(
        r"\(default[: ]\s*\"?([^\")]*?)\"?\s*\)", t
    )
    if m and m.group(1):
        found["default"] = m.group(1)
    m = re.search(r"\[possible values:\s*([^\]]*)\]", t) or re.search(
        r"\((?:choices|possible values):\s*([^)]*)\)", t
    )
    if m:
        found["choices"] = [c.split(":")[0].strip() for c in m.group(1).split(",") if c.strip()]
    m = re.search(r"\[aliases:\s*([^\]]*)\]", t)
    if m:
        found["aliases"] = [a.strip() for a in m.group(1).split(",") if a.strip()]
    m = re.search(r"\[env:\s*([A-Za-z_][A-Za-z0-9_]*)=?[^\]]*\]", t)
    if m:
        found["env"] = m.group(1)
    if "default" not in found:
        m = re.search(r"(?i)\bdefaults?(?: is| to|:)\s+[`\"']([^`\"']+)[`\"']", text) or re.search(
            r"(?i)\bdefaults?(?: is| to)\s+(\d+(?:\.\d+)?|true|false)\b", text
        )
        if m:
            found["prose_default"] = m.group(1)
    return found


def set_field(obj: dict, name: str, value: object, route: str) -> None:
    obj[name] = value
    obj.setdefault("provenance", {})[name] = route


def expand_no(long: str) -> list[str]:
    return (
        [long.replace("[no-]", "", 1), long.replace("[no-]", "no-", 1)]
        if "[no-]" in long
        else [long]
    )


def make_options(rows: list[dict], layout: str, counts: dict, registry: dict) -> list[dict]:
    args: list[dict] = []
    for row in rows:
        info = parse_spec(row["spec"], layout)
        if not info["longs"] and not info["shorts"]:
            continue
        text = " ".join(row["desc"]).strip()
        marks = read_markers(text)
        if "choices" not in marks and row["values"]:
            marks["choices"] = row["values"]
        for long in expand_no(info["longs"][0]) if info["longs"] else [None]:
            args.append(one_option(info, long, text, marks, (counts, registry)))
    return args


def one_option(info: dict, long: str | None, text: str, marks: dict, ctx: tuple) -> dict:
    counts, registry = ctx
    arg: dict = {"id": snake(long or info["shorts"][0])}
    negative = bool(long and info["longs"] and "[no-]" in info["longs"][0] and "--no-" in long)
    if long:
        set_field(arg, "long", long, "help")
    if info["shorts"]:
        set_field(arg, "short", info["shorts"][0], "help")
    extra = [a for a in info["longs"][1:]] + [a for a in marks.get("aliases", [])]
    if extra:
        set_field(arg, "aliases", [{"name": a} for a in extra], "help")
    if not negative:
        for key in ("value_name", "value_optional", "equals_required", "repeatable"):
            if key in info:
                set_field(arg, key, info[key], "help")
        if "default" in marks:
            set_field(arg, "default_values", [marks["default"]], "help")
        elif "prose_default" in marks:
            set_field(arg, "default_values", [marks["prose_default"]], "prose")
            counts["prose"] += 1
        choices = marks.get("choices") or info.get("brace_choices")
        if choices:
            set_field(arg, "choices", choices, "help")
        elif info.get("heuristic_choices"):
            set_field(arg, "choices", info["heuristic_choices"], "heuristic")
            counts["heuristic"] += 1
    if "env" in marks:
        set_field(arg, "env", marks["env"], "help")
    if text:
        set_field(arg, "help", text, "help")
    kind = registry.get(long) if long else None
    if kind:
        set_field(arg, "value_type", kind, "registry")
    return arg


def make_operands(rows: list[dict]) -> list[dict]:
    args = []
    for position, row in enumerate(rows):
        name = row["spec"].removesuffix("...").strip("<>[]")
        arg: dict = {"id": snake(name)}
        set_field(arg, "value_name", name, "help")
        if row["spec"].endswith("..."):
            set_field(arg, "repeatable", True, "help")
        set_field(arg, "position", position, "help")
        text = " ".join(row["desc"]).strip()
        if text:
            set_field(arg, "help", text, "help")
        args.append(arg)
    return args


def link_negations(args: list[dict]) -> None:
    by_long = {a["long"]: a for a in args if "long" in a}
    for arg in args:
        positive = by_long.get(arg.get("long", "").replace("--no-", "--", 1))
        if arg.get("long", "").startswith("--no-") and positive:
            set_field(arg, "negates", positive["id"], "help")


def unique_ids(args: list[dict]) -> None:
    seen: dict[str, int] = {}
    for arg in args:
        seen[arg["id"]] = seen.get(arg["id"], 0) + 1
        if seen[arg["id"]] > 1:
            arg["id"] = f"{arg['id']}_{seen[arg['id']]}"


def parse_help(text: str, layout: str, registry: dict) -> dict:
    """One node's help: summary, args, command rows, counters; parsed means a heading or flag row."""
    summary, sections = split_help(text)
    counts = {"f1": 0, "f2": 0, "f3": 0, "prose": 0, "heuristic": 0}
    option_rows: list[dict] = []
    operand_rows: list[dict] = []
    commands: list[dict] = []
    for kind, lines in sections:
        if kind == "options":
            option_rows += parse_options(lines, layout, counts)
        elif kind == "commands":
            commands += parse_commands(lines)
        elif kind == "positional":
            operands, cmds = parse_positional(lines)
            operand_rows += operands
            commands += cmds
    args = make_options(option_rows, layout, counts, registry) + make_operands(operand_rows)
    link_negations(args)
    unique_ids(args)
    parsed = bool(option_rows or commands or operand_rows)
    return {
        "summary": summary,
        "args": args,
        "commands": commands,
        "counts": counts,
        "accepted": len(option_rows),
        "parsed": parsed,
        "sections": len(sections),
    }


def detect_layout(text: str) -> str:
    if re.search(r"(?m)^usage:", text) and re.search(r"(?m)^(options|optional arguments):", text):
        return "argparse"
    if re.search(r"(?m)^Usage:", text) and re.search(r"(?m)^(Available Commands|Flags):", text):
        return "cobra"
    if re.search(r"(?m)^Usage:", text) and re.search(r"(?m)^(Commands|Options):", text):
        return "clap"
    raise Usage("no layout profile matches the root help: pass --layout", "invalid_input")


# ------------------------------------------------------------------ help walk


def child_env(home: str) -> dict:
    env = {"PATH": os.environ.get("PATH", ""), "HOME": home, "USERPROFILE": home}
    if os.name == "nt":
        env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", "")
    env.update(NO_COLOR="1", TERM="dumb", PAGER="cat", COLUMNS="200")
    return env


def invoke(argv: list[str], env: dict, cwd: str, timeout: float) -> tuple[int, str, str]:
    """Run one help invocation; return (exit code, stream, text). Never a shell string."""
    try:
        proc = subprocess.run(  # noqa: S603
            argv, capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout,
            env=env, cwd=cwd, check=False,
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        return 124, "stderr", ""
    except OSError as err:
        raise Usage(f"cannot start {argv[0]}: {err.strerror}") from None
    out = proc.stdout.decode("utf-8", "replace")
    err = proc.stderr.decode("utf-8", "replace")
    stream = "stdout" if out.strip() else "stderr"
    return proc.returncode % 256, stream, out if stream == "stdout" else err


def help_node(path: list[str], probe: tuple[int, str], parsed: dict, row: dict | None) -> dict:
    node: dict = {"path": list(path)}
    summary = (row or {}).get("desc") or parsed["summary"]
    if summary:
        set_field(node, "summary", summary, "help")
    if row and row["aliases"]:
        set_field(node, "aliases", [{"name": a} for a in row["aliases"]], "help")
    node["help_probe"] = {"exit_code": probe[0], "stream": probe[1]}
    node["args"] = parsed["args"]
    node["commands"] = []
    return node


def help_walk(
    opts: argparse.Namespace, vocabulary: dict | None, tool: str
) -> tuple[dict, int, int]:
    binary = list(opts.operands)
    if not binary:
        raise Usage("--extractor help needs the binary after --")
    registry = {
        r["name"]: r["type"]
        for r in (vocabulary or {"flag": []})["flag"]
        if r["type"] != "reserved"
    }
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as cwd, tempfile.TemporaryDirectory() as home:
        env = child_env(home)
        layout = opts.layout
        queue: collections.deque = collections.deque([([], None, None)])
        walked = invocations = accepted = dropped = prose = heuristic = 0
        f_counts = {"f1": 0, "f2": 0, "f3": 0}
        root: dict | None = None
        texts: list[str] = []
        capped = False
        while queue:
            if walked >= opts.max_nodes:
                capped = True
                break
            path, parent, row = queue.popleft()
            code, stream, text = invoke(binary + path + [opts.help_flag], env, cwd, opts.timeout)
            invocations += 1
            texts.append(text)
            if layout == "auto":
                layout = detect_layout(text) if text.strip() else "auto"
                if layout == "auto":
                    raise Usage("the root help is empty: pass --layout", "invalid_input")
            parsed = parse_help(text, layout, registry)
            if parent is None and not parsed["parsed"]:
                raise Usage(
                    "the root help did not parse (no heading, flag row or command)", "invalid_input"
                )
            node = help_node(path, (code, stream), parsed, row)
            if parent is None:
                root = node
            else:
                parent["commands"].append(node)
            walked += 1
            accepted += parsed["accepted"]
            for key in f_counts:
                f_counts[key] += parsed["counts"][key]
            prose += parsed["counts"]["prose"]
            heuristic += parsed["counts"]["heuristic"]
            if not parsed["parsed"]:
                accepted += 1
                dropped += 1
            queue.extend(
                ([*path, r["name"]], node, r) for r in parsed["commands"] if r["name"] != "help"
            )
    dropped += sum(f_counts.values())
    elapsed = int((time.monotonic() - started) * 1000)
    lost = [f for f in HELP_LOST if not (f == "value_type" and registry)]
    extractor = {
        "kind": "help", "framework": layout, "help_flag": opts.help_flag, "node_count": walked,
        "invocation_count": invocations, "elapsed_ms": elapsed, "capped": capped,
        "recovered_fields": list(HELP_RECOVERED), "lost_fields": lost,
        "suspect": suspect(f_counts, prose, heuristic, dropped - sum(f_counts.values())),
        "crosscheck": {"kind": "none"},
    }  # fmt: skip
    dump = {"schema_version": 1, "tool": tool, "extractor": extractor, "root": root}
    env_vars = env_rows(root, texts, tool, vocabulary)
    if env_vars:
        dump["env_vars"] = env_vars
    return dump, dropped, accepted + sum(f_counts.values())


def suspect(f_counts: dict, prose: int, heuristic: int, unparsed: int) -> dict:
    return {
        "dropped_rows": {
            "f1_count": f_counts["f1"],
            "f2_count": f_counts["f2"] + unparsed,
            "f3_count": f_counts["f3"],
        },
        "prose_default_count": prose,
        "heuristic_choice_count": heuristic,
    }


def all_args(node: dict):
    yield from node["args"]
    for child in node["commands"]:
        yield from all_args(child)


def env_rows(root: dict, texts: list[str], tool: str, vocabulary: dict | None) -> list[dict]:
    prefix = (family_tool(vocabulary, tool) or {}).get("env_prefix") or re.sub(
        r"\W", "_", tool
    ).upper()
    names: dict[str, str | None] = {}
    for arg in all_args(root):
        if "env" in arg:
            names.setdefault(arg["env"], arg.get("long"))
    for text in texts:
        for name in re.findall(rf"\b{re.escape(prefix)}_[A-Z0-9_]+\b", text):
            names.setdefault(name.rstrip("_"), None)
    rows = []
    for name, flag in names.items():
        row = {"name": name}
        if flag:
            row["flag"] = flag
        row["source"] = "prose"
        rows.append(row)
    return rows


# ---------------------------------------------------------------- argparse AST

TYPE_MAP = {"int": "int", "str": "string", "Path": "path", "PurePath": "path"}
SWITCH_ACTIONS = {"store_true", "store_false", "store_const", "help", "version"}


def tail_name(node: ast.AST) -> str:
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else ""


def literal(node: ast.AST | None) -> tuple[bool, object]:
    if isinstance(node, ast.Constant):
        return True, node.value
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        items = [literal(e) for e in node.elts]
        if all(ok for ok, _ in items):
            return True, [v for _, v in items]
    return False, None


class AstWalk(ast.NodeVisitor):
    """Follow ArgumentParser, add_subparsers, add_parser and add_argument through assignments."""

    def __init__(self) -> None:
        self.parsers: dict[str, dict] = {}
        self.subs: dict[str, dict] = {}
        self.groups: dict[str, tuple[dict, list | None]] = {}
        self.root: dict | None = None
        self.dyn: set[str] = set()
        self.dropped = 0
        self.accepted = 0
        self.loop = 0
        self.exclusive: list[list[dict]] = []

    # structure
    def new_node(self, path: list[str], call: ast.Call, summary_key: str) -> dict:
        kw = {k.arg: k.value for k in call.keywords if k.arg}
        cmd: dict = {"path": path}
        ok, summary = literal(kw.get(summary_key) or kw.get("description"))
        if ok and isinstance(summary, str):
            set_field(cmd, "summary", summary, "native")
        elif summary_key in kw:
            self.dyn.add("summary")
        ok, aliases = literal(kw.get("aliases"))
        if ok and aliases:
            set_field(cmd, "aliases", [{"name": str(a)} for a in aliases], "native")
        elif "aliases" in kw:
            self.dyn.add("aliases")
        if "parents" in kw:
            self.dropped += 1
        if tail_name(kw.get("help")) == "SUPPRESS":
            set_field(cmd, "hidden", True, "native")
        if literal(kw.get("deprecated")) == (True, True):
            set_field(cmd, "deprecated", True, "native")
        cmd["args"], cmd["commands"] = [], []
        node = {"cmd": cmd, "pos": 0, "ids": set()}
        if literal(kw.get("add_help")) != (True, False):
            self.put_help(node)
        return node

    def visit_Assign(self, assign: ast.Assign) -> None:
        call = assign.value
        if (
            len(assign.targets) == 1
            and isinstance(assign.targets[0], ast.Name)
            and isinstance(call, ast.Call)
        ):
            var, tail = assign.targets[0].id, tail_name(call.func)
            recv = tail_name(call.func.value) if isinstance(call.func, ast.Attribute) else ""
            if tail == "ArgumentParser":
                node = self.new_node([], call, "description")
                self.parsers[var] = node
                self.root = self.root or node
            elif tail == "add_subparsers" and recv in self.parsers:
                self.subs[var] = self.parsers[recv]
            elif tail == "add_parser" and recv in self.subs:
                self.add_parser(var, call, self.subs[recv])
            elif tail in ("add_argument_group", "add_mutually_exclusive_group"):
                owner = self.parsers.get(recv) or (
                    self.groups[recv][0] if recv in self.groups else None
                )
                if owner:
                    members: list | None = [] if tail == "add_mutually_exclusive_group" else None
                    self.groups[var] = (owner, members)
                    if members is not None:
                        self.exclusive.append(members)
        self.generic_visit(assign)

    def add_parser(self, var: str, call: ast.Call, parent: dict) -> None:
        ok, name = literal(call.args[0]) if call.args else (False, None)
        if not (ok and isinstance(name, str)):
            self.dropped += 1
            return
        node = self.new_node([*parent["cmd"]["path"], name], call, "help")
        parent["cmd"]["commands"].append(node["cmd"])
        self.parsers[var] = node

    def visit_For(self, node: ast.AST) -> None:
        self.loop += 1
        self.generic_visit(node)
        self.loop -= 1

    visit_While = visit_AsyncFor = visit_ListComp = visit_SetComp = visit_GeneratorExp = visit_For

    def visit_Call(self, call: ast.Call) -> None:
        if tail_name(call.func) == "add_argument" and isinstance(call.func, ast.Attribute):
            recv = tail_name(call.func.value)
            members = None
            node = self.parsers.get(recv)
            if recv in self.groups:
                node, members = self.groups[recv]
            if node:
                self.add_argument(node, call, members)
        self.generic_visit(call)

    # arguments
    def put_help(self, node: dict) -> None:
        node["ids"].add("help")
        out = {"id": "help"}
        set_field(out, "long", "--help", "native")
        set_field(out, "short", "-h", "native")
        set_field(out, "value_type", "bool", "native")
        set_field(out, "arity", {"min": 0, "max": 0}, "native")
        set_field(out, "help", "show this help message and exit", "native")
        node["cmd"]["args"].append(out)

    def add_argument(self, node: dict, call: ast.Call, members: list | None) -> None:
        names = [literal(a) for a in call.args]
        kw = {k.arg: k.value for k in call.keywords if k.arg}
        if (
            not call.args
            or not all(ok and isinstance(v, str) for ok, v in names)
            or any(k.arg is None for k in call.keywords)
        ):
            self.dropped += 1
            return
        if self.loop:
            self.dropped += 1
            return
        self.accepted += 1
        strs = [v for _, v in names]
        dashed = [n for n in strs if n.startswith("-")]
        longs = [n for n in dashed if n.startswith("--")]
        shorts = [n for n in dashed if not n.startswith("--") and len(n) == 2]
        arg: dict = {}
        ok, dest = literal(kw.get("dest"))
        base = dest if ok and isinstance(dest, str) else (longs or dashed or strs)[0].lstrip("-")
        arg["id"] = snake(base)
        if arg["id"] in node["ids"]:
            arg["id"] += "_2"
        node["ids"].add(arg["id"])
        action = (
            tail_name(kw["action"])
            if "action" in kw and not isinstance(kw["action"], ast.Constant)
            else ""
        )
        if isinstance(kw.get("action"), ast.Constant):
            action = str(kw["action"].value)
        if dashed:
            if longs:
                set_field(arg, "long", longs[0], "native")
            if shorts:
                set_field(arg, "short", shorts[0], "native")
            extra = longs[1:] + [n for n in dashed if n not in longs and n not in shorts]
            if extra:
                set_field(arg, "aliases", [{"name": n} for n in extra], "native")
        self.value_fields(arg, kw, action, bool(dashed), (base, node))
        self.common_fields(arg, kw, bool(dashed))
        node["cmd"]["args"].append(arg)
        if members is not None:
            members.append(arg)
        if action == "BooleanOptionalAction" and longs:
            neg = {"id": "no_" + arg["id"]}
            set_field(neg, "long", longs[0].replace("--", "--no-", 1), "native")
            set_field(neg, "value_type", "bool", "native")
            set_field(neg, "arity", {"min": 0, "max": 0}, "native")
            set_field(neg, "negates", arg["id"], "native")
            node["cmd"]["args"].append(neg)
        if not dashed:
            set_field(arg, "value_name", str(literal(kw.get("metavar"))[1] or strs[0]), "native")
            set_field(arg, "position", node["pos"], "native")
            node["pos"] += 1

    def value_fields(self, arg: dict, kw: dict, action: str, is_flag: bool, ctx: tuple) -> None:
        base, _ = ctx
        if is_flag and action in SWITCH_ACTIONS | {"count", "BooleanOptionalAction"}:
            set_field(arg, "value_type", "count" if action == "count" else "bool", "native")
            set_field(arg, "arity", {"min": 0, "max": 0}, "native")
            return
        ok, metavar = literal(kw.get("metavar"))
        if is_flag:
            set_field(arg, "value_name", str(metavar) if ok and metavar else base.upper(), "native")
        type_node = kw.get("type")
        kind = "string" if type_node is None else TYPE_MAP.get(tail_name(type_node))
        if kind:
            set_field(arg, "value_type", kind, "native")
        else:
            self.dyn.add("value_type")
        nargs_ok, nargs = literal(kw.get("nargs")) if "nargs" in kw else (True, None)
        if tail_name(kw.get("nargs")) == "REMAINDER":
            set_field(arg, "passthrough", True, "native")
            nargs_ok, nargs = True, "*"
        if not nargs_ok:
            self.dyn.update({"arity", "repeatable", "value_optional"})
        elif nargs in ("*", "+") or (isinstance(nargs, int) and nargs > 1) or action == "append":
            set_field(arg, "repeatable", True, "native")
        if nargs_ok:
            bounds = {"?": (0, 1), "*": (0, None), "+": (1, None)}.get(
                nargs, (nargs, nargs) if isinstance(nargs, int) else (1, 1)
            )
            arity = {"min": bounds[0]} | ({"max": bounds[1]} if bounds[1] is not None else {})
            set_field(arg, "arity", arity, "native")
            if nargs == "?" and is_flag:
                set_field(arg, "value_optional", True, "native")
            if not is_flag and (nargs in (None, "+") or isinstance(nargs, int)):
                set_field(arg, "required", True, "native")

    def common_fields(self, arg: dict, kw: dict, is_flag: bool) -> None:
        if "choices" in kw:
            ok, choices = literal(kw["choices"])
            if ok and isinstance(choices, list):
                set_field(arg, "choices", [str(c) for c in choices], "native")
            else:
                self.dyn.add("choices")
        if "default" in kw:
            ok, default = literal(kw["default"])
            if ok and default is not None:
                values = default if isinstance(default, list) else [default]
                set_field(
                    arg,
                    "default_values",
                    [str(v).lower() if isinstance(v, bool) else str(v) for v in values],
                    "native",
                )
            elif not ok:
                self.dyn.add("default_values")
        if "required" in kw and is_flag:
            ok, required = literal(kw["required"])
            if ok and required:
                set_field(arg, "required", True, "native")
            elif not ok:
                self.dyn.add("required")
        if tail_name(kw.get("help")) == "SUPPRESS" or literal(kw.get("help")) == (
            True,
            "==SUPPRESS==",
        ):
            set_field(arg, "hidden", True, "native")
        elif "help" in kw:
            ok, text = literal(kw["help"])
            if ok and isinstance(text, str):
                set_field(arg, "help", text, "native")
            else:
                self.dyn.add("help")
        if literal(kw.get("deprecated")) == (True, True):
            set_field(arg, "deprecated", True, "native")


def strip_field(node: dict, name: str) -> None:
    node.pop(name, None)
    node.get("provenance", {}).pop(name, None)
    for arg in node["args"]:
        arg.pop(name, None)
        arg.get("provenance", {}).pop(name, None)
    for child in node["commands"]:
        strip_field(child, name)


def ast_walk(path: pathlib.Path, tool: str) -> tuple[dict, int, int]:
    try:
        tree = ast.parse(path.read_bytes(), filename=str(path))
    except (OSError, SyntaxError, ValueError) as err:
        raise Usage(f"{display_path(path)}: cannot parse: {err}", "invalid_input") from None
    walker = AstWalk()
    walker.visit(tree)
    if walker.root is None:
        raise Usage(
            f"{display_path(path)}: no ArgumentParser(...) assignment found", "invalid_input"
        )
    for members in walker.exclusive:
        for arg in members:
            others = [m["id"] for m in members if m is not arg]
            if others:
                set_field(arg, "conflicts", others, "native")
    root = walker.root["cmd"]
    recovered = [f for f in AST_RECOVERED if f not in walker.dyn]
    lost = AST_LOST + sorted(walker.dyn & set(AST_RECOVERED))
    for name in walker.dyn:
        strip_field(root, name)
    count = 0
    stack = [root]
    while stack:
        count += 1
        stack += stack.pop()["commands"]
    extractor = {
        "kind": "argparse_ast", "framework": "argparse", "node_count": count,
        "recovered_fields": recovered, "lost_fields": lost,
        "suspect": suspect({"f1": 0, "f2": walker.dropped, "f3": 0}, 0, 0, 0),
        "crosscheck": {"kind": "none"},
    }  # fmt: skip
    dump = {"schema_version": 1, "tool": tool, "extractor": extractor, "root": root}
    return dump, walker.dropped, walker.accepted + walker.dropped


# --------------------------------------------------------------------- writer


def check_provenance(dump: dict) -> list[str]:
    """FAM-GATE-25 writer check: provenance on every field, no lost field in any object."""
    lost = set(dump["extractor"]["lost_fields"])
    errors: list[str] = []
    stack = [dump["root"]]
    while stack:
        node = stack.pop()
        stack += node["commands"]
        for obj in [node, *node["args"]]:
            keys = set(obj) - NO_PROVENANCE
            prov = set(obj.get("provenance", {}))
            where = "/".join(node["path"]) or "root"
            errors += [f"{where}: {k} has no provenance" for k in sorted(keys - prov)]
            errors += [f"{where}: provenance names absent {k}" for k in sorted(prov - keys)]
            errors += [f"{where}: lost field {k} present" for k in sorted(keys & lost)]
    return errors


def read_retirements(path: pathlib.Path, schema: dict) -> list[dict]:
    raw = read_toml(path)
    if raw.get("schema_version") != 1 or set(raw) - {"schema_version", "retirement"}:
        raise Usage(
            f"{display_path(path)}: expected schema_version = 1 and [[retirement]] rows",
            "invalid_input",
        )
    rows = raw.get("retirement", [])
    for index, row in enumerate(rows):
        errors = validate(row, schema["$defs"]["retirement"], schema)
        if errors:
            raise Usage(f"{display_path(path)}: retirement[{index}]: {errors[0]}", "invalid_input")
    return rows


def render(dump: dict) -> bytes:
    text = json.dumps(dump, ensure_ascii=False, indent=2)
    if len(text.encode("utf-8")) > 65536:
        text = json.dumps(dump, ensure_ascii=False, separators=(",", ":"))
    return (text + "\n").encode("utf-8")


def finish(dump: dict, ratio: tuple[int, int], opts: argparse.Namespace) -> int:
    if opts.retirements:
        schema = read_json(pathlib.Path(__file__).with_name("surface.schema.json"))
        rows = read_retirements(opts.retirements, schema)
        if rows:
            dump["retirements"] = rows
    schema = read_json(pathlib.Path(__file__).with_name("surface.schema.json"))
    problems = check_provenance(dump) + validate(dump, schema, schema)
    if problems:
        raise Usage("builder defect, dump not written: " + "; ".join(problems[:5]), "internal")
    data = render(dump)
    if str(opts.output) == "-":
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
    else:
        try:
            opts.output.write_bytes(data)
        except OSError as err:
            raise Usage(f"{display_path(opts.output)}: cannot write: {err.strerror}") from None
    sys.stderr.write("fidelity: " + fidelity_line(dump) + "\n")
    dropped, candidates = ratio
    incomplete = bool(dump["extractor"].get("capped")) or (
        candidates and dropped / candidates > DROP_LIMIT
    )
    return EXIT_FINDINGS if incomplete else EXIT_CLEAN


def parse_timeout(text: str) -> float:
    m = DURATION_RE.match(text)
    if not m:
        raise Usage(f"--timeout {text!r}: use <n>ms, <n>s or <n>m (a bare number is refused)")
    return int(m.group(1)) * {"ms": 0.001, "s": 1, "m": 60}[m.group(2)]


def build_parser() -> Parser:
    parser = Parser(prog="surface_dump.py", description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--extractor", choices=("help", "argparse-ast"), help="extraction route")
    parser.add_argument("--layout", choices=("auto", "clap", "argparse", "cobra"), default="auto")
    parser.add_argument("--help-flag", default="--help", metavar="FLAG", help="default --help")
    parser.add_argument("--max-nodes", type=int, default=400, metavar="N", help="1 to 10000")
    parser.add_argument("--timeout", default="10s", metavar="DURATION", help="per invocation")
    parser.add_argument("--vocabulary", type=pathlib.Path, metavar="PATH", help="map value types")
    parser.add_argument("--retirements", type=pathlib.Path, metavar="PATH", help="retirements.toml")
    parser.add_argument("--tool", metavar="NAME", help="the dump's tool name")
    parser.add_argument(
        "-o", "--output", type=pathlib.Path, default=pathlib.Path("-"), metavar="PATH"
    )
    parser.add_argument("--self-test", action="store_true", help="run over bundled fixtures")
    parser.add_argument(
        "operands", nargs="*", metavar="BIN_OR_FILE", help="FILE.py, or BIN [ARG...] after --"
    )
    return parser


def main(argv: list[str]) -> int:
    opts = build_parser().parse_args(argv)
    if opts.self_test:
        return self_test()
    if not opts.extractor:
        raise Usage("--extractor help|argparse-ast is required")
    if not 1 <= opts.max_nodes <= 10000:
        raise Usage("--max-nodes must be 1 to 10000")
    if not re.match(r"^--?[A-Za-z][A-Za-z0-9-]*$", opts.help_flag):
        raise Usage(f"--help-flag {opts.help_flag!r} is not a flag")
    opts.timeout = parse_timeout(opts.timeout)
    vocabulary = load_vocabulary(opts.vocabulary)
    if opts.extractor == "argparse-ast":
        if len(opts.operands) != 1:
            raise Usage("--extractor argparse-ast takes exactly one FILE.py")
        path = pathlib.Path(opts.operands[0])
        tool = opts.tool or path.stem
        dump, dropped, candidates = ast_walk(path, tool)
    else:
        if not opts.operands:
            raise Usage("--extractor help needs the binary after --")
        tool = opts.tool or pathlib.Path(opts.operands[0]).stem
        dump, dropped, candidates = help_walk(opts, vocabulary, tool)
    return finish(dump, (dropped, candidates), opts)


# ------------------------------------------------------------------ self-test


def pointer(doc: object, ptr: str) -> object:
    for part in [p.replace("~1", "/").replace("~0", "~") for p in ptr.split("/")[1:]]:
        doc = doc[int(part)] if isinstance(doc, list) else doc[part]
    return doc


def expand_argv(argv: list[str], case: pathlib.Path) -> list[str]:
    out: list[str] = []
    for item in argv:
        out += [sys.executable, "-I", "-c", STUB_CLI, str(case)] if item == "{stub}" else [item]
    return out


def run_case(case: pathlib.Path, script: pathlib.Path) -> list[str]:
    """Run one fixture directory; return the differences, empty when it passed."""
    spec = read_toml(case / "case.toml")
    env = {"PATH": os.environ.get("PATH", ""), "NO_COLOR": "1"}
    if os.name == "nt":
        env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", "")
    cmd = [sys.executable, "-I", str(script), *expand_argv(spec["argv"], case)]
    proc = subprocess.run(  # noqa: S603
        cmd,
        capture_output=True,
        stdin=subprocess.DEVNULL,
        env=env,
        cwd=case,
        check=False,
        timeout=120,
    )
    errors: list[str] = []
    stderr = proc.stderr.decode("utf-8", "replace")
    if proc.returncode != spec["exit_code"]:
        errors.append(f"exit {proc.returncode}, expected {spec['exit_code']}")
    errors += [f"stderr lacks {s!r}" for s in spec.get("stderr_contains", []) if s not in stderr]
    if spec["exit_code"] == 2:
        return errors + (["stdout not empty"] if proc.stdout else [])
    if not re.match(
        r"^fidelity: .* \| walked .* \| recovers=.* \| lost=.* \| suspect .* \| crosscheck=", stderr
    ):
        errors.append("stderr is not the fidelity line")
    if stderr.count("\n") != 1:
        errors.append("stderr is not exactly one line")
    try:
        dump = strict_loads(proc.stdout)
        schema = read_json(script.with_name("surface.schema.json"))
        errors += [f"schema: {e}" for e in validate(dump, schema, schema)[:3]]
        errors += [f"provenance: {e}" for e in check_provenance(dump)[:3]]
        for ptr, want in spec.get("expect", {}).items():
            got = pointer(dump, ptr)
            if got != want:
                errors.append(f"{ptr} is {got!r}, expected {want!r}")
        lost = dump["extractor"]["lost_fields"]
        errors += [f"{f} not in lost_fields" for f in spec.get("lost", []) if f not in lost]
        for ptr in spec.get("absent", []):
            try:
                pointer(dump, ptr)
                errors.append(f"{ptr} is present")
            except (KeyError, IndexError):
                pass
    except (StrictJSONError, KeyError, IndexError) as err:
        errors.append(f"dump unreadable: {err}")
    return errors


def writer_defects() -> list[str]:
    """FAM-GATE-25 writer check on planted dumps: a missing provenance entry and a lost field."""
    base = {"extractor": {"lost_fields": ["help"]}, "root": {"path": [], "commands": []}}
    missing = {**base, "root": {**base["root"], "args": [{"id": "a", "long": "--a"}]}}
    lost = {
        **base,
        "root": {
            **base["root"],
            "args": [{"id": "a", "help": "x", "provenance": {"help": "help"}}],
        },
    }
    clean = {
        **base,
        "root": {
            **base["root"],
            "args": [{"id": "a", "long": "--a", "provenance": {"long": "help"}}],
        },
    }
    wrong = []
    if not check_provenance(missing):
        wrong.append("writer check passed an arg with no provenance")
    if not check_provenance(lost):
        wrong.append("writer check passed a lost field present")
    if check_provenance(clean):
        wrong.append("writer check flagged a clean arg")
    return wrong


def self_test() -> int:
    script = pathlib.Path(__file__).resolve()
    root = script.parent / "fixtures" / "surface_dump"
    if not root.is_dir():
        raise Usage(f"{display_path(root)}: no fixtures", "invalid_input")
    cases = sorted(d for d in root.iterdir() if d.is_dir())
    if not cases:
        raise Usage(f"{display_path(root)}: no fixture directories", "invalid_input")
    failed = passed = 0
    for case in cases:
        errors = run_case(case, script)
        passed += not errors
        if errors:
            failed += 1
            sys.stdout.write(f"FAIL {case.name}: {'; '.join(errors)}\n")
    names = {c.name for c in cases}
    uncovered = [
        r for r in DECIDES if f"{r.lower()}-red" not in names or f"{r.lower()}-green" not in names
    ]
    for problem in writer_defects():
        failed += 1
        sys.stdout.write(f"FAIL writer: {problem}\n")
    for rule in uncovered:
        sys.stdout.write(f"FAIL coverage: {rule} lacks a red case or a green twin\n")
    sys.stdout.write(
        f"self-test: {passed} cases passed, "
        f"{len(DECIDES) - len(uncovered)} of {len(DECIDES)} rules covered\n"
    )
    return EXIT_FINDINGS if failed or uncovered else EXIT_CLEAN


if __name__ == "__main__":
    sys.exit(run(main, sys.argv[1:], "surface_dump.py"))
