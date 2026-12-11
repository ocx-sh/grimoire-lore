#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Decide the argument rules that a surface.json dump and the registry can decide.

surface_lint.py [--vocabulary PATH] [--exemptions PATH] [--today YYYY-MM-DD]
                [--format plain|json] [--json] [--must-only] [DUMP...]
surface_lint.py --self-test

Reads surface.json dumps (see surface_dump.py), the family registry vocabulary.toml and
exemptions.toml. Several dumps of one family are linted together, so the cross-tool rules
see them in one run. Without DUMP only the registry rules run. A tool that vocabulary.toml
does not list is foreign: its hits print as info notes. A field the extractor did not
recover prints under "did not run:", never as a pass.

Decides: ARGS-VAL-01 02 03 04 05 06 08 10 12 13 14 17 18 19 20 23 (20 is info only);
ARGS-CMD-01 02 03 04 05 06 09 10 11 12 13 16 20 (11 is info only); ARGS-EVO-07 13 15;
SEAM-01 02 16 20 21 22 24; FAM-VOC-01 02 03 04b 05 06 07 09 12 22 23 24 25 26;
JDOC-NAME-02 and JDOC-SHAPE-05 (registry); JDOC-SHAPE-04; FAM-GATE-01 06 25 31.

Does not decide: anything that needs the binary to run (argv probes), the source of the
product, help wording beyond the regexes in the rule rows, change over time (surface_diff.py),
ARGS-VAL-14 on a plain string flag (an unverified note only), the judged halves of
ARGS-CMD-01 and 04 (named role, single operand), and the cross-tool halves of SEAM-01 and
SEAM-02 for a flag whose config key the dump did not recover. FAM-VOC-02, 07 and 12 compare
family tools with each other and each foreign tool with itself.

Fails on MUST and SHOULD findings; --must-only fails on MUST only.
Exit 0 clean, 1 findings, 2 usage error or broken input.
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
import subprocess  # noqa: E402, I001 - only the self-test needs it; kept out of the shared block


DECIDES = (
    "ARGS-VAL-01", "ARGS-VAL-02", "ARGS-VAL-03", "ARGS-VAL-04", "ARGS-VAL-05", "ARGS-VAL-06",
    "ARGS-VAL-08", "ARGS-VAL-10", "ARGS-VAL-12", "ARGS-VAL-13", "ARGS-VAL-14", "ARGS-VAL-17",
    "ARGS-VAL-18", "ARGS-VAL-19", "ARGS-VAL-20", "ARGS-VAL-23",
    "ARGS-CMD-01", "ARGS-CMD-02", "ARGS-CMD-03", "ARGS-CMD-04", "ARGS-CMD-05", "ARGS-CMD-06",
    "ARGS-CMD-09", "ARGS-CMD-10", "ARGS-CMD-11", "ARGS-CMD-12", "ARGS-CMD-13", "ARGS-CMD-16",
    "ARGS-CMD-20",
    "ARGS-EVO-07", "ARGS-EVO-13", "ARGS-EVO-15",
    "SEAM-01", "SEAM-02", "SEAM-16", "SEAM-20", "SEAM-21", "SEAM-22", "SEAM-24",
    "FAM-VOC-01", "FAM-VOC-02", "FAM-VOC-03", "FAM-VOC-04b", "FAM-VOC-05", "FAM-VOC-06",
    "FAM-VOC-07", "FAM-VOC-09", "FAM-VOC-12", "FAM-VOC-22", "FAM-VOC-23", "FAM-VOC-24",
    "FAM-VOC-25", "FAM-VOC-26",
    "JDOC-NAME-02", "JDOC-SHAPE-04", "JDOC-SHAPE-05",
    "FAM-GATE-01", "FAM-GATE-06", "FAM-GATE-25", "FAM-GATE-31",
)  # fmt: skip
MUST_RULES = frozenset(
    {
        "ARGS-VAL-01", "ARGS-VAL-10", "ARGS-VAL-12", "ARGS-VAL-14", "ARGS-CMD-01", "SEAM-01",
        "SEAM-20", "SEAM-22", "FAM-VOC-02", "FAM-VOC-03", "FAM-VOC-05",
    }
)  # fmt: skip
INFO_CAP = 5  # info notes shown per rule and dump; the rest print as one count
INFO_RULES = frozenset({"ARGS-VAL-20", "ARGS-CMD-11"})  # CONSIDER: info notes only
PARSER_KINDS = frozenset(
    {"clap", "argparse_ast", "argparse_runtime", "click_info", "commander_capture", "cobra"}
)
DEFAULT_MARK = re.compile(r"\(default[: )]|\[default:")
RETIRE_PROVENANCE_SKIP = frozenset({"id", "path", "args", "commands", "help_probe", "provenance"})
GENERIC_OPERANDS = frozenset({"IDENTIFIER", "STRING", "VALUE", "ARG", "ARGS", "INPUT"})
OPERAND_CATEGORIES = frozenset(
    {"intrinsic_pair", "program_inputs", "subject_placement", "revision_pathspec"}
)
RENAMED_NEGATION = re.compile(
    r"^--(?:(?:disable|without|skip|enable|dont|not)|no-(?:skip|disable|without|ignore|omit)"
    r"|(?:clear|remove|reset|unset))-(.+)$"
)
UNIT_SUFFIX = re.compile(r"-(?:ms|s|sec|secs|seconds|min|minutes|h|hours|d|days)$")
UNIT_NAMES = frozenset({"SECONDS", "SECS", "MS", "DAYS", "HOURS", "MINUTES"})
BOUND_WORDS = re.compile(
    r"\b(?:between|at most|at least|max(?:imum)?|min(?:imum)?|0 to)\b", re.IGNORECASE
)
CHOICE_RE = re.compile(r"^[a-z0-9]+([-_][a-z0-9]+)*$")
REQUIRED_FLAG_NAMES = frozenset(
    {"identifier", "package", "source", "name", "spec", "root", "path", "repo", "host", "pr"}
)
QUERY_FLAGS = frozenset(
    {"--query", "--jq", "--filter", "--template", "--jsonpath", "--go-template", "--select"}
)
GENERIC_VALUE_NAMES = frozenset({"STRING", "INT", "FILE", "BOOL"})
PAIR_FIELDS = (
    "value_type", "short", "repeatable", "arity", "default_values", "choices", "equals_required"
)  # fmt: skip


class Skip(Exception):
    """A rule cannot run on this dump; the message is the input name for did not run."""


def walk(node: dict):
    yield node
    for child in node["commands"]:
        yield from walk(child)


def is_flag(arg: dict) -> bool:
    return bool(arg.get("long") or arg.get("short"))


def is_switch(arg: dict) -> bool:
    return is_flag(arg) and not arg.get("value_name")


def label(arg: dict) -> str:
    return arg.get("long") or arg.get("short") or arg.get("value_name") or arg["id"]


def operands(cmd: dict) -> list[dict]:
    ops = [a for a in cmd["args"] if not is_flag(a) and not a.get("passthrough")]
    return sorted(ops, key=lambda a: a.get("position", 0))


def operand_name(arg: dict) -> str:
    return arg.get("value_name") or arg["id"]


def plural(name: str) -> bool:
    upper = name.upper()
    return upper.endswith("S") and not upper.endswith("SS")


def glob_match(name: str, patterns: list[str]) -> bool:
    return any(re.fullmatch(re.escape(p).replace(r"\*", ".*"), name) for p in patterns)


class Ctx:
    """One dump with its registry row and the report it writes to."""

    def __init__(self, report: Report, path: pathlib.Path, dump: dict, vocab: dict | None):
        self.report, self.vocab, self.dump = report, vocab, dump
        self.path = display_path(path)
        self.tool = dump["tool"]
        row = family_tool(vocab, self.tool)
        self.family, self.row = row is not None, row or {}
        self.kind = dump["extractor"]["kind"]
        self.root = dump["root"]
        self.cmds = list(walk(self.root))
        self.node = {tuple(c["path"]): c for c in self.cmds}
        self.args = [(c, a) for c in self.cmds for a in c["args"]]
        self.leaves = [c for c in self.cmds if not c["commands"] and c["path"]]
        self.leaves = [c for c in self.leaves if c["path"][-1] != "help"]
        self.retired = {r["old"] for r in dump.get("retirements", [])}
        ex = dump["extractor"]
        self.repeats_root = "global" not in ex["recovered_fields"] and self.kind not in PARSER_KINDS
        self.root_flags = {a["long"]: self.spec(a) for a in self.root["args"] if a.get("long")}
        self.collapsed = 0
        self.shown: dict[str, int] = {}

    @staticmethod
    def spec(arg: dict) -> str:
        return json.dumps({k: v for k, v in arg.items() if k != "provenance"}, sort_keys=True)

    def table(self, name: str):
        return self.vocab[name] if self.vocab else {}

    def visible(self, cmd: dict) -> dict[str, dict]:
        """Long flags usable on cmd: its own and the global ones of its ancestors."""
        out = {}
        for size in range(len(cmd["path"])):
            for a in self.node[tuple(cmd["path"][:size])]["args"]:
                if a.get("long") and a.get("global"):
                    out[a["long"]] = a
        out.update({a["long"]: a for a in cmd["args"] if a.get("long")})
        return out

    def hit(self, rule: str, message: str, cmd: dict | None = None, arg: dict | None = None):
        # shortcut: a help walk repeats every root flag in each subcommand's help; one report
        # at the root stands for all repeats. Upgrade: none needed once a parser model supplies global.
        root_spec = self.root_flags.get(arg.get("long")) if arg and cmd and cmd["path"] else None
        if self.repeats_root and root_spec and root_spec == self.spec(arg):
            self.collapsed += 1
            return
        command = " ".join(cmd["path"]) if cmd else ""
        flag = label(arg) if arg else None
        if rule in INFO_RULES or not self.family:
            where = " ".join(p for p in (self.tool, command, flag) if p)
            tail = "" if self.family else " (foreign tool)"
            self.report.checked(rule)
            self.shown[rule] = self.shown.get(rule, 0) + 1
            if self.shown[rule] <= INFO_CAP:
                self.report.note("info", f"{where}: {message}{tail}", rule=rule, path=self.path)
            return
        severity = "must" if rule in MUST_RULES else "should"
        self.report.finding(
            self.path, rule, severity, message, tool=self.tool, command=command, flag=flag
        )


RULES: list[tuple] = []
CROSS: list[tuple] = []


def rule(rule_id: str, *fields: str, registry: bool = False):
    def deco(fn):
        RULES.append((rule_id, fields, registry, fn))
        return fn

    return deco


def cross(rule_id: str):
    def deco(fn):
        CROSS.append((rule_id, fn))
        return fn

    return deco


def lacks(x: Ctx, fields: tuple, registry: bool) -> str:
    """The input a rule misses on this dump, or an empty string."""
    if registry and x.vocab is None:
        return "registry"
    ex = x.dump["extractor"]
    for f in fields:
        if f in ex["recovered_fields"] or (x.kind in PARSER_KINDS and f not in ex["lost_fields"]):
            continue
        return f"field {f} " + ("lost" if f in ex["lost_fields"] else "not looked at")
    return ""


# --- value grammar ---------------------------------------------------------------------------


@rule("ARGS-VAL-01", "value_type", "arity")
def val01(x: Ctx):
    for c, a in x.args:
        if not is_switch(a):
            continue
        if a.get("arity", {}).get("max", 0) > 0:
            x.hit("ARGS-VAL-01", "switch takes values; declare it value-less", c, a)
        elif a.get("value_type", "bool") not in ("bool", "count"):
            x.hit("ARGS-VAL-01", f"switch has value type {a['value_type']}; expected bool", c, a)


def pairs(cmd: dict):
    """Yield (negative, positive) long-flag pairs on one command."""
    by = {a["long"]: a for a in cmd["args"] if a.get("long")}
    for lg, neg in by.items():
        if lg.startswith("--no-") and "--" + lg[5:] in by:
            yield neg, by["--" + lg[5:]]


@rule("ARGS-VAL-02", "overrides")
def val02(x: Ctx):
    for c in x.cmds:
        for neg, pos in pairs(c):
            if not (is_switch(neg) and is_switch(pos)):
                continue
            both = pos["id"] in neg.get("overrides", []) and neg["id"] in pos.get("overrides", [])
            if not both:
                msg = f"{neg['long']} and {pos['long']} do not override each other in both ways"
                x.hit("ARGS-VAL-02", msg, c, neg)


@rule("ARGS-VAL-03")
def val03(x: Ctx):
    for c in x.cmds:
        longs = {a["long"]: a for a in c["args"] if a.get("long")}
        for lg, a in longs.items():
            m = RENAMED_NEGATION.match(lg)
            pos = longs.get("--" + m.group(1)) if m else None
            if pos is not None and is_switch(a) and is_switch(pos):
                x.hit(
                    "ARGS-VAL-03", f"{lg} negates {pos['long']}; spell it --no-{m.group(1)}", c, a
                )
            if lg.startswith("--no-") and a.get("value_name"):
                x.hit("ARGS-VAL-03", f"{lg} takes a value; a --no-X flag is a switch", c, a)


@rule("ARGS-VAL-04")
def val04(x: Ctx):
    allowed = x.table("orphans_allow") or []
    for c in x.cmds:
        seen = x.visible(c)
        for a in c["args"]:
            lg = a.get("long", "")
            if lg.startswith("--no-") and "--" + lg[5:] not in seen and lg not in allowed:
                x.hit("ARGS-VAL-04", f"{lg} has no --{lg[5:]} on this command", c, a)


@rule("ARGS-VAL-05")
def val05(x: Ctx):
    for parent in x.cmds:
        kids = parent["commands"]
        negs = {
            a["long"][5:]: k
            for k in kids
            for a in k["args"]
            if a.get("long", "").startswith("--no-")
        }
        for k in kids:
            have = {a.get("long") for a in k["args"]}
            for name, owner in negs.items():
                if f"--{name}" in have and f"--no-{name}" not in have:
                    msg = f"--no-{name} exists on {' '.join(owner['path'])} but not here"
                    x.hit(
                        "ARGS-VAL-05",
                        msg,
                        k,
                        next(a for a in k["args"] if a.get("long") == f"--{name}"),
                    )


@rule("ARGS-VAL-06", "default_values")
def val06(x: Ctx):
    if x.kind not in PARSER_KINDS:
        raise Skip("field default_values lost")
    for c in x.cmds:
        if not c["path"] or c["path"][-1] not in ("set", "update", "edit", "config"):
            continue
        for neg, pos in pairs(c):
            if neg.get("default_values") or pos.get("default_values"):
                x.hit(
                    "ARGS-VAL-06",
                    f"{pos['long']} pair has a default; absent must mean unchanged",
                    c,
                    pos,
                )


@rule("ARGS-VAL-08", "help")
def val08(x: Ctx):
    for c in x.cmds:
        for neg, pos in pairs(c):
            texts = [pos.get("help"), neg.get("help")]
            if texts == [None, None]:
                continue
            texts = [t or "" for t in texts]
            if texts[0] == texts[1]:
                count = len(DEFAULT_MARK.findall(texts[0]))
            else:
                count = sum(len(DEFAULT_MARK.findall(t)) for t in texts)
                if all(re.search(r"unchanged|inherit", t.lower()) for t in texts):
                    count = 1
            if count != 1:
                msg = f"{pos['long']} pair states {count} default markers; expected exactly 1"
                x.hit("ARGS-VAL-08", msg, c, pos)


@rule("ARGS-VAL-10", "value_optional", "equals_required")
def val10(x: Ctx):
    for c, a in x.args:
        if a.get("value_optional") and not a.get("equals_required"):
            x.hit("ARGS-VAL-10", "optional value without require-equals; attach it with =", c, a)


@rule("ARGS-VAL-12", "arity")
def val12(x: Ctx):
    for c, a in x.args:
        ar = a.get("arity")
        if ar and is_flag(a) and ar.get("max", 2) > 1 and ar["min"] != ar.get("max"):
            msg = f"arity {ar['min']}..{ar.get('max', 'unbounded')}; one value per occurrence"
            x.hit("ARGS-VAL-12", msg, c, a)


@rule("ARGS-VAL-13", "delimiter", "repeatable")
def val13(x: Ctx):
    for c, a in x.args:
        if a.get("delimiter") and not a.get("repeatable"):
            x.hit("ARGS-VAL-13", "splits on a delimiter but is not repeatable", c, a)


@rule("ARGS-VAL-14", "delimiter", "value_type")
def val14(x: Ctx):
    for c, a in x.args:
        if a.get("delimiter") != ",":
            continue
        kind = a.get("value_type")
        if kind in ("path", "glob", "regex", "url", "key_value"):
            x.hit("ARGS-VAL-14", f"splits on , but a {kind} value can contain a comma", c, a)
        elif kind == "string":
            where = " ".join([x.tool, *c["path"], label(a)])
            x.report.note("unverified", f"{where}: string flag splits on ,", rule="ARGS-VAL-14")


@rule("ARGS-VAL-17", "choices")
def val17(x: Ctx):
    skipped, seps, first_underscore = 0, set(), None
    for c, a in x.args:
        if a.get("provenance", {}).get("choices") == "heuristic":
            skipped += 1
            continue
        for v in a.get("choices", []):
            if not CHOICE_RE.match(v):
                x.hit("ARGS-VAL-17", f"choice {v!r} is not lowercase with one separator", c, a)
            seps |= {s for s in "-_" if s in v}
            if "_" in v and first_underscore is None:
                first_underscore = (c, a)
    if seps == {"-", "_"} and first_underscore:
        x.hit("ARGS-VAL-17", "choice values mix - and _ in one tool", *first_underscore)
    if skipped:
        msg = f"{x.tool}: {skipped} choice lists with heuristic provenance skipped"
        x.report.note("info", msg, rule="ARGS-VAL-17", path=x.path)


@rule("ARGS-VAL-18")
def val18(x: Ctx):
    for c, a in x.args:
        if a.get("long") and UNIT_SUFFIX.search(a["long"]):
            x.hit(
                "ARGS-VAL-18", "unit in the flag name; take a <DURATION> with a unit suffix", c, a
            )
        elif a.get("value_name", "").upper() in UNIT_NAMES:
            x.hit("ARGS-VAL-18", f"value name {a['value_name']} names a unit; use DURATION", c, a)


@rule("ARGS-VAL-19", "help", "default_values")
def val19(x: Ctx):
    for c, a in x.args:
        text = a.get("help", "")
        has_default = DEFAULT_MARK.search(text) or a.get("default_values")
        bounded = a.get("value_name") and not a.get("choices") and BOUND_WORDS.search(text)
        if bounded and not has_default:
            x.hit("ARGS-VAL-19", "help names a bound and shows no default", c, a)


@rule("ARGS-VAL-20", "value_name", "repeatable")
def val20(x: Ctx):
    for c, a in x.args:
        if a.get("repeatable") and is_flag(a) and plural(a.get("value_name", "")):
            x.hit(
                "ARGS-VAL-20",
                f"list flag value name {a['value_name']} is plural; use singular",
                c,
                a,
            )


@rule("ARGS-VAL-23", "hyphen_values_allowed")
def val23(x: Ctx):
    for c in x.cmds:
        loose = [a for a in c["args"] if a.get("hyphen_values_allowed")]
        for a in loose:
            if a.get("value_type") == "int":
                x.hit("ARGS-VAL-23", "int flag accepts hyphen-leading values", c, a)
        if len(loose) > 1:
            x.hit("ARGS-VAL-23", f"{len(loose)} args accept hyphen-leading values", c, loose[1])


# --- command shape ---------------------------------------------------------------------------


@rule("ARGS-CMD-01")
def cmd01(x: Ctx):
    pair_rows = x.table("operand_pair") or []
    for c in x.cmds:
        ops = operands(c)
        kinds = {("*" if a.get("repeatable") else a["id"]) for a in ops}
        command, names = " ".join(c["path"]), {operand_name(a) for a in ops}
        rows = [r for r in pair_rows if (r["tool"], r["command"]) == (x.tool, command)]
        named = [
            r for r in rows if r["category"] in OPERAND_CATEGORIES and set(r["operands"]) == names
        ]
        if len(kinds) > 1 and not named:
            x.hit(
                "ARGS-CMD-01",
                f"{len(kinds)} operand kinds; keep one and pass the rest as flags",
                c,
                ops[1],
            )
        for r in rows:
            if r["category"] == "subject_placement" and len(ops) > 1 and ops[1].get("required"):
                x.hit(
                    "ARGS-CMD-01",
                    "second operand of a subject_placement pair is required",
                    c,
                    ops[1],
                )


def concept_of(x: Ctx, name: str) -> str:
    def norm(text: str) -> str:
        text = re.sub(r"[-_]", "", text.lower())
        return text.removesuffix("s")

    mapped = {norm(n): row["key"] for row in x.table("concept") or [] for n in row["names"]}
    return mapped.get(norm(name), norm(name))


@rule("ARGS-CMD-02")
def cmd02(x: Ctx):
    as_operand: dict[str, set] = {}
    for c in x.cmds:
        for a in operands(c):
            key = concept_of(x, operand_name(a))
            as_operand.setdefault(key, set()).add(tuple(c["path"]))
            if key.startswith(("dest.", "ctx.")):
                x.hit("ARGS-CMD-02", f"{key} concept passed as an operand; use a flag", c, a)
    for c, a in x.args:
        if a.get("long") and a.get("value_name"):
            where = as_operand.get(concept_of(x, a["long"].lstrip("-")), set())
            if where - {tuple(c["path"])}:
                x.hit("ARGS-CMD-02", f"{a['long']} is an operand on another command", c, a)


@rule("ARGS-CMD-03", "value_name", "position", "repeatable")
def cmd03(x: Ctx):
    groups: dict[str, dict] = {}
    for c in x.cmds:
        for a in operands(c):
            name = operand_name(a)
            spec = (name, a.get("position"), a.get("required"), a.get("repeatable"))
            first = groups.setdefault(concept_of(x, name), {}).setdefault(spec, (c, a))
            if len(groups[concept_of(x, name)]) == 2 and first == (c, a):
                x.hit(
                    "ARGS-CMD-03",
                    f"operand {name} differs in name, position, required or repeat",
                    c,
                    a,
                )
            if name.upper() in GENERIC_OPERANDS:
                x.hit("ARGS-CMD-03", f"operand name {name} is generic; name its role", c, a)
            if plural(name) != bool(a.get("repeatable")):
                x.hit("ARGS-CMD-03", f"operand {name} is plural only when repeatable", c, a)


@rule("ARGS-CMD-04", "required")
def cmd04(x: Ctx):
    for c in x.cmds:
        ops = operands(c)
        if any(a.get("required") for a in ops) or sum(bool(a.get("repeatable")) for a in ops) > 1:
            continue
        for a in c["args"]:
            if a.get("required") and a.get("long", "")[2:] in REQUIRED_FLAG_NAMES:
                x.hit(
                    "ARGS-CMD-04",
                    f"{a['long']} is required and the command has no subject operand",
                    c,
                    a,
                )


@rule("ARGS-CMD-05", "conflicts", "help")
def cmd05(x: Ctx):
    relation = re.compile(r"cannot be (?:used|combined) with|mutually exclusive", re.IGNORECASE)
    for c, a in x.args:
        if relation.search(a.get("help", "")) and not a.get("conflicts"):
            x.hit("ARGS-CMD-05", "help states a conflict the parser does not declare", c, a)


@rule("ARGS-CMD-06", registry=True)
def cmd06(x: Ctx):
    verbs = x.table("verbs")
    forbidden = {w: v for v, row in verbs.items() for w in row.get("forbidden", [])}
    skip = set(x.row.get("local_verbs", [])) | set(x.table("noun_leaves"))
    unlisted = []
    for c in x.leaves:
        name = c["path"][-1]
        if name in verbs or name in skip:
            continue
        if name in forbidden:
            x.hit("ARGS-CMD-06", f"{name} is a forbidden synonym of {forbidden[name]}", c)
        else:
            unlisted.append(name)
    if unlisted:
        msg = (
            f"{x.tool}: {len(unlisted)} leaves outside the verb registry: {', '.join(unlisted[:8])}"
        )
        x.report.note("info", msg, rule="ARGS-CMD-06", path=x.path)


def first_word(text: str) -> str:
    m = re.match(r"[A-Za-z]+", text.strip())
    return m.group(0).lower() if m else ""


@rule("ARGS-CMD-09", "summary", registry=True)
def cmd09(x: Ctx):
    verbs, nouns = x.table("verbs"), set(x.table("noun_leaves"))
    for c in x.leaves:
        name = c["path"][-1]
        if name not in verbs or name in nouns or not c.get("summary"):
            continue
        word = first_word(c["summary"])
        stems = {word, word.removesuffix("s"), word.removesuffix("es")}
        if not stems & ({name} | set(verbs[name].get("gloss", []))):
            x.hit("ARGS-CMD-09", f"summary opens with {word!r}; expected {name} or its gloss", c)


@rule("ARGS-CMD-10", registry=True)
def cmd10(x: Ctx):
    verbs, limits = x.table("verbs"), x.table("limits")
    for c in x.cmds:
        if not c["path"]:
            continue
        name = c["path"][-1]
        if c["commands"] and name in verbs:
            x.hit("ARGS-CMD-10", f"group {name} is named after a verb; name groups with nouns", c)
        if c["commands"] and name.endswith("s") and name not in x.table("plural_ok"):
            x.hit("ARGS-CMD-10", f"group {name} is plural; use the singular", c)
        if "depth" in limits and len(c["path"]) > limits["depth"]:
            x.hit("ARGS-CMD-10", f"path is {len(c['path'])} words deep; limit {limits['depth']}", c)


@rule("ARGS-CMD-11", registry=True)
def cmd11(x: Ctx):
    top, limit = x.root["commands"], x.table("limits").get("top_level")
    if limit and len(top) > limit:
        x.hit("ARGS-CMD-11", f"{len(top)} top-level commands; the limit is {limit}", x.root)
    if any(c["commands"] for c in top):
        local = set(x.row.get("local_verbs", []))
        for c in top:
            if (
                not c["commands"]
                and re.fullmatch(r"[a-z]+-[a-z]+", c["path"][-1])
                and c["path"][-1] not in local
            ):
                x.hit("ARGS-CMD-11", f"flat leaf {c['path'][-1]} beside command groups", c)


@rule("ARGS-CMD-12", "value_name", registry=True)
def cmd12(x: Ctx):
    verbs = x.table("verbs")
    for c in x.leaves:
        name = c["path"][-1]
        inverse = verbs.get(name, {}).get("inverse")
        if not inverse:
            continue
        twin = x.node.get((*c["path"][:-1], inverse))
        if twin is None:
            x.hit("ARGS-CMD-12", f"no sibling {inverse} for {name}", c)
            continue
        mine, theirs = ([operand_name(a) for a in operands(n)] for n in (c, twin))
        short, longer = min(mine, theirs, key=len), max(mine, theirs, key=len)
        if longer[: len(short)] != short:
            x.hit(
                "ARGS-CMD-12", f"operands of {name} and {inverse} are not a prefix of each other", c
            )


@rule("ARGS-CMD-13", "aliases", registry=True)
def cmd13(x: Ctx):
    allowed, by_name = x.table("aliases"), {}
    for c in x.cmds:
        if not c["path"]:
            continue
        names = [a["name"] for a in c.get("aliases", [])]
        if len(names) > 1:
            x.hit("ARGS-CMD-13", f"{len(names)} aliases; at most one", c)
        for a in c.get("aliases", []):
            if a["name"] not in allowed:
                x.hit("ARGS-CMD-13", f"alias {a['name']} is not in the registry", c)
            elif allowed[a["name"]] != c["path"][-1]:
                x.hit("ARGS-CMD-13", f"alias {a['name']} belongs to {allowed[a['name']]}", c)
            old = " ".join([*c["path"][:-1], a["name"]])
            if a.get("hidden") and old not in x.retired and a["name"] not in x.retired:
                x.hit("ARGS-CMD-13", f"hidden alias {a['name']} has no retirements row", c)
        if not c["commands"]:
            by_name.setdefault(c["path"][-1], []).append((c, set(names)))
    for name, group in by_name.items():
        union = set().union(*(s for _, s in group))
        for c, s in group:
            if s != union:
                x.hit("ARGS-CMD-13", f"leaf {name} lacks alias {min(union - s)} of its twin", c)


@rule("ARGS-CMD-16")
def cmd16(x: Ctx):
    by_name: dict[str, list] = {}
    for c in x.leaves:
        by_name.setdefault(c["path"][-1], []).append(c)
    for group in by_name.values():
        if len({tuple(c["path"][:-1]) for c in group}) < 2:
            continue
        seen: dict[str, tuple] = {}
        for c in group:
            for a in c["args"]:
                if not a.get("long"):
                    continue
                spec = json.dumps([a.get(f) for f in PAIR_FIELDS], default=str)
                if seen.setdefault(a["long"], (spec, c))[0] != spec:
                    msg = f"{a['long']} differs from the same flag on {' '.join(seen[a['long']][1]['path'])}"
                    x.hit("ARGS-CMD-16", msg, c, a)


@rule("ARGS-CMD-20", "conflicts")
def cmd20(x: Ctx):
    for c in x.cmds:
        by = {a["long"]: a for a in c["args"] if a.get("long")}
        if "--check" in by:
            for f in ("--fix", "--write"):
                if f in by and by["--check"]["id"] not in by[f].get("conflicts", []):
                    x.hit("ARGS-CMD-20", f"{f} does not conflict with --check", c, by[f])


# --- evolution -------------------------------------------------------------------------------


def old_names(c: dict, a: dict | None) -> set[str]:
    command = " ".join(c["path"])
    if a is None:
        return {command}
    spelled = [s for s in (a.get("long"), a.get("short")) if s]
    return set(spelled) | {f"{command} {s}".strip() for s in spelled}


def spellings(x: Ctx):
    """Yield (command, arg or None, node) for every command below the root and every arg."""
    for c in x.cmds:
        if c["path"]:
            yield c, None, c
        for a in c["args"]:
            yield c, a, a


@rule("ARGS-EVO-07", "hidden", "deprecated")
def evo07(x: Ctx):
    for c, a, node in spellings(x):
        if (node.get("hidden") or node.get("deprecated")) and not old_names(c, a) & x.retired:
            what = "hidden" if node.get("hidden") else "deprecated"
            x.hit("ARGS-EVO-07", f"{what} spelling has no retirements row", c, a)


@rule("ARGS-EVO-13", "deprecated", "hidden")
def evo13(x: Ctx):
    for c, a, node in spellings(x):
        if node.get("deprecated") and not node.get("hidden"):
            x.hit("ARGS-EVO-13", "deprecated spelling is still listed in help", c, a)


@rule("ARGS-EVO-15", "stability")
def evo15(x: Ctx):
    for c, a, node in spellings(x):
        text = node.get("help" if a else "summary", "")
        if node.get("stability") == "experimental" and not text.lower().startswith(
            "(experimental)"
        ):
            x.hit("ARGS-EVO-15", "experimental surface does not open with (experimental)", c, a)


@rule("JDOC-SHAPE-04", "output_mode")
def shape04(x: Ctx):
    for c in x.leaves or [x.root]:
        if "output_mode" not in c:
            x.hit("JDOC-SHAPE-04", "leaf command declares no output mode", c)


# --- flag, env and config seam ---------------------------------------------------------------


def env_pairs(x: Ctx) -> list[tuple]:
    """(env name, arg, command) for every env var linked to a flag."""
    out, seen = [], set()
    longs = {a["long"]: (c, a) for c, a in reversed(x.args) if a.get("long")}
    for c, a in x.args:
        if a.get("env"):
            out.append((a["env"], a, c))
            seen.add((a["env"], a.get("long")))
    for e in x.dump.get("env_vars", []):
        if e.get("flag") in longs and (e["name"], e["flag"]) not in seen:
            c, a = longs[e["flag"]]
            out.append((e["name"], a, c))
    return out


def expected_env(prefix: str, a: dict) -> str:
    stem = a.get("config_key") or a["long"][2:]
    return f"{prefix}_{re.sub(r'[-.]', '_', stem).upper()}"


@rule("SEAM-01", "env", registry=True)
def seam01(x: Ctx):
    prefix = x.row.get("env_prefix")
    if not prefix:
        raise Skip("registry")
    foreign, excused = (
        x.table("foreign_env"),
        {(r["tool"], r["env"]) for r in x.table("env_exception")},
    )
    pairs_ = env_pairs(x)
    linked = {name for name, _, _ in pairs_}
    for name, a, c in pairs_:
        want = expected_env(prefix, a) if a.get("long") else name
        if name != want and (x.tool, name) not in excused:
            x.hit("SEAM-01", f"{name} backs {label(a)}; expected {want}", c, a)
    known = linked | {e["name"] for e in x.dump.get("env_vars", [])}
    for name in sorted(known):
        if not name.startswith(prefix + "_") and not glob_match(name, foreign):
            x.hit("SEAM-01", f"{name} lacks the {prefix}_ prefix", x.root)
    flags = {expected_env(prefix, a): a for _, a in x.args if a.get("long")}
    for e in x.dump.get("env_vars", []):
        if e["name"] not in linked and e["name"] in flags and "flag" not in e:
            x.hit(
                "SEAM-01",
                f"{e['name']} is the derived name of {flags[e['name']]['long']} but is not linked",
                x.root,
            )
    for r in x.table("env_exception"):
        if r["tool"] == x.tool and r["env"] not in linked:
            x.hit("SEAM-01", f"env_exception {r['env']} matches no flag and env pair", x.root)


@rule("SEAM-02", "env", registry=True)
def seam02(x: Ctx):
    prefix = x.row.get("env_prefix")
    if not prefix:
        raise Skip("registry")
    per_flag: dict[str, list] = {}
    for name, a, c in env_pairs(x):
        if a.get("long") and name != expected_env(prefix, a):
            owner = next(
                (b for _, b in x.args if b.get("long") and expected_env(prefix, b) == name), None
            )
            if owner is not None and owner["long"] != a["long"]:
                x.hit("SEAM-02", f"{name} derives from {owner['long']} but backs {a['long']}", c, a)
        per_flag.setdefault(a.get("long", ""), []).append((name.replace("DEFAULT_", "", 1), a, c))
    for items in per_flag.values():
        names = [n for n, _, _ in items]
        if len(names) > len(set(names)):
            x.hit("SEAM-02", f"two env vars back {label(items[0][1])}", items[0][2], items[0][1])


@rule("SEAM-16", "help", "env")
def seam16(x: Ctx):
    prefix = x.row.get("env_prefix") or x.tool.upper()
    known = {e["name"] for e in x.dump.get("env_vars", [])} | {
        a["env"] for _, a in x.args if a.get("env")
    }
    has_key = not lacks(x, ("config_key",), False)
    for c, a in x.args:
        text = a.get("help", "")
        if a.get("env") and f"[env: {a['env']}" not in text:
            x.hit("SEAM-16", f"help lacks [env: {a['env']}]", c, a)
        if has_key and a.get("config_key") and f"[config: {a['config_key']}]" not in text:
            x.hit("SEAM-16", f"help lacks [config: {a['config_key']}]", c, a)
        for token in sorted(set(re.findall(rf"\b{re.escape(prefix)}_[A-Z0-9_]+\b", text))):
            if token not in known:
                x.hit("SEAM-16", f"help names {token}, which no flag or env_vars row backs", c, a)


@rule("SEAM-20", "global", "choices")
def seam20(x: Ctx):
    for c, a in x.args:
        at_root = not c["path"] and a.get("global")
        if a.get("long") == "--format" and not at_root:
            x.hit("SEAM-20", "--format is defined here; define it once at the root as global", c, a)
        if a.get("long") == "--json" and c["path"]:
            x.hit("SEAM-20", "per-command --json; use the global --format json", c, a)
        offers_json = "json" in [v.lower() for v in a.get("choices", [])]
        if offers_json and a.get("long") not in ("--format", "--progress", "--message-format"):
            x.hit("SEAM-20", f"{label(a)} offers json; only --format selects JSON", c, a)


@rule("SEAM-21", "choices")
def seam21(x: Ctx):
    found = [(c, a) for c, a in x.args if a.get("long") == "--format"]
    if not found:
        msg = f"{x.tool} has no --format"
        x.report.note("absent", msg, rule="SEAM-21", path=x.path)
        return
    c, a = found[0]
    if set(a.get("choices", [])) != {"plain", "json"}:
        x.hit(
            "SEAM-21", f"--format choices are {a.get('choices', [])}; expected plain and json", c, a
        )


@rule("SEAM-22", "choices", "value_type")
def seam22(x: Ctx):
    for c, a in x.args:
        if a.get("long") == "--output" or a.get("short") == "-o":
            if a.get("choices"):
                x.hit("SEAM-22", "output takes a destination path, not a format", c, a)
            elif a.get("value_type", "path") != "path":
                x.hit("SEAM-22", f"output has value type {a['value_type']}; expected path", c, a)
        if a.get("long") == "--json" and a.get("value_name"):
            x.hit("SEAM-22", "--json takes a value; make it a switch", c, a)


@rule("SEAM-24")
def seam24(x: Ctx):
    for c, a in x.args:
        if a.get("long") in QUERY_FLAGS:
            x.hit("SEAM-24", f"{a['long']} embeds a query language; offer a bounded --fields", c, a)


# --- family vocabulary -----------------------------------------------------------------------


@rule("FAM-VOC-03", registry=True)
def voc03(x: Ctx):
    banned = {w for row in x.table("flag") for w in row.get("forbid", [])}
    for c, a in x.args:
        for spelling in [a.get("long"), *[al["name"] for al in a.get("aliases", [])]]:
            if spelling in banned:
                x.hit("FAM-VOC-03", f"{spelling} is a registered forbidden synonym", c, a)


@rule("FAM-VOC-04b", registry=True)
def voc04b(x: Ctx):
    shorts = x.table("short")
    for c, a in x.args:
        if not a.get("short"):
            continue
        rows = [r for r in shorts if r["letter"] == a["short"][1:]]
        if any(r["policy"] == "reserved" for r in rows):
            x.hit("FAM-VOC-04b", f"{a['short']} is a reserved letter", c, a)
            continue
        ok = any(
            r.get("long") == a.get("long") and (r["policy"] != "local" or r["tool"] == x.tool)
            for r in rows
        )
        if not ok:
            x.hit(
                "FAM-VOC-04b",
                f"{a['short']} has no short row for {a.get('long', 'a short-only flag')}",
                c,
                a,
            )


@rule("FAM-VOC-05")
def voc05(x: Ctx):
    for c, a in x.args:
        if a.get("short") == "-v" and not (is_switch(a) and a.get("long") == "--verbose"):
            x.hit("FAM-VOC-05", "-v is not a switch with long --verbose", c, a)


@rule("FAM-VOC-06")
def voc06(x: Ctx):
    for c, a in x.args:
        if a.get("long") == "--force" and a.get("short"):
            x.hit("FAM-VOC-06", f"--force has the short {a['short']}; spell it out", c, a)


@rule("FAM-VOC-09", "help")
def voc09(x: Ctx):
    for c, a in x.args:
        text = a.get("help", "").lower()
        if a.get("long") == "--frozen" and not ("locked" in text and "offline" in text):
            x.hit("FAM-VOC-09", "--frozen help does not mention both locked and offline", c, a)


@rule("FAM-VOC-22")
def voc22(x: Ctx):
    for c, a in x.args:
        if a.get("long") in ("--cwd", "--chdir", "--working-dir"):
            x.hit("FAM-VOC-22", f"{a['long']} is not the family spelling; use --directory", c, a)
        if a.get("short") == "-C" and a.get("long") != "--directory":
            x.hit("FAM-VOC-22", "-C is bound to something other than --directory", c, a)


@rule("FAM-VOC-23")
def voc23(x: Ctx):
    for c in x.cmds:
        seen = x.visible(c)
        if "--yes" in seen and "--no-input" not in seen:
            x.hit("FAM-VOC-23", "--yes without --no-input", c, seen["--yes"])


@rule("FAM-VOC-24")
def voc24(x: Ctx):
    for c, a in x.args:
        if a.get("long") == "--limit" and a.get("value_type", "int") != "int":
            x.hit("FAM-VOC-24", f"--limit has value type {a['value_type']}; expected int", c, a)
        if a.get("long") == "--profile":
            x.hit("FAM-VOC-24", "--profile has no family meaning; record a decision", c, a)


@rule("FAM-VOC-26")
def voc26(x: Ctx):
    for c, a in x.args:
        if a.get("long") == "--dry-run" and a.get("value_name"):
            x.hit("FAM-VOC-26", "--dry-run takes a value; keep it a switch", c, a)


def groups(ctxs: list[Ctx]) -> dict[str, list[Ctx]]:
    """Family tools compare with each other; a foreign tool compares with itself."""
    out: dict[str, list[Ctx]] = {}
    for x in ctxs:
        out.setdefault("" if x.family else x.tool, []).append(x)
    return out


def occurrences(members: list[Ctx]) -> dict[str, list[tuple]]:
    out: dict[str, list[tuple]] = {}
    for x in members:
        for c, a in x.args:
            if a.get("long"):
                out.setdefault(a["long"], []).append((x, c, a))
    return out


def norm_type(kind: str) -> str:
    return "bool" if kind == "count" else kind


@cross("FAM-VOC-02")
def voc02(ctxs: list[Ctx], vocab: dict | None):
    registered = {r["name"]: r["type"] for r in vocab["flag"]} if vocab else {}
    for members in groups(ctxs).values():
        for lg, obs in occurrences(members).items():
            first_a = obs[0][2]
            kinds = {norm_type(a["value_type"]) for _, _, a in obs if a.get("value_type")}
            if len(kinds) > 1:
                x, c, a = next(
                    (
                        o
                        for o in obs
                        if o[2].get("value_type")
                        and norm_type(o[2]["value_type"])
                        != norm_type(first_a.get("value_type", ""))
                    ),
                    obs[-1],
                )
                x.hit("FAM-VOC-02", f"{lg} has value types {sorted(kinds)}", c, a)
            for x, c, a in obs[1:]:
                if is_switch(a) != is_switch(first_a):
                    x.hit(
                        "FAM-VOC-02", f"{lg} is a switch in one place and valued in another", c, a
                    )
                    break
            want, done = registered.get(lg), set()
            for x, c, a in obs:
                if not want or want == "reserved" or x.tool in done:
                    continue
                bad_kind = a.get("value_type") and norm_type(a["value_type"]) != norm_type(want)
                if is_switch(a) != (norm_type(want) == "bool") or bad_kind:
                    done.add(x.tool)
                    x.hit("FAM-VOC-02", f"{lg} differs from its registered type {want}", c, a)


def first_sentence(a: dict) -> str:
    text = re.sub(r"\[[^\]]*\]", "", a.get("help", "")).strip()
    sentence = re.split(r"\.\s|\n", text)[0].rstrip(".").lower()
    if a.get("value_name"):
        sentence = sentence.replace(a["value_name"].lower(), "")
    return " ".join(sentence.split())


@cross("FAM-VOC-07")
def voc07(ctxs: list[Ctx], vocab: dict | None):
    for members in groups(ctxs).values():
        occ = occurrences(members)
        for lg in ("--config", "--project"):
            firsts: dict[str, tuple] = {}
            for x, c, a in occ.get(lg, []):
                firsts.setdefault(x.tool, (x, c, a))
                if a.get("value_type", "path") != "path" and firsts[x.tool][2] is a:
                    x.hit(
                        "FAM-VOC-07", f"{lg} has value type {a['value_type']}; expected path", c, a
                    )
            texts = {t: first_sentence(a) for t, (_, _, a) in firsts.items()}
            if len(set(texts.values())) > 1:
                base = next(iter(texts.values()))
                for tool, (x, c, a) in firsts.items():
                    if texts[tool] != base:
                        x.hit(
                            "FAM-VOC-07", f"{lg} help differs across tools: {texts[tool]!r}", c, a
                        )


@cross("FAM-VOC-12")
def voc12(ctxs: list[Ctx], vocab: dict | None):
    for members in groups(ctxs).values():
        for lg, obs in occurrences(members).items():
            names, done = {}, set()
            for x, c, a in obs:
                vn = a.get("value_name")
                if not vn:
                    continue
                names.setdefault(vn, (x, c, a))
                if vn.upper() in GENERIC_VALUE_NAMES and (x.tool, vn) not in done:
                    done.add((x.tool, vn))
                    x.hit("FAM-VOC-12", f"value name {vn} is generic; name the concept", c, a)
            for x, c, a in list(names.values())[1:]:
                x.hit("FAM-VOC-12", f"{lg} has value names {sorted(names)}", c, a)
                break


# --- registry, exemptions and dump shape -----------------------------------------------------


@rule("FAM-GATE-01", registry=True)
def gate01(x: Ctx):
    if x.row.get("owned") and x.kind in ("help", "help_completion"):
        x.hit(
            "FAM-GATE-01",
            "owned tool dumped from a help walk; export it from the parser model",
            x.root,
        )


@rule("FAM-GATE-25")
def gate25(x: Ctx):
    lost = set(x.dump["extractor"]["lost_fields"])
    for c, a in [(c, None) for c in x.cmds] + x.args:
        node = a or c
        for key in node:
            if key in lost:
                x.hit("FAM-GATE-25", f"field {key} is listed as lost but present", c, a)
            elif key not in RETIRE_PROVENANCE_SKIP and key not in node.get("provenance", {}):
                x.hit("FAM-GATE-25", f"field {key} has no provenance entry", c, a)


@rule("FAM-GATE-31", "value_type")
def gate31(x: Ctx):
    if x.kind not in ("help", "help_completion"):
        return
    for c, a in x.args:
        if "value_type" in a and a.get("provenance", {}).get("value_type") != "registry":
            x.hit("FAM-GATE-31", "help-walk value_type is not from the registry", c, a)


def registry_rules(report: Report, vocab: dict | None, path: str):
    ids = ("FAM-VOC-01", "FAM-VOC-25", "JDOC-NAME-02", "JDOC-SHAPE-05")
    if vocab is None:
        for r in ids:
            report.missing(r, "registry")
        return
    flags, shorts = vocab["flag"], vocab["short"]
    for r in ids:
        report.checked(r)

    def bad(rule_id: str, message: str, pointer: str):
        sev = "must" if rule_id in MUST_RULES else "should"
        report.finding(path, rule_id, sev, message, pointer=pointer)

    for i, f in enumerate(flags):
        has = any(
            s["policy"] in ("bound", "bound-weak") and s.get("long") == f["name"] for s in shorts
        )
        if f.get("short") and not has:
            bad(
                "FAM-VOC-01",
                f"{f['name']} has short {f['short']} and no bound short row",
                f"/flag/{i}",
            )
    names = {f["name"] for f in flags}
    for i, s in enumerate(shorts):
        if s["policy"] not in ("bound", "bound-weak"):
            continue
        if s["long"] not in names:
            bad(
                "FAM-VOC-01",
                f"short {s['letter']} names {s['long']}, which has no flag row",
                f"/short/{i}",
            )
        if s["letter"] not in "hVvqj" and not str(s.get("why", "")).strip():
            bad(
                "FAM-VOC-25",
                f"short {s['letter']} is outside the core set and has no why",
                f"/short/{i}",
            )
    missing = [k for k in ("key_case", "enum_case", "discriminator") if k not in vocab["json"]]
    if missing:
        bad("JDOC-NAME-02", f"[json] does not declare {', '.join(missing)}", "/json")
    undeclared = [t["name"] for t in vocab["tool"] if "presence" not in t]
    if "policy" not in vocab["json"]["presence"] and (undeclared or not vocab["tool"]):
        bad("JDOC-SHAPE-05", "[json.presence].policy is not declared", "/json/presence")


def gate06(report: Report, exemptions: Exemptions):
    if not exemptions.path:
        report.missing("FAM-GATE-06", "exemptions")
        return
    report.checked("FAM-GATE-06")
    counts: dict[tuple, int] = {}
    for row in exemptions.rows:
        if row["table"] == "exemption":
            key = (row["rule"], row["tool"])
            counts[key] = counts.get(key, 0) + 1
    pinned = {(r["rule"], r["tool"]) for r in exemptions.rows if r["table"] == "pin"}
    for (rule_id, tool), n in sorted(counts.items()):
        if n > 3 and (rule_id, tool) not in pinned:
            msg = f"{n} exemptions for {rule_id}; record one [[pin]] instead"
            report.finding(
                exemptions.path, "FAM-GATE-06", "should", msg, tool=tool, pointer=rule_id
            )


# --- command line ----------------------------------------------------------------------------


def lint(args: argparse.Namespace) -> int:
    fmt = output_format(args)
    vocab = load_vocabulary(args.vocabulary)
    exemptions = Exemptions(args.exemptions, args.today)
    if not args.dumps and vocab is None:
        raise Usage("no DUMP and no --vocabulary: nothing to check")
    report = Report(DECIDES)
    ctxs = []
    for path in args.dumps:
        dump = load_surface(path)
        report.fidelity.append(fidelity_line(dump))
        ctxs.append(Ctx(report, path, dump, vocab))
    for rule_id, fields, registry, fn in RULES:
        if not ctxs:
            report.missing(rule_id, "surface")
        for x in ctxs:
            why = lacks(x, fields, registry)
            if why:
                report.missing(rule_id, why)
                continue
            try:
                fn(x)
            except Skip as err:
                report.missing(rule_id, str(err))
            else:
                report.checked(rule_id)
    for rule_id, fn in CROSS:
        if ctxs:
            fn(ctxs, vocab)
            report.checked(rule_id)
        else:
            report.missing(rule_id, "surface")
    for x in ctxs:
        for rule_id, n in sorted(x.shown.items()):
            if n > INFO_CAP:
                msg = f"{x.tool}: {n - INFO_CAP} more hits not shown"
                report.note("info", msg, path=x.path, rule=rule_id)
        if x.collapsed:
            msg = (
                f"{x.tool}: {x.collapsed} hits on root flags repeated in subcommand help collapsed"
            )
            report.note("info", msg, path=x.path, rule="FAM-GATE-25")
    registry_rules(report, vocab, display_path(args.vocabulary) if args.vocabulary else "")
    gate06(report, exemptions)
    exemptions.apply(report, {x.tool for x in ctxs})
    return report.emit(fmt, args.must_only)


def self_test() -> int:
    base = pathlib.Path(__file__).resolve().parent / "fixtures" / "surface_lint"
    cases = sorted(base.glob("*/case.toml")) if base.is_dir() else []
    if not cases:
        raise Usage("no fixture directory found beside the script", "invalid_input")
    env = {
        "NO_COLOR": "1",
        "PATH": os.environ.get("PATH", ""),
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
    }
    failed, names = 0, set()
    for case in cases:
        spec, folder = read_toml(case), case.parent
        names.add(folder.name)
        argv = [*spec["argv"], "--today", "2026-12-11"]
        if not spec.get("plain"):
            argv += ["--format", "json"]
        proc = subprocess.run(  # noqa: S603 - this interpreter running this script
            [sys.executable, "-I", str(pathlib.Path(__file__).resolve()), *argv],
            cwd=folder, env=env, stdin=subprocess.DEVNULL, capture_output=True, check=False,
        )  # fmt: skip
        out = proc.stdout.decode("utf-8", "replace")
        diffs = []
        if proc.returncode != spec["exit_code"]:
            diffs.append(f"exit {proc.returncode}, expected {spec['exit_code']}")
        elif spec["exit_code"] != 2 and spec.get("plain"):
            lines = out.splitlines()
            if not (lines[-2].startswith("ran: ") and lines[-1].startswith("did not run: ")):
                diffs.append("plain output does not end with ran and did not run")
            diffs += [f"missing {s!r}" for s in spec.get("stdout_contains", []) if s not in out]
        elif spec["exit_code"] != 2:
            doc = strict_loads(proc.stdout)
            notes = doc["notes"]
            got = {f["rule"] for f in doc["findings"]}
            ran = {n["rule"] for n in notes if n["type"] == "ran"}
            skipped = {n["rule"] for n in notes if n["type"] == "did_not_run"}
            diffs += [f"rules {sorted(got)}, expected {spec['rules']}"] * (
                got != set(spec["rules"])
            )
            diffs += [f"{r} not in ran" for r in spec.get("ran", []) if r not in ran]
            diffs += [
                f"{r} not in did not run" for r in spec.get("did_not_run", []) if r not in skipped
            ]
            diffs += [f"missing {s!r}" for s in spec.get("stdout_contains", []) if s not in out]
        if diffs:
            failed += 1
            print(f"FAIL {folder.name}: {'; '.join(diffs)}")
    uncovered = []
    for r in DECIDES:
        stem = r.lower()
        need = (
            (f"{stem}-info", f"{stem}-green")
            if r in INFO_RULES
            else (f"{stem}-red", f"{stem}-green")
        )
        if not all(n in names for n in need):
            uncovered.append(r)
    if uncovered:
        print(f"FAIL coverage: no red and green case for {', '.join(uncovered)}")
    covered = len(DECIDES) - len(uncovered)
    print(
        f"self-test: {len(cases) - failed} cases passed, {covered} of {len(DECIDES)} rules covered"
    )
    return EXIT_FINDINGS if failed or uncovered else EXIT_CLEAN


def main(argv: list[str]) -> int:
    parser = Parser(prog="surface_lint.py", description=__doc__.split("\n\n", 1)[0])
    add_common(parser)
    parser.add_argument("dumps", nargs="*", type=pathlib.Path, metavar="DUMP")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    return lint(args)


if __name__ == "__main__":
    sys.exit(run(main, sys.argv[1:], "surface_lint.py"))
