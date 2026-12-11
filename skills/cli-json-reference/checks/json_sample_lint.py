#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Lint emitted JSON documents and JSON Lines streams for bytes, values, presence and envelopes.

  json_sample_lint.py [--tool NAME] [--vocabulary PATH] [--exemptions PATH] [--today YYYY-MM-DD]
                      [--format plain|json] [--json] [--must-only] SAMPLE...
  json_sample_lint.py --cases PATH [--surface DUMP] [--timeout DURATION] [options] -- BIN [ARG...]
  json_sample_lint.py --self-test

A SAMPLE is a .json file (one document) or a .jsonl file (a stream). With --cases, the binary
after -- runs once per case of cases.toml and its stdout and exit code are linted.

Decides (V = vocabulary.toml needed, C = cases mode needed):
  JDOC-SHAPE-01 one object per document; JDOC-EVO-01 schema_version first
  JDOC-SHAPE-06 no null under omit (V); JDOC-SHAPE-08 items and warnings are arrays
  JDOC-SHAPE-12 empty case (C); JDOC-SHAPE-17 bytes; JDOC-SHAPE-18 sorted keys (V)
  JDOC-SHAPE-22 stream framing; JDOC-SHAPE-23 and 24 findings documents
  JDOC-SHAPE-25, 26, 27 error envelope; JDOC-SHAPE-29 exit versus document (C)
  JDOC-SHAPE-30 usage case (C, V); JDOC-NAME-12 timestamps; JDOC-NAME-15 _ms keys
  JDOC-NAME-17 safe integers; JDOC-NAME-20 non-finite; JDOC-NAME-21 floats (V)
  JDOC-NAME-22 digests; JDOC-NAME-25 portable paths (V); JDOC-NAME-27 duplicate keys, -0
  JDOC-NAME-31 one type per key path; JDOC-EVO-29 requires
  FAM-VOC-03 forbidden keys (V); FAM-VOC-15 digest-shaped values; FAM-VOC-16 kind values (V)
  FAM-GATE-08 four cases per JSON-emitting leaf (C, --surface)

Does not decide: key case and enum case (schema only, FAM-GATE-10), required versus optional,
enum membership, the meaning of null, cross-field rules, determinism across reruns
(JDOC-SHAPE-19), machine-local paths (JDOC-SHAPE-20), JDOC-SHAPE-06 under the null policy
(needs a schema), JDOC-SHAPE-17 on a pty (B probe), JDOC-SHAPE-22 on a killed stream.
Findings of the shipped halves: the schema_version value and position of a findings document
belong to JDOC-EVO-01 and JDOC-SHAPE-23, a missing retryable to JDOC-SHAPE-27, and a stream
line 1 without schema_version to JDOC-EVO-01. An array item takes the key of its array with one
trailing s removed for JDOC-NAME-22 and FAM-VOC-15.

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

import fnmatch  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402

DECIDES = (
    "FAM-GATE-08",
    "FAM-VOC-03",
    "FAM-VOC-15",
    "FAM-VOC-16",
    "JDOC-EVO-01",
    "JDOC-EVO-29",
    "JDOC-NAME-12",
    "JDOC-NAME-15",
    "JDOC-NAME-17",
    "JDOC-NAME-20",
    "JDOC-NAME-21",
    "JDOC-NAME-22",
    "JDOC-NAME-25",
    "JDOC-NAME-27",
    "JDOC-NAME-31",
    "JDOC-SHAPE-01",
    "JDOC-SHAPE-06",
    "JDOC-SHAPE-08",
    "JDOC-SHAPE-12",
    "JDOC-SHAPE-17",
    "JDOC-SHAPE-18",
    "JDOC-SHAPE-22",
    "JDOC-SHAPE-23",
    "JDOC-SHAPE-24",
    "JDOC-SHAPE-25",
    "JDOC-SHAPE-26",
    "JDOC-SHAPE-27",
    "JDOC-SHAPE-29",
    "JDOC-SHAPE-30",
)
SHOULD = frozenset(
    {
        "FAM-GATE-08",
        "FAM-VOC-15",
        "FAM-VOC-16",
        "JDOC-EVO-29",
        "JDOC-NAME-21",
        "JDOC-NAME-25",
        "JDOC-SHAPE-08",
        "JDOC-SHAPE-17",
        "JDOC-SHAPE-18",
        "JDOC-SHAPE-24",
        "JDOC-SHAPE-26",
        "JDOC-SHAPE-27",
        "JDOC-SHAPE-30",
    }
)
SNAKE_RE = re.compile(r"^[a-z][a-z0-9]*(_[a-z][a-z0-9]*)*$")
TS_START = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:")
TS_FULL = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{3}|\.\d{6}|\.\d{9})?Z$")
DIGEST_RE = re.compile(r"^(sha256:[0-9a-f]{64}|sha384:[0-9a-f]{96}|sha512:[0-9a-f]{128})$")
DIGEST_KEY = re.compile(r"(^|_)digest$")
ESCAPE_RE = re.compile(r"\\(u[0-9a-fA-F]{4}|.)")
CASE_TYPES = ("success", "empty", "not_found", "usage")
JSON_MODES = ("report", "report_then_fail", "stream")
CLASSIC_ENV = ("PATH", "SYSTEMROOT")

# Used only by --self-test fixtures that run a binary; the shared contract fixes this text.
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


def child_env(home: str) -> dict[str, str]:
    """The environment of every run: nothing but PATH, SYSTEMROOT and fixed terminal settings."""
    env = {k: os.environ[k] for k in CLASSIC_ENV if k in os.environ}
    env.update(HOME=home, USERPROFILE=home, NO_COLOR="1", TERM="dumb", PAGER="cat", COLUMNS="200")
    return env


def ptr_join(parent: str, key: object) -> str:
    return f"{parent}/{str(key).replace('~', '~0').replace('/', '~1')}"


def ptr_match(pattern: str, pointer: str) -> bool:
    """RFC 6901 pointer match in which a segment * matches any one segment."""
    want, got = pattern.split("/"), pointer.split("/")
    return len(want) == len(got) and all(w in ("*", g) for w, g in zip(want, got, strict=True))


def kind_of(node: object) -> str:
    if node is None:
        return "null"
    for kind, test in (
        ("boolean", lambda n: isinstance(n, bool)),
        ("object", lambda n: isinstance(n, dict)),
        ("array", lambda n: isinstance(n, list)),
        ("string", lambda n: isinstance(n, str)),
        ("integer", lambda n: isinstance(n, int)),
    ):
        if test(node):
            return kind
    return "fractional number"


def first_null(node: object, pointer: str = "") -> str | None:
    if node is None:
        return pointer or "/"
    items = (
        node.items()
        if isinstance(node, dict)
        else enumerate(node)
        if isinstance(node, list)
        else ()
    )
    for key, value in items:
        found = first_null(value, ptr_join(pointer, key))
        if found:
            return found
    return None


def parse_duration(text: str) -> float:
    match = re.fullmatch(r"(\d+)(ms|s|m)", text)
    if not match:
        raise Usage(f"--timeout {text!r}: expected <n>ms, <n>s or <n>m")
    return int(match[1]) * {"ms": 0.001, "s": 1, "m": 60}[match[2]]


class Lint:
    """The sample rules, one linter per run; findings go to the shared Report."""

    def __init__(self, report: Report, vocab: dict | None, tool: str | None) -> None:
        self.r = report
        self.vocab = vocab
        self.tool = tool
        row = family_tool(vocab, tool) if tool else {}
        self.foreign = row is None
        row = row or {}
        v = vocab or {}
        j = v.get("json", {})
        presence = j.get("presence", {})
        self.sorted = (row.get("key_order") or v.get("key_order") or "declaration") == "sorted"
        self.policy = row.get("presence") or presence.get("policy")
        self.opaque = presence.get("opaque_paths", [])
        self.digits = j.get("timestamp_digits")
        self.floats = j.get("float_paths", [])
        self.portable = j.get("portable_paths", [])
        self.maps = j.get("map_paths", [])
        self.mirrors = j.get("mirrors", [])
        self.forbidden = [re.compile(p) for t in v.get("term", []) for p in t.get("forbidden", [])]
        self.kinds = v.get("kind", {}).get("values", [])
        self.error_kinds = v.get("error_kinds", {})
        self.usage_class = v.get("exit", {}).get("usage", {}).get("class", [])
        self.report_then_fail = row.get("report_then_fail", [])
        self.types: dict[str, dict[str, tuple[str, str]]] = {}
        self.kind_exit: dict[str, dict[object, str]] = {}

    def declare(self, cases: bool, surface: bool) -> None:
        """Mark each rule as ran, or as did not run with the input it lacks."""
        blocked = {}
        if not self.vocab:
            for rule in ("JDOC-SHAPE-06", "JDOC-SHAPE-18", "JDOC-NAME-21"):
                blocked[rule] = "registry"
        if self.policy == "null":
            blocked["JDOC-SHAPE-06"] = "schema"
        elif not self.policy:
            blocked["JDOC-SHAPE-06"] = "registry"
        for rule, have in (
            ("JDOC-NAME-25", self.portable),
            ("FAM-VOC-03", self.forbidden),
            ("FAM-VOC-16", self.kinds),
        ):
            if not have:
                blocked[rule] = "registry"
        if cases:
            if not self.usage_class:
                blocked["JDOC-SHAPE-30"] = "registry"
            if not surface:
                blocked["FAM-GATE-08"] = "surface"
        else:
            for rule in ("JDOC-SHAPE-12", "JDOC-SHAPE-30", "FAM-GATE-08"):
                blocked[rule] = "cases"
            blocked["JDOC-SHAPE-29"] = "exit code"
        for rule in DECIDES:
            if rule in blocked:
                self.r.missing(rule, blocked[rule])
            else:
                self.r.checked(rule)

    def hit(  # noqa: PLR0913 - one keyword per optional record field
        self,
        path: str,
        rule: str,
        message: str,
        *,
        line: int | None = None,
        pointer: str | None = None,
        severity: str | None = None,
        command: str | None = None,
        tool: str | None = None,
    ) -> None:
        if rule not in self.r.ran:
            return  # the rule's input is missing (declare put it in did not run)
        if self.foreign:
            self.r.note("info", f"{self.tool} (foreign tool): {message}", rule=rule, path=path)
            return
        sev = severity or ("should" if rule in SHOULD else "must")
        self.r.finding(
            path,
            rule,
            sev,
            message,
            line=line,
            tool=tool or self.tool,
            command=command,
            pointer=pointer,
        )

    # ---- bytes ----------------------------------------------------------------------------

    def byte_checks(self, path: str, data: bytes, stream: bool) -> None:
        bad = "JDOC-SHAPE-17"
        if not data:
            return
        if data.startswith(b"\xef\xbb\xbf"):
            self.hit(path, bad, "byte order mark; write UTF-8 without BOM")
        if b"\r" in data:
            line = data[: data.index(b"\r")].count(b"\n") + 1
            self.hit(path, bad, "carriage return; end lines with \\n only", line=line)
        text = data.decode("utf-8", "replace")
        for m in ESCAPE_RE.finditer(text):
            if m[1][0] == "u" and int(m[1][1:], 16) >= 0x20:
                line = text.count("\n", 0, m.start()) + 1
                self.hit(
                    path,
                    bad,
                    f"escape \\{m[1]} of a printable character; write it literally",
                    line=line,
                )
                break
        if stream:
            return
        if not data.endswith(b"\n"):
            self.hit(path, bad, "no final newline; end the document with exactly one \\n")
        elif data.endswith(b"\n\n"):
            self.hit(path, bad, "more than one final newline; end with exactly one \\n")
        lines = data.split(b"\n")
        if len(data) <= 65536 and len(lines) > 2:
            second = lines[1]
            if not second.startswith(b"  ") or second.startswith(b"   "):
                self.hit(path, bad, "line 2 does not start with exactly two spaces", line=2)

    # ---- parse ----------------------------------------------------------------------------

    def parse(
        self, path: str, data: bytes, syntax_rule: str, line: int | None = None
    ) -> tuple[object, bool]:
        try:
            return strict_loads(data), True
        except StrictJSONError as err:
            if err.code == "bom":
                return self.parse(path, data[3:], syntax_rule, line)  # byte_checks reported it
            rule = {
                "duplicate_key": "JDOC-NAME-27",
                "non_finite": "JDOC-NAME-20",
                "encoding": "JDOC-SHAPE-17",
                "surrogate": "JDOC-SHAPE-17",
            }.get(err.code, syntax_rule)
            self.hit(path, rule, f"{err.code}: {err}", line=line)
            return None, False

    # ---- one document -----------------------------------------------------------------------

    def lint_document(
        self, path: str, data: bytes, *, exit_code: int | None = None, failing: bool = False
    ) -> object:
        """Lint one emitted document; return the parsed value, or None when it did not parse."""
        syntax_rule = "JDOC-SHAPE-29" if failing else "JDOC-SHAPE-01"
        self.byte_checks(path, data, stream=False)
        if not data.strip():
            self.hit(path, syntax_rule, "empty output; expected one JSON document")
            return None
        doc, ok = self.parse(path, data, syntax_rule)
        if not ok:
            return None
        if not isinstance(doc, dict):
            self.hit(path, "JDOC-SHAPE-01", f"root is {kind_of(doc)}; expected an object")
            return doc
        self.walk(path, doc, "", "", None, False, None)
        self.root_checks(path, doc, exit_code, check_version=True)
        return doc

    def walk(  # noqa: PLR0913, PLR0917 - the walk carries its position
        self,
        path: str,
        node: object,
        ptr: str,
        star: str,
        key: str | None,
        in_array: bool,
        line: int | None,
    ) -> None:
        def hit(rule: str, message: str, **kw: object) -> None:
            self.hit(path, rule, message, line=line, pointer=ptr, **kw)

        self.types.setdefault(star, {}).setdefault(kind_of(node), (path, ptr))
        if isinstance(node, dict):
            if self.sorted and list(node) != sorted(node):
                hit("JDOC-SHAPE-18", "keys are not in code-point order")
            in_map = any(ptr_match(p, ptr) for p in self.maps)
            for k, v in node.items():
                child = ptr_join(ptr, k)
                if not in_map and any(rx.search(k) for rx in self.forbidden):
                    self.hit(
                        path,
                        "FAM-VOC-03",
                        f"key {k!r} is a forbidden spelling",
                        line=line,
                        pointer=child,
                    )
                self.member_checks(path, k, v, child, line)
                self.walk(path, v, child, f"{star}/{k}", k, False, line)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                self.walk(path, v, f"{ptr}/{i}", f"{star}/*", key, True, line)
        elif isinstance(node, str):
            self.string_checks(path, node, ptr, key, in_array, line)
        elif node is None:
            if self.policy == "omit" and not any(ptr_match(p, ptr) for p in self.opaque):
                hit("JDOC-SHAPE-06", "null under the omit policy; omit the key")
        elif isinstance(node, JInt):
            if abs(node) > MAX_SAFE_INT:
                hit("JDOC-NAME-17", f"integer {node} exceeds 2^53-1; write it as a string")
            if node == 0 and node.token.startswith("-0"):
                hit("JDOC-NAME-27", "negative zero -0; write 0", severity="should")
        elif isinstance(node, JFloat):
            if self.vocab and not any(ptr_match(p, ptr) for p in self.floats):
                hit("JDOC-NAME-21", f"fractional number {node.token}; use an integer in a unit")
            if node == 0 and node.token.startswith("-0"):
                hit("JDOC-NAME-27", f"negative zero {node.token}; write 0", severity="should")

    def member_checks(self, path: str, k: str, v: object, ptr: str, line: int | None) -> None:
        def hit(rule: str, message: str) -> None:
            self.hit(path, rule, message, line=line, pointer=ptr)

        if k.endswith("_ms") and not (isinstance(v, JInt) and v >= 0):
            hit("JDOC-NAME-15", f"{k} is not a non-negative integer")
        if k in ("items", "warnings") and not isinstance(v, list):
            hit("JDOC-SHAPE-08", f"{k} is {kind_of(v)}; expected an array")
        if k == "requires" and isinstance(v, list):
            if not v:
                hit("JDOC-EVO-29", "requires is an empty array; omit the member")
            elif not all(isinstance(s, str) and SNAKE_RE.match(s) for s in v):
                hit("JDOC-EVO-29", "requires holds a value that is not lowercase snake case")
        if (
            k == "kind"
            and isinstance(v, str)
            and ptr != "/error/kind"
            and self.kinds
            and v not in self.kinds
        ):
            hit("FAM-VOC-16", f"kind {v!r} is not in [kind].values")

    def string_checks(  # noqa: PLR0913, PLR0917 - one value and its position
        self, path: str, v: str, ptr: str, key: str | None, in_array: bool, line: int | None
    ) -> None:
        def hit(rule: str, message: str) -> None:
            self.hit(path, rule, message, line=line, pointer=ptr)

        if TS_START.match(v):
            full = TS_FULL.match(v)
            if not full:
                hit("JDOC-NAME-12", f"timestamp {v!r} is not RFC 3339 UTC with T and Z")
            elif self.digits is not None and len(full[1] or ".") - 1 != self.digits:
                hit(
                    "JDOC-NAME-12",
                    f"timestamp {v!r} has {len(full[1] or '.') - 1} fraction digits, expected {self.digits}",
                )
        if key is not None:
            name = key.removesuffix("s") if in_array else key
            is_digest = bool(DIGEST_KEY.search(name))
            if is_digest and not DIGEST_RE.match(v):
                hit(
                    "JDOC-NAME-22",
                    f"{key} value is not sha256:, sha384: or sha512: plus lowercase hex",
                )
            elif not is_digest and DIGEST_RE.match(v):
                hit(
                    "FAM-VOC-15",
                    f"a digest value sits under {key!r}; name the key digest or *_digest",
                )
        if any(ptr_match(p, ptr) for p in self.portable) and (
            v.startswith("/") or re.match(r"^[A-Za-z]:", v) or "\\" in v or ".." in v.split("/")
        ):
            hit("JDOC-NAME-25", f"path {v!r} is not portable; use a relative path with /")

    # ---- document roots -----------------------------------------------------------------------

    def root_checks(
        self,
        path: str,
        doc: dict,
        exit_code: int | None,
        *,
        check_version: bool,
        line: int | None = None,
    ) -> None:
        def hit(rule: str, message: str, ptr: str = "", **kw: object) -> None:
            self.hit(path, rule, message, line=line, pointer=ptr, **kw)

        version = doc.get("schema_version")
        if check_version:
            if not (isinstance(version, JInt) and version >= 1):
                hit("JDOC-EVO-01", "schema_version is missing or not an integer of 1 or more")
            elif not self.sorted and "findings" not in doc and next(iter(doc)) != "schema_version":
                hit("JDOC-EVO-01", "schema_version is not the first key", severity="should")
        if "findings" in doc:
            self.findings_doc(path, doc, line)
        if "error" in doc:
            self.error_doc(path, doc, exit_code, line)

    def findings_doc(self, path: str, doc: dict, line: int | None) -> None:
        def hit(message: str, ptr: str) -> None:
            self.hit(path, "JDOC-SHAPE-23", message, line=line, pointer=ptr)

        if next(iter(doc)) != "schema_version":
            hit("schema_version is not the first key", "")
        findings = doc["findings"]
        if not isinstance(findings, list):
            hit("findings is not an array", "/findings")
            return
        for i, f in enumerate(findings):
            at = f"/findings/{i}"
            if not isinstance(f, dict):
                hit("finding is not an object", at)
                continue
            for name in ("path", "rule", "severity", "message"):
                if not isinstance(f.get(name), str):
                    hit(f"finding lacks string {name}", at)
            if f.get("severity") not in (None, "must", "should") and isinstance(
                f.get("severity"), str
            ):
                hit(f"severity {f['severity']!r} is not must or should", at)
            for name in ("line", "column"):
                if name in f and not (isinstance(f[name], JInt) and f[name] >= 1):
                    hit(f"{name} is not an integer of 1 or more", at)
            for name in ("page", "file", "where", "location"):
                if name in f:
                    hit(f"finding key {name!r}; use path", at)
            fpath = f.get("path")
            if isinstance(fpath, str) and ("\\" in fpath or fpath.startswith("./")):
                hit(f"path {fpath!r} has a backslash or a leading ./", at)
            msg = f.get("message")
            if isinstance(msg, str) and ("\n" in msg or "\x1b" in msg):
                hit("message has a newline or an escape character", at)
        skipped = doc.get("skipped", [])
        for i, s in enumerate(skipped if isinstance(skipped, list) else []):
            if not (
                isinstance(s, dict)
                and isinstance(s.get("path"), str)
                and isinstance(s.get("reason"), str)
            ):
                hit("skipped item lacks string path or reason", f"/skipped/{i}")
        keys = []
        for f in findings:
            if not isinstance(f, dict) or not all(
                isinstance(f.get(n), str) for n in ("path", "rule", "message")
            ):
                return
            line_no = f.get("line", 0)
            keys.append(
                (f["path"], line_no if isinstance(line_no, int) else 0, f["rule"], f["message"])
            )
        if keys != sorted(keys):
            self.hit(
                path,
                "JDOC-SHAPE-24",
                "findings are not sorted by (path, line, rule, message)",
                line=line,
                pointer="/findings",
            )

    def error_doc(self, path: str, doc: dict, exit_code: int | None, line: int | None) -> None:
        def hit(rule: str, message: str, ptr: str = "/error") -> None:
            self.hit(path, rule, message, line=line, pointer=ptr)

        if not isinstance(doc.get("command"), str):
            hit("JDOC-SHAPE-25", "document lacks string command", "")
        code = doc.get("exit_code")
        if not isinstance(code, JInt):
            hit("JDOC-SHAPE-25", "document lacks integer exit_code", "")
        elif exit_code is not None and code != exit_code:
            hit("JDOC-SHAPE-25", f"exit_code {code} differs from process exit {exit_code}", "")
        err = doc["error"]
        if not isinstance(err, dict):
            hit("JDOC-SHAPE-25", "error is not an object")
            return
        for name in ("kind", "message"):
            if not isinstance(err.get(name), str):
                hit("JDOC-SHAPE-25", f"error lacks string {name}")
        if not isinstance(err.get("context"), dict):
            hit("JDOC-SHAPE-25", "error lacks object context")
        if "retryable" not in err:
            hit("JDOC-SHAPE-27", "error lacks retryable")
        elif not isinstance(err["retryable"], bool):
            hit("JDOC-SHAPE-25", "error.retryable is not a boolean")
        for name in ("exit", "code"):
            if name in err:
                hit("JDOC-SHAPE-25", f"error has {name!r}; the exit code lives in exit_code")
        null_at = first_null(doc)
        if null_at:
            hit("JDOC-SHAPE-25", "null in an error document; omit the member", null_at)
        kind = err.get("kind")
        if isinstance(kind, str):
            if not SNAKE_RE.match(kind):
                hit("JDOC-SHAPE-26", f"error.kind {kind!r} is not snake case", "/error/kind")
            elif self.error_kinds and kind not in self.error_kinds:
                hit("JDOC-SHAPE-26", f"error.kind {kind!r} is not in [error_kinds]", "/error/kind")
            if exit_code is not None:
                group = "usage" if exit_code in self.usage_class else exit_code
                seen = self.kind_exit.setdefault(kind, {})
                seen.setdefault(group, path)
        detail = err.get("detail")
        if isinstance(detail, str) and not SNAKE_RE.match(detail):
            hit("JDOC-SHAPE-26", f"error.detail {detail!r} is not snake case", "/error/detail")

    # ---- streams ------------------------------------------------------------------------------

    def lint_stream(self, path: str, data: bytes) -> None:
        rule = "JDOC-SHAPE-22"
        self.byte_checks(path, data, stream=True)
        if not data.strip():
            self.hit(path, "JDOC-SHAPE-01", "empty output; expected a JSON Lines stream")
            return
        if not data.endswith(b"\n"):
            self.hit(path, rule, "no final newline")
        raw = data.split(b"\n")
        if raw[-1] == b"":
            raw.pop()
        records: list[tuple[int, dict]] = []
        for number, row in enumerate(raw, 1):
            if not row.strip():
                self.hit(path, rule, "blank line", line=number)
                continue
            rec, ok = self.parse(path, row, rule, number)
            if not ok:
                continue
            if not isinstance(rec, dict):
                self.hit(path, rule, f"record is {kind_of(rec)}; expected an object", line=number)
                continue
            kind = rec.get("type")
            if not isinstance(kind, str):
                self.hit(path, rule, "record lacks string type", line=number)
                kind = ""
            self.walk(path, rec, "", f"{kind}:", None, False, number)
            if number == 1:
                self.root_checks(path, rec, None, check_version=True, line=1)
            records.append((number, rec))
        if not records or records[0][0] != 1 or records[0][1].get("type") != "start":
            self.hit(path, rule, "line 1 is not a record with type start", line=1)
        ends = [(n, r) for n, r in records if r.get("type") == "end"]
        if len(ends) != 1:
            self.hit(path, rule, f"{len(ends)} end records; expected exactly one")
        elif ends[0][0] != records[-1][0]:
            self.hit(path, rule, "end record is not the last line", line=ends[0][0])
        elif not isinstance(ends[0][1].get("ok"), bool):
            self.hit(path, rule, "end record lacks boolean ok", line=ends[0][0])

    # ---- run level ------------------------------------------------------------------------------

    def finish(self) -> None:
        for star, kinds in sorted(self.types.items()):
            if len(kinds) > 1:
                path, ptr = list(kinds.values())[1]
                self.hit(
                    path,
                    "JDOC-NAME-31",
                    f"key path {star or '/'} has types {', '.join(kinds)}",
                    pointer=ptr,
                )
        for kind, groups in sorted(self.kind_exit.items()):
            if len(groups) > 1:
                path = list(groups.values())[1]
                self.hit(
                    path,
                    "JDOC-SHAPE-26",
                    f"error.kind {kind!r} maps to exit codes {', '.join(map(str, groups))}",
                )


def load_cases(path: pathlib.Path) -> dict:
    raw = read_toml(path)
    where = display_path(path)
    _check_table(where, raw, {"schema_version", "case"}, {"tool", "timeout"})
    if raw["schema_version"] != 1:
        raise Usage(f"{where}: schema_version must be 1", "invalid_input")
    for i, case in enumerate(raw["case"]):
        _check_table(f"{where}: case[{i}]", case, {"command", "type", "argv"}, {"cwd", "timeout"})
        if case["type"] not in CASE_TYPES:
            raise Usage(
                f"{where}: case[{i}].type {case['type']!r} is not one of {CASE_TYPES}",
                "invalid_input",
            )
    return raw


def run_case(
    binary: list[str], case: dict, base: pathlib.Path, timeout: float
) -> tuple[bytes, int]:
    with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as empty:
        cwd = base / case["cwd"] if "cwd" in case else pathlib.Path(empty)
        try:
            done = subprocess.run(  # noqa: S603 - argv is a list, never a shell string
                [*binary, *case["argv"]],
                cwd=cwd,
                env=child_env(home),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as err:
            raise Usage(f"case {case['command']} {case['type']}: {err}", "invalid_input") from None
    return done.stdout, done.returncode


def surface_nodes(dump: dict) -> list[dict]:
    nodes, stack = [], [dump["root"]]
    while stack:
        node = stack.pop()
        nodes.append(node)
        stack.extend(node.get("commands", []))
    return nodes


def lint_cases(
    lint: Lint,
    cases_path: pathlib.Path,
    binary: list[str],
    default_timeout: float,
    dump_path: pathlib.Path | None,
) -> None:
    spec = load_cases(cases_path)
    base = cases_path.parent
    timeout = parse_duration(spec["timeout"]) if "timeout" in spec else default_timeout
    seen: dict[str, set[str]] = {}
    for case in spec["case"]:
        out, code = run_case(
            binary, case, base, parse_duration(case["timeout"]) if "timeout" in case else timeout
        )
        label = f"{display_path(cases_path)}::{case['command']}::{case['type']}"
        seen.setdefault(case["command"], set()).add(case["type"])
        doc = lint.lint_document(label, out, exit_code=code, failing=code != 0)
        root = doc if isinstance(doc, dict) else None
        if (
            code != 0
            and root is not None
            and "error" not in root
            and case["command"] not in lint.report_then_fail
        ):
            lint.hit(label, "JDOC-SHAPE-29", f"exit {code} without an error document")
        if code == 0 and root is not None and "error" in root:
            lint.hit(label, "JDOC-SHAPE-29", "exit 0 with an error document")
        if case["type"] == "empty" and not (
            code == 0 and root is not None and root.get("items") == []
        ):
            lint.hit(
                label,
                "JDOC-SHAPE-12",
                f"empty case: expected exit 0 and items == [], got exit {code}",
            )
        if case["type"] == "usage":
            error = root.get("error") if root else None
            if code not in lint.usage_class:
                lint.hit(
                    label,
                    "JDOC-SHAPE-30",
                    f"usage case exits {code}; expected one of {lint.usage_class}",
                )
            elif not (isinstance(error, dict) and error.get("kind") == "usage_error"):
                lint.hit(
                    label, "JDOC-SHAPE-30", "usage case document has no error.kind usage_error"
                )
    if dump_path is None:
        return
    dump = load_surface(dump_path)
    nodes = surface_nodes(dump)
    known = {" ".join(n["path"]) for n in nodes}
    has_mode = "output_mode" in dump["extractor"]["recovered_fields"] or any(
        "output_mode" in n for n in nodes
    )
    for node in nodes:
        name = " ".join(node["path"])
        if node.get("commands") or (has_mode and node.get("output_mode") not in JSON_MODES):
            continue
        lacking = [t for t in CASE_TYPES if t not in seen.get(name, set())]
        if lacking:
            lint.hit(
                display_path(dump_path),
                "FAM-GATE-08",
                f"no {', '.join(lacking)} case",
                command=name,
                tool=dump["tool"],
            )
    for name in sorted(set(seen) - known):
        lint.hit(
            display_path(cases_path),
            "FAM-GATE-08",
            f"case names command {name!r}, which the dump does not have",
            command=name,
            tool=dump["tool"],
        )


def split_binary(argv: list[str]) -> tuple[list[str], list[str]]:
    """Split argv at the first --; the rest is the binary and its arguments."""
    return (argv[: argv.index("--")], argv[argv.index("--") + 1 :]) if "--" in argv else (argv, [])


def main(argv: list[str]) -> int:
    argv, binary = split_binary(argv)
    parser = Parser(prog="json_sample_lint.py", description=__doc__.split("\n\n", 1)[0])
    add_common(parser)
    parser.add_argument("--tool", metavar="NAME", help="the emitting tool, for registry lookups")
    parser.add_argument(
        "--cases", type=pathlib.Path, metavar="PATH", help="cases.toml; the binary follows --"
    )
    parser.add_argument(
        "--surface", type=pathlib.Path, metavar="DUMP", help="surface.json for FAM-GATE-08"
    )
    parser.add_argument(
        "--timeout", default="10s", metavar="DURATION", help="per case, <n>ms, <n>s or <n>m"
    )
    parser.add_argument("samples", nargs="*", type=pathlib.Path, metavar="SAMPLE")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    fmt = output_format(args)
    timeout = parse_duration(args.timeout)
    if not args.samples and not args.cases:
        raise Usage("no input: pass SAMPLE files or --cases PATH with a binary after --")
    if args.cases and not binary:
        raise Usage("--cases needs the binary after --")
    vocab = load_vocabulary(args.vocabulary)
    exemptions = Exemptions(args.exemptions, args.today)
    report = Report(DECIDES)
    tool = args.tool
    if args.cases and not tool:
        tool = load_cases(args.cases).get("tool")
    lint = Lint(report, vocab, tool)
    lint.declare(bool(args.cases), bool(args.cases and args.surface))
    report.fidelity.append(
        fidelity_line(None, "cases" if args.cases else "json", len(args.samples))
    )
    for sample in args.samples:
        shown = display_path(sample)
        try:
            data = sample.read_bytes()
        except OSError as err:
            raise Usage(f"{shown}: cannot read: {err.strerror}", "invalid_input") from None
        spec = next(
            (
                m["spec"]
                for m in lint.mirrors
                if fnmatch.fnmatch(shown, m["match"]) or fnmatch.fnmatch(sample.name, m["match"])
            ),
            None,
        )
        if spec:
            report.skip(shown, f"borrowed: {spec}")
        elif sample.suffix == ".jsonl":
            lint.lint_stream(shown, data)
        else:
            lint.lint_document(shown, data)
    if args.cases:
        lint_cases(lint, args.cases, binary, timeout, args.surface)
    lint.finish()
    exemptions.apply(report, {tool or ""})
    return report.emit(fmt, args.must_only)


def self_test() -> int:
    root = pathlib.Path(__file__).resolve().parent / "fixtures" / "json_sample_lint"
    cases = sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    if not cases:
        raise Usage(f"no fixtures under {display_path(root)}", "invalid_input")
    failures, red, green = [], set(), set()
    with tempfile.TemporaryDirectory() as home:
        env = child_env(home)
        for case in cases:
            spec = read_toml(case / "case.toml")
            stub = [sys.executable, "-I", "-c", STUB_CLI, str(case)]
            argv = [a for item in spec["argv"] for a in (stub if item == "{stub}" else [item])]
            lead = [] if spec.get("plain") else ["--format", "json"]
            done = subprocess.run(  # noqa: S603 - this script under the running interpreter
                [
                    sys.executable,
                    "-I",
                    str(pathlib.Path(__file__).resolve()),
                    *lead,
                    "--today",
                    "2026-12-11",
                    *argv,
                ],
                cwd=case,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                check=False,
            )
            out = done.stdout.decode("utf-8", "replace")
            diffs = (
                []
                if done.returncode == spec["exit_code"]
                else [f"exit {done.returncode}, want {spec['exit_code']}"]
            )
            if spec.get("plain"):
                lines = out.splitlines()
                diffs += [f"missing {s!r}" for s in spec.get("stdout_contains", []) if s not in out]
                if (
                    len(lines) < 2
                    or not lines[-2].startswith("ran: ")
                    or not lines[-1].startswith("did not run: ")
                ):
                    diffs.append("plain output does not end with ran: and did not run:")
            elif done.returncode != EXIT_USAGE:
                notes = strict_loads(done.stdout)
                found = {f["rule"] for f in notes["findings"]}
                names = {
                    t: {n["rule"] for n in notes["notes"] if n["type"] == t}
                    for t in ("ran", "did_not_run")
                }
                if found != set(spec["rules"]):
                    diffs.append(f"rules {sorted(found)}, want {sorted(spec['rules'])}")
                diffs += [f"{r} not in ran" for r in spec.get("ran", []) if r not in names["ran"]]
                diffs += [
                    f"{r} not in did not run"
                    for r in spec.get("did_not_run", [])
                    if r not in names["did_not_run"]
                ]
            if diffs:
                failures.append(f"FAIL {case.name}: {'; '.join(diffs)}")
            if case.name.endswith("-red"):
                red.add(case.name[:-4].upper())
            elif case.name.endswith("-green"):
                green.add(case.name[:-6].upper())
    uncovered = [r for r in DECIDES if r not in red or r not in green]
    failures += [f"FAIL coverage: {r} lacks a red or green case" for r in uncovered]
    write_stdout("".join(f"{line}\n" for line in failures))
    passed = len(cases) - sum(1 for line in failures if not line.startswith("FAIL coverage"))
    write_stdout(
        f"self-test: {passed} cases passed, {len(DECIDES) - len(uncovered)} of {len(DECIDES)} rules covered\n"
    )
    return EXIT_FINDINGS if failures else EXIT_CLEAN


if __name__ == "__main__":
    sys.exit(run(main, sys.argv[1:], "json_sample_lint.py"))
