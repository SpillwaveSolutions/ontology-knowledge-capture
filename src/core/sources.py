"""Authorized, pinned access to source bytes.

The order is fixed: authorize against the trusted evidence scope, confine the
path, then open, hash and resolve the anchor. A source that is not granted is
never opened, and its contents never leave this module.
"""
from __future__ import annotations

import datetime as _dt
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .canon import digest, jcs, sha256_hex

ANCHOR_RE = re.compile(r"^(#{1,6}) .*\{#([a-z0-9-]+)\}\s*$")
HEADING_RE = re.compile(r"^ {0,3}(#{1,6})(\s|$)")
# A line such as ```x``` is inline code: the text after an opening fence holds no backtick.
FENCE_RE = re.compile(r"^ {0,3}(`{3,}(?!.*`)|~{3,})")
GRANT_KEYS = ("family", "source_id", "root", "relative_path", "revision", "anchor")
DATE_FIELDS = ("date", "decided", "decision_date", "meeting_date", "created", "updated", "timestamp")
PIN_KEYS = ("family", "source_id", "relative_path", "revision", "anchor")


REASONS = frozenset({"not-granted", "path-escape", "symlink", "missing-file", "sha256-mismatch", "anchor-missing", "malformed-table", "no-table"})


class Refusal(Exception):
    def __init__(self, code: str, entry: dict):
        self.code = code
        self.ref = "ref_" + digest({k: entry.get(k) for k in GRANT_KEYS})[:16]
        self.entry_id = entry.get("entry_id")
        super().__init__(f"{code} {self.ref}")

    def record(self) -> dict:
        # Safe: an opaque reference and a reason code. No path text or content.
        return {"entry_id": self.entry_id, "reason": self.code, "ref": self.ref}


@dataclass
class SourceReader:
    """Opens source files and keeps a log of every path it read."""

    opened: list = field(default_factory=list)

    def read(self, path: Path) -> bytes:
        self.opened.append(str(path.resolve()))
        return path.read_bytes()


@dataclass
class EvidenceScope:
    scope_id: str
    actor: str
    grants: frozenset

    @classmethod
    def from_json(cls, data: dict) -> "EvidenceScope":
        return cls(data["scope_id"], data["actor"],
                   frozenset(jcs({k: g[k] for k in GRANT_KEYS}) for g in data["grants"]))

    def allows(self, entry: dict) -> bool:
        try:
            return jcs({k: entry[k] for k in GRANT_KEYS}) in self.grants
        except KeyError:
            return False


def pin_of(entry: dict, text: str = "") -> dict:
    """The pin of a claim. It also holds the date of the source, when the file's header gives one."""
    return {k: entry[k] for k in PIN_KEYS} | source_date(text)


def source_date(text: str) -> dict:
    """The date in the file's header (its front matter), and the name of the field that gave it."""
    m = re.match(r"\ufeff?---\s*\n(.*?)\n---\s*(\n|$)", text, re.S)
    if not m:
        return {}
    try:
        head = yaml.safe_load(m.group(1))
    except (yaml.YAMLError, ValueError, RecursionError):  # ValueError: a date that does not exist
        return {}
    for k in DATE_FIELDS if isinstance(head, dict) else ():
        try:
            day = re.match(r"(\d{4}-\d\d-\d\d)([Tt ]\d\d?:\d\d.*)?$", str(head.get(k)))
            return {"date": str(_dt.date.fromisoformat(day.group(1))), "date_field": k}
        except (AttributeError, ValueError):
            continue
    return {}


def _fence(line: str, fence: str | None) -> str | None:
    """The code block that is open after this line, by its opening fence."""
    f = FENCE_RE.match(line)
    if not fence:
        return f.group(1) if f else None
    # Only a bare fence of the same kind, at least as long, closes a code block.
    return None if f and f.group(1).startswith(fence) and not line.strip().strip(fence[0]) else fence


def section(text: str, anchor: str) -> str | None:
    """The text under an anchored heading, up to the next heading of its level or above, anchored or not.

    Headings in a code block do not count. None if there is no such section, or if its end is in doubt: a
    code block in it that is never closed, or that holds an anchored heading. The text after that point may
    belong to a section that has no grant."""
    out, level, fence = None, 0, None
    for line in text.splitlines():
        h, m = HEADING_RE.match(line), ANCHOR_RE.match(line)
        was, fence = fence, _fence(line, fence)
        if was:
            if out is not None and h and ANCHOR_RE.match(line.strip()):
                return None
        elif h and out is not None and len(h.group(1)) <= level:
            return "\n".join(out)
        elif m and out is None and m.group(2) == anchor:
            out, level = [], len(m.group(1))
            continue
        if out is not None:
            out.append(line)
    return None if out is None or fence else "\n".join(out)


def open_pinned(entry: dict, fixture_root: Path, scope: EvidenceScope, reader: SourceReader,
                with_text: bool = False):
    """Return the anchored section text of an authorized, pinned source, or raise Refusal.

    With with_text, return (whole file text, section text) so a caller can bind
    derived data to the pinned revision."""
    if not scope.allows(entry):
        raise Refusal("not-granted", entry)
    # A manifest field such as declared_permission is ignored: only the scope grants.
    rp = entry["relative_path"]
    parts = Path(rp).parts
    if Path(rp).is_absolute() or ".." in parts or not parts:
        raise Refusal("path-escape", entry)
    base = (fixture_root / entry["root"]).resolve()
    target = fixture_root / entry["root"] / rp
    probe = target
    while probe != fixture_root and probe != probe.parent:
        if probe.is_symlink():
            raise Refusal("symlink", entry)
        probe = probe.parent
    if base not in target.resolve().parents:
        raise Refusal("path-escape", entry)
    if not target.is_file():
        raise Refusal("missing-file", entry)
    data = reader.read(target)
    actual = sha256_hex(data)
    if actual != entry["sha256"] or actual != entry["revision"]:
        raise Refusal("sha256-mismatch", entry)
    text = data.decode("utf-8")
    body = section(text, entry["anchor"])
    if body is None:
        raise Refusal("anchor-missing", entry)
    return (text, body) if with_text else body


class MalformedTable(ValueError):
    """The rows cannot be read without a guess, so a list from them could be wrong."""


def _cells(line: str) -> list[str]:
    """The cells of a row that starts with a pipe. `\\|` is a pipe inside a cell, and `\\\\` is a backslash that escapes nothing."""
    cells = [""]
    for part in re.findall(r"\\.|\\$|\||[^\\|]+", line[1:]):
        if part == "|":
            cells.append("")
        else:
            cells[-1] += "|" if part == "\\|" else part
    if not cells[-1].strip():  # after the closing pipe
        cells.pop()
    return [c.strip() for c in cells]


def _dashes(line: str) -> bool:
    return line.startswith("|") and "-" in line and set(line) <= set("|-: ")


# These start another block, so they can follow a table without a blank line.
BLOCK_RE = re.compile(r"#{1,6}(\s|$)|>|[-*+]\s|\d+[.)]\s|<|([-*_]\s*){3,}$|\[[^\]]+\]:")


def table(section_text: str) -> list[dict] | None:
    """The rows of the first Markdown table: a header line, a line of dashes, then the rows. None if there is
    no table. A table in a code block is an example, not data."""
    lines, fence = [], None
    for line in section_text.splitlines():
        was, fence = fence, _fence(line, fence)
        lines.append("" if was or fence else line.strip())
    for i, line in enumerate(lines[:-1]):
        if line.startswith("|") and not _dashes(line) and _dashes(lines[i + 1]) and len(_cells(line)) == len(_cells(lines[i + 1])):
            return _rows(_cells(line), lines[i + 2:])
    return None


def _rows(header: list[str], lines: list[str]) -> list[dict]:
    names = [h for h in header if h]
    if len(set(names)) < len(names):
        raise MalformedTable("two columns with the same name")
    rows, end = [], len(lines)
    for n, line in enumerate(lines):
        if not line or BLOCK_RE.match(line):
            end = n
            break
        if _dashes(line):
            continue
        # A row without its outer pipes, or with a cell too many or too few, would move or lose cells.
        if not line.startswith("|") or len(_cells(line)) != len(header):
            raise MalformedTable("a row does not match the header")
        rows.append(dict(zip(header, _cells(line))))
    rest = lines[end:]
    for n, line in enumerate(rest):
        starts = n == 0 or not rest[n - 1].startswith("|")
        if line.startswith("|") and starts and not (n + 1 < len(rest) and _dashes(rest[n + 1])):
            raise MalformedTable("a row is cut off from its table")
    return rows


def parse_rows(section_text: str) -> list[dict]:
    return table(section_text) or []
