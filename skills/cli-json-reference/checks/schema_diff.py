#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Diff each JSON Schema against a committed baseline, per direction, and red every unacknowledged change.

schema_diff.py --contract PATH --baseline DIR [--ledger PATH] [--format plain|json] [--must-only]
schema_diff.py --self-test

Reads the current manifest (contract.toml), the release baseline directory (its own contract.toml,
each schema at the same relative path, KNOWN-MISSES.md) and the optional ledger. The manifest
direction picks the column: output checks L(new) subset of L(old), input the reverse, both takes
the worse. Pairing and normalising come first (refs, required-added, wrapped arms, arms by
identity). Change codes: B01-B12, IN-01..IN-07, U01-U07 (undecidable causes), C01, D01. A SAFE
change is counted and never reported; UNDECIDABLE stays red until a ledger row acknowledges it.

Decides: JDOC-EVO-05 (bump marker and unacknowledged changes), 07, 08 (removal), 09, 16, 29 (diff);
JDOC-SHAPE-11, 26 (diff), 31; JSCH-03; FAM-GATE-02 (undecidable stays red), 14 (direction change),
15, 16, 17 (schema), 21 (schema); the self-test covers FAM-GATE-22, 32, 33, 34.

Does not decide: whether a meaning changed at an unchanged type (JDOC-EVO-06), whether a reader
fills a default, cross-field rules, the output column of a changed default (annotation), remote or
cross-file $ref targets (U05), and SEAM-27. --exemptions is accepted for flag parity and unused:
the ledger is the only waiver here.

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

import subprocess  # noqa: E402 - the self-test runs each fixture in a child process
from collections import Counter  # noqa: E402

DECIDES = (
    "FAM-GATE-02",
    "FAM-GATE-14",
    "FAM-GATE-15",
    "FAM-GATE-16",
    "FAM-GATE-17",
    "FAM-GATE-21",
    "JDOC-EVO-05",
    "JDOC-EVO-07",
    "JDOC-EVO-08",
    "JDOC-EVO-09",
    "JDOC-EVO-16",
    "JDOC-EVO-29",
    "JDOC-SHAPE-11",
    "JDOC-SHAPE-26",
    "JDOC-SHAPE-31",
    "JSCH-03",
)
MUST_RULES = frozenset({"FAM-GATE-02", "FAM-GATE-14", "FAM-GATE-16", "JDOC-EVO-05", "JDOC-EVO-16"})
MUST_RULES |= {"JSCH-03"}
CODES = (
    *(f"B{n:02d}" for n in range(1, 13)),
    *(f"IN-{n:02d}" for n in range(1, 8)),
    *(f"U{n:02d}" for n in range(1, 8)),
    "C01",
    "D01",
)
UNDECIDABLE_RULE = {"U01": "FAM-GATE-15", "C01": "FAM-GATE-14", "D01": "FAM-GATE-17"}
ALLOWED = frozenset(
    "type properties required additionalProperties unevaluatedProperties items prefixItems "  # noqa: SIM905
    "enum const oneOf anyOf allOf not $ref $defs minimum maximum exclusiveMinimum "
    "exclusiveMaximum minLength maxLength minItems maxItems pattern format uniqueItems "
    "propertyNames default deprecated description title examples $schema $id $comment".split()
)
SINGLE = ("additionalProperties", "unevaluatedProperties", "items", "not", "propertyNames")
SINGLE += ("if", "then", "else", "contains", "additionalItems", "unevaluatedItems")
MAPS = ("properties", "patternProperties", "$defs", "definitions", "dependentSchemas")
LISTS = ("oneOf", "anyOf", "allOf", "prefixItems")
BOUNDS = {
    "minimum": True,
    "exclusiveMinimum": True,
    "minLength": True,
    "minItems": True,
    "maximum": False,
    "exclusiveMaximum": False,
    "maxLength": False,
    "maxItems": False,
}
RANK = {"SAFE": 0, "UNDECIDABLE": 1, "BREAKING": 2}
DIRECTIONS = ("output", "input", "both")
CLASSES = {
    "input-strict",
    "input-fleet",
    "lock",
    "output",
    "wire",
    "public-wire",
    "extensible",
    "llm-portable",
}
ROLES = {"report", "error", "stream", "findings", "config", "provenance", "bundle", "other"}
CONTRACT_KEYS = (
    {"path", "document", "tool", "direction", "class"},
    {
        "role",
        "reader",
        "published",
        "source_format",
        "borrowed",
        "dialect",
        "description_percent",
        "closed_by_bump",
        "null_paths",
    },
)
MARKER_PTR = "/properties/schema_version/const"


def esc(name: str) -> str:
    return name.replace("~", "~0").replace("/", "~1")


def unesc(name: str) -> str:
    return name.replace("~1", "/").replace("~0", "~")


def dumps(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def load_contract(path: pathlib.Path) -> dict[str, dict]:
    """contract.toml entries keyed by document; a shape error is exit 2."""
    raw = read_toml(path)
    where = display_path(path)
    unknown = sorted(raw.keys() - {"schema_version", "ignore", "schema"})
    if unknown:
        raise Usage(f"{where}: unknown key {', '.join(unknown)}", "invalid_input")
    entries: dict[str, dict] = {}
    for index, row in enumerate(raw.get("schema", [])):
        _check_table(f"{where}: schema[{index}]", row, *CONTRACT_KEYS)
        if row["direction"] not in DIRECTIONS or row["class"] not in CLASSES:
            raise Usage(f"{where}: schema[{index}]: bad direction or class", "invalid_input")
        if row.get("role", "other") not in ROLES or row["document"] in entries:
            raise Usage(f"{where}: schema[{index}]: bad role or repeated document", "invalid_input")
        entries[row["document"]] = dict(row, file=path.parent / row["path"])
    return entries


def resolve(doc: object, node: object, ptr: str) -> tuple[object, str]:
    """Follow local $ref hops (siblings merge over the target); an unresolvable $ref stays."""
    for _ in range(20):
        if not (isinstance(node, dict) and str(node.get("$ref", "")).startswith("#")):
            break
        target = node["$ref"][1:]
        cur = doc
        try:
            for part in [unesc(p) for p in target.split("/")[1:]]:
                cur = cur[int(part)] if isinstance(cur, list) else cur[part]
        except (KeyError, IndexError, ValueError, TypeError):
            break
        rest = {k: v for k, v in node.items() if k != "$ref"}
        node = {**cur, **rest} if rest and isinstance(cur, dict) else cur
        ptr = target
    return node, ptr


def flat(doc: object, node: object, depth: int = 0) -> object:
    """The node with local refs expanded, for equality tests only."""
    if isinstance(node, dict):
        if "$ref" in node and depth < 6:
            target, _ = resolve(doc, node, "")
            if not (isinstance(target, dict) and "$ref" in target):
                return flat(doc, target, depth + 1)
        return {k: flat(doc, v, depth) for k, v in node.items()}
    if isinstance(node, list):
        return [flat(doc, v, depth) for v in node]
    return node


def schema_keys(node: object, ptr: str, side: str) -> set[tuple[str, str, str]]:
    """Every (side, pointer, keyword) at a schema position under node, refs not followed."""
    out: set[tuple[str, str, str]] = set()
    if not isinstance(node, dict):
        return out
    out |= {(side, ptr, kw) for kw in node}
    for kw in SINGLE:
        out |= schema_keys(node.get(kw), f"{ptr}/{kw}", side)
    for kw in MAPS:
        for name, child in (node.get(kw) if isinstance(node.get(kw), dict) else {}).items():
            out |= schema_keys(child, f"{ptr}/{kw}/{esc(name)}", side)
    for kw in LISTS:
        for i, child in enumerate(node.get(kw) if isinstance(node.get(kw), list) else []):
            out |= schema_keys(child, f"{ptr}/{kw}/{i}", side)
    return out


def type_set(node: dict) -> set[str] | None:
    t = node.get("type")
    if t is None:
        return None
    return {t} if isinstance(t, str) else set(t)


def widen_numbers(types: set[str] | None) -> set[str] | None:
    return None if types is None else types | ({"integer"} if "number" in types else set())


def json_type(value: object) -> str:
    for name in ("boolean", "null", "string", "array", "object", "integer", "number"):
        if JSON_TYPES[name](value):
            return name
    return "object"


def value_set(node: dict) -> set[str] | None:
    if isinstance(node.get("enum"), list):
        return {dumps(v) for v in node["enum"]}
    return {dumps(node["const"])} if "const" in node else None


def disjoint(a: dict, b: dict) -> bool:
    """True when no instance can match both nodes (distinct values or disjoint type sets)."""
    va, vb = value_set(a), value_set(b)
    if va is not None and vb is not None:
        return not va & vb
    ta = {json_type(v) for v in a["enum"]} if "enum" in a else type_set(a)
    tb = {json_type(v) for v in b["enum"]} if "enum" in b else type_set(b)
    if va is not None and "const" in a:
        ta = {json_type(a["const"])}
    if vb is not None and "const" in b:
        tb = {json_type(b["const"])}
    if ta is None or tb is None:
        return False
    return not (widen_numbers(ta) & widen_numbers(tb))


def closed(node: dict) -> bool:
    return node.get("additionalProperties") is False or node.get("unevaluatedProperties") is False


def opaque(node: dict) -> bool:
    plain = not any(k in node for k in ("properties", "$ref", "oneOf", "anyOf", "allOf"))
    return node.get("type") == "object" and plain


def marker(schema: object) -> int | None:
    prop = schema.get("properties", {}).get("schema_version") if isinstance(schema, dict) else None
    if not isinstance(prop, dict):
        return None
    value = prop.get("const")
    if value is None and isinstance(prop.get("enum"), list) and len(prop["enum"]) == 1:
        value = prop["enum"][0]
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def under(lp: tuple, names: tuple[str, ...]) -> bool:
    """lp passes through an error object (a name holding 'error') and then one of names."""
    for i, part in enumerate(lp):
        if part in names and i > 0 and "error" in lp[i - 1].lower():
            return True
    return False


class Differ:
    """Walks one baseline schema against one current schema and collects changes."""

    def __init__(self, old: object, new: object, entry: dict, open_enums: list[str]) -> None:
        self.old, self.new, self.entry = old, new, entry
        self.open_enums = open_enums
        self.changes: list[dict] = []
        self.read: set[tuple[str, str, str]] = set()
        self.memo: set[tuple[str, str]] = set()

    def raw(self) -> set[tuple[str, str, str]]:
        return schema_keys(self.old, "", "o") | schema_keys(self.new, "", "n")

    def chg(self, ptr: str, lp: tuple, msg: str, out=None, inp=None, **ctx) -> None:
        self.changes.append({"ptr": ptr, "lp": lp, "msg": msg, "cand": (out, inp), **ctx})

    def touch(self, node: dict, ptr: str, side: str) -> None:
        self.read |= {(side, ptr, kw) for kw in node}

    def mark(self, node: object, ptr: str, side: str) -> None:
        self.read |= schema_keys(node, ptr, side)

    def is_open(self, node: dict, ptr: str) -> bool:
        flagged = any(k.startswith("x-") and k.endswith("enum") and node[k] is True for k in node)
        return flagged or any(self.glob(p, ptr) for p in self.open_enums)

    @staticmethod
    def glob(pattern: str, ptr: str) -> bool:
        a, b = pattern.split("/"), ptr.split("/")
        return len(a) == len(b) and all(x in ("*", y) for x, y in zip(a, b, strict=True))

    # ---- walking ----
    def walk(self, o: object, n: object, po: str, pn: str, lp: tuple) -> None:
        o = {} if o is True else o
        n = {} if n is True else n
        if not isinstance(o, dict) or not isinstance(n, dict):
            if o != n:
                self.chg(
                    po, lp, "boolean schema changed", ("U05", "UNDECIDABLE"), ("U05", "UNDECIDABLE")
                )
            return
        if o == n:  # identical subtrees: refs inside are compared at their $defs entry
            self.mark(o, po, "o")
            self.mark(n, pn, "n")
            return
        self.touch(o, po, "o")
        self.touch(n, pn, "n")
        ro, rn = o.get("$ref"), n.get("$ref")
        if (ro is not None or rn is not None) and ro != rn:
            to, tpo = resolve(self.old, o, po)
            tn, tpn = resolve(self.new, n, pn)
            if (isinstance(to, dict) and "$ref" in to) or (isinstance(tn, dict) and "$ref" in tn):
                self.chg(po, lp, "unresolvable $ref changed", *[("U05", "UNDECIDABLE")] * 2)
            elif (tpo, tpn) not in self.memo:
                self.memo.add((tpo, tpn))
                self.walk(to, tn, tpo, tpn, lp)
            return
        if self.wrapped(o, n, po, pn, lp):
            return
        self.node(o, n, po, pn, lp)

    def wrapped(self, o: dict, n: dict, po: str, pn: str, lp: tuple) -> bool:
        """FAM-GATE-32 (c): one side wraps the other as an arm; diff only the other arms."""
        for kw in ("oneOf", "anyOf"):
            for wrapper, plain, pw, pp, wdoc, pdoc, new_side in (
                (n, o, pn, po, self.new, self.old, True),
                (o, n, po, pn, self.old, self.new, False),
            ):
                arms = wrapper.get(kw)
                if not isinstance(arms, list) or any(k in plain for k in ("oneOf", "anyOf")):
                    continue
                want = dumps(flat(pdoc, plain))
                hit = [i for i, a in enumerate(arms) if dumps(flat(wdoc, a)) == want]
                if not hit:
                    continue
                self.mark(plain, pp, "n" if not new_side else "o")
                self.mark(wrapper, pw, "n" if new_side else "o")
                for i, arm in enumerate(arms):
                    if i != hit[0]:
                        if new_side:
                            self.arm_added(kw, arm, [plain], (wrapper, pw), (f"{pw}/{kw}/{i}", lp))
                        else:
                            self.arm_removed(kw, arm, f"{pw}/{kw}/{i}", lp)
                return True
        return False

    def node(self, o: dict, n: dict, po: str, pn: str, lp: tuple) -> None:
        for kw in sorted(o.keys() | n.keys()):
            if kw not in ALLOWED and not kw.startswith("x-") and o.get(kw) != n.get(kw):
                where = po if kw in o else pn
                self.chg(
                    f"{where}/{esc(kw)}",
                    lp,
                    f"keyword {kw} is outside the allowlist",
                    *[("U01", "UNDECIDABLE")] * 2,
                )
                self.mark(o.get(kw), f"{po}/{kw}", "o")
                self.mark(n.get(kw), f"{pn}/{kw}", "n")
        for kw in ("description", "title"):
            if o.get(kw) != n.get(kw):
                where = po if kw in o else pn
                self.chg(f"{where}/{kw}", lp, f"{kw} changed", doc=True)
        for kw, code in (("$schema", "U07"), ("pattern", "U02"), ("format", "U03")):
            if o.get(kw) != n.get(kw) and not (kw == "pattern" and (kw not in o or kw not in n)):
                where = po if kw in o else pn
                self.chg(f"{where}/{kw}", lp, f"{kw} changed", *[(code, "UNDECIDABLE")] * 2)
        if "pattern" in o != ("pattern" in n):
            added = "pattern" in n
            self.chg(
                f"{pn if added else po}/pattern",
                lp,
                f"pattern {'added' if added else 'removed'}",
                ("B06", "SAFE" if added else "BREAKING"),
                ("IN-05", "BREAKING" if added else "SAFE"),
            )
        self.types(o, n, po, pn, lp)
        skip_props = self.opaque_flip(o, n, po, pn, lp)
        if not skip_props:
            self.properties(o, n, po, pn, lp)
        else:
            for side, node, ptr in (("o", o, po), ("n", n, pn)):
                for name, child in (node.get("properties") or {}).items():
                    self.mark(child, f"{ptr}/properties/{esc(name)}", side)
        for kw in ("additionalProperties", "unevaluatedProperties"):
            self.addl(kw, o, n, po, pn, lp)
        if lp != ("schema_version",):
            self.values(o, n, po, pn, lp)
        self.bounds(o, n, po, pn, lp)
        self.flag("uniqueItems", o, n, po, pn, lp)
        self.default(o, n, po, pn, lp)
        for kw in ("items", "propertyNames"):
            self.child(kw, o, n, po, pn, lp)
        self.not_(o, n, po, pn, lp)
        self.prefix(o, n, po, pn, lp)
        for kw in ("oneOf", "anyOf"):
            self.arms(kw, o, n, po, pn, lp)
        self.allof(o, n, po, pn, lp)
        self.defs(o, n, po, pn, lp)

    # ---- keyword handlers ----
    def types(self, o: dict, n: dict, po: str, pn: str, lp: tuple) -> None:
        a, b = type_set(o), type_set(n)
        if a == b:
            return
        ea, eb = widen_numbers(a), widen_numbers(b)
        if ea == eb:
            return
        widened = (eb is None) or (ea is not None and ea < eb)
        narrowed = (ea is None) or (eb is not None and eb < ea)
        null_only = a is not None and b is not None and (a ^ b) == {"null"}
        out = "BREAKING" if not narrowed else "SAFE"
        inp = "BREAKING" if not widened else "SAFE"
        codes = ("B11", "B11") if null_only else ("B04", "IN-03")
        word = "widened" if widened else "narrowed" if narrowed else "changed incompatibly"
        self.chg(
            f"{po}/type" if "type" in o else f"{pn}/type",
            lp,
            f"type {word}",
            (codes[0], out),
            (codes[1], inp),
        )

    def opaque_flip(self, o: dict, n: dict, po: str, pn: str, lp: tuple) -> bool:
        to_struct = opaque(o) and "properties" in n and type_set(n) in (None, {"object"})
        to_opaque = opaque(n) and "properties" in o and type_set(o) in (None, {"object"})
        if not (to_struct or to_opaque):
            return False
        inp = "BREAKING" if to_struct and closed(n) else "SAFE"
        word = "became structured" if to_struct else "became opaque"
        self.chg(po, lp, f"opaque leaf {word}", ("B07", "BREAKING"), ("IN-05", inp))
        return True

    def properties(self, o: dict, n: dict, po: str, pn: str, lp: tuple) -> None:
        a = o.get("properties") if isinstance(o.get("properties"), dict) else {}
        b = n.get("properties") if isinstance(n.get("properties"), dict) else {}
        req_o, req_n = set(o.get("required", [])), set(n.get("required", []))
        strict = self.entry.get("reader") == "strict"
        for name in [*a, *(k for k in b if k not in a)]:
            qo, qn = f"{po}/properties/{esc(name)}", f"{pn}/properties/{esc(name)}"
            sub = (*lp, name)
            if name in a and name in b:
                self.walk(a[name], b[name], qo, qn, sub)
                if (name in req_o) != (name in req_n):
                    self.required_flip(name, name in req_n, b[name], qo, sub)
            elif name in a:
                self.mark(a[name], qo, "o")
                dep = isinstance(a[name], dict) and a[name].get("deprecated") is True
                sc = "BREAKING" if closed(n) or strict else "SAFE"
                self.chg(
                    qo,
                    sub,
                    f"property {name} removed",
                    ("B02", "BREAKING"),
                    ("IN-02", sc),
                    deprecated=dep,
                )
            else:
                self.mark(b[name], qn, "n")
                self.prop_added(name, name in req_n, b[name], closed(o), (qn, sub))

    def prop_added(
        self, name: str, required: bool, node: object, old_closed: bool, at: tuple
    ) -> None:
        ptr, lp = at
        has_default = isinstance(node, dict) and "default" in node
        if name == "requires":
            self.chg(ptr, lp, "requires property added", *[("B12", "BREAKING")] * 2)
            return
        out = "BREAKING" if old_closed else "SAFE"
        if required:
            inp = ("IN-01", "SAFE" if has_default else "BREAKING")
            word = "required property"
        else:
            strict = self.entry.get("reader") == "strict"
            inp = ("IN-07", "SAFE" if old_closed or strict else "UNDECIDABLE")
            word = "optional property"
        self.chg(
            ptr,
            lp,
            f"{word} {name} added to a {'closed' if old_closed else 'open'} node",
            ("B10", out),
            inp,
        )

    def required_flip(self, name: str, now: bool, node: object, ptr: str, lp: tuple) -> None:
        if now:
            has_default = isinstance(node, dict) and "default" in node
            self.chg(
                ptr,
                lp,
                f"{name} became required",
                ("B03", "SAFE"),
                ("IN-01", "SAFE" if has_default else "BREAKING"),
            )
        else:
            self.chg(ptr, lp, f"{name} became optional", ("B03", "BREAKING"), ("IN-01", "SAFE"))

    def addl(self, kw: str, o: dict, n: dict, po: str, pn: str, lp: tuple) -> None:  # noqa: PLR0913, PLR0917
        a, b = o.get(kw, True), n.get(kw, True)
        beside = any(k in x for x in (o, n) for k in ("allOf", "$ref"))
        if isinstance(a, dict) and isinstance(b, dict):
            self.walk(a, b, f"{po}/{kw}", f"{pn}/{kw}", lp)
            return
        self.mark(a, f"{po}/{kw}", "o")
        self.mark(b, f"{pn}/{kw}", "n")
        if a == b:
            return
        if kw == "unevaluatedProperties" and beside:
            self.chg(
                f"{po}/{kw}",
                lp,
                f"{kw} changed beside allOf or $ref",
                *[("U06", "UNDECIDABLE")] * 2,
            )
        elif isinstance(a, dict) or isinstance(b, dict):
            self.chg(
                f"{po}/{kw}",
                lp,
                f"{kw} changed between boolean and schema",
                *[("U04", "UNDECIDABLE")] * 2,
            )
        else:
            self.chg(
                f"{po}/{kw}",
                lp,
                f"{kw} {'closed' if b is False else 'opened'}",
                ("B06", "SAFE" if b is False else "BREAKING"),
                ("IN-05", "BREAKING" if b is False else "SAFE"),
            )

    def values(self, o: dict, n: dict, po: str, pn: str, lp: tuple) -> None:
        a, b = value_set(o), value_set(n)
        if a == b:
            return
        kw = "enum" if "enum" in o or "enum" in n else "const"
        where = f"{po}/{kw}" if (kw in o) else f"{pn}/{kw}"
        if a is None or b is None:
            added = a is None
            self.chg(
                where,
                lp,
                f"{kw} {'added' if added else 'removed'}",
                ("B05" if added else "B06", "SAFE" if added else "BREAKING"),
                ("IN-04", "BREAKING" if added else "SAFE"),
            )
            return
        gone, new = sorted(a - b), sorted(b - a)
        norm = lambda s: re.sub(r"[-_ ]", "", s.lower())  # noqa: E731
        renamed = [(g, w) for g in gone for w in new if norm(g) == norm(w)]
        gone = [g for g in gone if g not in {r[0] for r in renamed}]
        new = [w for w in new if w not in {r[1] for r in renamed}]
        if renamed:
            self.chg(
                where,
                lp,
                f"{kw} entry renamed: {renamed[0][0]} to {renamed[0][1]}",
                ("B08", "BREAKING"),
                ("IN-04", "BREAKING"),
            )
        if gone:
            self.chg(
                where,
                lp,
                f"{kw} value removed: {', '.join(gone)}",
                ("B05", "BREAKING"),
                ("IN-04", "BREAKING"),
            )
        if new:
            inp = "BREAKING" if kw == "const" else "SAFE"
            out = "SAFE" if self.is_open(o, po) else "BREAKING"
            self.chg(where, lp, f"{kw} value added: {', '.join(new)}", ("B09", out), ("IN-04", inp))

    def bounds(self, o: dict, n: dict, po: str, pn: str, lp: tuple) -> None:
        for kw, low in BOUNDS.items():
            a, b = o.get(kw), n.get(kw)
            if a == b:
                continue
            nums = all(
                isinstance(x, int | float) and not isinstance(x, bool)
                for x in (a, b)
                if x is not None
            )
            if not nums:
                self.chg(f"{po}/{kw}", lp, f"{kw} is not a number", *[("U01", "UNDECIDABLE")] * 2)
                continue
            tighter = a is None or (b is not None and (b > a if low else b < a))
            where = f"{pn}/{kw}" if a is None else f"{po}/{kw}"
            self.chg(
                where,
                lp,
                f"{kw} {'tightened' if tighter else 'loosened'}",
                ("B06", "SAFE" if tighter else "BREAKING"),
                ("IN-05", "BREAKING" if tighter else "SAFE"),
            )

    def flag(self, kw: str, o: dict, n: dict, po: str, pn: str, lp: tuple) -> None:  # noqa: PLR0913, PLR0917
        a, b = o.get(kw) is True, n.get(kw) is True
        if a != b:
            self.chg(
                f"{po}/{kw}",
                lp,
                f"{kw} turned {'on' if b else 'off'}",
                ("B06", "SAFE" if b else "BREAKING"),
                ("IN-05", "BREAKING" if b else "SAFE"),
            )

    def default(self, o: dict, n: dict, po: str, pn: str, lp: tuple) -> None:
        if o.get("default", "<none>") != n.get("default", "<none>") or ("default" in o) != (
            "default" in n
        ):
            where = po if "default" in o else pn
            self.chg(
                f"{where}/default",
                lp,
                "default added, changed or removed",
                None,
                ("IN-06", "BREAKING"),
            )

    def child(self, kw: str, o: dict, n: dict, po: str, pn: str, lp: tuple) -> None:  # noqa: PLR0913, PLR0917
        a, b = o.get(kw), n.get(kw)
        if isinstance(a, dict) and isinstance(b, dict):
            self.walk(a, b, f"{po}/{kw}", f"{pn}/{kw}", lp)
        elif isinstance(a, dict) or isinstance(b, dict):
            added = a is None
            self.mark(a, f"{po}/{kw}", "o")
            self.mark(b, f"{pn}/{kw}", "n")
            self.chg(
                f"{pn if added else po}/{kw}",
                lp,
                f"{kw} {'added' if added else 'removed'}",
                ("B06", "SAFE" if added else "BREAKING"),
                ("IN-05", "BREAKING" if added else "SAFE"),
            )

    def not_(self, o: dict, n: dict, po: str, pn: str, lp: tuple) -> None:
        a, b = o.get("not"), n.get("not")
        if a is None and b is None:
            return
        sa = value_set(a) if isinstance(a, dict) else None
        sb = value_set(b) if isinstance(b, dict) else None
        self.mark(a, f"{po}/not", "o")
        self.mark(b, f"{pn}/not", "n")
        if dumps(a) == dumps(b):
            return
        if (a is None or sa is not None) and (b is None or sb is not None):
            grew = (sb or set()) > (sa or set())
            shrank = (sb or set()) < (sa or set())
            if grew or shrank:
                self.chg(
                    f"{po}/not",
                    lp,
                    f"blocked set {'grew' if grew else 'shrank'}",
                    ("B06", "SAFE" if grew else "BREAKING"),
                    ("IN-05", "BREAKING" if grew else "SAFE"),
                )
                return
        self.chg(
            f"{po}/not", lp, "not over a non-finite or replaced set", *[("U01", "UNDECIDABLE")] * 2
        )

    def prefix(self, o: dict, n: dict, po: str, pn: str, lp: tuple) -> None:
        a, b = o.get("prefixItems"), n.get("prefixItems")
        if a is None and b is None:
            return
        a, b = a or [], b or []
        for i in range(min(len(a), len(b))):
            self.walk(a[i], b[i], f"{po}/prefixItems/{i}", f"{pn}/prefixItems/{i}", lp)
        if len(a) != len(b):
            for i, x in enumerate(a[len(b) :], len(b)):
                self.mark(x, f"{po}/prefixItems/{i}", "o")
            for i, x in enumerate(b[len(a) :], len(a)):
                self.mark(x, f"{pn}/prefixItems/{i}", "n")
            self.chg(f"{po}/prefixItems", lp, "tuple arity changed", *[("U05", "UNDECIDABLE")] * 2)

    def arm_key(self, doc: object, arm: object) -> tuple | None:
        node, _ = (
            resolve(doc, arm, "") if isinstance(arm, dict) and "$ref" not in arm else (arm, "")
        )
        if not isinstance(arm, dict):
            return None
        if "$ref" in arm:
            return ("ref", arm["$ref"])
        if "const" in arm:
            return ("const", dumps(arm["const"]))
        if "enum" in arm:
            return ("enum", dumps(sorted(dumps(v) for v in arm["enum"])))
        types = type_set(node)
        if types is None:
            return None
        return ("tp", tuple(sorted(types)), tuple(sorted(arm.get("properties", {}))))

    def arms(self, kw: str, o: dict, n: dict, po: str, pn: str, lp: tuple) -> None:  # noqa: PLR0913, PLR0917
        a, b = o.get(kw), n.get(kw)
        if not isinstance(a, list) and not isinstance(b, list):
            return
        a, b = a or [], b or []
        if dumps(a) == dumps(b):
            for i, x in enumerate(a):
                self.mark(x, f"{po}/{kw}/{i}", "o")
                self.mark(x, f"{pn}/{kw}/{i}", "n")
            return
        ka = [self.arm_key(self.old, x) for x in a]
        kb = [self.arm_key(self.new, x) for x in b]
        if None in ka + kb or len(set(ka)) != len(ka) or len(set(kb)) != len(kb):
            for i, x in enumerate(a):
                self.mark(x, f"{po}/{kw}/{i}", "o")
            for i, x in enumerate(b):
                self.mark(x, f"{pn}/{kw}/{i}", "n")
            self.chg(f"{po}/{kw}", lp, f"{kw} arms cannot be paired", *[("U05", "UNDECIDABLE")] * 2)
            return
        for i, key in enumerate(ka):
            if key in kb:
                j = kb.index(key)
                self.walk(a[i], b[j], f"{po}/{kw}/{i}", f"{pn}/{kw}/{j}", lp)
            else:
                self.mark(a[i], f"{po}/{kw}/{i}", "o")
                self.arm_removed(kw, a[i], f"{po}/{kw}/{i}", lp)
        for j, key in enumerate(kb):
            if key not in ka:
                self.mark(b[j], f"{pn}/{kw}/{j}", "n")
                self.arm_added(kw, b[j], a, (o, po), (f"{pn}/{kw}/{j}", lp))

    def arm_removed(self, kw: str, arm: object, ptr: str, lp: tuple) -> None:
        self.chg(ptr, lp, f"{kw} arm removed", ("B05", "BREAKING"), ("IN-04", "BREAKING"))

    def arm_added(self, kw: str, arm: object, old_arms: list, holder: tuple, at: tuple) -> None:
        (holder, hptr), (ptr, lp) = holder, at
        out = "SAFE" if self.is_open(holder, hptr) else "BREAKING"
        inp = ("IN-04", "SAFE")
        if kw == "oneOf":
            new_node, _ = resolve(self.new, arm, "")
            olds = [resolve(self.old, x, "")[0] for x in old_arms]
            if not all(
                isinstance(x, dict) and isinstance(new_node, dict) and disjoint(new_node, x)
                for x in olds
            ):
                inp = ("U05", "UNDECIDABLE")
        self.chg(ptr, lp, f"{kw} arm added", ("B09", out), inp)

    def allof(self, o: dict, n: dict, po: str, pn: str, lp: tuple) -> None:
        a, b = o.get("allOf") or [], n.get("allOf") or []
        if not a and not b:
            return
        if len(a) == len(b):
            for i in range(len(a)):
                self.walk(a[i], b[i], f"{po}/allOf/{i}", f"{pn}/allOf/{i}", lp)
            return
        sa, sb = {dumps(x) for x in a}, {dumps(x) for x in b}
        for i, x in enumerate(a):
            self.mark(x, f"{po}/allOf/{i}", "o")
            if dumps(x) not in sb:
                self.chg(
                    f"{po}/allOf/{i}",
                    lp,
                    "allOf member removed",
                    ("B06", "BREAKING"),
                    ("IN-05", "SAFE"),
                )
        for i, x in enumerate(b):
            self.mark(x, f"{pn}/allOf/{i}", "n")
            if dumps(x) not in sa:
                self.chg(
                    f"{pn}/allOf/{i}",
                    lp,
                    "allOf member added",
                    ("B06", "SAFE"),
                    ("IN-05", "BREAKING"),
                )

    def defs(self, o: dict, n: dict, po: str, pn: str, lp: tuple) -> None:
        for kw in ("$defs", "definitions"):
            a = o.get(kw) if isinstance(o.get(kw), dict) else {}
            b = n.get(kw) if isinstance(n.get(kw), dict) else {}
            for name in [*a, *(k for k in b if k not in a)]:
                qo, qn = f"{po}/{kw}/{esc(name)}", f"{pn}/{kw}/{esc(name)}"
                if name in a and name in b:
                    self.walk(a[name], b[name], qo, qn, (kw, name))
                else:
                    self.mark(a.get(name), qo, "o")
                    self.mark(b.get(name), qn, "n")


def finish(differ: Differ, entry: dict, path: str, enabled: bool) -> tuple[list[dict], dict]:
    """Choose each change's column verdict, name its rule, and count the verdicts."""
    direction = entry["direction"]
    cols = ("output", "input") if direction == "both" else (direction,)
    counts = {c: Counter() for c in cols}
    out: list[dict] = []
    role = entry.get("role", "other")
    for ch in differ.changes:
        base = {
            "document": entry["document"],
            "pointer": ch["ptr"],
            "subjects": [entry["document"]],
            "path": path,
        }
        if ch.get("doc"):
            out.append(
                dict(
                    base,
                    code="D01",
                    rule="FAM-GATE-17",
                    severity="should",
                    verdict="DOC",
                    message=ch["msg"],
                )
            )
            continue
        cands = [(c, ch["cand"][("output", "input").index(c)]) for c in cols]
        cands = [(c, x) for c, x in cands if x]
        if not cands:
            continue
        for c, (_, verdict) in cands:
            counts[c][verdict] += 1
        _, (code, verdict) = max(cands, key=lambda x: RANK[x[1][1]])
        rule = rule_for(code, ch["lp"], ch.get("deprecated", False), role)
        out.append(
            dict(
                base,
                code=code,
                rule=rule,
                severity="must" if rule in MUST_RULES else "should",
                verdict="INFO" if verdict == "SAFE" else verdict,
                message=ch["msg"],
            )
        )
    return out, counts


def rule_for(code: str, lp: tuple, deprecated: bool, role: str) -> str:
    if code in UNDECIDABLE_RULE:
        return UNDECIDABLE_RULE[code]
    if code.startswith("U"):
        return "FAM-GATE-02"
    if code == "B02" and role == "error" and under(lp[:-1], ("context",)):
        return "JDOC-SHAPE-31"
    table = {
        "B03": "JDOC-SHAPE-11",
        "B11": "JDOC-SHAPE-11",
        "B09": "JDOC-EVO-16",
        "B10": "JDOC-EVO-07",
        "B12": "JDOC-EVO-29",
    }
    if code in table:
        return table[code]
    if code == "B02" and not deprecated:
        return "JDOC-EVO-08"
    if code == "B05" and under(lp, ("kind", "detail")):
        return "JDOC-SHAPE-26"
    return "JDOC-EVO-05"


def compare(contract: pathlib.Path, baseline: pathlib.Path, open_enums: list[str]):
    """Yield (entry, baseline entry or None, differ or None) for every current document."""
    current = load_contract(contract)
    if not baseline.is_dir():
        raise Usage(f"{display_path(baseline)}: baseline directory not found", "invalid_input")
    before = load_contract(baseline / "contract.toml")
    results = []
    for doc, entry in current.items():
        new = read_json(entry["file"])
        prior = before.get(doc)
        if prior is None:
            results.append((entry, None, None, new))
            continue
        old = read_json(baseline / prior["path"])
        differ = Differ(old, new, entry, open_enums)
        differ.walk(old, new, "", "", ())
        results.append((entry, prior, differ, old))
    return current, before, results


def main(argv: list[str]) -> int:
    parser = Parser(prog="schema_diff.py", description=__doc__.split("\n\n", 1)[0])
    add_common(parser)
    parser.add_argument("--contract", type=pathlib.Path, metavar="PATH", help="contract.toml")
    parser.add_argument(
        "--baseline", type=pathlib.Path, metavar="DIR", help="release baseline directory"
    )
    parser.add_argument("--ledger", type=pathlib.Path, metavar="PATH", help="ledger.toml")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    fmt = output_format(args)
    if args.contract is None or args.baseline is None:
        raise Usage("--contract and --baseline are required")
    vocabulary = load_vocabulary(args.vocabulary)
    open_enums = vocabulary["json"].get("enums_open", []) if vocabulary else []
    ledger = load_ledger(args.ledger)
    report = Report(DECIDES)
    current, before, results = compare(args.contract, args.baseline, open_enums)
    report.fidelity.append(fidelity_line(None, "schema", len(results)))
    changes: list[dict] = []
    contract_path = display_path(args.contract)
    for entry, prior, differ, other in results:
        report.checked("JDOC-EVO-05")
        if differ is None:
            check_new(report, entry, other)
            continue
        path = display_path(entry["file"])
        found, counts = finish(differ, entry, path, True)
        changes += found
        for col, count in counts.items():
            total = sum(count.values())
            share = count["UNDECIDABLE"] * 100 // total if total else 0
            report.note(
                "verdicts",
                f"document={entry['document']} direction={col} safe={count['SAFE']} "
                f"breaking={count['BREAKING']} undecidable={count['UNDECIDABLE']} share={share}%",
            )
        for key in ("direction", "reader"):
            if prior.get(key) != entry.get(key):
                changes.append(
                    {
                        "document": entry["document"],
                        "pointer": f"/{key}",
                        "subjects": [entry["document"]],
                        "path": contract_path,
                        "code": "C01",
                        "rule": "FAM-GATE-14",
                        "severity": "must",
                        "verdict": "BREAKING",
                        "message": f"{key} changed from {prior.get(key)!r} to {entry.get(key)!r}",
                    }
                )
        mine = [c for c in found if c["verdict"] != "INFO" or c["code"] != "D01"]
        broke = any(c["verdict"] == "BREAKING" for c in mine)
        semantic = any(
            r["document"] == entry["document"] and r["rule"] == "semantic" for r in ledger
        )
        check_marker(report, entry, other, read_json(entry["file"]), broke or semantic)
        check_id(report, entry, other, read_json(entry["file"]), broke)
    for doc, prior in before.items():
        if doc not in current:
            changes.append(
                {
                    "document": doc,
                    "pointer": "",
                    "subjects": [doc],
                    "path": display_path(args.baseline / prior["path"]),
                    "code": "B01",
                    "rule": "JDOC-EVO-05",
                    "severity": "must",
                    "verdict": "BREAKING",
                    "message": "root removed",
                }
            )
    if results or changes:
        for rule in DECIDES:
            if rule not in ("FAM-GATE-16", "JSCH-03"):
                report.checked(rule)
    ledger_gate(
        report,
        changes,
        ledger,
        display_path(args.ledger) if args.ledger else "",
        {r[0]["document"] for r in results} | set(before),
    )
    if not args.ledger:
        report.missing("FAM-GATE-16", "ledger")
    known = args.baseline / "KNOWN-MISSES.md"
    if report.findings and results:
        if known.is_file() and known.stat().st_size:
            report.note("info", f"known misses: {display_path(known)}", rule="FAM-GATE-21")
        else:
            report.finding(
                display_path(known),
                "FAM-GATE-21",
                "should",
                "red run and KNOWN-MISSES.md is absent or empty beside the baseline",
            )
    return report.emit(fmt, args.must_only)


def check_new(report: Report, entry: dict, schema: object) -> None:
    for rule in ("JDOC-EVO-09",):
        report.checked(rule)
    value = marker(schema)
    if value is not None and value != 1:
        report.finding(
            display_path(entry["file"]),
            "JDOC-EVO-09",
            "should",
            f"new document starts at schema_version {value}, expected 1",
            pointer=MARKER_PTR,
        )


def check_marker(report: Report, entry: dict, old: object, new: object, bump: bool) -> None:
    before, after = marker(old), marker(new)
    path = display_path(entry["file"])
    if before is None and after is not None:
        report.checked("JDOC-EVO-09")
        if after != 1 and not (after == 2 and bump):
            report.finding(
                path,
                "JDOC-EVO-09",
                "should",
                f"marker introduced at {after}, expected 1",
                pointer=MARKER_PTR,
            )
        return
    if before is None or after is None:
        return
    expected = before + (1 if bump else 0)
    if after != expected:
        why = (
            "a breaking or semantic change needs a bump"
            if bump
            else "no breaking change allows no bump"
        )
        report.finding(
            path,
            "JDOC-EVO-05",
            "must",
            f"schema_version is {after}, expected {expected} ({why})",
            pointer=MARKER_PTR,
        )


def check_id(report: Report, entry: dict, old: object, new: object, broke: bool) -> None:
    if not entry.get("published"):
        return
    found = [
        re.search(r"/v([1-9][0-9]*)\.json$", str(s.get("$id", "")))
        for s in (old, new)
        if isinstance(s, dict)
    ]
    if len(found) != 2 or not all(found):
        return
    before, after = int(found[0].group(1)), int(found[1].group(1))
    report.checked("JSCH-03")
    if broke and after == before:
        report.finding(
            display_path(entry["file"]),
            "JSCH-03",
            "must",
            f"breaking change keeps $id v{before}",
            pointer="/$id",
        )
    elif not broke and after != before:
        report.finding(
            display_path(entry["file"]),
            "JSCH-03",
            "must",
            f"no breaking change but $id moved from v{before} to v{after}",
            pointer="/$id",
        )


def self_test() -> int:
    root = pathlib.Path(__file__).resolve().parent / "fixtures" / "schema_diff"
    cases = sorted(d for d in root.iterdir() if d.is_dir()) if root.is_dir() else []
    if not cases:
        raise Usage(f"no fixtures under {display_path(root)}", "invalid_input")
    failures: list[str] = []
    red: set[str] = set()
    green: set[str] = set()
    msgs: dict[str, str] = {}
    env = {
        "NO_COLOR": "1",
        "PATH": os.environ.get("PATH", ""),
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
    }
    for case in cases:
        spec = tomllib.loads((case / "case.toml").read_text(encoding="utf-8"))
        plain = spec.get("plain", False)
        tail = [] if plain else ["--format", "json"]
        cmd = [
            sys.executable,
            "-I",
            str(pathlib.Path(__file__).resolve()),
            *spec["argv"],
            *tail,
            "--today",
            "2026-12-11",
        ]
        done = subprocess.run(  # noqa: S603 - argv list, interpreter is sys.executable
            cmd, cwd=case, env=env, stdin=subprocess.DEVNULL, capture_output=True, check=False
        )
        text = done.stdout.decode("utf-8", "replace")
        bad = []
        if done.returncode != spec["exit_code"]:
            bad.append(f"exit {done.returncode}, want {spec['exit_code']}")
        if plain:
            lines = text.splitlines()
            ran = (
                {r.strip() for r in lines[-2].removeprefix("ran: ").split(",")}
                if len(lines) > 1
                else set()
            )
            found: set[str] = set()
            if (
                len(lines) < 2
                or not lines[-2].startswith("ran: ")
                or not lines[-1].startswith("did not run: ")
            ):
                bad.append("last two lines are not ran: and did not run:")
            bad += [f"missing {s!r}" for s in spec.get("stdout_contains", []) if s not in text]
        else:
            try:
                doc = strict_loads(done.stdout)
            except StrictJSONError as err:
                doc = {"findings": [], "notes": []}
                bad.append(f"stdout is not JSON: {err}")
            found = {f["rule"] for f in doc.get("findings", [])}
            ran = {x["rule"] for x in doc.get("notes", []) if x["type"] == "ran"}
            idle = {x["rule"] for x in doc.get("notes", []) if x["type"] == "did_not_run"}
            msgs[case.name] = " ".join(f["message"] for f in doc.get("findings", []))
            if "count" in spec and len(doc.get("findings", [])) != spec["count"]:
                bad.append(f"{len(doc.get('findings', []))} findings, want {spec['count']}")
            if found != set(spec["rules"]):
                bad.append(f"rules {sorted(found)}, want {sorted(spec['rules'])}")
            bad += [f"{r} not in ran" for r in spec.get("ran", []) if r not in ran]
            bad += [f"{r} not in did not run" for r in spec.get("did_not_run", []) if r not in idle]
        if (case / "baseline").is_dir() and spec["exit_code"] != 2:
            bad += keyword_check(case)
        if bad:
            failures.append(f"FAIL {case.name}: {'; '.join(bad)}")
        elif spec["exit_code"] == 1:
            red |= found
        elif spec["exit_code"] == 0 and not spec["rules"]:
            green |= ran
    names = {c.name for c in cases}
    need = {f"{code.lower()}-red" for code in CODES} | {
        "wrap_in_oneof",
        "shared_def_one_finding",
        "required_added_one_finding",
    }
    uncovered = [f"case {n} missing" for n in sorted(need - names)]
    uncovered += [f"{r} has no red case" for r in DECIDES if r not in red]
    uncovered += [f"{r} has no green twin" for r in DECIDES if r not in green]
    for code in CODES:
        if f"{code.lower()}-red" in names and code not in msgs.get(
            f"{code.lower()}-red", f"{code}"
        ):
            uncovered.append(f"{code.lower()}-red does not name {code}")
    for line in failures + uncovered:
        print(line if line.startswith("FAIL") else f"FAIL coverage: {line}")
    covered = len(DECIDES) - len({r for r in DECIDES if r not in red or r not in green})
    print(
        f"self-test: {len(cases) - len(failures)} cases passed, {covered} of {len(DECIDES)} rules covered"
    )
    return EXIT_FINDINGS if failures or uncovered else EXIT_CLEAN


def keyword_check(case: pathlib.Path) -> list[str]:
    """FAM-GATE-15: keywords the walk read equal the raw keyword count of both documents."""
    try:
        _, _, results = compare(case / "contract.toml", case / "baseline", [])
    except Usage:
        return []
    out = []
    for entry, _, differ, _ in results:
        if differ is not None and differ.read != differ.raw():
            missed = len(differ.raw() - differ.read)
            out.append(f"{entry['document']}: {missed} keywords not read")
    return out


if __name__ == "__main__":
    sys.exit(run(main, sys.argv[1:], "schema_diff.py"))
